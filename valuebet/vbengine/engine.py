"""Motore: quota giusta di mercato, fusione con il modello, selezione value bet, puntate (Kelly frazionato),
registro delle scommesse fittizie, regolamento con risultati e CLV, report."""
from __future__ import annotations

import csv
import datetime as dt
import gzip
import json
import math
import os
from statistics import median

from . import model as mdl
from .data import UK, UTC, Config, Match, load_fixtures, load_history, load_results

SELECTIONS = {"1X2": ("1", "X", "2"), "OU25": ("Over 2.5", "Under 2.5")}

LEDGER_FIELDS = [
    "bet_id", "placed_at", "snapshot_time", "league", "kickoff", "home", "away", "market", "selection",
    "book", "odds", "stake", "p_market", "p_model", "p_final", "ev", "ref_quality", "ref_source", "n_books",
    "status", "score", "pnl", "settled_at", "close_ref_prob", "clv", "close_book_odds",
]


# =========================================================================== valore
def market_reference(book_odds: dict, cfg: Config):
    """Probabilità "giuste" del mercato. Priorità: riferimenti sharp liquidi (Pinnacle, Betfair Exchange),
    altrimenti la media di mercato. Ritorna (probs, qualità, fonte) oppure None."""
    sharp = []
    for b in cfg.sharp:
        o = book_odds.get(b)
        if o and mdl.overround(o) <= cfg.max_sharp_overround:
            sharp.append((b, mdl.fair_probs(o)))
    if sharp:
        n = len(sharp[0][1])
        probs = [sum(p[i] for _, p in sharp) / len(sharp) for i in range(n)]
        return probs, "sharp", "+".join(b for b, _ in sharp)
    avg = book_odds.get("Avg") if cfg.use_consensus else None
    if avg:
        return mdl.fair_probs(avg), "consensus", "Avg"
    return None


def blend(p_mkt, p_mod, w: float) -> list[float]:
    """Fusione geometrica (logaritmica): p ∝ p_mkt^w · p_mod^(1-w)."""
    g = [max(a, 1e-9) ** w * max(b, 1e-9) ** (1 - w) for a, b in zip(p_mkt, p_mod)]
    s = sum(g)
    return [x / s for x in g]


def named_books(book_odds: dict, cfg: Config) -> list[str]:
    return [b for b in book_odds if b not in cfg.aggregates and b not in cfg.reference_only]


def bettable_books(book_odds: dict, cfg: Config) -> list[str]:
    """"*" = tutti i bookmaker presenti tranne i riferimenti sharp, le colonne aggregate e le fonti solo-riferimento."""
    if "*" in cfg.bettable:
        return [b for b in named_books(book_odds, cfg) if b not in cfg.sharp and b not in cfg.not_bettable]
    return [b for b in cfg.bettable if b in book_odds and b not in cfg.reference_only]


def candidates_for_match(m: Match, model_probs: dict | None, cfg: Config) -> list[dict]:
    """Per ogni mercato al massimo una scommessa: l'esito/bookmaker con EV più alto che passa tutti i filtri."""
    out = []
    for market in cfg.markets:
        bo = m.odds.get(market) or {}
        ref = market_reference(bo, cfg)
        if not ref:
            continue
        p_mkt, quality, source = ref
        books = named_books(bo, cfg)
        if len(books) < cfg.min_books.get(market, 3):
            continue
        p_mod = (model_probs or {}).get(market)
        if p_mod is None and cfg.require_agreement:
            continue
        w = cfg.w_sharp if quality == "sharp" else cfg.w_consensus
        p_fin = blend(p_mkt, p_mod, w) if p_mod else list(p_mkt)
        min_ev = cfg.min_ev_sharp if quality == "sharp" else cfg.min_ev_consensus
        confirm = [mdl.fair_probs(bo[c]) for c in cfg.confirm if bo.get(c)]
        best = None
        for i, sel in enumerate(SELECTIONS[market]):
            if cfg.require_agreement and p_mod[i] < p_mkt[i]:
                continue
            for b in bettable_books(bo, cfg):
                price = bo[b][i]
                if not (cfg.min_odds <= price <= cfg.max_odds):
                    continue
                others = [bo[x][i] for x in books if x != b]
                if others and price / median(others) > cfg.max_outlier_ratio:
                    continue  # quota fuori linea: probabile errore palese / quota vecchia
                ev = p_fin[i] * price - 1
                if ev < min_ev or any(pc[i] * price < 1 for pc in confirm):
                    continue
                if best is None or ev > best["ev"]:
                    best = dict(league=m.league, kickoff=m.kickoff, home=m.home, away=m.away,
                                event_key=m.event_key, market=market, sel_index=i, selection=sel, book=b,
                                odds=price, p_market=p_mkt[i], p_model=p_mod[i] if p_mod else None,
                                p_final=p_fin[i], ev=ev, ref_quality=quality, ref_source=source,
                                n_books=len(books))
        if best:
            out.append(best)
    return out


# =========================================================================== puntate
def kelly(p: float, o: float) -> float:
    return max(0.0, (p * o - 1) / (o - 1))


def allocate(cands: list[dict], bankroll: float, open_exposure: float, open_by_event: dict,
             cfg: Config) -> list[tuple[dict, float]]:
    """Kelly frazionato con limiti per scommessa, per partita e sull'esposizione totale."""
    out = []
    exposure = open_exposure
    by_event = dict(open_by_event)
    for c in sorted(cands, key=lambda c: -c["ev"]):
        stake = bankroll * cfg.kelly_fraction * kelly(c["p_final"], c["odds"])
        stake = min(stake, bankroll * cfg.max_stake_pct,
                    bankroll * cfg.max_event_pct - by_event.get(c["event_key"], 0.0),
                    bankroll * cfg.max_open_pct - exposure)
        stake = math.floor(stake / cfg.round_to) * cfg.round_to
        if stake < cfg.min_stake:
            continue
        out.append((c, stake))
        exposure += stake
        by_event[c["event_key"]] = by_event.get(c["event_key"], 0.0) + stake
    return out


def outcome_index(market: str, hg: int, ag: int) -> int:
    if market == "1X2":
        return 0 if hg > ag else (1 if hg == ag else 2)
    if market == "OU25":
        return 0 if hg + ag >= 3 else 1
    raise ValueError(market)


# =========================================================================== stato su disco
def _p(cfg: Config, *names) -> str:
    return os.path.join(cfg.state_dir, *names)


def load_sim(cfg: Config) -> dict | None:
    path = _p(cfg, "sim.json")
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return json.load(f)


def init_sim(cfg: Config, now: dt.datetime | None = None, force: bool = False) -> dict:
    now = now or dt.datetime.now(UTC)
    os.makedirs(cfg.state_dir, exist_ok=True)
    if load_sim(cfg) and not force:
        raise SystemExit("Simulazione già inizializzata (state/sim.json). Usa --force per ricominciare da zero.")
    sim = {"start": now.isoformat(), "end": (now + dt.timedelta(days=cfg.days)).isoformat(),
           "bankroll": cfg.bankroll, "config": cfg.raw}
    with open(_p(cfg, "sim.json"), "w") as f:
        json.dump(sim, f, indent=2, ensure_ascii=False)
    save_ledger(cfg, [])
    with open(_p(cfg, "runs.csv"), "w", newline="") as f:
        csv.writer(f).writerow(["run_at", "snapshot_time", "fixtures_in_window", "candidates", "new_bets",
                                "settled", "open", "bankroll", "note"])
    return sim


def load_ledger(cfg: Config) -> list[dict]:
    path = _p(cfg, "ledger.csv")
    if not os.path.exists(path):
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def save_ledger(cfg: Config, rows: list[dict]) -> None:
    os.makedirs(cfg.state_dir, exist_ok=True)
    tmp = _p(cfg, "ledger.csv.tmp")
    with open(tmp, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=LEDGER_FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in LEDGER_FIELDS})
    os.replace(tmp, _p(cfg, "ledger.csv"))


def _f(x, default=0.0) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def bankroll_now(sim: dict, ledger: list[dict]) -> float:
    return float(sim["bankroll"]) + sum(_f(r["pnl"]) for r in ledger if r["status"] in ("won", "lost", "void"))


# =========================================================================== ciclo
def settle_open(cfg: Config, ledger: list[dict], now: dt.datetime) -> int:
    open_rows = [r for r in ledger if r["status"] == "open"
                 and dt.datetime.fromisoformat(r["kickoff"]) < now - dt.timedelta(hours=2)]
    if not open_rows:
        return 0
    settled = 0
    for league in sorted({r["league"] for r in open_rows}):
        idx = {m.event_key: m for m in load_results(cfg, cfg.current_season, league, max_age_s=1800)}
        for r in open_rows:
            if r["league"] != league:
                continue
            ko = dt.datetime.fromisoformat(r["kickoff"])
            key = f"{league}|{ko.astimezone(UK).date().isoformat()}|{r['home']}|{r['away']}"
            m = idx.get(key)
            if not m or not m.played:
                continue
            i = SELECTIONS[r["market"]].index(r["selection"])
            stake, odds = float(r["stake"]), float(r["odds"])
            won = outcome_index(r["market"], m.fthg, m.ftag) == i
            r["status"] = "won" if won else "lost"
            r["pnl"] = f"{stake * (odds - 1) if won else -stake:.2f}"
            r["score"] = f"{m.fthg}-{m.ftag}"
            r["settled_at"] = now.isoformat()
            close = m.close.get(r["market"]) or {}
            ref = market_reference(close, cfg)
            if ref:
                r["close_ref_prob"] = f"{ref[0][i]:.4f}"
                r["clv"] = f"{odds * ref[0][i] - 1:.4f}"
            if close.get(r["book"]):
                r["close_book_odds"] = f"{close[r['book']][i]:.2f}"
            settled += 1
    return settled


def fit_for_league(cfg: Config, league: str, ref_time: dt.datetime, season: str | None = None):
    cur, hist = load_history(cfg, league, season)
    priors = mdl.promoted_priors(cur, hist, cfg.model)
    return mdl.fit_league(cur + hist, ref_time, cfg.model, priors)


def scan(cfg: Config, fixtures: list[Match], now: dt.datetime, end: dt.datetime) -> tuple[list[dict], list[dict]]:
    """Valuta tutte le partite nella finestra. Ritorna (candidati, righe di audit per ogni esito)."""
    min_ko = now + dt.timedelta(minutes=cfg.min_minutes_before)
    window = [f for f in fixtures if f.league in cfg.leagues and min_ko <= f.kickoff <= end]
    cands, audit = [], []
    for league in sorted({f.league for f in window}):
        ratings = fit_for_league(cfg, league, now)
        known = set(ratings.attack) | set(ratings.priors)
        for f in [x for x in window if x.league == league]:
            probs = None
            if f.home in known and f.away in known and ratings.n_matches > 0:
                probs = mdl.predict_markets(ratings, f.home, f.away, int(cfg.model["max_goals"]))
            cs = candidates_for_match(f, probs, cfg)
            cands += cs
            for market in cfg.markets:
                bo = f.odds.get(market) or {}
                ref = market_reference(bo, cfg)
                for i, sel in enumerate(SELECTIONS[market]):
                    best_b = max(bettable_books(bo, cfg), key=lambda b: bo[b][i], default=None)
                    audit.append({
                        "league": league, "kickoff": f.kickoff.isoformat(), "home": f.home, "away": f.away,
                        "market": market, "selection": sel,
                        "p_market": f"{ref[0][i]:.4f}" if ref else "",
                        "ref": ref[2] if ref else "",
                        "p_model": f"{probs[market][i]:.4f}" if probs else "",
                        "best_book": best_b or "", "best_odds": bo[best_b][i] if best_b else "",
                        "selected": any(c["event_key"] == f.event_key and c["market"] == market
                                        and c["sel_index"] == i for c in cs),
                    })
    return cands, audit


def place_bets(cfg: Config, sim: dict, ledger: list[dict], now: dt.datetime) -> dict:
    end = dt.datetime.fromisoformat(sim["end"])
    fixtures, snap_time, text = load_fixtures(cfg)
    info = {"snapshot_time": snap_time.isoformat() if snap_time else "", "fixtures_in_window": 0,
            "candidates": 0, "new_bets": 0, "note": ""}
    if snap_time is None or now - snap_time > dt.timedelta(hours=cfg.max_snapshot_age_h):
        info["note"] = "quote del file fixtures troppo vecchie: nessuna nuova scommessa"
        return info
    if text:
        snap_dir = _p(cfg, "snapshots")
        os.makedirs(snap_dir, exist_ok=True)
        path = os.path.join(snap_dir, f"fixtures_{snap_time.strftime('%Y%m%dT%H%MZ')}.csv.gz")
        if not os.path.exists(path):
            with gzip.open(path, "wt", encoding="utf-8") as f:
                f.write(text)
    cands, audit = scan(cfg, fixtures, now, end)
    info["fixtures_in_window"] = len({a["home"] + a["away"] + a["kickoff"] for a in audit})
    with open(_p(cfg, "last_scan.csv"), "w", newline="") as f:
        if audit:
            w = csv.DictWriter(f, fieldnames=list(audit[0]))
            w.writeheader()
            w.writerows(audit)
    taken = {(r["league"], r["kickoff"], r["home"], r["away"], r["market"]) for r in ledger}
    cands = [c for c in cands if (c["league"], c["kickoff"].isoformat(), c["home"], c["away"], c["market"]) not in taken]
    info["candidates"] = len(cands)
    bank = bankroll_now(sim, ledger)
    open_rows = [r for r in ledger if r["status"] == "open"]
    by_event = {}
    for r in open_rows:
        ko = dt.datetime.fromisoformat(r["kickoff"])
        k = f"{r['league']}|{ko.astimezone(UK).date().isoformat()}|{r['home']}|{r['away']}"
        by_event[k] = by_event.get(k, 0.0) + float(r["stake"])
    alloc = allocate(cands, bank, sum(float(r["stake"]) for r in open_rows), by_event, cfg)
    n0 = len(ledger)
    for j, (c, stake) in enumerate(alloc, 1):
        ledger.append({
            "bet_id": f"B{n0 + j:04d}", "placed_at": now.isoformat(), "snapshot_time": info["snapshot_time"],
            "league": c["league"], "kickoff": c["kickoff"].isoformat(), "home": c["home"], "away": c["away"],
            "market": c["market"], "selection": c["selection"], "book": c["book"], "odds": f"{c['odds']:.2f}",
            "stake": f"{stake:.2f}", "p_market": f"{c['p_market']:.4f}",
            "p_model": f"{c['p_model']:.4f}" if c["p_model"] is not None else "",
            "p_final": f"{c['p_final']:.4f}", "ev": f"{c['ev']:.4f}", "ref_quality": c["ref_quality"],
            "ref_source": c["ref_source"], "n_books": c["n_books"], "status": "open", "pnl": "",
        })
    info["new_bets"] = len(alloc)
    return info


def run_cycle(cfg: Config, now: dt.datetime | None = None) -> dict:
    now = now or dt.datetime.now(UTC)
    sim = load_sim(cfg)
    if not sim:
        raise SystemExit("Nessuna simulazione: esegui prima `python3 -m vbengine init`.")
    ledger = load_ledger(cfg)
    settled = settle_open(cfg, ledger, now)
    end = dt.datetime.fromisoformat(sim["end"])
    if now < end:
        info = place_bets(cfg, sim, ledger, now)
    else:
        info = {"snapshot_time": "", "fixtures_in_window": 0, "candidates": 0, "new_bets": 0,
                "note": "finestra di 7 giorni chiusa: solo regolamento delle scommesse aperte"}
    save_ledger(cfg, ledger)
    info.update(settled=settled, open=sum(1 for r in ledger if r["status"] == "open"),
                bankroll=round(bankroll_now(sim, ledger), 2), run_at=now.isoformat())
    with open(_p(cfg, "runs.csv"), "a", newline="") as f:
        csv.writer(f).writerow([info["run_at"], info["snapshot_time"], info["fixtures_in_window"],
                                info["candidates"], info["new_bets"], info["settled"], info["open"],
                                info["bankroll"], info["note"]])
    write_report(cfg, now)
    return info


# =========================================================================== report
def summarize(rows: list[dict]) -> dict:
    st = [r for r in rows if r["status"] in ("won", "lost")]
    staked = sum(float(r["stake"]) for r in st)
    pnl = sum(float(r["pnl"]) for r in st)
    exp = sum(float(r["stake"]) * float(r["ev"]) for r in st)
    var = sum((float(r["stake"]) * float(r["odds"])) ** 2 * float(r["p_final"]) * (1 - float(r["p_final"]))
              for r in st)
    clvs = [float(r["clv"]) for r in st if r.get("clv")]
    return {
        "n": len(rows), "settled": len(st), "won": sum(r["status"] == "won" for r in st),
        "open": sum(r["status"] == "open" for r in rows),
        "staked": staked, "pnl": pnl, "roi": pnl / staked if staked else 0.0,
        "expected_pnl": exp, "sd": math.sqrt(var),
        "avg_ev": sum(float(r["ev"]) for r in rows) / len(rows) if rows else 0.0,
        "avg_odds": sum(float(r["odds"]) for r in rows) / len(rows) if rows else 0.0,
        "avg_clv": sum(clvs) / len(clvs) if clvs else None, "n_clv": len(clvs),
        "beat_close": sum(c > 0 for c in clvs) / len(clvs) if clvs else None,
    }


def _eur(x: float) -> str:
    return f"{x:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")


def _pct(x) -> str:
    return "n/d" if x is None else f"{x * 100:+.2f}%"


def _share(x) -> str:
    return "n/d" if x is None else f"{x * 100:.0f}%"


def _clv_cell(r: dict) -> str:
    return f"{float(r['clv']) * 100:+.1f}%" if r.get("clv") else ""


def write_report(cfg: Config, now: dt.datetime | None = None) -> str:
    now = now or dt.datetime.now(UTC)
    sim = load_sim(cfg)
    ledger = load_ledger(cfg)
    s = summarize(ledger)
    bank = bankroll_now(sim, ledger)
    end = dt.datetime.fromisoformat(sim["end"])
    open_stake = sum(float(r["stake"]) for r in ledger if r["status"] == "open")
    open_exp = sum(float(r["stake"]) * float(r["ev"]) for r in ledger if r["status"] == "open")
    status = "IN CORSO" if now < end else ("CONCLUSA" if s["open"] == 0 else "FINESTRA CHIUSA, in attesa di risultati")
    L = [f"# Simulazione value betting — report", "",
         f"_Aggiornato: {now.astimezone(UK).strftime('%d/%m/%Y %H:%M')} (UK) · stato: **{status}**_", "",
         f"- Finestra scommesse: {dt.datetime.fromisoformat(sim['start']).astimezone(UK):%d/%m/%Y %H:%M} → "
         f"{end.astimezone(UK):%d/%m/%Y %H:%M} (UK)",
         f"- Conto iniziale: **{_eur(float(sim['bankroll']))}** · conto attuale (realizzato): **{_eur(bank)}** · "
         f"in gioco: {_eur(open_stake)}",
         f"- Profitto/perdita realizzato: **{_eur(s['pnl'])}** su {_eur(s['staked'])} puntati "
         f"(ROI {_pct(s['roi'])})",
         f"- Scommesse: {s['n']} totali · {s['settled']} chiuse ({s['won']} vinte) · {s['open']} aperte",
         f"- EV medio al momento della giocata: {_pct(s['avg_ev'])} · quota media {s['avg_odds']:.2f}",
         f"- Profitto atteso sulle chiuse (Σ puntata×EV): {_eur(s['expected_pnl'])} · "
         f"deviazione standard ±{_eur(s['sd'])}",
         f"- Intervallo 90% atteso del risultato sulle chiuse: {_eur(s['expected_pnl'] - 1.645 * s['sd'])} … "
         f"{_eur(s['expected_pnl'] + 1.645 * s['sd'])}",
         f"- **CLV medio** (vs chiusura Betfair Exchange/Pinnacle senza margine): {_pct(s['avg_clv'])} "
         f"su {s['n_clv']} scommesse · battuta la chiusura nel "
         f"{_share(s['beat_close'])} dei casi",
         f"- Scommesse aperte: EV atteso {_eur(open_exp)}", ""]
    for title, key in (("Per campionato", "league"), ("Per mercato", "market"), ("Per bookmaker", "book")):
        groups = sorted({r[key] for r in ledger})
        if not groups:
            continue
        L += [f"## {title}", "", "| | Scommesse | Chiuse | Puntato | P/L | ROI | CLV medio |", "|---|---|---|---|---|---|---|"]
        for g in groups:
            t = summarize([r for r in ledger if r[key] == g])
            L.append(f"| {g} | {t['n']} | {t['settled']} | {_eur(t['staked'])} | {_eur(t['pnl'])} | "
                     f"{_pct(t['roi'])} | {_pct(t['avg_clv'])} |")
        L.append("")
    if ledger:
        L += ["## Scommesse", "",
              "| ID | Partita | Inizio (UK) | Mercato | Esito | Book | Quota | Puntata | EV | Stato | Risultato | P/L | CLV |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in ledger[-200:]:
            ko = dt.datetime.fromisoformat(r["kickoff"]).astimezone(UK)
            L.append(f"| {r['bet_id']} | {r['league']} {r['home']} – {r['away']} | {ko:%d/%m %H:%M} | {r['market']} | "
                     f"{r['selection']} | {r['book']} | {r['odds']} | {_eur(float(r['stake']))} | "
                     f"{float(r['ev']) * 100:.1f}% | {r['status']} | {r.get('score', '')} | "
                     f"{_eur(float(r['pnl'])) if r.get('pnl') else ''} | "
                     f"{_clv_cell(r)} |")
        L.append("")
    L += ["## Come leggere questi numeri", "",
          "- In 7 giorni il P/L è dominato dalla varianza: confrontalo con l'intervallo 90% atteso.",
          "- Il **CLV** è l'indicatore più affidabile su campioni piccoli: se è positivo, le quote prese "
          "battevano il mercato efficiente.",
          "- Quote: snapshot di football-data.co.uk (bet365, bwin versioni internazionali); le quote dei siti .it "
          "possono differire leggermente.", ""]
    text = "\n".join(L)
    with open(_p(cfg, "report.md"), "w") as f:
        f.write(text)
    return text

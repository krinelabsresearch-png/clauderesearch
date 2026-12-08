"""Backtest walk-forward su una stagione passata con le stesse regole della simulazione.

Per ogni campionato la stagione viene divisa in blocchi (lun-mer, gio-dom). Il modello viene stimato solo con
le partite giocate prima dell'inizio del blocco; le quote usate sono quelle "di apertura" di football-data
(raccolte il martedì/venerdì), il CLV è calcolato contro la chiusura di Betfair Exchange / Pinnacle."""
from __future__ import annotations

import datetime as dt
import math
from itertools import groupby

from . import model as mdl
from .data import UTC, Config, load_history
from .engine import SELECTIONS, allocate, blend, candidates_for_match, market_reference, outcome_index


def _block_start(t: dt.datetime) -> dt.datetime:
    d = t.astimezone(UTC)
    monday = (d - dt.timedelta(days=d.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    return monday + dt.timedelta(days=3) if d.weekday() >= 3 else monday


def build_dataset(cfg: Config, season: str, leagues: list[str], verbose: bool = True,
                  polymarket: bool = False, pm_shift_h: float = 0.0) -> list[dict]:
    """polymarket=True: aggiunge i prezzi Polymarket (book "PM") allo snapshot e alla chiusura di ogni partita."""
    rows = []
    for lg in leagues:
        cur, hist = load_history(cfg, lg, season)
        if not cur:
            continue
        if polymarket:
            from . import polymarket as pm
            pm.attach(cfg, lg, cur, verbose=verbose, open_shift_h=pm_shift_h)
        priors = mdl.promoted_priors(cur, hist, cfg.model)
        cur.sort(key=lambda m: m.kickoff)
        warm = None
        n0 = len(rows)
        for bstart, ms in groupby(cur, key=lambda m: _block_start(m.kickoff)):
            ms = list(ms)
            train = hist + [m for m in cur if m.kickoff < bstart]
            r = mdl.fit_league(train, bstart, cfg.model, priors, warm=warm)
            warm = r
            for m in ms:
                if m.played:
                    rows.append({"m": m, "block": bstart,
                                 "probs": mdl.predict_markets(r, m.home, m.away, int(cfg.model["max_goals"]))})
        if verbose:
            print(f"  {lg}: {len(rows) - n0} partite")
    return rows


def simulate(cfg: Config, rows: list[dict], clv_cfg: Config | None = None) -> dict:
    """clv_cfg: configurazione da cui prendere il riferimento di chiusura per il CLV (default: cfg). Per
    confrontare riferimenti diversi va tenuta fissa, altrimenti ognuno si misura col proprio metro."""
    clv_cfg = clv_cfg or cfg
    bank = peak = cfg.bankroll
    max_dd = 0.0
    bets = []
    rows = sorted(rows, key=lambda r: r["block"])
    for _, blk in groupby(rows, key=lambda r: r["block"]):
        blk = list(blk)
        by_key = {r["m"].event_key: r["m"] for r in blk}
        cands = [c for r in blk for c in candidates_for_match(r["m"], r["probs"], cfg)]
        for c, stake in allocate(cands, bank, 0.0, {}, cfg):
            m = by_key[c["event_key"]]
            won = outcome_index(c["market"], m.fthg, m.ftag) == c["sel_index"]
            pnl = stake * (c["odds"] - 1) if won else -stake
            ref = market_reference(m.close.get(c["market"]) or {}, clv_cfg)
            clv = c["odds"] * ref[0][c["sel_index"]] - 1 if ref else None
            bets.append({**c, "stake": stake, "pnl": pnl, "clv": clv})
            bank += pnl
        peak = max(peak, bank)
        max_dd = max(max_dd, (peak - bank) / peak)
    staked = sum(b["stake"] for b in bets)
    pnl = sum(b["pnl"] for b in bets)
    clvs = [b["clv"] for b in bets if b["clv"] is not None]
    return {"bets": len(bets), "staked": staked, "pnl": pnl, "roi": pnl / staked if staked else 0.0,
            "final_bank": bank, "max_dd": max_dd,
            "avg_ev": sum(b["ev"] for b in bets) / len(bets) if bets else 0.0,
            "avg_clv": sum(clvs) / len(clvs) if clvs else None,
            "beat_close": sum(c > 0 for c in clvs) / len(clvs) if clvs else None,
            "detail": bets}


def calibration(cfg: Config, rows: list[dict]) -> dict:
    """Log-loss sul mercato 1X2 (più basso = meglio): modello, mercato di apertura, fusione, chiusura."""
    acc = {"modello": [], "mercato_apertura": [], "fusione": [], "mercato_chiusura": []}
    for r in rows:
        m = r["m"]
        op = market_reference(m.odds.get("1X2") or {}, cfg)
        cl = market_reference(m.close.get("1X2") or {}, cfg)
        if not op or not cl or op[1] != "sharp":
            continue
        i = outcome_index("1X2", m.fthg, m.ftag)
        pm = r["probs"]["1X2"]
        acc["modello"].append(-math.log(max(pm[i], 1e-9)))
        acc["mercato_apertura"].append(-math.log(op[0][i]))
        acc["fusione"].append(-math.log(blend(op[0], pm, cfg.w_sharp)[i]))
        acc["mercato_chiusura"].append(-math.log(cl[0][i]))
    return {k: (sum(v) / len(v) if v else None, len(v)) for k, v in acc.items()}


# --------------------------------------------------------------------------- confronto con Polymarket
PM_VARIANTS = [
    ("PS+BFE (attuale)", dict(sharp=["PS", "BFE"], confirm=[])),
    ("PS+BFE+PM (media)", dict(sharp=["PS", "BFE", "PM"], confirm=[])),
    ("solo PM", dict(sharp=["PM"], confirm=[])),
    ("PS+BFE, PM conferma", dict(sharp=["PS", "BFE"], confirm=["PM"])),
]


def pm_subset(rows: list[dict]) -> list[dict]:
    """Partite con prezzo Polymarket allo snapshot e almeno un riferimento sharp classico: stesso campione per tutti."""
    return [r for r in rows if "PM" in (r["m"].odds.get("1X2") or {})
            and any(b in (r["m"].odds.get("1X2") or {}) for b in ("PS", "BFE"))]


def pm_calibration(cfg: Config, rows: list[dict]) -> list[tuple[str, float, float | None, int]]:
    """Log-loss 1X2 (più basso = previsione migliore) di ogni riferimento, all'apertura e alla chiusura,
    sulle sole partite in cui tutti i riferimenti confrontati sono disponibili."""
    out = []
    refs = [("PS+BFE", ["PS", "BFE"]), ("PS+BFE+PM", ["PS", "BFE", "PM"]), ("PM", ["PM"])]
    cfgs = {n: cfg.copy_with(sharp=s, use_consensus=False) for n, s in refs}
    both = [r for r in rows
            if all(market_reference(r["m"].odds.get("1X2") or {}, c) for c in cfgs.values())]
    both_c = [r for r in both
              if all(market_reference(r["m"].close.get("1X2") or {}, c) for c in cfgs.values())]
    for name, c in cfgs.items():
        op = [-math.log(market_reference(r["m"].odds["1X2"], c)[0][outcome_index("1X2", r["m"].fthg, r["m"].ftag)])
              for r in both]
        cl = [-math.log(market_reference(r["m"].close["1X2"], c)[0][outcome_index("1X2", r["m"].fthg, r["m"].ftag)])
              for r in both_c]
        out.append((name, sum(op) / len(op) if op else float("nan"), sum(cl) / len(cl) if cl else None,
                    len(op), len(cl)))
    return out


def pm_compare(cfg: Config, rows: list[dict]) -> list[tuple[str, dict, dict]]:
    """Stesse regole, cambia solo il riferimento della quota giusta. Il CLV è misurato sempre contro la stessa
    chiusura: PS+BFE (metro abituale) e PS+BFE+PM (metro che include Polymarket)."""
    clv_a = cfg.copy_with(sharp=["PS", "BFE"], use_consensus=False)
    clv_b = cfg.copy_with(sharp=["PS", "BFE", "PM"], use_consensus=False)
    out = []
    for name, over in PM_VARIANTS:
        c = cfg.copy_with(use_consensus=False, **over)
        a = simulate(c, rows, clv_a)
        b = simulate(c, rows, clv_b)
        a.pop("detail")
        b.pop("detail")
        out.append((name, a, b))
    return out


def grid(cfg: Config, rows: list[dict]) -> list[dict]:
    """Varia: accordo del modello, peso del mercato, EV minimo, uso della media di mercato senza riferimento sharp."""
    out = []
    for consensus in (False, True):
        for agree in (True, False):
            for w in (0.75, 0.9, 1.0):
                for ev in (0.0, 0.01, 0.02, 0.03, 0.05):
                    c = cfg.copy_with(w_sharp=w, min_ev_sharp=ev, require_agreement=agree,
                                      w_consensus=w, use_consensus=consensus,
                                      min_ev_consensus=max(ev, cfg.min_ev_consensus))
                    s = simulate(c, rows)
                    s.pop("detail")
                    out.append({"consensus": consensus, "agree": agree, "w_market": w, "min_ev": ev, **s})
    return out


def fmt_row(s: dict) -> str:
    clv = "  n/d " if s["avg_clv"] is None else f"{s['avg_clv'] * 100:+6.2f}%"
    return (f"bets {s['bets']:5d}  ROI {s['roi'] * 100:+6.2f}%  P/L {s['pnl']:+10.2f}  "
            f"finale {s['final_bank']:10.2f}  maxDD {s['max_dd'] * 100:5.1f}%  CLV {clv}")

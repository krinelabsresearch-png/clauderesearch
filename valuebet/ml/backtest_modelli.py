"""Backtest della strategia di value betting con i modelli statistici di ml/ al posto del Dixon-Coles del motore.

Stesse regole del motore (vbengine): probabilità = riferimento sharp di apertura (Pinnacle, poi Betfair Exchange)
senza margine (metodo power), scommessa solo sui bookmaker del portafoglio (adm = bet365 e bwin, ampio = tutti),
EV >= 1%, quote 1,30-7,00, quota non fuori linea, almeno 3 bookmaker (2 per l'over/under), al massimo una
scommessa per mercato e partita, Kelly 1/4 con i limiti di config.toml, blocchi lun-mer / gio-dom.
Cambia solo il modello usato come filtro di accordo (o come componente della probabilità nelle strategie nuove).

Previsioni dei modelli: ml/preds/*.parquet (walk-forward, solo informazioni pre-partita), abbinate alle partite
del motore con la stessa chiave di ml/models/motore_dc.py. Il Dixon-Coles del motore viene anche stimato
direttamente con vbengine.backtest.build_dataset (riferimento esatto).

CLV = quota presa × probabilità di chiusura senza margine (power) − 1, contro la chiusura Pinnacle; dove Pinnacle
manca (2026/27) contro la chiusura Betfair Exchange.

Strategie nuove (ml/RISULTATI_MODELLI.md, sezione 6: la chiusura si muove verso XGBoost quando questo si discosta
dall'apertura) con parametri scelti SOLO sulle stagioni 1617-1718 e verificati su 1819-2627.

Uso (dalla cartella valuebet/, un solo processo):
    OMP_NUM_THREADS=1 python3 -m ml.backtest_modelli                # tutto (usa la cache se c'è)
    OMP_NUM_THREADS=1 python3 -m ml.backtest_modelli --verifica     # + confronto esatto col backtest del motore
    OMP_NUM_THREADS=1 python3 -m ml.backtest_modelli --modelli-extra catboost glm stack   # altri modelli come filtro
Cache (riprendibile): stagioni e tabelle in --cache (default /tmp/claude-0/s/213505076758/scratchpad/bt_cache).
"""
from __future__ import annotations

import argparse
import datetime as dt
import math
import os
import pickle
import re
import sys
import time
from statistics import median

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from vbengine import backtest as bt  # noqa: E402
from vbengine import engine  # noqa: E402
from vbengine import model as mdl  # noqa: E402
from vbengine.data import UK, load_config  # noqa: E402

SEASONS = [f"{y:02d}{y + 1:02d}" for y in range(16, 27)]
TUNE = ["1617", "1718"]
TEST = [s for s in SEASONS if s not in TUNE]
DEFAULT_CACHE = "/tmp/claude-0/s/213505076758/scratchpad/bt_cache"
# colonne aggregate di Betbrain (stagioni fino al 2018/19): non sono bookmaker, non si contano e non si scommettono
EXTRA_AGGREGATES = ["BbMx", "BbAv"]
MODELS = {  # nome breve -> file in ml/preds (dc_motore = stima diretta del motore, non da file)
    "motore_dc": "motore_dc", "A": "dixon_coles", "B": "ratings", "C": "gbm", "C+": "gbm_rating"}
MODEL_LABEL = {"dc_motore": "Dixon-Coles del motore (stima diretta)", "motore_dc": "Dixon-Coles del motore (file ml/preds)",
               "A": "A · Dixon-Coles dinamico", "B": "B · Rating", "C": "C · XGBoost",
               "C+": "C+ · XGBoost con rating"}
MKTS = ["1X2", "OU25"]


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# =========================================================================== dati
def _key(lega, date, home, away):
    clean = lambda s: re.sub(r"\W+", "", s.replace("\x92", "'").strip())  # noqa: E731  (come motore_dc)
    return f"{lega}_{date:%Y%m%d}_{clean(home)}_{clean(away)}"


def base_config():
    cfg = load_config(os.path.join(ROOT, "config.toml"))
    return cfg.copy_with(aggregates=list(cfg.aggregates) + EXTRA_AGGREGATES)


def profile_config(name: str):
    c = base_config().for_profile(name)
    return c.copy_with(aggregates=list(c.aggregates) + EXTRA_AGGREGATES)


def season_rows(season: str, cache: str) -> list[dict]:
    """Partite giocate della stagione con blocco e probabilità del Dixon-Coles del motore (build_dataset)."""
    path = os.path.join(cache, f"stagione_{season}.pkl")
    if os.path.exists(path):
        with open(path, "rb") as f:
            return pickle.load(f)
    log(f"stagione {season}: build_dataset del motore (download dove serve + stima Dixon-Coles)...")
    rows = bt.build_dataset(base_config(), season, base_config().leagues, verbose=False)
    for r in rows:
        r["season"] = season
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        pickle.dump(rows, f)
    os.replace(tmp, path)
    log(f"stagione {season}: {len(rows)} partite")
    return rows


def load_preds() -> tuple[dict, dict]:
    ds = pd.read_parquet(os.path.join(ROOT, "ml", "data", "dataset.parquet"),
                         columns=["match_id", "lega", "stagione", "data", "squadra_casa", "squadra_trasf"])
    idx = {_key(lg, d, h, a) + "|" + s: mid for mid, lg, s, d, h, a in
           zip(ds["match_id"], ds["lega"], ds["stagione"], ds["data"], ds["squadra_casa"], ds["squadra_trasf"])}
    preds = {}
    for short, fn in MODELS.items():
        p = pd.read_parquet(os.path.join(ROOT, "ml", "preds", f"{fn}.parquet"),
                            columns=["match_id", "p_casa", "p_pari", "p_trasf", "p_over25"])
        preds[short] = {mid: (a, b, c, o) for mid, a, b, c, o in
                        zip(p["match_id"], p["p_casa"], p["p_pari"], p["p_trasf"], p["p_over25"])}
    return idx, preds


def model_probs(short: str, r: dict, preds: dict) -> dict | None:
    if short == "dc_motore":
        return r["probs"]
    v = preds[short].get(r.get("mid"))
    if v is None:
        return None
    return {"1X2": (v[0], v[1], v[2]), "OU25": (v[3], 1.0 - v[3])}


def _devig(o):
    return mdl.fair_probs(o) if o else None


def best_prices(bo: dict, books: list[str], cfg, n: int):
    """Per ogni esito la quota migliore (e il bookmaker) tra quelli scommettibili che passano i filtri del motore
    (limiti di quota, quota non fuori linea). A parità di esito l'EV cresce con la quota, quindi la scelta del
    motore (EV massimo) coincide con la quota massima; a parità vince il primo bookmaker, come nel motore."""
    out = []
    for i in range(n):
        best = (np.nan, "")
        for b in engine.bettable_books(bo, cfg):
            price = bo[b][i]
            if not (cfg.min_odds <= price <= cfg.max_odds):
                continue
            others = [bo[x][i] for x in books if x != b]
            if others and price / median(others) > cfg.max_outlier_ratio:
                continue
            if np.isnan(best[0]) or price > best[0]:
                best = (price, b)
        out.append(best)
    return out


def market_table(rows: list[dict], preds: dict, profiles: dict, cache: str, season: str) -> pd.DataFrame:
    """Una riga per (partita, mercato) con riferimento sharp, quote migliori per portafoglio, chiusure e modelli."""
    path = os.path.join(cache, f"tabella_{season}.parquet")
    if os.path.exists(path):
        return pd.read_parquet(path)
    cfg = base_config()  # sharp, filtri di quota e margine sono uguali per tutti i portafogli
    clv_cfg = cfg.copy_with(use_consensus=False)
    recs = []
    for r in rows:
        m = r["m"]
        for market in MKTS:
            bo = m.odds.get(market) or {}
            ref = engine.market_reference(bo, cfg)
            if not ref or ref[1] != "sharp":
                continue
            books = engine.named_books(bo, cfg)
            if len(books) < cfg.min_books.get(market, 3):
                continue
            n = len(ref[0])
            rec = {"season": season, "block": r["block"], "event_key": m.event_key, "league": m.league,
                   "mid": r.get("mid"), "market": market, "out": engine.outcome_index(market, m.fthg, m.ftag),
                   "src": ref[2], "n_books": len(books)}
            any_price = False
            for pname, pcfg in profiles.items():
                for i, (price, book) in enumerate(best_prices(bo, books, pcfg, n)):
                    rec[f"pr_{pname}_{i}"] = price
                    rec[f"bk_{pname}_{i}"] = book
                    any_price |= not np.isnan(price)
            if not any_price:
                continue
            cl = m.close.get(market) or {}
            cps, cbf = _devig(cl.get("PS")), _devig(cl.get("BFE"))
            cen = engine.market_reference(cl, clv_cfg)
            for i in range(3):
                rec[f"pm_{i}"] = ref[0][i] if i < n else np.nan
                rec[f"cps_{i}"] = cps[i] if cps and i < n else np.nan
                rec[f"cbf_{i}"] = cbf[i] if cbf and i < n else np.nan
                rec[f"cen_{i}"] = cen[0][i] if cen and i < n else np.nan
            for short in ["dc_motore"] + list(MODELS):
                mp = model_probs(short, r, preds)
                for i in range(3):
                    rec[f"m_{short}_{i}"] = mp[market][i] if mp and i < n else np.nan
            recs.append(rec)
    df = pd.DataFrame(recs)
    df.to_parquet(path + ".tmp", index=False)
    os.replace(path + ".tmp", path)
    return df


def build_all(cache: str, profiles: dict) -> tuple[pd.DataFrame, dict]:
    os.makedirs(cache, exist_ok=True)
    idx, preds = None, None
    tabs, stats = [], {}
    for s in SEASONS:
        tpath = os.path.join(cache, f"tabella_{s}.parquet")
        spath = os.path.join(cache, f"stats_{s}.pkl")
        if os.path.exists(tpath) and os.path.exists(spath):
            tabs.append(pd.read_parquet(tpath))
            with open(spath, "rb") as f:
                stats[s] = pickle.load(f)
            continue
        if idx is None:
            log("lettura previsioni dei modelli e del dataset...")
            idx, preds = load_preds()
        rows = season_rows(s, cache)
        for r in rows:
            m = r["m"]
            r["mid"] = idx.get(_key(m.league, m.kickoff.astimezone(UK).date(), m.home, m.away) + "|" + s)
        log(f"stagione {s}: tabella dei mercati...")
        t = market_table(rows, preds, profiles, cache, s)
        st = {"partite": len(rows), "abbinate": sum(r["mid"] is not None for r in rows)}
        with open(spath, "wb") as f:
            pickle.dump(st, f)
        stats[s] = st
        tabs.append(t)
        log(f"stagione {s}: {st['abbinate']}/{st['partite']} partite abbinate, {len(t)} righe mercato")
    T = pd.concat(tabs, ignore_index=True)
    # stesso universo per tutte le strategie: partite con le previsioni di tutti i modelli
    T = T[T["mid"].notna()].reset_index(drop=True)
    T["block"] = pd.to_datetime(T["block"], utc=True)
    return T, stats


def add_extra_models(T: pd.DataFrame, specs: list[str]) -> pd.DataFrame:
    """Aggiunge le probabilità di altri modelli (ml/preds/<file>.parquet) alla tabella già in cache e una strategia
    "filtro di accordo" per ciascuno: così ogni nuovo modello passa dallo stesso backtest senza ricostruire la cache."""
    is1 = (T["market"] == "1X2").to_numpy()
    for spec in specs:
        short, fn = spec.split("=", 1) if "=" in spec else (spec, spec)
        p = pd.read_parquet(os.path.join(ROOT, "ml", "preds", f"{fn}.parquet")).set_index("match_id")
        sub = p.reindex(T["mid"])
        p1 = sub[["p_casa", "p_pari", "p_trasf"]].to_numpy(float)
        ov = sub["p_over25"].to_numpy(float)
        for i, ou in enumerate((ov, 1 - ov, np.full(len(T), np.nan))):
            T[f"m_{short}_{i}"] = np.where(is1, p1[:, i], ou)
        missing = int(np.isnan(p1[:, 0]).sum())
        if missing:
            log(f"[avviso] {short}: {missing} righe senza previsione (nessuna scommessa con questo filtro)")
        MODEL_LABEL.setdefault(short, short)
        BASE_STRATS.insert(-1, strat(f"{short} (filtro di accordo)", short, 0.0))
    return T


# =========================================================================== strategie
def strat(nome, modello=None, filtro=None, fusione=None, w=0.0, min_ev=0.01, famiglia="base"):
    """modello: modello usato (None = nessuno). filtro: X (prob.) = scommetti solo se modello − mercato >= X
    sull'esito (0 = filtro di accordo del motore; None = nessun filtro). fusione: None (probabilità = mercato),
    "lin" = (1−w)·mercato + w·modello, "log" = pool log-lineare mercato^(1−w)·modello^w (come engine.blend)."""
    return dict(nome=nome, modello=modello, filtro=filtro, fusione=fusione, w=w, min_ev=min_ev, famiglia=famiglia)


def select(T: pd.DataFrame, s: dict, profile: str) -> pd.DataFrame:
    """Applica la strategia a ogni riga (partita, mercato): al massimo una scommessa, l'esito con EV più alto."""
    P = T[[f"pm_{i}" for i in range(3)]].to_numpy()
    PR = T[[f"pr_{profile}_{i}" for i in range(3)]].to_numpy(dtype=float)
    valid = ~np.isnan(PR) & ~np.isnan(P)
    if s["modello"]:
        M = T[[f"m_{s['modello']}_{i}" for i in range(3)]].to_numpy()
    if s["fusione"] == "lin":
        PF = (1 - s["w"]) * P + s["w"] * M
    elif s["fusione"] == "log":
        g = np.maximum(P, 1e-9) ** (1 - s["w"]) * np.maximum(M, 1e-9) ** s["w"]
        g = np.where(np.isnan(P), 0.0, g)
        PF = g / g.sum(axis=1, keepdims=True)
    else:
        PF = P
    if s["filtro"] is not None:
        diff = M - P
        valid &= (diff >= s["filtro"]) if s["filtro"] > 0 else (M >= P)
    EV = PF * PR - 1
    valid &= EV >= s["min_ev"]
    EVm = np.where(valid, EV, -np.inf)
    has = valid.any(axis=1)
    sel = EVm.argmax(axis=1)
    rows = np.nonzero(has)[0]
    sel = sel[rows]
    sub = T.iloc[rows]
    take = lambda pref: sub[[f"{pref}_{i}" for i in range(3)]].to_numpy()[np.arange(len(rows)), sel]  # noqa: E731
    odds = PR[rows, sel]
    cps, cbf, cen = take("cps"), take("cbf"), take("cen")
    clv_close = np.where(~np.isnan(cps), cps, cbf)
    out = pd.DataFrame({
        "season": sub["season"].to_numpy(), "block": sub["block"].to_numpy(), "event_key": sub["event_key"].to_numpy(),
        "league": sub["league"].to_numpy(), "market": sub["market"].to_numpy(), "sel": sel,
        "book": sub[[f"bk_{profile}_{i}" for i in range(3)]].to_numpy()[np.arange(len(rows)), sel],
        "odds": odds, "p_market": P[rows, sel], "p_model": M[rows, sel] if s["modello"] else np.nan,
        "p_final": PF[rows, sel], "ev": EV[rows, sel], "won": (sub["out"].to_numpy() == sel),
        "clv": odds * clv_close - 1, "clv_src": np.where(~np.isnan(cps), "PS", np.where(~np.isnan(cbf), "BFE", "")),
        "clv_motore": odds * cen - 1,
    })
    out["pnl_flat"] = np.where(out["won"], out["odds"] - 1, -1.0)
    return out


def kelly_sim(bets: pd.DataFrame, cfg) -> tuple[pd.DataFrame, dict]:
    """Puntate Kelly come vbengine.backtest.simulate: blocchi in ordine, engine.allocate sul conto di inizio blocco."""
    bank = peak = cfg.bankroll
    max_dd = 0.0
    stakes = np.zeros(len(bets))
    bets = bets.reset_index(drop=True)
    for _, g in bets.groupby("block", sort=True):
        cands = [{"ev": e, "p_final": p, "odds": o, "event_key": k, "_i": i}
                 for i, e, p, o, k in zip(g.index, g["ev"], g["p_final"], g["odds"], g["event_key"])]
        for c, stake in engine.allocate(cands, bank, 0.0, {}, cfg):
            stakes[c["_i"]] = stake
            bank += stake * (c["odds"] - 1) if bets.at[c["_i"], "won"] else -stake
        peak = max(peak, bank)
        max_dd = max(max_dd, (peak - bank) / peak)
    bets = bets.assign(stake=stakes, pnl_kelly=np.where(bets["won"], stakes * (bets["odds"] - 1), -stakes))
    return bets, {"final_bank": bank, "max_dd": max_dd}


# =========================================================================== metriche
def cluster_se(x: np.ndarray, g: np.ndarray) -> float:
    """Errore standard della media con correlazione dentro lo stesso blocco (lun-mer / gio-dom)."""
    n = len(x)
    if n < 2:
        return float("nan")
    r = x - x.mean()
    sums = pd.Series(r).groupby(g).sum().to_numpy()
    G = len(sums)
    if G < 2:
        return float("nan")
    return math.sqrt((sums ** 2).sum() * G / (G - 1)) / n


def metrics(b: pd.DataFrame, kinfo: dict | None = None) -> dict:
    n = len(b)
    out = {"n": n}
    if n == 0:
        return out
    c = b["clv"].dropna()
    pf = b["pnl_flat"].to_numpy()
    cum = np.cumsum(pf[np.argsort(b["block"].to_numpy(), kind="stable")])
    out.update(
        roi_flat=pf.mean(), se_roi=pf.std(ddof=1) / math.sqrt(n) if n > 1 else float("nan"), pnl_flat=pf.sum(),
        dd_flat=float(np.max(np.maximum.accumulate(np.concatenate([[0], cum])) - np.concatenate([[0], cum]))),
        ev=b["ev"].mean(), odds=b["odds"].mean(), n_clv=len(c),
        clv=c.mean() if len(c) else float("nan"),
        se_clv_naive=c.std(ddof=1) / math.sqrt(len(c)) if len(c) > 1 else float("nan"),
        se_clv=cluster_se(c.to_numpy(), b.loc[c.index, "block"].to_numpy()) if len(c) > 1 else float("nan"),
        clv_pos=(c > 0).mean() if len(c) else float("nan"), sum_clv=c.sum(),
        clv_motore=b["clv_motore"].mean(),
    )
    out["z_clv"] = out["clv"] / out["se_clv"] if out["se_clv"] and out["se_clv"] > 0 else float("nan")
    if "stake" in b:
        k = b[b["stake"] > 0]
        st = k["stake"].sum()
        out.update(n_kelly=len(k), staked=st, pnl_kelly=k["pnl_kelly"].sum(),
                   roi_kelly=k["pnl_kelly"].sum() / st if st else float("nan"),
                   clv_kelly=(k["clv"] * k["stake"]).sum() / k.loc[k["clv"].notna(), "stake"].sum()
                   if k["clv"].notna().any() else float("nan"))
    if kinfo:
        out.update(kinfo)
    return out


def run(T: pd.DataFrame, s: dict, profile: str, seasons: list[str], cfg) -> tuple[pd.DataFrame, dict]:
    b = select(T[T["season"].isin(seasons)], s, profile)
    b, kinfo = kelly_sim(b, cfg)
    return b, metrics(b, kinfo)


# =========================================================================== griglia delle strategie nuove
GRID_MODEL = "C+"  # modello delle strategie S1–S4 (cambia con --modello-griglia)


def grid_strategies() -> list[dict]:
    g = []
    for fus in ("lin", "log"):
        for w in (0.05, 0.1, 0.15, 0.2, 0.3):
            for agree in (False, True):
                for ev in (0.01, 0.02):
                    nm = (f"{'lineare' if fus == 'lin' else 'log-lineare'} w={w:.2f}"
                          f"{' + accordo' if agree else ''} EV≥{ev:.0%}")
                    g.append(strat(nm, GRID_MODEL, 0.0 if agree else None, fus, w, ev,
                                   famiglia="S1 fusione lineare" if fus == "lin" else "S2 pool log-lineare"))
    for x in (0.0, 0.005, 0.01, 0.02, 0.03, 0.04, 0.05, 0.075):
        for ev in (0.01, 0.02):
            g.append(strat(f"disaccordo ≥ {x * 100:.1f} pp EV≥{ev:.0%}", GRID_MODEL, x, None, 0.0, ev,
                           famiglia="S3 disaccordo minimo"))
    for w in (0.1, 0.2, 0.3):
        for x in (0.01, 0.02, 0.03):
            g.append(strat(f"lineare w={w:.2f} + disaccordo ≥ {x * 100:.0f} pp", GRID_MODEL, x, "lin", w, 0.01,
                           famiglia="S4 fusione + disaccordo"))
    return g


BASE_STRATS = [
    strat("Motore attuale (DC del motore, stima diretta)", "dc_motore", 0.0),
    strat("DC del motore (file ml/preds)", "motore_dc", 0.0),
    strat("A · Dixon-Coles dinamico", "A", 0.0),
    strat("B · Rating", "B", 0.0),
    strat("C · XGBoost", "C", 0.0),
    strat("C+ · XGBoost con rating", "C+", 0.0),
    strat("Nessun filtro (solo sharp vs soft)", None, None),
]


def tune(T, profile, cfg, min_bets=30):
    rows, best = [], {}
    for s in grid_strategies():
        _, m = run(T, s, profile, TUNE, cfg)
        rows.append((s, m))
        if m["n"] >= min_bets and m.get("sum_clv") is not None:
            fam = s["famiglia"]
            if fam not in best or m["sum_clv"] > best[fam][1]["sum_clv"]:
                best[fam] = (s, m)
    return rows, best


# =========================================================================== formattazione
def pct(x, d=2, sign=True):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    return f"{x * 100:{'+' if sign else ''}.{d}f}%".replace(".", ",")


def num(x, d=1):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    s = f"{x:,.{d}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def ci(m):
    if m.get("n", 0) < 2 or math.isnan(m.get("se_clv", float("nan"))):
        return "–"
    return f"[{pct(m['clv'] - 1.96 * m['se_clv'])}; {pct(m['clv'] + 1.96 * m['se_clv'])}]"


def table(header, rows):
    L = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    L += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return L


MAIN_HDR = ["strategia", "scommesse", "CLV medio", "IC 95%", "z", "CLV>0", "EV medio", "ROI flat (±ES)",
            "P/L flat (u)", "maxDD flat (u)", "Kelly: n", "ROI Kelly", "conto finale", "maxDD Kelly"]


def main_row(name, m):
    if m["n"] == 0:
        return [name, 0] + ["–"] * (len(MAIN_HDR) - 2)
    return [name, m["n"], pct(m["clv"]), ci(m), num(m["z_clv"], 1), pct(m["clv_pos"], 0, False), pct(m["ev"]),
            f"{pct(m['roi_flat'], 1)} (±{pct(m['se_roi'], 1, False)})", num(m["pnl_flat"]), num(m["dd_flat"]),
            m["n_kelly"], pct(m["roi_kelly"], 1), num(m["final_bank"], 0) + " €", pct(m["max_dd"], 1, False)]


def season_table(results, seasons):
    hdr = ["strategia"] + [f"{s[:2]}/{s[2:]}" for s in seasons] + ["stagioni CLV>0"]
    rows = []
    for name, b in results:
        cells, pos = [], 0
        for s in seasons:
            x = b[b["season"] == s]
            m = metrics(x)
            if m["n"] == 0:
                cells.append("0")
                continue
            pos += m["clv"] > 0
            cells.append(f"{pct(m['clv'], 1)} ({m['n']})")
        rows.append([name] + cells + [f"{pos}/{len(seasons)}"])
    return table(hdr, rows)


def season_roi_table(results, seasons):
    hdr = ["strategia"] + [f"{s[:2]}/{s[2:]}" for s in seasons]
    rows = []
    for name, b in results:
        rows.append([name] + [pct(metrics(b[b["season"] == s]).get("roi_flat"), 0) for s in seasons])
    return table(hdr, rows)


def market_tbl(results):
    hdr = ["strategia", "1X2: n", "1X2: CLV (z)", "1X2: ROI flat", "OU2,5: n", "OU2,5: CLV (z)", "OU2,5: ROI flat"]
    rows = []
    for name, b in results:
        r = [name]
        for mk in MKTS:
            m = metrics(b[b["market"] == mk])
            if m["n"] == 0:
                r += [0, "–", "–"]
            else:
                r += [m["n"], f"{pct(m['clv'])} ({num(m['z_clv'], 1)})", pct(m["roi_flat"], 1)]
        rows.append(r)
    return table(hdr, rows)


def overlap(b1: pd.DataFrame, b2: pd.DataFrame, n1: str, n2: str):
    k = ["event_key", "market", "sel"]
    a = b1.set_index(k)
    c = b2.set_index(k)
    common = a.index.intersection(c.index)
    only1 = a.index.difference(c.index)
    only2 = c.index.difference(a.index)
    rows = []
    for lab, df in ((f"in entrambe", a.loc[common]), (f"solo {n1}", a.loc[only1]), (f"solo {n2}", c.loc[only2])):
        m = metrics(df.reset_index())
        rows.append((lab, m))
    return rows


# =========================================================================== la chiusura è imparziale rispetto al modello?
def closing_bias(T: pd.DataFrame) -> list[str]:
    """Su TUTTE le partite 1X2 con Pinnacle (apertura e chiusura), esiti casa e trasferta, x = modello − apertura:
    (a) chiusura − apertura = β·x  (il mercato si muove verso il modello?)
    (b) esito − chiusura   = β·x  (dopo il movimento, il modello aggiunge ancora qualcosa? 0 = chiusura imparziale)
    (c) esito − apertura   = β·x
    Errori standard raggruppati per blocco (lun-mer / gio-dom). Se (a) > 0 ma (b) < 0, il CLV ottenuto filtrando
    col modello sovrastima il vantaggio vero: la chiusura si sposta verso il modello più di quanto dicano gli esiti."""
    t0 = T[(T["market"] == "1X2") & T["cps_0"].notna() & T["src"].str.contains("PS")]
    rows = []
    for per, ss in (("1617–1718", TUNE), ("1819–2627", TEST)):
        t = t0[t0["season"].isin(ss)]
        for mod in ["dc_motore", "A", "B", "C", "C+"]:
            x = np.concatenate([(t[f"m_{mod}_{i}"] - t[f"pm_{i}"]).to_numpy() for i in (0, 2)])
            g = np.concatenate([t["block"].to_numpy()] * 2)
            ys = {"a": np.concatenate([(t[f"cps_{i}"] - t[f"pm_{i}"]).to_numpy() for i in (0, 2)]),
                  "b": np.concatenate([((t["out"] == i) - t[f"cps_{i}"]).to_numpy() for i in (0, 2)]),
                  "c": np.concatenate([((t["out"] == i) - t[f"pm_{i}"]).to_numpy() for i in (0, 2)])}
            cells = []
            for k in "abc":
                y = ys[k].astype(float)
                sxx = (x * x).sum()
                b = (x * y).sum() / sxx
                s = pd.Series(x * (y - b * x)).groupby(g).sum().to_numpy()
                se = math.sqrt((s ** 2).sum()) / sxx
                cells.append(f"{num(b, 3)} ({num(b / se, 1)})")
            rows.append([per, MODEL_LABEL[mod], len(t)] + cells)
    return table(["stagioni", "modello", "partite", "(a) chiusura − apertura: β (t)",
                  "(b) esito − chiusura: β (t)", "(c) esito − apertura: β (t)"], rows)


# =========================================================================== verifica col motore
def verify(T_all_cache: str, profiles: dict, seasons: list[str]) -> list[str]:
    """Confronto esatto con vbengine.backtest.simulate (stesse partite, stessa configurazione del portafoglio)."""
    idx, preds = load_preds()
    L = []
    for s in seasons:
        rows = season_rows(s, T_all_cache)
        uni = []
        for r in rows:
            m = r["m"]
            r["mid"] = idx.get(_key(m.league, m.kickoff.astimezone(UK).date(), m.home, m.away) + "|" + s)
            if r["mid"] is not None:
                uni.append(r)
        T = pd.read_parquet(os.path.join(T_all_cache, f"tabella_{s}.parquet"))
        T = T[T["mid"].notna()].reset_index(drop=True)
        T["block"] = pd.to_datetime(T["block"], utc=True)
        for pname, pcfg in profiles.items():
            for label, short, agree in (("DC motore", "dc_motore", True), ("nessun filtro", None, False),
                                        ("C+", "C+", True), ("DC file", "motore_dc", True)):
                c = pcfg.copy_with(require_agreement=agree)
                er = [dict(r, probs=model_probs(short, r, preds) if short else r["probs"]) for r in uni]
                e = bt.simulate(c, er)
                eset = {(d["event_key"], d["market"], d["sel_index"], d["book"], d["stake"]) for d in e["detail"]}
                st = strat(label, short, 0.0 if agree else None)
                b, k = run(T, st, pname, [s], pcfg)
                bk = b[b["stake"] > 0]
                mset = set(zip(bk["event_key"], bk["market"], bk["sel"], bk["book"], bk["stake"]))
                same = eset == mset
                L.append(f"| {s} | {pname} | {label} | {len(eset)} | {len(mset)} | {'sì' if same else 'NO'} | "
                         f"{num(e['final_bank'], 2)} | {num(k['final_bank'], 2)} |")
                log(L[-1])
        # Dixon-Coles stimato dal motore vs file ml/preds/motore_dc.parquet (stesse scommesse?)
        for pname, pcfg in profiles.items():
            b1 = select(T, strat("x", "dc_motore", 0.0), pname)
            b2 = select(T, strat("x", "motore_dc", 0.0), pname)
            k1 = set(zip(b1["event_key"], b1["market"], b1["sel"]))
            k2 = set(zip(b2["event_key"], b2["market"], b2["sel"]))
            L.append(f"| {s} | {pname} | DC stima diretta vs file | {len(k1)} | {len(k2)} | "
                     f"comuni {len(k1 & k2)} | | |")
            log(L[-1])
    return L


# =========================================================================== main
def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default=DEFAULT_CACHE)
    ap.add_argument("--profili", default="adm,ampio")
    ap.add_argument("--verifica", action="store_true", help="confronto esatto con vbengine.backtest.simulate")
    ap.add_argument("--verifica-stagioni", default="2324,1718,2627")
    ap.add_argument("--out", default=None, help="file markdown delle tabelle (default: <cache>/tabelle.md)")
    ap.add_argument("--modello-griglia", default="C+",
                    help="modello usato dalle strategie tarate S1–S4 (es. stack_v2, se aggiunto con --modelli-extra)")
    ap.add_argument("--modelli-extra", nargs="*", default=[],
                    help="altri modelli da provare come filtro: nome=file (file in ml/preds senza .parquet)")
    a = ap.parse_args(argv)
    names = a.profili.split(",")
    profiles = {p: profile_config(p) for p in ("adm", "ampio")}  # la tabella contiene sempre entrambi
    T, stats = build_all(a.cache, profiles)
    T = add_extra_models(T, a.modelli_extra)
    global GRID_MODEL
    GRID_MODEL = a.modello_griglia
    log(f"righe mercato nell'universo comune: {len(T)}")
    L = ["# Tabelle generate da ml/backtest_modelli.py", "",
         f"Generato il {dt.datetime.now():%Y-%m-%d %H:%M}.", ""]
    L += ["## Partite", ""]
    L += table(["stagione", "partite giocate (motore)", "abbinate alle previsioni", "righe mercato (sharp + filtri)",
                "di cui 1X2", "di cui OU2,5"],
               [[s, stats[s]["partite"], stats[s]["abbinate"], int((T["season"] == s).sum()),
                 int(((T["season"] == s) & (T["market"] == "1X2")).sum()),
                 int(((T["season"] == s) & (T["market"] == "OU25")).sum())] for s in SEASONS])
    L.append("")
    L += ["## La chiusura Pinnacle è imparziale rispetto al modello? (tutte le partite, esiti casa e trasferta)", ""]
    L += closing_bias(T)
    L.append("")
    if a.verifica:
        L += ["## Verifica: stesse scommesse del backtest del motore", "",
              "| stagione | portafoglio | filtro | scommesse motore | scommesse script | identiche | conto motore | conto script |",
              "|---|---|---|---|---|---|---|---|"]
        L += verify(a.cache, profiles, a.verifica_stagioni.split(","))
        L.append("")
    detail_dir = os.path.join(a.cache, "scommesse")
    os.makedirs(detail_dir, exist_ok=True)
    for p in names:
        cfg = profiles[p]
        log(f"[{p}] taratura delle strategie nuove su {TUNE}...")
        grid_rows, best = tune(T, p, cfg)
        chosen = [dict(best[f][0], nome=f"{f}: {best[f][0]['nome']}") for f in sorted(best)]
        strats = BASE_STRATS + chosen
        res_test, res_tune, res_all = [], [], []
        for s in strats:
            b, m = run(T, s, p, TEST, cfg)
            bt_, mt = run(T, s, p, TUNE, cfg)
            res_test.append((s, b, m))
            res_tune.append((s, bt_, mt))
            b.assign(strategia=s["nome"]).to_csv(os.path.join(detail_dir, f"{p}_{re.sub(r'\W+', '_', s['nome'])[:60]}.csv"),
                                                  index=False)
        L += [f"## Portafoglio {p} ({', '.join(cfg.bettable)})", ""]
        L += [f"### {p}: verifica fuori campione 1819–2627 (Kelly: conto continuo da {num(cfg.bankroll, 0)} €)", ""]
        L += table(MAIN_HDR, [main_row(s["nome"], m) for s, _, m in res_test])
        L.append("")
        L += [f"### {p}: stagioni di taratura 1617–1718", ""]
        L += table(MAIN_HDR, [main_row(s["nome"], m) for s, _, m in res_tune])
        L.append("")
        L += [f"### {p}: CLV per stagione (fuori campione; tra parentesi le scommesse)", ""]
        L += season_table([(s["nome"], b) for s, b, _ in res_test], TEST)
        L.append("")
        L += [f"### {p}: ROI a puntata fissa per stagione (fuori campione)", ""]
        L += season_roi_table([(s["nome"], b) for s, b, _ in res_test], TEST)
        L.append("")
        L += [f"### {p}: per mercato (fuori campione)", ""]
        L += market_tbl([(s["nome"], b) for s, b, _ in res_test])
        L.append("")
        # sovrapposizione DC del motore vs C+ (indici cercati per nome: i modelli extra spostano le posizioni)
        idx = {st["nome"]: i for i, (st, _, _) in enumerate(res_test)}
        i_dc, i_cp, i_nf = (idx["Motore attuale (DC del motore, stima diretta)"], idx["C+ · XGBoost con rating"],
                            idx["Nessun filtro (solo sharp vs soft)"])
        bd = res_test[i_dc][1]
        bc = res_test[i_cp][1]
        L += [f"### {p}: scommesse in comune tra filtro DC del motore e filtro C+ (fuori campione)", ""]
        ov = overlap(bd, bc, "DC motore", "C+")
        L += table(["gruppo", "scommesse", "CLV medio", "IC 95%", "z", "ROI flat"],
                   [[lab, m["n"], pct(m.get("clv")), ci(m), num(m.get("z_clv"), 1), pct(m.get("roi_flat"), 1)]
                    for lab, m in ov])
        def diff_line(ov, lab):
            if ov[1][1]["n"] > 1 and ov[2][1]["n"] > 1:
                d = ov[2][1]["clv"] - ov[1][1]["clv"]
                se = math.sqrt(ov[1][1]["se_clv"] ** 2 + ov[2][1]["se_clv"] ** 2)
                return [f"- {lab}: {pct(d)}, z = {num(d / se, 1)} "
                        f"(solo DC {ov[1][1]['n']} scommesse, solo C+ {ov[2][1]['n']})."]
            return []
        L += ["", "Differenza di CLV medio tra le scommesse scelte solo da C+ e quelle scelte solo dal DC del motore:"]
        L += diff_line(ov, "tutte le stagioni 1819–2627")
        nocovid = [s for s in TEST if s not in ("1920", "2021")]
        ov2 = overlap(bd[bd["season"].isin(nocovid)], bc[bc["season"].isin(nocovid)], "DC motore", "C+")
        L += diff_line(ov2, "escluse 1920 e 2021 (stagioni COVID)")
        # stagione per stagione: CLV medio C+ − DC del motore
        cells, wins = [], 0
        for s in TEST:
            m1, m2 = metrics(bd[bd["season"] == s]), metrics(bc[bc["season"] == s])
            if m1["n"] and m2["n"]:
                d = m2["clv"] - m1["clv"]
                wins += d > 0
                cells.append(pct(d, 1))
            else:
                cells.append("–")
        L += ["", f"CLV medio filtro C+ − filtro DC del motore, per stagione:", ""]
        L += table([f"{s[:2]}/{s[2:]}" for s in TEST] + ["C+ meglio"], [cells + [f"{wins}/{len(TEST)}"]])
        # il filtro C+ separa le scommesse buone? (scommesse senza filtro tenute / scartate da C+)
        bn = res_test[i_nf][1]
        ov3 = overlap(bn, bc, "nessun filtro", "C+")
        L += ["", f"Scommesse senza filtro tenute o scartate dal filtro C+ (e, sotto, dal filtro DC del motore):", ""]
        ov4 = overlap(bn, bd, "nessun filtro", "DC motore")
        L += table(["gruppo", "scommesse", "CLV medio", "IC 95%", "z", "ROI flat"],
                   [[lab, m["n"], pct(m.get("clv")), ci(m), num(m.get("z_clv"), 1), pct(m.get("roi_flat"), 1)]
                    for lab, m in [("tenute da C+", ov3[0][1]), ("scartate da C+", ov3[1][1]),
                                   ("tenute dal DC motore", ov4[0][1]), ("scartate dal DC motore", ov4[1][1])]])
        # stagione per stagione (anche taratura): ROI flat delle scommesse tenute e scartate da C+
        bn_all = pd.concat([res_tune[i_nf][1], bn])
        bc_all = pd.concat([res_tune[i_cp][1], bc])
        kc = set(zip(bc_all["event_key"], bc_all["market"], bc_all["sel"]))
        kept = np.array([k in kc for k in zip(bn_all["event_key"], bn_all["market"], bn_all["sel"])])
        hdr, c1, c2 = [], ["ROI flat tenute da C+"], ["ROI flat scartate da C+"]
        for s in SEASONS:
            x = bn_all[bn_all["season"] == s]
            kk = kept[(bn_all["season"] == s).to_numpy()]
            hdr.append(f"{s[:2]}/{s[2:]}{' (tar.)' if s in TUNE else ''}")
            c1.append(f"{pct(x['pnl_flat'][kk].mean(), 0)} ({int(kk.sum())})")
            c2.append(f"{pct(x['pnl_flat'][~kk].mean(), 0)} ({int((~kk).sum())})")
        L += ["", "ROI flat per stagione delle scommesse senza filtro tenute / scartate da C+ (tra parentesi il numero):", ""]
        L += table(["gruppo"] + hdr, [c1, c2])
        # differenza tra risultato e CLV: il ROI conferma il CLV?
        L += ["", "Controllo: ROI flat − CLV (se il CLV misura il vantaggio vero, la differenza è ~0):", ""]
        rr = []
        for s, b, m in res_test:
            g = b["pnl_flat"] - b["clv"]
            g = g.dropna()
            if len(g) > 1:
                rr.append([s["nome"], len(g), pct(g.mean(), 1), num(g.mean() / (g.std(ddof=1) / math.sqrt(len(g))), 1)])
        L += table(["strategia", "scommesse", "ROI − CLV", "z (ES semplice)"], rr)
        # CLV medio del motore: contro la media PS+BFE con filtro sul margine (metrica di vbengine)
        dmc = res_test[i_dc][2]
        L += ["", f"CLV del motore attuale con la metrica di vbengine (media chiusura PS+BFE): {pct(dmc['clv_motore'])}."]
        # strategie nuove sullo stesso sottoinsieme di partite del filtro DC
        L.append("")
        L += [f"### {p}: griglia delle strategie nuove ({GRID_MODEL}) — taratura 1617–1718 e, solo per controllo, 1819–2627", "",
              "La scelta è fatta sulla colonna \"taratura\" (criterio: somma del CLV = profitto atteso a puntata fissa, "
              "con almeno 30 scommesse); la colonna di verifica NON è stata usata per scegliere.", ""]
        gr = []
        for s, mt in grid_rows:
            _, mv = run(T, s, p, TEST, cfg)
            mark = " **(scelta)**" if any(s is best[f][0] for f in best) else ""
            gr.append([s["famiglia"], s["nome"] + mark, mt["n"], pct(mt.get("clv")), num(mt.get("sum_clv")),
                       mv["n"], pct(mv.get("clv")), num(mv.get("z_clv"), 1), num(mv.get("sum_clv")),
                       pct(mv.get("roi_flat"), 1)])
        L += table(["famiglia", "strategia", "tar.: n", "tar.: CLV", "tar.: ΣCLV (u)", "ver.: n", "ver.: CLV",
                    "ver.: z", "ver.: ΣCLV (u)", "ver.: ROI flat"], gr)
        L.append("")
    out = a.out or os.path.join(a.cache, "tabelle.md")
    with open(out, "w") as f:
        f.write("\n".join(L) + "\n")
    log(f"scritto {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

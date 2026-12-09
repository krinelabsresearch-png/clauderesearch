"""Strategia "al contrario" (scommettere quando Pinnacle va contro il modello) provata con tutti i modelli.

Ipotesi dell'utente: se al modello si va contro, non serve un modello sofisticato. Per ogni modello (dal Dixon-Coles
del motore allo stacking v2) e per un modello di controllo ingenuo ("frequenze": solo le frequenze storiche
1/X/2 e over 2,5 della lega nelle stagioni precedenti, nessuna squadra) si calcolano, con le regole del motore:

- X0: scommesse del motore (EV >= 1% contro Pinnacle di apertura) solo dove Pinnacle > modello sull'esito;
- X1, X2: idem con Pinnacle − modello >= 1 / 2 punti percentuali;
- N05, N10: probabilità = Pinnacle + λ·(Pinnacle − modello) con λ = 0,05 / 0,10, poi EV >= 1%.

Taratura 2016/17–2017/18 e verifica 2018/19–2026/27, stesso universo di partite per tutti i modelli.
Uso (da valuebet/):  OMP_NUM_THREADS=1 python3 -m ml.backtest_contrario_modelli
"""
from __future__ import annotations

import argparse
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ml import backtest_conferma as BC  # noqa: E402
from ml import backtest_contrario as BX  # noqa: E402
from ml import backtest_modelli as B  # noqa: E402

TUNE, TEST = B.TUNE, B.TEST
NATIVE = ["dc_motore", "A", "B", "C", "C+"]
EXTRA = ["dixon_coles_v2", "ratings_v2", "rf", "rf_v2", "catboost", "catboost_v2", "glm", "glm_v2", "lgbm",
         "xgb_v2", "stack_v2"]
LABEL = {"freq": "frequenze di lega (controllo ingenuo)", "dc_motore": "Dixon-Coles del motore",
         "A": "A · Dixon-Coles dinamico", "B": "B · Rating", "C": "C · XGBoost", "C+": "C+ · XGBoost con rating"}
STRATS = [("X", 0.0, "X0"), ("X", 0.01, "X1"), ("X", 0.02, "X2"), ("N", 0.05, "N05"), ("N", 0.10, "N10")]


def add_frequency_model(T: pd.DataFrame) -> pd.DataFrame:
    """Frequenze 1/X/2 e over 2,5 della lega in tutte le stagioni PRECEDENTI (dal 2012/13): nessuna informazione
    sulle squadre né sulla stagione in corso."""
    ds = pd.read_parquet(os.path.join(ROOT, "ml", "data", "dataset.parquet"),
                         columns=["match_id", "lega", "stagione", "target_esito", "target_over25"])
    g = (ds.assign(h=ds["target_esito"].eq("H"), d=ds["target_esito"].eq("D"), a=ds["target_esito"].eq("A"),
                   o=ds["target_over25"].astype(float))
         .groupby(["lega", "stagione"])[["h", "d", "a", "o"]].agg(["sum", "count"]))
    rates = {}
    for lg, sub in g.groupby(level=0):
        cum = sub.droplevel(0).sort_index().cumsum().shift(1)  # solo stagioni precedenti
        for s, r in cum.iterrows():
            if pd.notna(r[("h", "count")]) and r[("h", "count")] > 0:
                rates[(lg, s)] = tuple(r[(c, "sum")] / r[(c, "count")] for c in "hdao")
    lg = ds.set_index("match_id")["lega"]
    R = np.array([rates.get((lg.get(m), s), (np.nan,) * 4) for m, s in zip(T["mid"], T["season"])], dtype=float)
    is1 = (T["market"] == "1X2").to_numpy()
    T["m_freq_0"] = np.where(is1, R[:, 0], R[:, 3])
    T["m_freq_1"] = np.where(is1, R[:, 1], 1 - R[:, 3])
    T["m_freq_2"] = np.where(is1, R[:, 2], np.nan)
    return T


def ll_1x2(T: pd.DataFrame, mod: str) -> float:
    t = T[(T["market"] == "1X2") & T["season"].isin(TEST)]
    M = t[[f"m_{mod}_{i}" for i in range(3)]].to_numpy(float)
    return float(-np.mean(np.log(np.clip(M[np.arange(len(t)), t["out"].astype(int).to_numpy()], 1e-12, None))))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default=B.DEFAULT_CACHE)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--out", default=os.path.join(ROOT, "ml", "backtest_report", "tabelle_contrario_modelli.md"))
    a = ap.parse_args(argv)
    profiles = {p: B.profile_config(p) for p in ("adm", "ampio")}
    T, _ = B.build_all(a.cache, profiles)
    T = B.add_extra_models(T, EXTRA)
    T = add_frequency_model(T)
    models = ["freq"] + NATIVE + EXTRA
    ok = np.ones(len(T), dtype=bool)
    for m in models:
        ok &= T[f"m_{m}_0"].notna().to_numpy()
    T = T[ok].reset_index(drop=True)
    B.log(f"universo comune: {len(T)} righe mercato")
    t1 = T[(T["market"] == "1X2") & T["season"].isin(TEST)]
    P1 = t1[["pm_0", "pm_1", "pm_2"]].to_numpy(float)
    ll_pin = float(-np.mean(np.log(P1[np.arange(len(t1)), t1["out"].astype(int).to_numpy()])))
    L = ["# Strategia \"al contrario\" con tutti i modelli", "",
         "Tabelle generate da `ml/backtest_contrario_modelli.py`. X0 = scommesse del motore solo dove Pinnacle > "
         "modello; X1/X2 = Pinnacle − modello ≥ 1/2 pp; N05/N10 = probabilità Pinnacle + λ·(Pinnacle − modello). "
         "ROI a puntata fissa; tra parentesi le scommesse. Log-loss 1X2 del modello sulle stesse partite "
         f"(verifica; Pinnacle apertura = {ll_pin:.4f}).", ""]
    for p in ("adm", "ampio"):
        cfg = profiles[p]
        _, mP_t = BX.run(T, "stack_v2", p, TUNE, cfg, "P", None)
        bP_v, mP_v = BX.run(T, "stack_v2", p, TEST, cfg, "P", None)
        L += [f"## Portafoglio {p} ({', '.join(cfg.bettable)})", "",
              f"Riferimento P (solo distanza da Pinnacle): taratura {B.pct(mP_t['roi_flat'], 1)} ({mP_t['n']}), "
              f"verifica {B.pct(mP_v['roi_flat'], 1)} ({mP_v['n']}), conto Kelly finale in verifica "
              f"{B.num(mP_v['final_bank'], 0)} €.", ""]
        rows_v, rows_t, rows_w = [], [], []
        for mod in models:
            lab = LABEL.get(mod, mod)
            ver, tun = {}, {}
            for kind, par, short in STRATS:
                ver[short] = BX.run(T, mod, p, TEST, cfg, kind, par)
                tun[short] = BX.run(T, mod, p, TUNE, cfg, kind, par)[1]
            cell = lambda m: f"{B.pct(m['roi_flat'], 1)} ({m['n']})" if m["n"] else "–"  # noqa: E731
            bs = BC.block_bootstrap(bP_v, ver["X1"][0], a.boot)
            rows_v.append([lab, f"{ll_1x2(T, mod):.4f}"] + [cell(ver[s][1]) for _, _, s in STRATS]
                          + [B.num(ver["X1"][1]["final_bank"], 0) + " €", B.pct(bs["roi"][3], 0, sign=False)])
            rows_t.append([lab] + [cell(tun[s]) for _, _, s in STRATS])
            bx = ver["X0"][0].dropna(subset=["clv"])
            pc = (bx["clv"] + 1) / bx["odds"]
            rows_w.append([lab, len(bx), B.pct(bx["p_model"].mean(), 2, sign=False),
                           B.pct(bx["p_market"].mean(), 2, sign=False), B.pct(pc.mean(), 2, sign=False),
                           B.pct(bx["won"].mean(), 2, sign=False),
                           B.pct(bx["won"].mean() - bx["p_market"].mean(), 2)])
            B.log(f"[{p}] {mod}: fatto")
        L += [f"### {p}: verifica 2018/19–2026/27", ""]
        L += B.table(["modello", "log-loss 1X2", "X0", "X1", "X2", "N05", "N10", "X1: conto Kelly",
                      "P(X1 meglio di P)"], rows_v) + [""]
        L += [f"### {p}: taratura 2016/17–2017/18", ""]
        L += B.table(["modello", "X0", "X1", "X2", "N05", "N10"], rows_t) + [""]
        L += [f"### {p}: chi aveva ragione sulle scommesse X0 (verifica)", ""]
        L += B.table(["modello", "scommesse", "modello", "Pinnacle apertura", "Pinnacle chiusura",
                      "frequenza osservata", "osservata − apertura"], rows_w) + [""]
    with open(a.out, "w") as f:
        f.write("\n".join(L) + "\n")
    B.log(f"scritto {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Stacking: combinazione log-lineare delle matrici dei punteggi di più modelli, con pesi stimati walk-forward.

Per ogni stagione s, i pesi w_k (uno per modello, più un esponente di "temperatura" implicito nella somma dei pesi)
si stimano minimizzando l'obiettivo comune (log-loss 1X2 + 0,3 × log-loss del risultato esatto) sulle stagioni
PRECEDENTI a s per cui tutti i modelli hanno previsioni fuori campione, e si applicano a s:

    log P(h, a) = Σ_k w_k · log P_k(h, a) + costante       (poi normalizzata a somma 1)

Uso:  cd valuebet && python3 -m ml.stacking --modelli gbm_rating catboost glm [--nome stack] [--min-stagioni 2]
"""
from __future__ import annotations

import argparse
import os
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ml import common as C  # noqa: E402


def pool(mats: list[np.ndarray], w) -> np.ndarray:
    lp = sum(wi * np.log(np.clip(m, 1e-12, None)) for wi, m in zip(w, mats))
    lp -= lp.max(1, keepdims=True)
    e = np.exp(lp)
    return e / e.sum(1, keepdims=True)


def obj(w, mats, y, cell):
    p = pool(mats, w)
    pm = p.reshape(-1, C.G, C.G)
    ll_score = -np.mean(np.log(np.clip(p[np.arange(len(p)), cell], 1e-12, None)))
    return C.logloss_1x2(C.outcome_probs(pm), y) + 0.3 * ll_score


def fit(mats, y, cell):
    k = len(mats)
    res = minimize(obj, np.ones(k) / k, args=(mats, y, cell), method="L-BFGS-B", bounds=[(-1, 3)] * k)
    return res.x


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelli", nargs="+", required=True)
    ap.add_argument("--nome", default="stack")
    ap.add_argument("--min-stagioni", type=int, default=2, help="stagioni precedenti minime per stimare i pesi")
    a = ap.parse_args()
    preds = {m: pd.read_parquet(os.path.join(C.PREDS, f"{m}.parquet")).set_index("match_id") for m in a.modelli}
    ids = sorted(set.intersection(*[set(p.index) for p in preds.values()]))
    ds = pd.read_parquet(os.path.join(C.DATA, "dataset.parquet"),
                         columns=["match_id", "stagione", "data", "target_esito", "target_gol_casa", "target_gol_trasf"])
    ds = ds[ds["match_id"].isin(ids)].sort_values(["data", "match_id"]).reset_index(drop=True)
    y = ds["target_esito"].map({"H": 0, "D": 1, "A": 2}).to_numpy()
    cell = (np.minimum(ds["target_gol_casa"].to_numpy().astype(int), C.G - 1) * C.G
            + np.minimum(ds["target_gol_trasf"].to_numpy().astype(int), C.G - 1))
    mats = [preds[m].loc[ds["match_id"], C.SCORE_COLS].to_numpy(float) for m in a.modelli]
    seasons = sorted(ds["stagione"].unique())
    frames, log = [], []
    for i, s in enumerate(seasons):
        if i < a.min_stagioni:
            continue
        tr = ds["stagione"].isin(seasons[:i]).to_numpy()
        te = (ds["stagione"] == s).to_numpy()
        w = fit([m[tr] for m in mats], y[tr], cell[tr])
        p = pool([m[te] for m in mats], w).reshape(-1, C.G, C.G)
        frames.append(C.to_frame(ds.loc[te, "match_id"], ds.loc[te, "stagione"], p))
        log.append((s, *np.round(w, 3)))
        print(f"  {s}: pesi " + ", ".join(f"{m}={x:.3f}" for m, x in zip(a.modelli, w)), flush=True)
    path = C.save_preds(frames, a.nome)
    pd.DataFrame(log, columns=["stagione"] + a.modelli).to_csv(os.path.join(C.PREDS, f"{a.nome}_pesi.csv"),
                                                                index=False)
    print(f"scritto {path}")


if __name__ == "__main__":
    main()

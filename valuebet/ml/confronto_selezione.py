"""Confronto dei modelli sulle sole stagioni di selezione (protocollo v2): obiettivo per stagione.

Serve a scegliere lo stacking SENZA guardare il test. Non calcola nulla sulle stagioni 1819+.
Uso:  cd valuebet && python3 -m ml.confronto_selezione [--modelli ...]
"""
from __future__ import annotations

import argparse
import glob
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ml import common as C  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelli", nargs="*", default=None)
    a = ap.parse_args()
    names = a.modelli or sorted(os.path.basename(p)[:-8] for p in glob.glob(os.path.join(C.PREDS, "*.parquet")))
    ds = pd.read_parquet(os.path.join(C.DATA, "dataset.parquet"),
                         columns=["match_id", "stagione", "target_esito", "target_gol_casa", "target_gol_trasf"])
    ds = ds[ds["stagione"].isin(C.SELEZIONE)].set_index("match_id")
    ds["y"] = ds["target_esito"].map({"H": 0, "D": 1, "A": 2})
    rows = []
    for n in names:
        p = pd.read_parquet(os.path.join(C.PREDS, f"{n}.parquet"), columns=["match_id"] + C.SCORE_COLS)
        p = p[p["match_id"].isin(ds.index)].set_index("match_id")
        row = {"modello": n}
        for s in C.SELEZIONE:
            ids = ds.index[ds["stagione"] == s].intersection(p.index)
            if len(ids) < 0.95 * (ds["stagione"] == s).sum():
                continue  # stagione non coperta (o coperta solo in parte) dal modello
            m = p.loc[ids, C.SCORE_COLS].to_numpy(float).reshape(-1, C.G, C.G)
            row[s] = C.objective(m, ds.loc[ids])
        rows.append(row)
    t = pd.DataFrame(rows).set_index("modello")
    full = t.dropna()
    t["media_1617_1718"] = t[["1617", "1718"]].mean(axis=1)
    t["media_4"] = full[C.SELEZIONE].mean(axis=1)
    print(t.sort_values("media_1617_1718").round(5).to_string())


if __name__ == "__main__":
    main()

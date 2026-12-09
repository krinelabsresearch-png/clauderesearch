"""Riferimento: il Dixon-Coles del motore di value betting (vbengine/model.py), valutato con lo stesso protocollo.

Stesso modello e stessi parametri di config.toml usati nella simulazione: stima per singolo campionato,
decadimento 120 giorni, 50% gol + 50% xG dove ci sono (solo 2026/27), shrinkage, prior per le neopromosse,
riaddestramento a blocchi (lun-mer, gio-dom) con le sole partite precedenti, come vbengine.backtest.build_dataset.

Uso:  cd valuebet && python3 -m ml.models.motore_dc     (scrive ml/preds/motore_dc.parquet)
"""
from __future__ import annotations

import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import groupby

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from vbengine import model as mdl  # noqa: E402
from vbengine.backtest import _block_start  # noqa: E402
from vbengine.data import UK, load_config, load_history  # noqa: E402

G = 7
SEASONS = [f"{y:02d}{y + 1:02d}" for y in range(16, 27)]


def _key(lega, date, home, away):
    clean = lambda s: re.sub(r"\W+", "", s.replace("\x92", "'").strip())  # noqa: E731
    return f"{lega}_{date:%Y%m%d}_{clean(home)}_{clean(away)}"


def fold(mat) -> np.ndarray:
    """Matrice 11x11 del motore → 7x7 (la cella 6 raccoglie i 6+ gol)."""
    m = np.asarray(mat, float)
    f = np.zeros((G, G))
    for i in range(m.shape[0]):
        for j in range(m.shape[1]):
            f[min(i, G - 1), min(j, G - 1)] += m[i, j]
    return f / f.sum()


def one_season(season: str) -> list[dict]:
    cfg = load_config(os.path.join(ROOT, "config.toml"))
    rows = []
    for lg in cfg.leagues:
        cur, hist = load_history(cfg, lg, season)
        if not cur:
            continue
        priors = mdl.promoted_priors(cur, hist, cfg.model)
        cur.sort(key=lambda m: m.kickoff)
        warm = None
        for bstart, ms in groupby(cur, key=lambda m: _block_start(m.kickoff)):
            train = hist + [m for m in cur if m.kickoff < bstart]
            r = warm = mdl.fit_league(train, bstart, cfg.model, priors, warm=warm)
            for m in ms:
                if m.played:
                    rows.append({"key": _key(lg, m.kickoff.astimezone(UK).date(), m.home, m.away),
                                 "stagione": season, "f": fold(mdl.score_matrix(r, m.home, m.away, 10))})
    print(f"  {season}: {len(rows)} partite", flush=True)
    return rows


def main():
    with ProcessPoolExecutor(int(os.environ.get("MOTORE_PROCS", "2"))) as ex:
        rows = [r for part in ex.map(one_season, SEASONS) for r in part]
    ds = pd.read_parquet(os.path.join(ROOT, "ml", "data", "dataset.parquet"),
                         columns=["match_id", "lega", "stagione", "data", "squadra_casa", "squadra_trasf"])
    idx = {_key(lg, d, h, a) + "|" + s: mid for mid, lg, s, d, h, a in
           zip(ds["match_id"], ds["lega"], ds["stagione"], ds["data"], ds["squadra_casa"], ds["squadra_trasf"])}
    H = np.tril(np.ones((G, G)), -1).astype(bool)
    over = np.add.outer(np.arange(G), np.arange(G)) > 2.5
    out = []
    for r in rows:
        mid = idx.get(r["key"] + "|" + r["stagione"])
        if mid is None:
            continue
        f = r["f"]
        rec = {"match_id": mid, "p_casa": f[H].sum(), "p_pari": np.trace(f), "p_trasf": f[H.T].sum(),
               "p_over25": f[over].sum(), "lam_casa": float((f.sum(1) * np.arange(G)).sum()),
               "lam_trasf": float((f.sum(0) * np.arange(G)).sum())}
        rec.update({f"p_s_{h}_{a}": f[h, a] for h in range(G) for a in range(G)})
        out.append(rec)
    pred = pd.DataFrame(out).drop_duplicates("match_id")
    path = os.path.join(ROOT, "ml", "preds", "motore_dc.parquet")
    pred.to_parquet(path, index=False)
    print(f"scritto {path}: {len(pred)} partite abbinate su {len(rows)}")


if __name__ == "__main__":
    main()

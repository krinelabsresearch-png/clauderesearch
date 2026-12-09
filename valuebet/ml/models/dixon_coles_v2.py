"""Modello A, protocollo v2: ri-validazione leggera degli iperparametri del Dixon-Coles dinamico
sulle sole stagioni di selezione (1415-1718) e previsioni walk-forward per TUTTE le stagioni 1415-2627.

Riusa il motore di `ml.models.dixon_coles` (non modificato). Il fit e' rifatto ogni 7 giorni (piu' fine di
andata/ritorno di `common.folds`) usando solo partite con data STRETTAMENTE precedente al giorno di refit.

Esecuzione (da valuebet/):
    python3 -m ml.models.dixon_coles_v2 --tune     # solo selezione 1415-1718, scrive hp json + tabella trial
    python3 -m ml.models.dixon_coles_v2 --final    # previsioni 1415-2627 con gli hp scelti -> dixon_coles_v2.parquet
"""
import os
import sys
import json
import time
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from ml.models import dixon_coles as dc
from ml import common

threadpool_limits(1)
QUI = os.path.dirname(os.path.abspath(__file__))
HP_V2 = os.path.join(QUI, "dixon_coles_v2_hp.json")
TABELLA = os.path.join(QUI, "dixon_coles_v2_trial.csv")
CACHE = os.path.join(QUI, "_cache", "dc_v2_trial.json")
HP_VECCHI = json.load(open(os.path.join(QUI, "dixon_coles_hp.json")))

# vicinato attorno ai valori attuali (discesa per coordinate, un giro, poi un secondo se serve)
GRIGLIA = dict(emivita=[0.7, 1.0, 1.4], k=[4.0, 6.0, 9.0], wx=[0.1, 0.25, 0.4],
               s=[0.1, 0.2, 0.3], p=[0.05, 0.15, 0.25])


def chiave(h):
    return json.dumps({k: float(h[k]) for k in sorted(h)})


def valuta(R, h, cache):
    """Obiettivo common.objective per ciascuna stagione di selezione (cache su disco)."""
    key = chiave(h)
    if key in cache:
        return cache[key]
    t0 = time.time()
    pr = R.run(h, "1415", "1718", 7)
    d = R.d.loc[pr.index].copy()
    d["y"] = np.where(d.target_gol_casa > d.target_gol_trasf, 0, np.where(d.target_gol_casa == d.target_gol_trasf, 1, 2))
    M = pr[common.SCORE_COLS].values.reshape(-1, 7, 7)
    per = {}
    for s in common.SELEZIONE:
        m = (d.stagione == s).values
        per[s] = common.objective(M[m], d[m])
    out = dict(per=per, tot=float(sum(per.values())), sec=time.time() - t0)
    cache[key] = out
    json.dump(cache, open(CACHE, "w"))
    print(f"  {key} -> tot={out['tot']:.5f} " + " ".join(f"{s}={v:.4f}" for s, v in per.items())
          + f" ({out['sec']:.0f}s)", flush=True)
    return out


def meglio(a, b):
    """True se a batte b: somma migliore di >1e-4 e non peggiore in piu' di 1 stagione su 4 (stabilita')."""
    peggio = sum(a["per"][s] > b["per"][s] + 1e-5 for s in common.SELEZIONE)
    return a["tot"] < b["tot"] - 1e-4 and peggio <= 1


def tuning():
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    R = dc.Runner()
    hp = dict(HP_VECCHI)
    vecchio = valuta(R, hp, cache)
    best = vecchio
    for giro in range(2):
        mod = False
        for nome in ["emivita", "k", "wx", "s", "p"]:
            for v in GRIGLIA[nome]:
                if v == hp[nome]:
                    continue
                h = dict(hp)
                h[nome] = v
                o = valuta(R, h, cache)
                if meglio(o, best):
                    best, hp, mod = o, h, True
        print(f"giro {giro}: migliore {hp} tot={best['tot']:.5f}", flush=True)
        if not mod:
            break
    righe = []
    for k, v in cache.items():
        h = json.loads(k)
        righe.append({**h, "obj_tot": v["tot"], **{f"obj_{s}": v["per"][s] for s in common.SELEZIONE}})
    pd.DataFrame(righe).sort_values("obj_tot").round(5).to_csv(TABELLA, index=False)
    json.dump(dict(hp=hp, vecchi=HP_VECCHI, obj_tot=best["tot"], obj_per_stagione=best["per"],
                   obj_vecchi_tot=vecchio["tot"], obj_vecchi_per_stagione=vecchio["per"],
                   nota="scelti su 1415-1718 con common.objective (LL 1X2 + 0.3 LL score)"),
              open(HP_V2, "w"), indent=1)
    R.pool.close()
    print("hp v2:", hp, " vecchi:", HP_VECCHI, flush=True)


def finale():
    t0 = time.time()
    hp = json.load(open(HP_V2))["hp"]
    R = dc.Runner()
    pr = R.run(hp, "1415", "2627", 7)
    d = R.d
    att = d.index[d.stagione >= "1415"]
    assert set(att) == set(pr.index), (len(att), len(pr))
    M = pr[common.SCORE_COLS].values.reshape(-1, 7, 7)
    fr = common.to_frame(pr.match_id.values, d.loc[pr.index, "stagione"].values, M,
                         pr.lam_casa.values, pr.lam_trasf.values)
    path = common.save_preds([fr], "dixon_coles_v2")
    print("salvato", path, fr.shape, f"{time.time() - t0:.0f}s", flush=True)
    d = d.loc[pr.index].copy()
    d["y"] = np.where(d.target_gol_casa > d.target_gol_trasf, 0, np.where(d.target_gol_casa == d.target_gol_trasf, 1, 2))
    # solo diagnostica sulle stagioni di selezione (il test si guarda una volta sola, a fine progetto)
    for s in common.SELEZIONE:
        m = (d.stagione == s).values
        print(s, "obj", round(common.objective(M[m], d[m]), 5))
    R.pool.close()


if __name__ == "__main__":
    if "--tune" in sys.argv:
        tuning()
    if "--final" in sys.argv:
        finale()

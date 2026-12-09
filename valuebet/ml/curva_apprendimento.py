"""Curva di apprendimento: quanto peggiorano i modelli se si addestrano su meno stagioni?

Domanda: i risultati sono limitati dal periodo di addestramento troppo breve? Si riaddestrano GLM v2 (regressione
regolarizzata) e LightGBM v2, con gli iperparametri e il feature set già scelti, usando solo le ultime K stagioni
complete prima di ogni finestra (più la parte già giocata della stagione in corso), con K = 1, 2, 3, 5, 7 e "tutte"
(dal 2012/13). Valutazione walk-forward su 2022/23–2025/26 (finestre andata/ritorno di common.folds), dove "tutte"
vuol dire 10–13 stagioni. Le feature (forma, rating, ...) sono le stesse in tutti i casi: cambia solo il campione
su cui il modello impara.

Se togliere stagioni peggiora poco, aggiungerne non migliorerebbe molto (rendimenti decrescenti).
Uso (da valuebet/):  python3 -m ml.curva_apprendimento [--modelli glm lgbm]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ.setdefault(_v, "2")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ml import common as C  # noqa: E402
from ml.models import alt_lib as AL  # noqa: E402
from ml.models import glm_model as G  # noqa: E402
from ml.models import lgbm as LG  # noqa: E402

EVAL = ["2223", "2324", "2425", "2526"]
WINDOWS = [1, 2, 3, 5, 7, None]  # None = tutte le stagioni precedenti
HERE = os.path.dirname(os.path.abspath(__file__))


def glm_fit(ds, feats):
    hp = json.load(open(os.path.join(HERE, "models", "glm_model_hp.json")))["ac3c11fa"]   # selezione_v2 + v2
    sel = json.load(open(os.path.join(HERE, "models", "glm_ac3c11fa_sel.json")))
    return G.make_fit(ds, feats, hp), sel["rho"], sel["rec"]


def lgbm_fit(ds, feats):
    hp = json.load(open(os.path.join(HERE, "models", "lgbm_hp.json")))
    X = ds[feats]

    def fp(tr, te, fid):
        out = []
        for side in ("casa", "trasf"):
            m = LG.addestra("pois", X[tr], ds.loc[tr, f"target_gol_{side}"].to_numpy(float), None,
                            hp["pois"]["params"], hp["pois"]["n_alberi"], 7)
            out.append(LG.prevedi("pois", m, X[te], hp["pois"]["n_alberi"]))
        m = LG.addestra("cls", X[tr], ds.loc[tr, "y"].to_numpy(), None, hp["cls"]["params"], hp["cls"]["n_alberi"], 7)
        return out[0], out[1], LG.prevedi("cls", m, X[te], hp["cls"]["n_alberi"])
    return fp, hp["rho"], bool(hp.get("riconciliazione", True))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelli", nargs="+", default=["glm", "lgbm"])
    ap.add_argument("--out", default=os.path.join(HERE, "CURVA_APPRENDIMENTO_tabelle.md"))
    a = ap.parse_args(argv)
    ds = C.load_data(rating=True, extra=["features_v2.parquet"])
    feats = C.feature_list(ds, "selezione_v2")
    seasons = sorted(ds["stagione"].unique())
    pin = ds[["mkt_pin_ap_casa", "mkt_pin_ap_pari", "mkt_pin_ap_trasf"]].to_numpy(float)
    rows = []
    for name in a.modelli:
        fp, rho, rec = (glm_fit if name == "glm" else lgbm_fit)(ds, feats)
        for K in WINDOWS:
            t0 = time.time()
            res = {s: [] for s in EVAL}
            ntr = []
            for s, tr, te in C.folds(ds, EVAL):
                if K is not None:
                    first = seasons[max(0, seasons.index(s) - K)]
                    tr = tr & (ds["stagione"] >= first).to_numpy()
                lh, la, p3 = fp(tr, te, None)
                m = AL.build_matrix(np.asarray(lh), np.asarray(la), np.asarray(p3), rho, rec)
                d = ds[te]
                pm = C.outcome_probs(m)
                y = d["y"].to_numpy()
                ll = -np.log(np.clip(pm[np.arange(len(y)), y], 1e-12, None))
                pp = pin[te]
                okp = ~np.isnan(pp).any(1)
                llp = -np.log(np.clip(pp[np.arange(len(y)), y], 1e-12, None))
                res[s].append(dict(n=len(y), obj=C.objective(m, d) * len(y), ll=ll.sum(),
                                   gap=(ll[okp] - llp[okp]).sum(), npin=int(okp.sum())))
                ntr.append(int(tr.sum()))
            tot = {k: sum(r[k] for v in res.values() for r in v) for k in ("n", "obj", "ll", "gap", "npin")}
            row = dict(modello=name, finestra=("tutte" if K is None else f"ultime {K}"),
                       partite_train_medie=int(np.mean(ntr)), obiettivo=tot["obj"] / tot["n"],
                       ll_1x2=tot["ll"] / tot["n"], distanza_pinnacle_x1000=1000 * tot["gap"] / tot["npin"])
            for s in EVAL:
                row[f"ll_{s}"] = sum(r["ll"] for r in res[s]) / sum(r["n"] for r in res[s])
            rows.append(row)
            print(f"{name} {row['finestra']:>9}: train ~{row['partite_train_medie']:6d} partite, "
                  f"obiettivo {row['obiettivo']:.5f}, LL 1X2 {row['ll_1x2']:.5f}, "
                  f"distanza da Pinnacle {row['distanza_pinnacle_x1000']:+.2f}‰ ({time.time() - t0:.0f}s)", flush=True)
    t = pd.DataFrame(rows)
    t.to_csv(os.path.join(HERE, "curva_apprendimento.csv"), index=False)
    L = ["# Curva di apprendimento (tabelle)", "", "Generato da `ml/curva_apprendimento.py`; valutazione 2022/23–2025/26.", "",
         "| modello | stagioni di addestramento | partite di addestramento (media) | obiettivo | log-loss 1X2 | "
         "distanza da Pinnacle apertura (‰) | " + " | ".join(f"LL {s[:2]}/{s[2:]}" for s in EVAL) + " |",
         "|" + "---|" * (6 + len(EVAL))]
    for r in rows:
        L.append(f"| {r['modello']} | {r['finestra']} | {r['partite_train_medie']:,} | {r['obiettivo']:.5f} | "
                 f"{r['ll_1x2']:.5f} | {r['distanza_pinnacle_x1000']:+.2f} | "
                 + " | ".join(f"{r[f'll_{s}']:.5f}" for s in EVAL) + " |")
    with open(a.out, "w") as f:
        f.write("\n".join(L).replace(",", ".") + "\n")
    print(f"scritto {a.out}")


if __name__ == "__main__":
    main()

"""Modello foreste casuali: RandomForest / ExtraTrees (scikit-learn).

- due regressori dei gol (casa, trasferta) con criterio di Poisson -> lambda
- un classificatore 1X2 con foglie grandi (min_samples_leaf alto) per probabilita' lisce; le probabilita' si
  calibrano (opzione scelta sulla selezione) con una regressione logistica multinomiale sui log-probabilita' fuori-campione
  (OOB) della stessa foresta, poi si tagliano a [0.02, 0.95]
- come gbm.py: matrice Poisson + Dixon-Coles riconciliata con l'1X2 (scelta e rho sulla selezione)
NaN: imputazione con la mediana del train (le foreste sklearn non gestiscono i NaN in modo uniforme); lega/paese come codici.

Taratura (solo selezione): per RF ed ET si sceglie min_samples_leaf separatamente per i regressori e per il classificatore
sulle finestre di taratura (seconda meta' di ogni stagione di selezione, 100 alberi), poi si sceglie il tipo migliore;
il modello finale usa 250 alberi. Parametri in rf_model_hp.json.

Uso:  python3 -m ml.models.rf_model [--feature-set NAME] [--extra F.parquet] [--name NOME] [--tune]
"""
from ml.models import alt_lib as L  # noqa: I001
import os
import time

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier, ExtraTreesRegressor, RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LogisticRegression

import ml.common as C

HP_PATH = os.path.join(L.HERE, "rf_model_hp.json")
KINDS = {"rf": (RandomForestRegressor, RandomForestClassifier), "et": (ExtraTreesRegressor, ExtraTreesClassifier)}
LEAVES_REG = [50, 100, 300]
LEAVES_CLS = [50, 100, 300]
TUNE_FOLDS = ["1415_1", "1516_1", "1617_1", "1718_1"]
N_TUNE, N_FINAL = 80, 150   # (la versione base rf.parquet usava 100 / 250 alberi e max_samples 0.6)
MAX_FEAT = 0.33
MAX_SAMPLES = 0.4


def matrix(ds, feats):
    """Matrice numerica (lega/paese -> codici); i NaN restano, si imputano con la mediana del train."""
    X = ds[feats].copy()
    for c in X.columns:
        if str(X[c].dtype) == "category":
            X[c] = X[c].cat.codes.astype(float)
    return X.to_numpy(np.float32)


def impute(Xtr, Xte):
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isnan(med), 0.0, med)
    f = lambda A: np.where(np.isnan(A), med[None, :], A)  # noqa: E731
    return f(Xtr), f(Xte)


def reg(kind, leaf, n):
    return KINDS[kind][0](n_estimators=n, criterion="poisson", min_samples_leaf=leaf, max_features=MAX_FEAT,
                          bootstrap=True, max_samples=MAX_SAMPLES, n_jobs=L.THREADS, random_state=0)


def cls(kind, leaf, n):
    return KINDS[kind][1](n_estimators=n, min_samples_leaf=leaf, max_features=MAX_FEAT, bootstrap=True,
                          max_samples=MAX_SAMPLES, oob_score=True, n_jobs=L.THREADS, random_state=0)


def cls_proba(m, Xte, calibrate):
    p = m.predict_proba(Xte)
    if calibrate:
        oob = np.clip(m.oob_decision_function_, 1e-3, 1)
        oob = np.nan_to_num(oob, nan=1 / 3)
        cal = LogisticRegression(C=10.0, max_iter=200).fit(np.log(oob), m.y_oob_)
        p = cal.predict_proba(np.log(np.clip(p, 1e-3, 1)))
    p = np.clip(p, 0.02, 0.95)
    return p / p.sum(1, keepdims=True)


def make_fit(ds, X, hp):
    def fit_predict(tr, te, fid):
        Xtr, Xte = impute(X[tr], X[te])
        out = []
        for side in ("casa", "trasf"):
            m = reg(hp["kind"], hp["leaf_reg"], N_FINAL).fit(Xtr, ds.loc[tr, f"target_gol_{side}"].to_numpy(float))
            out.append(np.clip(m.predict(Xte), 0.05, None))
        y = ds.loc[tr, "y"].to_numpy()
        m = cls(hp["kind"], hp["leaf_cls"], N_FINAL).fit(Xtr, y)
        m.y_oob_ = y
        return out[0], out[1], cls_proba(m, Xte, hp["calibrate"])
    return fit_predict


def tune(ds, X, log):
    res = {}   # (kind) -> {'reg': {leaf: nll}, 'cls': {leaf: (ll_raw, ll_cal)}}
    k_prev, k = None, 0
    folds = []
    for s, tr, te in C.folds(ds, C.SELEZIONE):
        k = 0 if s != k_prev else k + 1
        k_prev = s
        if f"{s}_{k}" in TUNE_FOLDS:
            folds.append((tr, te))
    ntot = sum(te.sum() for _, te in folds)
    for kind in KINDS:
        r_reg = {l: 0.0 for l in LEAVES_REG}
        r_cls = {l: [0.0, 0.0] for l in LEAVES_CLS}
        for tr, te in folds:
            t0 = time.time()
            Xtr, Xte = impute(X[tr], X[te])
            for l in LEAVES_REG:
                for side in ("casa", "trasf"):
                    m = reg(kind, l, N_TUNE).fit(Xtr, ds.loc[tr, f"target_gol_{side}"].to_numpy(float))
                    mu = np.clip(m.predict(Xte), 0.05, None)
                    yy = ds.loc[te, f"target_gol_{side}"].to_numpy(float)
                    r_reg[l] += float(np.sum(mu - yy * np.log(mu))) / 2
            y, yte = ds.loc[tr, "y"].to_numpy(), ds.loc[te, "y"].to_numpy()
            for l in LEAVES_CLS:
                m = cls(kind, l, N_TUNE).fit(Xtr, y)
                m.y_oob_ = y
                for i, cal in enumerate((False, True)):
                    r_cls[l][i] += len(yte) * C.logloss_1x2(cls_proba(m, Xte, cal), yte)
            log(f"   {kind} finestra fatta ({time.time() - t0:.0f}s)")
        res[kind] = dict(reg={l: v / ntot for l, v in r_reg.items()},
                         cls={l: [x / ntot for x in v] for l, v in r_cls.items()})
        log(f"  {kind}: NLL Poisson {res[kind]['reg']}  LL 1X2 (raw, calibrata) {res[kind]['cls']}")
    best = None
    for kind, r in res.items():
        lr = min(r["reg"], key=r["reg"].get)
        lc, cal = min(((l, i) for l in r["cls"] for i in (0, 1)), key=lambda t: r["cls"][t[0]][t[1]])
        score = r["reg"][lr] + r["cls"][lc][cal]
        if best is None or score < best[0]:
            best = (score, dict(kind=kind, leaf_reg=lr, leaf_cls=lc, calibrate=bool(cal)))
    return {**best[1], "detail": res}


if __name__ == "__main__":
    args = L.parser(__doc__).parse_args()
    ds, feats = L.load(args)
    name = args.name or "rf"
    t0 = time.time()
    X = matrix(ds, feats)
    hps = L.load_json(HP_PATH) or {}
    key = L.fs_tag(args)
    if args.tune or key not in hps:
        hp = tune(ds, X, print)
        hps[key] = {**hp, "feature_set": args.feature_set, "extra": args.extra}
        L.save_json(HP_PATH, hps)
        print(f"taratura finita ({time.time() - t0:.0f}s): { {k: v for k, v in hp.items() if k != 'detail'} }")
    hp = hps[key]
    fp = make_fit(ds, X, hp)
    cdir = f"{L.CACHE}/rf_{key}/{L.cfg_tag({k: hp[k] for k in ('kind', 'leaf_reg', 'leaf_cls', 'calibrate')})}"
    raw = L.run_folds(ds, C.SELEZIONE, fp, cdir)
    mfn = L.load_matrix_fn(args.matrix) if args.matrix != "dc" else None
    t, rho, rec = L.selection_report(ds, raw, "rf", mfn)
    L.save_json(L.HERE + f"/rf_{key}_sel.json", dict(rho=rho, rec=rec, tab=t.to_dict("records")))
    if not args.no_final:
        L.final_predictions(ds, feats, fp, cdir, name, rho, rec, mfn)
    print(f"fine ({time.time() - t0:.0f}s)")

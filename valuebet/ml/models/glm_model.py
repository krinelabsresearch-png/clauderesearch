"""Modello GLM: regressione logistica multinomiale (1X2) + regressione di Poisson (gol casa / trasferta), regolarizzate L2.

Preprocessing adattato SOLO sulla finestra di addestramento: imputazione con la mediana, indicatori di valore mancante
(per le colonne con >0,5% di NaN), standardizzazione, troncatura a +-5 deviazioni, one-hot di lega e paese.
Poi come gbm.py: lambda -> Poisson + Dixon-Coles -> riconciliazione con l'1X2 (scelta e rho sulla selezione).

Taratura (stagioni di selezione, 8 finestre): forza di regolarizzazione del classificatore (C) e dei Poisson (alpha),
scelte separatamente minimizzando la loro perdita media. Salvati in glm_model_hp.json.

Uso:  python3 -m ml.models.glm_model [--feature-set NAME] [--extra F.parquet] [--name NOME] [--tune]
"""
from ml.models import alt_lib as L  # noqa: I001
import os
import time
import warnings

import numpy as np
import pandas as pd
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression, PoissonRegressor

import ml.common as C

warnings.filterwarnings("ignore", category=ConvergenceWarning)
HP_PATH = os.path.join(L.HERE, "glm_model_hp.json")
CATS = ["lega_cat", "paese_cat"]
GRID_C = [0.0003, 0.001, 0.003, 0.01, 0.03]
GRID_ALPHA = [0.001, 0.003, 0.01, 0.03, 0.1]


class Prep:
    """Imputazione mediana + indicatori NaN + standardizzazione + one-hot, tutto stimato sul train."""

    def __init__(self, num, cats):
        self.num, self.cats = num, cats

    def fit(self, df):
        x = df[self.num].astype(float)
        self.med = x.median().fillna(0.0).to_numpy()
        miss = x.isna().mean()
        self.ind = [c for c in self.num if 0.005 < miss[c] < 0.995]
        xi = x.fillna(pd.Series(self.med, index=self.num))
        self.mu = xi.mean().to_numpy()
        self.sd = xi.std().replace(0, 1).fillna(1).to_numpy()
        self.levels = {c: [v for v, n in df[c].astype(str).value_counts().items() if n >= 30] for c in self.cats}
        return self

    def transform(self, df):
        x = df[self.num].astype(float)
        nan = x.isna()
        xi = x.fillna(pd.Series(self.med, index=self.num)).to_numpy()
        z = np.clip((xi - self.mu) / self.sd, -5, 5)
        parts = [z, nan[self.ind].to_numpy(float)]
        for c in self.cats:
            v = df[c].astype(str).to_numpy()
            parts.append(np.stack([(v == l) for l in self.levels[c]], 1).astype(float))
        return np.hstack(parts)


def split_cols(feats):
    cats = [c for c in feats if c in CATS]
    return [c for c in feats if c not in cats], cats


def fit_one(ds, feats, tr, te):
    num, cats = split_cols(feats)
    p = Prep(num, cats).fit(ds[tr])
    return p.transform(ds[tr]), p.transform(ds[te])


def poisson_fit(Xtr, ytr, alpha):
    return PoissonRegressor(alpha=alpha, max_iter=400, tol=1e-6).fit(Xtr, ytr)


def tune(ds, feats, log):
    num, cats = split_cols(feats)
    ll_c = {c: [] for c in GRID_C}
    dev = {a: [] for a in GRID_ALPHA}
    n_tot = 0
    for s, tr, te in C.folds(ds, C.SELEZIONE):
        Xtr, Xte = fit_one(ds, feats, tr, te)
        n = te.sum()
        n_tot += n
        ytr, yte = ds.loc[tr, "y"].to_numpy(), ds.loc[te, "y"].to_numpy()
        for c in GRID_C:
            m = LogisticRegression(C=c, max_iter=300, tol=1e-5).fit(Xtr, ytr)
            ll_c[c].append(n * C.logloss_1x2(m.predict_proba(Xte), yte))
        for a in GRID_ALPHA:
            d = 0.0
            for side in ("casa", "trasf"):
                m = poisson_fit(Xtr, ds.loc[tr, f"target_gol_{side}"].to_numpy(float), a)
                mu = np.clip(m.predict(Xte), 1e-6, None)
                yy = ds.loc[te, f"target_gol_{side}"].to_numpy(float)
                d += float(np.sum(mu - yy * np.log(mu)))
            dev[a].append(d)
        log(f"   {s} fatto")
    r_c = {c: sum(v) / n_tot for c, v in ll_c.items()}
    r_a = {a: sum(v) / (2 * n_tot) for a, v in dev.items()}
    log(f"  LL 1X2 per C: { {k: round(v, 4) for k, v in r_c.items()} }")
    log(f"  Poisson NLL (senza costante) per alpha: { {k: round(v, 4) for k, v in r_a.items()} }")
    return dict(C=min(r_c, key=r_c.get), alpha=min(r_a, key=r_a.get), ll_C=r_c, nll_alpha=r_a)


def make_fit(ds, feats, hp):
    def fit_predict(tr, te, fid):
        Xtr, Xte = fit_one(ds, feats, tr, te)
        out = []
        for side in ("casa", "trasf"):
            m = poisson_fit(Xtr, ds.loc[tr, f"target_gol_{side}"].to_numpy(float), hp["alpha"])
            out.append(m.predict(Xte))
        m = LogisticRegression(C=hp["C"], max_iter=300, tol=1e-5).fit(Xtr, ds.loc[tr, "y"].to_numpy())
        return out[0], out[1], m.predict_proba(Xte)
    return fit_predict


if __name__ == "__main__":
    args = L.parser(__doc__).parse_args()
    ds, feats = L.load(args)
    name = args.name or "glm"
    t0 = time.time()
    hps = L.load_json(HP_PATH) or {}
    key = L.fs_tag(args)
    if args.tune or key not in hps:
        hp = tune(ds, feats, print)
        hps[key] = {**hp, "feature_set": args.feature_set, "extra": args.extra}
        L.save_json(HP_PATH, hps)
        print(f"taratura finita ({time.time() - t0:.0f}s): C={hp['C']} alpha={hp['alpha']}")
    hp = hps[key]
    fp = make_fit(ds, feats, hp)
    cdir = f"{L.CACHE}/glm_{key}/{L.cfg_tag(dict(C=hp['C'], alpha=hp['alpha']))}"
    raw = L.run_folds(ds, C.SELEZIONE, fp, cdir)
    mfn = L.load_matrix_fn(args.matrix) if args.matrix != "dc" else None
    t, rho, rec = L.selection_report(ds, raw, "glm", mfn)
    L.save_json(L.HERE + f"/glm_{key}_sel.json", dict(rho=rho, rec=rec, tab=t.to_dict("records")))
    if not args.no_final:
        L.final_predictions(ds, feats, fp, cdir, name, rho, rec, mfn)
    print(f"fine ({time.time() - t0:.0f}s)")

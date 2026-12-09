"""Riferimento veloce: LightGBM con parametri fissi (nessuna taratura), sulle stesse finestre di selezione.
Serve solo come termine di confronto per i modelli alternativi e come generatore di lambda per bivariate.py.

Uso:  python3 -m ml.models.lgbm_ref [--feature-set NAME] [--extra F.parquet] [--name NOME] [--no-final]
"""
from ml.models import alt_lib as L  # noqa: I001
import lightgbm as lgb
import numpy as np

PARAMS = dict(num_leaves=15, learning_rate=0.04, min_child_samples=100, colsample_bytree=0.5, subsample=0.8,
              subsample_freq=1, reg_lambda=5.0, num_threads=L.THREADS, verbose=-1, max_cat_to_onehot=1)
N_POIS, N_CLS = 250, 200


def make_fit(ds, feats):
    X = ds[feats]

    def fit_predict(tr, te, fid):
        Xtr, Xte = X[tr], X[te]
        out = []
        for side in ("casa", "trasf"):
            b = lgb.train({**PARAMS, "objective": "poisson", "poisson_max_delta_step": 0.7},
                          lgb.Dataset(Xtr, ds.loc[tr, f"target_gol_{side}"].to_numpy(float)), N_POIS)
            out.append(b.predict(Xte))
        b = lgb.train({**PARAMS, "objective": "multiclass", "num_class": 3},
                      lgb.Dataset(Xtr, ds.loc[tr, "y"].to_numpy()), N_CLS)
        return out[0], out[1], b.predict(Xte)
    return fit_predict


if __name__ == "__main__":
    args = L.parser(__doc__).parse_args()
    ds, feats = L.load(args)
    name = args.name or "lgbm_ref"
    cdir = f"{L.CACHE}/lgbm_ref_{L.fs_tag(args)}/{L.cfg_tag(PARAMS)}"
    fp = make_fit(ds, feats)
    raw = L.run_folds(ds, __import__("ml.common", fromlist=["x"]).SELEZIONE, fp, cdir)
    t, rho, rec = L.selection_report(ds, raw, "lgbm_ref")
    L.save_json(L.HERE + f"/lgbm_ref_{L.fs_tag(args)}_sel.json", dict(rho=rho, rec=rec, tab=t.to_dict("records")))
    if not args.no_final:
        L.final_predictions(ds, feats, fp, cdir, name, rho, rec, L.load_matrix_fn(args.matrix) if args.matrix != "dc" else None)

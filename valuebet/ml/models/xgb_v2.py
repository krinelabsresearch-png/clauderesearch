"""Modello XGBoost v2 (evoluzione di C+, ml/models/gbm.py): due regressori `count:poisson` (gol casa / trasferta)
→ matrice Poisson + Dixon-Coles ρ → riconciliazione con un classificatore `multi:softprob` 1X2.

Differenze rispetto a C+: feature v2 (ml/data/feature_sets.json), iperparametri separati per classificatore e
Poisson scelti con Optuna (`python3 -m ml.tuning --lib xgb`) SOLO sulle 8 finestre walk-forward di selezione
1415-1718 (common.folds; in C+ si usava l'early stopping direttamente sulle stagioni 1415-1516), media di 2 semi.
Iperparametri in ml/models/xgb_v2_hp.json.

Questo script produce le previsioni walk-forward di tutte le stagioni 1415-2627 in ml/preds/xgb_v2.parquet e
l'importanza delle feature (total gain medio sulle finestre) in ml/preds/xgb_v2_importanza.csv.
Metriche stampate solo sulle stagioni di selezione.

Uso (da valuebet/):  python3 -m ml.models.xgb_v2
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[_v] = "2"

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import xgboost as xgb  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
NOME = "xgb_v2"
HP_PATH = os.path.join(HERE, "xgb_v2_hp.json")
THREADS = int(os.environ.get("GBM_THREADS", "2"))

FISSI = dict(tree_method="hist", nthread=THREADS, max_cat_to_onehot=1, verbosity=0)
OBJ = {"pois": {"objective": "count:poisson", "max_delta_step": 0.7},
       "cls": {"objective": "multi:softprob", "num_class": 3}}

# vecchia configurazione C+ (gbm.py --rating, scelta su 1415-1516: profondità 3, eta 0,03, mcw 100, lambda 5,
# alberi Poisson 432 / 1X2 184, ρ = -0,034, riconciliazione, feature base_v1 = 265 colonne): serve come
# confronto sulle stagioni di selezione e come primo tentativo di Optuna
CPLUS = dict(eta=0.03, max_depth=3, min_child_weight=100.0, reg_lambda=5.0, subsample=0.8, colsample_bytree=0.5)
RIFERIMENTO = {"cls": dict(CPLUS), "pois": dict(CPLUS), "alberi": {"cls": 184, "pois": 432},
               "feature_set": "base_v1", "rho": -0.034, "semi": [0]}


def suggerisci(trial, kind: str) -> dict:
    """Spazio di ricerca di Optuna (kind = 'cls' classificatore 1X2, 'pois' regressori Poisson).
    min_child_weight è una somma di hessiane: ~0,2 per riga nel multiclasse, ~λ≈1,3 nel Poisson."""
    mcw = (2.0, 300.0) if kind == "cls" else (5.0, 1000.0)
    return dict(
        eta=trial.suggest_float("eta", 0.01, 0.1, log=True),
        max_depth=trial.suggest_int("max_depth", 2, 7),
        min_child_weight=trial.suggest_float("min_child_weight", *mcw, log=True),
        reg_lambda=trial.suggest_float("reg_lambda", 0.5, 100.0, log=True),
        subsample=trial.suggest_float("subsample", 0.5, 1.0),
        colsample_bytree=trial.suggest_float("colsample_bytree", 0.2, 0.9),
    )


def n_max(kind: str, hp: dict) -> int:
    return int(np.clip((8.0 if kind == "cls" else 20.0) / hp["eta"], 100, 1000))


def addestra(kind: str, X: pd.DataFrame, y: np.ndarray, w, hp: dict, n: int, seed: int):
    dm = xgb.DMatrix(X, label=y, weight=w, enable_categorical=True)
    return xgb.train({**FISSI, **hp, **OBJ[kind], "seed": seed}, dm, int(n))


def matrice(X: pd.DataFrame):
    return xgb.DMatrix(X, enable_categorical=True)


def prevedi(kind: str, mod, Xm, n: int) -> np.ndarray:
    return mod.predict(Xm, iteration_range=(0, int(n)))


def importanza(mod) -> pd.Series:
    return pd.Series(mod.get_score(importance_type="total_gain"), dtype=float)


if __name__ == "__main__":
    import sys

    sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
    from ml import tuning

    tuning.final_main(sys.modules[__name__])

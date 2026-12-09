"""Modello LightGBM v2 (stessa struttura di C+): due regressori Poisson (gol casa / trasferta) → matrice
Poisson + Dixon-Coles ρ → riconciliazione con un classificatore multiclasse 1X2.

Iperparametri e feature set scelti con `python3 -m ml.tuning --lib lgbm` SOLO sulle stagioni di selezione
1415-1718 (salvati in ml/models/lgbm_hp.json). Questo script legge il json e produce le previsioni walk-forward di
tutte le stagioni 1415-2627 (common.folds, addestramento solo su partite precedenti) in ml/preds/lgbm.parquet,
più l'importanza delle feature (gain medio sulle finestre) in ml/preds/lgbm_importanza.csv.
Metriche stampate solo sulle stagioni di selezione.

Uso (da valuebet/):  python3 -m ml.models.lgbm
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[_v] = "2"

import lightgbm as lgb  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
NOME = "lgbm"                                     # nome delle previsioni in ml/preds
HP_PATH = os.path.join(HERE, "lgbm_hp.json")
THREADS = int(os.environ.get("GBM_THREADS", "2"))

# parametri fissi (come in ml/feature_selection.py); quelli tarati arrivano da suggerisci()
FISSI = dict(max_bin=63, cat_smooth=50, min_data_per_group=200, bagging_freq=1, num_threads=THREADS, verbose=-1,
             deterministic=True, force_col_wise=True, feature_pre_filter=False)
_DS_KEYS = ("max_bin", "verbose", "min_data_per_group", "cat_smooth", "feature_pre_filter")

# configurazione di riferimento: quella della selezione delle feature (inserita come primo tentativo di Optuna)
RIFERIMENTO = {
    "cls": dict(learning_rate=0.02, num_leaves=12, min_child_samples=400, lambda_l2=20.0, feature_fraction=0.5,
                bagging_fraction=0.8),
    "pois": dict(learning_rate=0.05, num_leaves=12, min_child_samples=200, lambda_l2=5.0, feature_fraction=0.5,
                 bagging_fraction=0.8),
    "alberi": {"cls": 200, "pois": 250},
    "feature_set": "selezione_v2",
}


def suggerisci(trial, kind: str) -> dict:
    """Spazio di ricerca di Optuna (kind = 'cls' classificatore 1X2, 'pois' regressori Poisson)."""
    lr_lo, lr_hi = (0.01, 0.08) if kind == "cls" else (0.015, 0.1)
    return dict(
        learning_rate=trial.suggest_float("learning_rate", lr_lo, lr_hi, log=True),
        num_leaves=trial.suggest_int("num_leaves", 4, 32, log=True),
        min_child_samples=trial.suggest_int("min_child_samples", 50, 1500, log=True),
        lambda_l2=trial.suggest_float("lambda_l2", 0.1, 100.0, log=True),
        feature_fraction=trial.suggest_float("feature_fraction", 0.2, 0.9),
        bagging_fraction=trial.suggest_float("bagging_fraction", 0.5, 1.0),
    )


def n_max(kind: str, hp: dict) -> int:
    """Numero massimo di alberi da addestrare (il numero effettivo si sceglie tra i punti di controllo)."""
    return int(np.clip((8.0 if kind == "cls" else 20.0) / hp["learning_rate"], 100, 1000))


def addestra(kind: str, X: pd.DataFrame, y: np.ndarray, w, hp: dict, n: int, seed: int):
    obj = {"objective": "poisson"} if kind == "pois" else {"objective": "multiclass", "num_class": 3}
    p = {**FISSI, **hp, **obj, "seed": seed}
    d = lgb.Dataset(X, label=y, weight=w, params={k: p[k] for k in _DS_KEYS})
    return lgb.train(p, d, int(n))


def matrice(X: pd.DataFrame):
    """Rappresentazione per la previsione (per LightGBM basta il DataFrame)."""
    return X


def prevedi(kind: str, mod, Xm, n: int) -> np.ndarray:
    return mod.predict(Xm, num_iteration=int(n))


def importanza(mod) -> pd.Series:
    return pd.Series(mod.feature_importance("gain"), index=mod.feature_name(), dtype=float)


if __name__ == "__main__":
    import sys

    sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
    from ml import tuning

    tuning.final_main(sys.modules[__name__])

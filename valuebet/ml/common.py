"""Funzioni condivise dai modelli del calcio (protocollo v2, vedi ml/PROTOCOLLO.md).

- caricamento dati e feature consentite (`load_data`, `feature_list`)
- finestre walk-forward (`folds`): addestramento solo su partite precedenti, riaddestramento all'inizio
  dell'andata e del ritorno di ogni stagione
- matrice dei punteggi (Poisson + correzione Dixon-Coles), riconciliazione con un 1X2, metriche
- scrittura delle previsioni nel formato comune (`save_preds`)
"""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd
from scipy.stats import poisson

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "ml", "data")
PREDS = os.path.join(ROOT, "ml", "preds")

# Protocollo v2: le scelte (feature, iperparametri, modelli, pesi) si fanno SOLO su SELEZIONE;
# TEST si guarda una volta sola alla fine.
SELEZIONE = ["1415", "1516", "1617", "1718"]
TEST = [f"{y:02d}{y + 1:02d}" for y in range(18, 27)]
TUTTE = SELEZIONE + TEST

G = 7
H_MASK = np.tril(np.ones((G, G)), -1).astype(bool)
D_MASK = np.eye(G, dtype=bool)
A_MASK = np.triu(np.ones((G, G)), 1).astype(bool)
OVER = np.add.outer(np.arange(G), np.arange(G)) > 2.5
SCORE_COLS = [f"p_s_{h}_{a}" for h in range(G) for a in range(G)]
FORBIDDEN = ("mkt_", "post_", "target_")


# ------------------------------------------------------------------------- dati
def load_data(rating: bool = True, extra: list[str] | None = None) -> pd.DataFrame:
    """Dataset + (opzionale) rating pre-partita del modello B + altri file di feature in ml/data (chiave match_id)."""
    ds = pd.read_parquet(os.path.join(DATA, "dataset.parquet"))
    files = (["ratings_features.parquet"] if rating else []) + list(extra or [])
    for f in files:
        ds = ds.merge(pd.read_parquet(os.path.join(DATA, f)), on="match_id", how="left")
    ds["y"] = ds["target_esito"].map({"H": 0, "D": 1, "A": 2}).astype(int)
    for c in ("lega", "paese"):
        ds[c + "_cat"] = ds[c].astype("category")
    return ds.sort_values(["data", "match_id"]).reset_index(drop=True)


def feature_list(ds: pd.DataFrame, feature_set: str | None = None) -> list[str]:
    """Tutte le feature consentite, oppure l'insieme salvato in ml/data/feature_sets.json[feature_set]."""
    if feature_set:
        with open(os.path.join(DATA, "feature_sets.json")) as fh:
            feats = json.load(fh)[feature_set]
    else:
        prefixes = ("casa_", "trasf_", "diff_", "h2h_", "arbitro_", "lega_", "cal_", "geo_")
        extra = ("elo_", "pi_", "glicko_", "lg_", "dc_", "rx_")
        feats = [c for c in ds.columns if c.startswith(prefixes + extra)] + ["livello_lega", "lega_cat", "paese_cat"]
    bad = [c for c in feats if c.startswith(FORBIDDEN)]
    assert not bad, f"feature vietate: {bad}"
    # dict.fromkeys: toglie i doppioni (lega_cat ha anche il prefisso "lega_") mantenendo l'ordine
    return [c for c in dict.fromkeys(feats) if c in ds.columns]


def folds(ds: pd.DataFrame, seasons: list[str]):
    """Finestre walk-forward: per ogni stagione, andata (fino al 31/12) e ritorno (dal 1/1).
    Restituisce (stagione, maschera_train, maschera_test): train = tutte le partite con data precedente
    alla prima partita della finestra."""
    for s in seasons:
        jan = pd.Timestamp(f"20{int(s[:2]) + 1:02d}-01-01")
        season = ds["stagione"] == s
        for part in (season & (ds["data"] < jan), season & (ds["data"] >= jan)):
            if part.any():
                start = ds.loc[part, "data"].min()
                yield s, (ds["data"] < start).to_numpy(), part.to_numpy()


def time_weights(dates: pd.Series, ref: pd.Timestamp, half_life_days: float | None) -> np.ndarray:
    """Peso 0.5 ** (età / emivita); None = pesi uguali."""
    if not half_life_days:
        return np.ones(len(dates))
    age = (ref - dates).dt.days.to_numpy(float)
    return 0.5 ** (age / half_life_days)


# ------------------------------------------------------------------------- matrice dei punteggi
def score_matrix(lh, la, rho: float = 0.0) -> np.ndarray:
    """(n, 7, 7) Poisson indipendenti con correzione Dixon-Coles; la cella 6 raccoglie i 6+ gol."""
    lh, la = np.asarray(lh, float), np.asarray(la, float)
    k = np.arange(G)
    ph = poisson.pmf(k[None, :], lh[:, None])
    pa = poisson.pmf(k[None, :], la[:, None])
    ph[:, -1] += 1 - ph.sum(1)
    pa[:, -1] += 1 - pa.sum(1)
    m = ph[:, :, None] * pa[:, None, :]
    if rho:
        m[:, 0, 0] *= 1 - lh * la * rho
        m[:, 0, 1] *= 1 + lh * rho
        m[:, 1, 0] *= 1 + la * rho
        m[:, 1, 1] *= 1 - rho
        m = np.clip(m, 1e-12, None)
        m /= m.sum((1, 2), keepdims=True)
    return m


def outcome_probs(m: np.ndarray) -> np.ndarray:
    return np.stack([m[:, H_MASK].sum(1), m[:, D_MASK].sum(1), m[:, A_MASK].sum(1)], 1)


def reconcile(m: np.ndarray, p: np.ndarray) -> np.ndarray:
    """Riscala le regioni casa/pari/trasferta della matrice perché sommino al 1X2 p (n, 3)."""
    f = p / np.clip(outcome_probs(m), 1e-12, None)
    out = m.copy()
    for j, mask in enumerate((H_MASK, D_MASK, A_MASK)):
        out[:, mask] *= f[:, j:j + 1]
    return out / out.sum((1, 2), keepdims=True)


# ------------------------------------------------------------------------- metriche
def logloss_1x2(p, y) -> float:
    p, y = np.asarray(p), np.asarray(y)
    return float(-np.mean(np.log(np.clip(p[np.arange(len(p)), y], 1e-12, None))))


def logloss_score(m, gh, ga) -> float:
    i, j = np.minimum(np.asarray(gh).astype(int), G - 1), np.minimum(np.asarray(ga).astype(int), G - 1)
    return float(-np.mean(np.log(np.clip(m[np.arange(len(m)), i, j], 1e-12, None))))


def logloss_over(p, y) -> float:
    p = np.clip(np.asarray(p, float), 1e-12, 1 - 1e-12)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def objective(m, ds_part) -> float:
    """Obiettivo comune per le scelte: log-loss 1X2 + 0,3 × log-loss del risultato esatto."""
    return logloss_1x2(outcome_probs(m), ds_part["y"]) + 0.3 * logloss_score(
        m, ds_part["target_gol_casa"], ds_part["target_gol_trasf"])


# ------------------------------------------------------------------------- uscita
def to_frame(match_id, stagione, m, lh=None, la=None) -> pd.DataFrame:
    p = outcome_probs(m)
    if lh is None:
        lh = (m.sum(2) * np.arange(G)).sum(1)
        la = (m.sum(1) * np.arange(G)).sum(1)
    row = pd.DataFrame({"match_id": np.asarray(match_id), "stagione": np.asarray(stagione),
                        "p_casa": p[:, 0], "p_pari": p[:, 1], "p_trasf": p[:, 2], "p_over25": m[:, OVER].sum(1),
                        "lam_casa": np.asarray(lh, float), "lam_trasf": np.asarray(la, float)})
    return pd.concat([row, pd.DataFrame(m.reshape(len(m), -1), columns=SCORE_COLS)], axis=1)


def save_preds(frames: list[pd.DataFrame], name: str) -> str:
    pred = pd.concat(frames, ignore_index=True)
    s = pred[SCORE_COLS].sum(1)
    assert np.allclose(s, 1, atol=1e-6) and not pred.isna().any().any(), "previsioni non valide"
    os.makedirs(PREDS, exist_ok=True)
    path = os.path.join(PREDS, f"{name}.parquet")
    pred.to_parquet(path + ".tmp", index=False)
    os.replace(path + ".tmp", path)
    return path

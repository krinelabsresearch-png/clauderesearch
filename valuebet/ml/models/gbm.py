"""Modello C: gradient boosting (XGBoost) sul risultato esatto.

Perché XGBoost: tante feature eterogenee con valori mancanti (statistiche assenti nelle leghe minori,
arbitro solo in UK), interazioni non lineari (forma × classifica × riposo) e nessuna ipotesi di forma:
gli alberi gestiscono i NaN nativamente. LightGBM darebbe risultati quasi identici; XGBoost ha l'obiettivo
`count:poisson` ben collaudato.

Struttura
1. Due regressori Poisson (`count:poisson`): gol casa e gol trasferta → λ_casa, λ_trasf.
2. Matrice dei risultati: Poisson indipendenti con correzione Dixon-Coles ρ sui punteggi bassi
   (ρ stimato sulle stagioni di validazione e poi congelato).
3. Un classificatore multiclasse 1X2 (`multi:softprob`). Se in validazione migliora la log-loss del
   risultato esatto, la matrice viene "riconciliata": le regioni vittoria casa / pareggio / vittoria trasferta
   sono riscalate per sommare alle probabilità del classificatore (il Poisson indipendente sottostima i pareggi).

Validazione walk-forward (vedi ml/PROTOCOLLO.md)
- Iperparametri scelti solo su 1415 e 1516 (addestramento su tutto ciò che precede ciascuna stagione).
- Verifica 1617 → 2627: riaddestramento a inizio stagione (1° luglio) e a metà (1° gennaio), solo con partite precedenti.
- Input: solo colonne feature del dataset (+ rating pre-partita di ml/data/ratings_features.parquet con --rating);
  mai `mkt_*`, `post_*` o `target_*`.

Uso:  cd valuebet && python3 -m ml.models.gbm [--rating]
"""
from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "2")

import argparse  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import xgboost as xgb  # noqa: E402
from scipy.optimize import minimize_scalar  # noqa: E402
from scipy.stats import poisson  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from ml.dataset import feature_columns  # noqa: E402

DATA = os.path.join(ROOT, "ml", "data")
PREDS = os.path.join(ROOT, "ml", "preds")
G = 7                                # punteggi 0..6 (6 = "6 o più")
VALID = ["1415", "1516"]
TEST = [f"{y:02d}{y + 1:02d}" for y in range(16, 27)]
THREADS = int(os.environ.get("GBM_THREADS", "2"))

H_MASK = np.tril(np.ones((G, G)), -1).astype(bool)   # gol casa > gol trasferta
D_MASK = np.eye(G, dtype=bool)
A_MASK = np.triu(np.ones((G, G)), 1).astype(bool)
OVER = np.add.outer(np.arange(G), np.arange(G)) > 2.5


# ------------------------------------------------------------------------- matrice dei punteggi
def score_matrix(lh: np.ndarray, la: np.ndarray, rho: float = 0.0) -> np.ndarray:
    """(n, 7, 7) probabilità dei risultati; l'ultima riga/colonna raccoglie i 6+ gol."""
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
    """Riscala le tre regioni della matrice in modo che sommino a p (n, 3)."""
    f = p / np.clip(outcome_probs(m), 1e-12, None)
    out = m.copy()
    for j, mask in enumerate((H_MASK, D_MASK, A_MASK)):
        out[:, mask] *= f[:, j:j + 1]
    return out / out.sum((1, 2), keepdims=True)


def score_logloss(m, gh, ga):
    i, j = np.minimum(gh.astype(int), G - 1), np.minimum(ga.astype(int), G - 1)
    return float(-np.mean(np.log(np.clip(m[np.arange(len(m)), i, j], 1e-12, None))))


def logloss_1x2(p, y):
    return float(-np.mean(np.log(np.clip(p[np.arange(len(p)), y], 1e-12, None))))


def to_frame(match_id, m, lh, la) -> pd.DataFrame:
    p = outcome_probs(m)
    row = pd.DataFrame({"match_id": np.asarray(match_id), "p_casa": p[:, 0], "p_pari": p[:, 1], "p_trasf": p[:, 2],
                        "p_over25": m[:, OVER].sum(1), "lam_casa": lh, "lam_trasf": la})
    cells = pd.DataFrame(m.reshape(len(m), -1), columns=[f"p_s_{h}_{a}" for h in range(G) for a in range(G)])
    return pd.concat([row, cells], axis=1)


# ------------------------------------------------------------------------- dati
def load(use_rating: bool):
    ds = pd.read_parquet(os.path.join(DATA, "dataset.parquet"))
    feats = feature_columns(ds)
    if use_rating:
        rf = pd.read_parquet(os.path.join(DATA, "ratings_features.parquet"))
        ds = ds.merge(rf, on="match_id", how="left")
        feats += [c for c in rf.columns if c != "match_id"]
    for c in ("lega", "paese"):
        ds[c + "_cat"] = ds[c].astype("category")
        feats.append(c + "_cat")
    feats = [c for c in feats if not c.startswith(("mkt_", "post_", "target_"))]
    ds["y"] = ds["target_esito"].map({"H": 0, "D": 1, "A": 2})
    return ds, feats


def season_start(s: str) -> pd.Timestamp:
    return pd.Timestamp(f"20{s[:2]}-07-01")


def booster_params(p):
    return dict(tree_method="hist", nthread=THREADS, max_depth=p["max_depth"], eta=p["eta"], subsample=0.8,
                colsample_bytree=p["colsample"], min_child_weight=p["mcw"], reg_lambda=p["lambda"],
                max_cat_to_onehot=1)


POIS = {"objective": "count:poisson", "max_delta_step": 0.7}
CLS = {"objective": "multi:softprob", "num_class": 3, "eval_metric": "mlogloss"}


# ------------------------------------------------------------------------- addestramento
def fit_models(train, feats, params, n_trees):
    dm = xgb.DMatrix(train[feats], enable_categorical=True)
    base, models = booster_params(params), {}
    for side in ("casa", "trasf"):
        dm.set_label(train[f"target_gol_{side}"].to_numpy(float))
        models[side] = xgb.train({**base, **POIS}, dm, n_trees["pois"])
    dm.set_label(train["y"].to_numpy())
    models["1x2"] = xgb.train({**base, **CLS}, dm, n_trees["cls"])
    return models


def predict_models(models, df, feats):
    dm = xgb.DMatrix(df[feats], enable_categorical=True)
    return models["casa"].predict(dm), models["trasf"].predict(dm), models["1x2"].predict(dm)


def tune(ds, feats):
    """Sceglie profondità, peso minimo dei nodi e numero di alberi sulle stagioni di validazione (early stopping)."""
    grid = [dict(max_depth=d, eta=0.03, colsample=0.5, mcw=mcw, **{"lambda": 5.0}) for d in (3, 5) for mcw in (20, 100)]
    best = None
    for params in grid:
        tot, trees, base = 0.0, {"pois": [], "cls": []}, booster_params(params)
        for s in VALID:
            tr, va = ds[ds["data"] < season_start(s)], ds[ds["stagione"] == s]
            dtr = xgb.DMatrix(tr[feats], enable_categorical=True)
            dva = xgb.DMatrix(va[feats], enable_categorical=True)
            for side in ("casa", "trasf"):
                dtr.set_label(tr[f"target_gol_{side}"].to_numpy(float))
                dva.set_label(va[f"target_gol_{side}"].to_numpy(float))
                b = xgb.train({**base, **POIS}, dtr, 3000, evals=[(dva, "va")], early_stopping_rounds=100,
                              verbose_eval=False)
                trees["pois"].append(b.best_iteration + 1)
                tot += float(b.best_score)
            dtr.set_label(tr["y"].to_numpy())
            dva.set_label(va["y"].to_numpy())
            b = xgb.train({**base, **CLS}, dtr, 3000, evals=[(dva, "va")], early_stopping_rounds=100,
                          verbose_eval=False)
            trees["cls"].append(b.best_iteration + 1)
            tot += float(b.best_score)
        n_trees = {k: int(np.mean(v)) for k, v in trees.items()}
        print(f"  {params} -> somma perdite {tot:.4f}, alberi {n_trees}", flush=True)
        if best is None or tot < best[0]:
            best = (tot, params, n_trees)
    return best[1], best[2]


def run(use_rating: bool = False):
    t0 = time.time()
    ds, feats = load(use_rating)
    name = "gbm_rating" if use_rating else "gbm"
    print(f"{len(ds)} partite, {len(feats)} feature", flush=True)
    print("taratura su 1415-1516...", flush=True)
    params, n_trees = tune(ds, feats)
    print(f"scelti: {params}, alberi {n_trees}  ({time.time() - t0:.0f}s)", flush=True)

    # validazione con i parametri scelti: ρ Dixon-Coles e scelta della riconciliazione
    vals = []
    for s in VALID:
        tr, va = ds[ds["data"] < season_start(s)], ds[ds["stagione"] == s]
        vals.append((va, *predict_models(fit_models(tr, feats, params, n_trees), va, feats)))
    va = pd.concat([v[0] for v in vals])
    lh, la, pc = (np.concatenate([v[i] for v in vals]) for i in (1, 2, 3))
    gh, ga, y = va["target_gol_casa"].to_numpy(), va["target_gol_trasf"].to_numpy(), va["y"].to_numpy()
    rho = float(minimize_scalar(lambda r: score_logloss(score_matrix(lh, la, r), gh, ga), bounds=(-0.3, 0.3),
                                method="bounded").x)
    m0 = score_matrix(lh, la, rho)
    ll_s0, ll_s1 = score_logloss(m0, gh, ga), score_logloss(reconcile(m0, pc), gh, ga)
    use_rec = ll_s1 < ll_s0
    print(f"validazione: rho={rho:.3f}  1X2 log-loss Poisson {logloss_1x2(outcome_probs(m0), y):.4f} vs "
          f"classificatore {logloss_1x2(pc, y):.4f}; risultato esatto {ll_s0:.4f} vs riconciliato {ll_s1:.4f} → "
          f"{'riconcilio' if use_rec else 'solo Poisson'}", flush=True)

    # verifica walk-forward: riaddestramento a luglio e gennaio
    out = []
    for s in TEST:
        y0 = 2000 + int(s[:2])
        jan = pd.Timestamp(f"{y0 + 1}-01-01")
        season = ds[ds["stagione"] == s]
        for te in (season[season["data"] < jan], season[season["data"] >= jan]):   # andata / ritorno
            if te.empty:
                continue
            start = te["data"].min()   # (la 1920 finisce ad agosto 2020: nessuna partita resta esclusa)
            tr = ds[ds["data"] < start]
            lh, la, pc = predict_models(fit_models(tr, feats, params, n_trees), te, feats)
            m = score_matrix(lh, la, rho)
            if use_rec:
                m = reconcile(m, pc)
            out.append(to_frame(te["match_id"], m, lh, la))
            print(f"  {s} da {start:%Y-%m-%d}: {len(te)} partite, addestrato su {len(tr)}  ({time.time() - t0:.0f}s)",
                  flush=True)
    pred = pd.concat(out, ignore_index=True)
    os.makedirs(PREDS, exist_ok=True)
    pred.to_parquet(os.path.join(PREDS, f"{name}.parquet"), index=False)

    # importanza delle feature (modello 1X2 addestrato fino alla stagione 2526)
    mdl = fit_models(ds[ds["data"] < season_start("2526")], feats, params, n_trees)["1x2"]
    imp = pd.Series(mdl.get_score(importance_type="gain")).sort_values(ascending=False)
    imp.to_csv(os.path.join(PREDS, f"{name}_importanza.csv"), header=["gain"])
    print("feature più importanti (1X2):\n" + imp.head(25).round(1).to_string())
    print(f"scritto ml/preds/{name}.parquet: {len(pred)} partite ({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rating", action="store_true", help="aggiunge i rating pre-partita del modello B")
    run(ap.parse_args().rating)

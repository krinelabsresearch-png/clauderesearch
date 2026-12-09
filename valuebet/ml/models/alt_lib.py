"""Infrastruttura comune ai modelli alternativi (catboost, glm, rf, lightgbm di riferimento, bivariate).

- argomenti standard: --feature-set, --extra, --name, --matrix
- cache per finestra walk-forward (resume dopo un riavvio): gli output grezzi (lambda casa/trasferta e
  probabilita' 1X2 del classificatore) si salvano per ogni finestra, la matrice dei punteggi si costruisce dopo
- scelta di rho (Dixon-Coles) e della riconciliazione SOLO sulle stagioni di selezione
- tabella di selezione: obiettivo, LL 1X2, LL risultato esatto, LL over 2.5 per stagione
Protocollo v2: nessuna metrica sulle stagioni >= 1819.
"""
from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
os.environ.setdefault("MKL_NUM_THREADS", "2")

import argparse  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.optimize import minimize_scalar  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from ml import common as C  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "_cache")
THREADS = 2


def parser(desc: str) -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=desc)
    ap.add_argument("--feature-set", default=None, help="nome in ml/data/feature_sets.json (default: tutte le feature)")
    ap.add_argument("--extra", nargs="*", default=[], help="file parquet extra in ml/data (chiave match_id)")
    ap.add_argument("--name", default=None, help="nome delle previsioni in ml/preds (default: nome del modello)")
    ap.add_argument("--matrix", default="dc", choices=["dc", "bivariate"],
                    help="strato di uscita: Poisson+Dixon-Coles (dc) o quello scelto in bivariate_params.json")
    ap.add_argument("--tune", action="store_true", help="rifa' la taratura sulla selezione (altrimenti usa il json)")
    ap.add_argument("--no-final", action="store_true", help="solo selezione, niente previsioni su tutte le stagioni")
    return ap


def load(args):
    ds = C.load_data(rating=True, extra=args.extra or None)
    feats = list(dict.fromkeys(C.feature_list(ds, args.feature_set)))   # (lega_cat compare due volte nell'elenco di default)
    return ds, feats


def fs_tag(args) -> str:
    s = f"{args.feature_set}|{sorted(args.extra)}"
    return hashlib.md5(s.encode()).hexdigest()[:8]


def cfg_tag(cfg: dict) -> str:
    return hashlib.md5(json.dumps(cfg, sort_keys=True, default=str).encode()).hexdigest()[:10]


def run_folds(ds, seasons, fit_predict, cache_dir: str, log=print):
    """Per ogni finestra walk-forward chiama fit_predict(tr_mask, te_mask, fold_id) -> (lh, la, p3) e mette in cache.
    Restituisce dict fold_id -> dict(lh, la, p3, idx)."""
    os.makedirs(cache_dir, exist_ok=True)
    out, k_prev, k = {}, None, 0
    for s, tr, te in C.folds(ds, seasons):
        k = 0 if s != k_prev else k + 1
        k_prev = s
        fid = f"{s}_{k}"
        path = os.path.join(cache_dir, fid + ".npz")
        if os.path.exists(path):
            z = np.load(path)
            out[fid] = {a: z[a] for a in ("lh", "la", "p3", "idx")}
            continue
        t0 = time.time()
        lh, la, p3 = fit_predict(tr, te, fid)
        idx = np.flatnonzero(te)
        np.savez(path + ".tmp.npz", lh=lh, la=la, p3=p3, idx=idx)
        os.replace(path + ".tmp.npz", path)
        out[fid] = dict(lh=np.asarray(lh), la=np.asarray(la), p3=np.asarray(p3), idx=idx)
        log(f"    {fid}: train {tr.sum()} test {te.sum()}  lh={np.mean(lh):.2f} la={np.mean(la):.2f} ({time.time() - t0:.0f}s)")
    return out


def stack(raw: dict, seasons: list[str]):
    ids = [f for f in raw if f.split("_")[0] in seasons]
    return {a: np.concatenate([raw[f][a] for f in ids]) for a in ("lh", "la", "p3", "idx")}


def load_matrix_fn(kind: str):
    """Restituisce f(lh, la, rho) -> matrice (n,7,7). 'bivariate' usa ml/models/bivariate.py + bivariate_params.json."""
    if kind == "dc":
        return lambda lh, la, rho: C.score_matrix(lh, la, rho)
    from ml.models import bivariate as B
    with open(os.path.join(HERE, "bivariate_params.json")) as fh:
        params = json.load(fh)
    return lambda lh, la, rho: B.make_matrix(lh, la, params)


def fit_rho(lh, la, gh, ga, p3=None, y=None, matrix_fn=None):
    """rho che minimizza la LL del risultato esatto (con la riconciliazione se p3 e' dato)."""
    mf = matrix_fn or (lambda a, b, r: C.score_matrix(a, b, r))

    def f(r):
        m = mf(lh, la, r)
        if p3 is not None:
            m = C.reconcile(m, p3)
        return C.logloss_score(m, gh, ga)
    return float(minimize_scalar(f, bounds=(-0.3, 0.3), method="bounded", options={"xatol": 1e-3}).x)


def build_matrix(lh, la, p3, rho, use_rec, matrix_fn=None):
    m = (matrix_fn or (lambda a, b, r: C.score_matrix(a, b, r)))(lh, la, rho)
    return C.reconcile(m, p3) if use_rec else m


def choose_output(ds, sel, matrix_fn=None):
    """Su stack di selezione sceglie riconciliazione e rho. Restituisce (rho, use_rec, dict diagnostica)."""
    d = ds.iloc[sel["idx"]]
    gh, ga = d["target_gol_casa"].to_numpy(), d["target_gol_trasf"].to_numpy()
    res = {}
    for rec in (False, True):
        rho = fit_rho(sel["lh"], sel["la"], gh, ga, sel["p3"] if rec else None, matrix_fn=matrix_fn)
        m = build_matrix(sel["lh"], sel["la"], sel["p3"], rho, rec, matrix_fn)
        res[rec] = (C.objective(m, d), rho)
    use_rec = res[True][0] < res[False][0]
    return res[use_rec][1], use_rec, {"obj_noRec": res[False][0], "obj_rec": res[True][0]}


def metrics_table(ds, raw, seasons, rho, use_rec, matrix_fn=None) -> pd.DataFrame:
    rows = []
    for s in seasons:
        sel = stack(raw, [s])
        d = ds.iloc[sel["idx"]]
        m = build_matrix(sel["lh"], sel["la"], sel["p3"], rho, use_rec, matrix_fn)
        gh, ga = d["target_gol_casa"].to_numpy(), d["target_gol_trasf"].to_numpy()
        ll1 = C.logloss_1x2(C.outcome_probs(m), d["y"])
        lls = C.logloss_score(m, gh, ga)
        llo = C.logloss_over(m[:, C.OVER].sum(1), (gh + ga > 2.5).astype(float))
        rows.append(dict(stagione=s, n=len(d), obj=ll1 + 0.3 * lls, ll_1x2=ll1, ll_score=lls, ll_over=llo,
                         lam_h=sel["lh"].mean(), lam_a=sel["la"].mean(), p_pari=C.outcome_probs(m)[:, 1].mean(),
                         pari_oss=(d["y"] == 1).mean()))
    t = pd.DataFrame(rows)
    tot = t.drop(columns="stagione").mul(t["n"], axis=0).sum() / t["n"].sum()
    tot["n"] = t["n"].sum()
    tot["obj"] = t["obj"].sum()   # obiettivo = somma sulle 4 stagioni (come da protocollo)
    t = pd.concat([t, pd.DataFrame([{"stagione": "TOT", **tot.to_dict()}])], ignore_index=True)
    return t


def selection_report(ds, raw, label, matrix_fn=None, log=print):
    sel = stack(raw, C.SELEZIONE)
    rho, use_rec, diag = choose_output(ds, sel, matrix_fn)
    t = metrics_table(ds, raw, C.SELEZIONE, rho, use_rec, matrix_fn)
    log(f"[{label}] rho={rho:.3f} riconciliazione={'si' if use_rec else 'no'} "
        f"(obj senza {diag['obj_noRec']:.4f} / con {diag['obj_rec']:.4f})")
    log(t.round(4).to_string(index=False))
    return t, rho, use_rec


def final_predictions(ds, feats, fit_predict, cache_dir, name, rho, use_rec, matrix_fn=None, log=print):
    """Previsioni walk-forward su TUTTE le stagioni con scelte congelate; salva in ml/preds/<name>.parquet."""
    raw = run_folds(ds, C.TUTTE, fit_predict, cache_dir, log)
    frames = []
    for fid in raw:
        r = raw[fid]
        d = ds.iloc[r["idx"]]
        m = build_matrix(r["lh"], r["la"], r["p3"], rho, use_rec, matrix_fn)
        frames.append(C.to_frame(d["match_id"], d["stagione"], m, r["lh"], r["la"]))
    path = C.save_preds(frames, name)
    log(f"salvato {path}")
    return raw


def load_json(path):
    return json.load(open(path)) if os.path.exists(path) else None


def save_json(path, obj):
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=1, ensure_ascii=False, default=str)

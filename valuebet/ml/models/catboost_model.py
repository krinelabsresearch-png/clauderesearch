"""Modello CatBoost: due regressori Poisson (gol casa / trasferta) + classificatore MultiClass 1X2.

Struttura identica a gbm.py: lambda -> matrice Poisson + Dixon-Coles -> riconciliazione con l'1X2 del classificatore
(scelta e rho decisi sulla selezione). CatBoost gestisce le categoriche (lega, paese, e opzionalmente le identita' delle
squadre `paese|squadra`) con target statistics ordinate, e i NaN in modo nativo.

Taratura (solo stagioni di selezione 1415-1718): griglia piccola su profondita', learning rate, l2; per ogni
configurazione si fa early stopping sulle finestre di taratura (seconda meta' di ogni stagione di selezione) e si
sceglie la configurazione con la perdita di validazione minore; poi il numero di iterazioni si congela (media delle
iterazioni ottimali) e si valuta su tutte le 8 finestre di selezione con numero fisso. Infine si provano le squadre
come categoriche. Parametri salvati in catboost_model_hp.json.

Uso:  python3 -m ml.models.catboost_model [--feature-set NAME] [--extra F.parquet] [--name NOME] [--tune]
"""
from ml.models import alt_lib as L  # noqa: I001
import json
import os
import time

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier, CatBoostRegressor

import ml.common as C

HP_PATH = os.path.join(L.HERE, "catboost_model_hp.json")
CATS = ["lega_cat", "paese_cat"]
TEAM_CATS = ["team_h", "team_a"]
TUNE_FOLDS = ["1415_1", "1516_1", "1617_1", "1718_1"]
GRID = [dict(depth=d, learning_rate=0.03, l2_leaf_reg=l2) for d, l2 in ((4, 3), (4, 10), (6, 3), (6, 10), (8, 10))]
if os.environ.get("CB_LIGHT"):   # ricontrollo leggero (nuovi insiemi di feature): solo le due configurazioni migliori della prima taratura
    GRID = [dict(depth=d, learning_rate=0.03, l2_leaf_reg=10) for d in (4, 6)]
ES_CACHE = os.path.join(L.CACHE, "catboost_es.json")   # risultati early stopping per (feature-set, cfg, squadre): resume


def prepare(ds, feats, teams: bool):
    """Copia di lavoro con le categoriche come stringhe (CatBoost non accetta NaN/category pandas)."""
    cols = [c for c in feats]
    X = ds[cols].copy()
    for c in CATS:
        if c in X:
            X[c] = X[c].astype(str)
    cats = [c for c in CATS if c in X]
    if teams:
        X["team_h"] = (ds["paese"].astype(str) + "|" + ds["squadra_casa"].astype(str)).to_numpy()
        X["team_a"] = (ds["paese"].astype(str) + "|" + ds["squadra_trasf"].astype(str)).to_numpy()
        cats += TEAM_CATS
    return X, cats


def base_params(cfg):
    return dict(depth=cfg["depth"], learning_rate=cfg["learning_rate"], l2_leaf_reg=cfg["l2_leaf_reg"],
                thread_count=L.THREADS, verbose=0, random_seed=0)


def make_models(cfg, cats, iters=None, es=False):
    """Tre modelli; con es=True early stopping (iters=massimo), altrimenti iterazioni fisse."""
    bp = base_params(cfg)
    extra = dict(od_type="Iter", od_wait=60, use_best_model=True) if es else {}
    n = iters or {}
    mk = lambda k, mx: dict(iterations=mx if es else n[k], **extra)  # noqa: E731
    return (CatBoostRegressor(loss_function="Poisson", cat_features=cats, **bp, **mk("h", 2000)),
            CatBoostRegressor(loss_function="Poisson", cat_features=cats, **bp, **mk("a", 2000)),
            CatBoostClassifier(loss_function="MultiClass", cat_features=cats, **bp, **mk("c", 2000)))


def make_fit(ds, X, cats, cfg, iters):
    def fit_predict(tr, te, fid):
        mh, ma, mc = make_models(cfg, cats, iters)
        Xtr, Xte = X[tr], X[te]
        mh.fit(Xtr, ds.loc[tr, "target_gol_casa"].to_numpy(float))
        ma.fit(Xtr, ds.loc[tr, "target_gol_trasf"].to_numpy(float))
        mc.fit(Xtr, ds.loc[tr, "y"].to_numpy())
        return mh.predict(Xte, prediction_type="Exponent"), ma.predict(Xte, prediction_type="Exponent"), mc.predict_proba(Xte)
    return fit_predict


def es_scores(ds, X, cats, cfg, log, fkey=""):
    """Early stopping sulle finestre di taratura: ritorna perdita media e iterazioni ottimali medie per modello."""
    ck = f"{fkey}|{json.dumps(cfg, sort_keys=True)}|{'team_h' in X}"
    cache = L.load_json(ES_CACHE) or {}
    if ck in cache:
        log(f"   {cfg} (cache) -> {cache[ck]}")
        return cache[ck]
    res = {"h": [], "a": [], "c": []}
    k_prev, k = None, 0
    for s, tr, te in C.folds(ds, C.SELEZIONE):
        k = 0 if s != k_prev else k + 1
        k_prev = s
        if f"{s}_{k}" not in TUNE_FOLDS:
            continue
        mh, ma, mc = make_models(cfg, cats, es=True)
        for key, m, tgt in (("h", mh, "target_gol_casa"), ("a", ma, "target_gol_trasf"), ("c", mc, "y")):
            yt = ds[tgt].to_numpy(float if key != "c" else int)
            m.fit(X[tr], yt[tr], eval_set=(X[te], yt[te]))
            name = {"h": "Poisson", "a": "Poisson", "c": "MultiClass"}[key]
            res[key].append((m.get_best_score()["validation"][name], m.get_best_iteration() + 1))
    out = {k: dict(loss=float(np.mean([a for a, _ in v])), it=int(np.mean([b for _, b in v]))) for k, v in res.items()}
    log(f"   {cfg} -> {out}")
    cache = L.load_json(ES_CACHE) or {}
    cache[ck] = out
    L.save_json(ES_CACHE, cache)
    return out


def tune(ds, feats, log, fkey=""):
    """Griglia (senza squadre) poi confronto con le squadre come categoriche. Ritorna cfg, iters, teams."""
    X, cats = prepare(ds, feats, teams=False)
    best = None
    for cfg in GRID:
        o = es_scores(ds, X, cats, cfg, log, fkey)
        tot = sum(v["loss"] for v in o.values())
        if best is None or tot < best[0]:
            best = (tot, cfg, o)
    cfg, o = best[1], best[2]
    Xt, catst = prepare(ds, feats, teams=True)
    ot = es_scores(ds, Xt, catst, cfg, log, fkey)
    tot_t = sum(v["loss"] for v in ot.values())
    log(f"  senza squadre {best[0]:.4f} vs con squadre {tot_t:.4f}")
    teams = tot_t < best[0] - 1e-4
    if teams:
        o = ot
    iters = {k: max(30, int(v["it"] * 1.1)) for k, v in o.items()}   # +10% perche' il train finale e' un po' piu' grande
    return cfg, iters, teams, best[0], tot_t


if __name__ == "__main__":
    args = L.parser(__doc__).parse_args()
    ds, feats = L.load(args)
    name = args.name or "catboost"
    t0 = time.time()
    hp = L.load_json(HP_PATH)
    key = L.fs_tag(args)
    if args.tune or hp is None or key not in hp:
        cfg, iters, teams, a, b = tune(ds, feats, lambda *a: print(*a, flush=True), key)
        hp = (hp or {})
        hp[key] = dict(cfg=cfg, iters=iters, teams=teams, feature_set=args.feature_set, extra=args.extra,
                       loss_senza_squadre=a, loss_con_squadre=b)
        L.save_json(HP_PATH, hp)
        print(f"taratura finita ({time.time() - t0:.0f}s): {hp[key]}")
    h = hp[key]
    X, cats = prepare(ds, feats, h["teams"])
    fp = make_fit(ds, X, cats, h["cfg"], h["iters"])
    cdir = f"{L.CACHE}/catboost_{key}/{L.cfg_tag(h)}"
    raw = L.run_folds(ds, C.SELEZIONE, fp, cdir)
    mfn = L.load_matrix_fn(args.matrix) if args.matrix != "dc" else None
    t, rho, rec = L.selection_report(ds, raw, "catboost", mfn)
    L.save_json(L.HERE + f"/catboost_{key}_sel.json", dict(rho=rho, rec=rec, tab=t.to_dict("records")))
    if not args.no_final:
        L.final_predictions(ds, feats, fp, cdir, name, rho, rec, mfn)
    print(f"fine ({time.time() - t0:.0f}s)")

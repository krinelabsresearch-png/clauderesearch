"""Modello B, protocollo v2: ri-validazione leggera di rating + strato di regressione sulle sole stagioni di
selezione (1415-1718) e previsioni walk-forward per TUTTE le stagioni 1415-2627.

Riusa le funzioni di `ml.models.ratings` (non modificato). Scrive:
  ml/models/ratings_v2_hp.json, ml/models/ratings_v2_trial.csv
  ml/data/ratings_features_v2.parquet, ml/preds/ratings_v2.parquet   (solo con --final)

Esecuzione (da valuebet/):
    python3 -m ml.models.ratings_v2 --tune    # solo 1415-1718 (le partite oltre il 1 luglio 2018 non sono nemmeno usate)
    python3 -m ml.models.ratings_v2 --final   # rating e previsioni su tutte le stagioni, con gli hp scelti
"""
import os
import sys
import json
import time
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from threadpoolctl import threadpool_limits

from ml.models import ratings as R
from ml import common

threadpool_limits(1)
QUI = os.path.dirname(os.path.abspath(__file__))
HP_V2 = os.path.join(QUI, "ratings_v2_hp.json")
TABELLA = os.path.join(QUI, "ratings_v2_trial.csv")
CACHE_R = os.path.join(QUI, "_cache", "ratings_v2_rating_nm.json")
OUT_FEAT = os.path.join(common.DATA, "ratings_features_v2.parquet")
SEL = common.SELEZIONE
A_GLOB = {}
FINE_SEL = np.datetime64("2018-07-01").astype(np.int64)


def obiettivo_stagioni(A, W, P, idx_stag=SEL):
    """common.objective per stagione, dalla matrice finale dello strato (W = output di walk_forward)."""
    M = R.finalizza(W, P)
    idx = W["idx"]
    d = pd.DataFrame({"y": 2 - A["y"][idx], "target_gol_casa": A["gh"][idx], "target_gol_trasf": A["ga"][idx]})
    stag = A["stag"][idx]
    return {s: common.objective(M[stag == s], d[stag == s]) for s in idx_stag}


def meglio(a, b):
    """a batte b: somma migliore di >1e-4 e peggiore in al massimo 1 stagione su 4 (stabilita')."""
    peggio = sum(a[s] > b[s] + 1e-5 for s in SEL)
    return sum(a.values()) < sum(b.values()) - 1e-4 and peggio <= 1


def completa(F):
    """Porta le feature calcolate fino a n partite alla lunghezza piena (riempimento con 1 o 0: le righe oltre
    il 30/06/2018 non vengono mai lette nella selezione)."""
    N = len(A_GLOB["gh"])
    return {k: np.pad(v, (0, N - len(v)), constant_values=1.0 if k.startswith("lg_") else 0.0) for k, v in F.items()}


def tuning_rating_v2(A, n):
    """Nelder-Mead leggero sulla LL 1X2 proxy (fit su 1314, valutazione su 1415-1718), partendo dai valori attuali."""
    stag = A["stag"][:n]
    tr = np.flatnonzero(stag == "1314")
    va = np.flatnonzero(np.isin(stag, SEL))
    res = {}

    def nm(nome, runner, ref, keys, lo, hi, sistema, iters):
        x0 = np.array([ref[k] for k in keys], float)
        lo, hi = np.array(lo, float), np.array(hi, float)
        scale = np.maximum(np.abs(x0), 1e-3)

        def obj(z):
            x = np.clip(x0 + z * scale, lo, hi)
            p = dict(ref)
            p.update({k: v for k, v in zip(keys, x)})
            F = runner(A, p, n)
            F = {kk: np.pad(v, (0, A["n"] - n)) for kk, v in F.items()}
            F.update({"lg_gol_casa": np.ones(A["n"]), "lg_gol_trasf": np.ones(A["n"])})
            F["pi_casa_away"] = F.get("pi_casa_away", F.get("pi_casa_home"))
            F["pi_trasf_home"] = F.get("pi_trasf_home", F.get("pi_trasf_away"))
            for kk in ("elo_casa", "elo_trasf", "elo_hfa_lega", "glicko_casa", "glicko_trasf", "glicko_rd_casa",
                       "glicko_rd_trasf", "pi_casa_home", "pi_trasf_away"):
                F.setdefault(kk, np.zeros(A["n"]))
            return R.proxy_rating(A, F, sistema, tr, va)

        k = len(keys)
        t0 = time.time()
        partenza = obj(np.zeros(k))
        r = minimize(obj, np.zeros(k), method="Nelder-Mead",
                     options=dict(maxfev=iters, xatol=0.02, fatol=1e-5,
                                  initial_simplex=np.vstack([np.zeros(k), 0.15 * np.eye(k)])))
        x = np.clip(x0 + r.x * scale, lo, hi)
        p = dict(ref)
        p.update({k_: float(v) for k_, v in zip(keys, x)})
        print(f"{nome}: LL proxy {partenza:.5f} -> {r.fun:.5f} ({time.time() - t0:.0f}s) {p}", flush=True)
        res[nome] = dict(p=p, proxy_old=float(partenza), proxy_new=float(r.fun))

    nm("elo", R.run_elo, R.P_ELO, ["K", "hfa0", "gd_pow", "eta_h", "reg", "off", "new_off"],
       [3, 0, 0, 0, 0, 0, 0], [80, 150, 1.5, 10, 0.8, 250, 150], "elo", 70)
    nm("pi", R.run_pi, R.P_PI, ["lam", "gam", "reg", "off", "new_off"],
       [0.005, 0.0, 0.0, 0.0, 0.0], [0.3, 1.5, 0.8, 1.0, 0.6], "pi", 60)
    nm("glicko", R.run_glicko, R.P_GL, ["c", "rd0", "rd_max", "hfa", "mov", "reg", "off", "new_off"],
       [0.5, 60, 100, 0, 0, 0, 0, 0], [40, 350, 450, 150, 1, 0.8, 250, 150], "glicko", 80)
    return res


def tuning():
    t00 = time.time()
    os.makedirs(os.path.dirname(CACHE_R), exist_ok=True)
    d = R.carica()
    A = R.prepara(d)
    A_GLOB.update(A)
    n = int(np.searchsorted(A["day"], FINE_SEL))
    print(f"partite usate nella selezione: {n} (fino al 30/06/2018)", flush=True)
    if os.path.exists(CACHE_R):
        nmres = json.load(open(CACHE_R))
    else:
        nmres = tuning_rating_v2(A, n)
        json.dump(nmres, open(CACHE_R, "w"))
    nuovi = dict(elo=nmres["elo"]["p"], pi=nmres["pi"]["p"], glicko=nmres["glicko"]["p"])
    vecchi = dict(elo=R.P_ELO, pi=R.P_PI, glicko=R.P_GL)
    righe = []

    def pipeline(rat, P):
        F = R.walk_forward(A, completa(R.tutti_rating(A, n, rat["elo"], rat["pi"], rat["glicko"])), "all", SEL, P)
        return F

    # 1) scelta dei rating: sostituzione sistema per sistema, valutata con la pipeline completa (strato attuale)
    t0 = time.time()
    scelti = dict(vecchi)
    best = obiettivo_stagioni(A, pipeline(scelti, R.P_LAYER), R.P_LAYER)
    base_rating = dict(best)
    righe.append(dict(fase="rating", config="vecchi", tot=sum(best.values()), **{s: best[s] for s in SEL}, scelto=True))
    print("rating vecchi:", {s: round(v, 5) for s, v in best.items()}, f"tot={sum(best.values()):.5f} ({time.time() - t0:.0f}s)", flush=True)
    for sist in ("elo", "pi", "glicko"):
        prova = dict(scelti)
        prova[sist] = nuovi[sist]
        o = obiettivo_stagioni(A, pipeline(prova, R.P_LAYER), R.P_LAYER)
        ok = meglio(o, best)
        print(f"  sostituisco {sist}: tot={sum(o.values()):.5f} ({'accettato' if ok else 'rifiutato'})", flush=True)
        righe.append(dict(fase="rating", config=f"nuovo_{sist}", tot=sum(o.values()), **{s: o[s] for s in SEL}, scelto=ok))
        if ok:
            scelti, best = prova, o

    # 2) strato di regressione: griglia su (win, alpha, rho, recon) con i rating scelti
    F = completa(R.tutti_rating(A, n, scelti["elo"], scelti["pi"], scelti["glicko"]))
    base_layer = obiettivo_stagioni(A, R.walk_forward(A, F, "all", SEL, R.P_LAYER), R.P_LAYER)
    print("strato attuale con rating scelti:", {s: round(v, 5) for s, v in base_layer.items()}, flush=True)
    griglia = []
    for win in (2, 3, 4, 5):
        for alpha in (1e-4, 1e-3, 1e-2, 3e-2):
            P = dict(R.P_LAYER, win=win, alpha=alpha)
            t0 = time.time()
            W = R.walk_forward(A, F, "all", SEL, P)
            for rho in (0.0, -0.05, -0.1):
                for recon in ("direct", "ordered", "blend"):
                    P2 = dict(P, rho=rho, recon=recon)
                    o = obiettivo_stagioni(A, W, P2)
                    griglia.append((P2, o))
                    righe.append(dict(fase="strato", config=f"win={win} alpha={alpha:g} rho={rho} recon={recon}",
                                      tot=sum(o.values()), **{s: o[s] for s in SEL}, scelto=False))
            print(f"win={win} alpha={alpha:g} ({time.time() - t0:.0f}s)", flush=True)
    griglia.sort(key=lambda t: sum(t[1].values()))
    layer, o_layer = dict(R.P_LAYER), base_layer
    for P2, o in griglia:
        if meglio(o, base_layer):
            layer, o_layer = P2, o
            break
    for r in righe:
        if r["fase"] == "strato" and r["config"] == f"win={layer['win']} alpha={layer['alpha']:g} rho={layer['rho']} recon={layer['recon']}":
            r["scelto"] = True
    pd.DataFrame(righe).round(5).to_csv(TABELLA, index=False)
    json.dump(dict(P_ELO=scelti["elo"], P_PI=scelti["pi"], P_GL=scelti["glicko"], P_LAYER=layer,
                   vecchi=dict(P_ELO=R.P_ELO, P_PI=R.P_PI, P_GL=R.P_GL, P_LAYER=R.P_LAYER),
                   obj_vecchi_per_stagione=base_rating, obj_vecchi_tot=sum(base_rating.values()),
                   obj_nuovi_per_stagione=o_layer, obj_nuovi_tot=sum(o_layer.values()),
                   nota="scelti su 1415-1718 con common.objective (LL 1X2 + 0.3 LL score)"),
              open(HP_V2, "w"), indent=1)
    print("hp scelti:", scelti, layer, f"obj vecchi={sum(base_rating.values()):.5f} nuovi={sum(o_layer.values()):.5f}",
          f"({time.time() - t00:.0f}s)", flush=True)


def finale():
    t00 = time.time()
    hp = json.load(open(HP_V2))
    d = R.carica()
    A = R.prepara(d)
    F = R.tutti_rating(A, None, hp["P_ELO"], hp["P_PI"], hp["P_GL"])
    feat = pd.DataFrame({"match_id": d.match_id.values})
    for k, v in F.items():
        feat[k] = v
    feat["pi_atteso_gd"] = R._pig(F["pi_casa_home"]) - R._pig(F["pi_trasf_away"])
    feat["elo_diff"] = F["elo_casa"] - F["elo_trasf"]
    feat["glicko_diff"] = F["glicko_casa"] - F["glicko_trasf"]
    feat.to_parquet(OUT_FEAT, index=False)
    print("feature salvate", OUT_FEAT, feat.shape, f"({time.time() - t00:.0f}s)", flush=True)
    stagioni = [s for s in sorted(set(A["stag"])) if s >= "1415"]
    W = R.walk_forward(A, F, "all", stagioni, hp["P_LAYER"])
    M = R.finalizza(W, hp["P_LAYER"])
    idx = W["idx"]
    o = np.argsort(idx)
    idx, M, lh, la = idx[o], M[o], W["lh"][o], W["la"][o]
    assert set(d.match_id.values[idx]) == set(d.match_id.values[A["stag"] >= "1415"]) and len(set(idx)) == len(idx)
    fr = common.to_frame(d.match_id.values[idx], A["stag"][idx], M, lh, la)
    print("salvato", common.save_preds([fr], "ratings_v2"), fr.shape, f"({time.time() - t00:.0f}s)", flush=True)
    dd = pd.DataFrame({"y": 2 - A["y"][idx], "target_gol_casa": A["gh"][idx], "target_gol_trasf": A["ga"][idx]})
    for s in SEL:  # diagnostica solo sulla selezione
        m = A["stag"][idx] == s
        print(s, "obj", round(common.objective(M[m], dd[m]), 5))


if __name__ == "__main__":
    if "--tune" in sys.argv:
        tuning()
    if "--final" in sys.argv:
        finale()

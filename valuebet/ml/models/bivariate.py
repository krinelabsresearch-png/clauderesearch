"""Studio dello strato di uscita (matrice dei punteggi) sopra le lambda di un modello fisso.

Le lambda (gol attesi casa/trasferta) e l'1X2 del classificatore vengono dalle previsioni di selezione del LightGBM
di riferimento (ml/models/lgbm_ref.py, cache per finestra walk-forward, solo stagioni 1415-1718: nessun dato di test).
Confronto di quattro strati:
  (a) Poisson indipendenti + Dixon-Coles (rho)                     [attuale]
  (b) Poisson + gonfiaggio della diagonale (Karlis-Ntzoufras): con prob. p il risultato e' un pareggio con distribuzione
      proporzionale alla diagonale della base (p stimato sulla selezione); anche con DC
  (c) Poisson bivariata con covarianza lambda3 = c * sqrt(lh*la) (le medie marginali restano lh e la)
  (d) marginali binomiali negative (dispersione r), indipendenti, con/senza DC
Parametri stimati minimizzando la log-loss del risultato esatto sulla selezione; stabilita' verificata con
leave-one-season-out. Si valuta sia lo strato "puro" sia riconciliato con l'1X2 del classificatore.
Esporta `make_matrix(lh, la, params)`; scrive bivariate_params.json.

Uso:  python3 -m ml.models.bivariate [--lambdas lgbm_ref|catboost]
"""
import os
import sys

os.environ.setdefault("OMP_NUM_THREADS", "2")
import json  # noqa: E402

import numpy as np  # noqa: E402
from scipy.optimize import minimize  # noqa: E402
from scipy.stats import nbinom, poisson  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from ml import common as C  # noqa: E402

G = C.G
N = 16   # griglia larga prima di raccogliere le code nella cella 6


def _collapse(m):
    """(n, N, N) -> (n, 7, 7), le code finiscono nell'ultima cella di ciascun lato; poi normalizza."""
    out = m[:, :G, :G].copy()
    out[:, G - 1, :G] += m[:, G:, :G].sum(1)
    out[:, :G, G - 1] += m[:, :G, G:].sum(2)
    out[:, G - 1, G - 1] += m[:, G:, G:].sum((1, 2))
    return out / out.sum((1, 2), keepdims=True)


def make_matrix(lh, la, params):
    """Matrice (n,7,7) dei punteggi.
    params: rho (Dixon-Coles, default 0), c_cov (covarianza bivariata: lambda3 = c_cov*sqrt(lh*la), default 0),
            r_nb (dispersione binomiale negativa, assente = Poisson), p_infl (gonfiaggio diagonale, default 0)."""
    lh, la = np.asarray(lh, float), np.asarray(la, float)
    k = np.arange(N)
    c = params.get("c_cov", 0.0)
    r = params.get("r_nb")
    if c:
        l3 = np.minimum(c * np.sqrt(lh * la), 0.95 * np.minimum(lh, la))
        l1, l2 = lh - l3, la - l3
        p1, p2, p3 = (poisson.pmf(k[None, :], x[:, None]) for x in (l1, l2, l3))
        m = np.zeros((len(lh), N, N))
        for j in range(N):   # j = componente comune
            a = np.zeros((len(lh), N))
            b = np.zeros((len(lh), N))
            a[:, j:] = p1[:, :N - j]
            b[:, j:] = p2[:, :N - j]
            m += p3[:, j, None, None] * a[:, :, None] * b[:, None, :]
    elif r:
        p1 = nbinom.pmf(k[None, :], r, r / (r + lh[:, None]))
        p2 = nbinom.pmf(k[None, :], r, r / (r + la[:, None]))
        m = p1[:, :, None] * p2[:, None, :]
    else:
        p1, p2 = poisson.pmf(k[None, :], lh[:, None]), poisson.pmf(k[None, :], la[:, None])
        m = p1[:, :, None] * p2[:, None, :]
    m = _collapse(m)
    rho = params.get("rho", 0.0)
    if rho:
        m[:, 0, 0] *= 1 - lh * la * rho
        m[:, 0, 1] *= 1 + lh * rho
        m[:, 1, 0] *= 1 + la * rho
        m[:, 1, 1] *= 1 - rho
        m = np.clip(m, 1e-12, None)
        m /= m.sum((1, 2), keepdims=True)
    p = params.get("p_infl", 0.0)
    if p:
        d = np.einsum("nii->ni", m)
        add = np.zeros_like(m)
        idx = np.arange(G)
        add[:, idx, idx] = d / d.sum(1, keepdims=True)
        m = (1 - p) * m + p * add
    return m


# ------------------------------------------------------------------------- studio
LAYERS = {   # nome -> (parametri liberi, funzione vettore -> params, punto iniziale)
    "a_poisson_DC": (["rho"], lambda v: dict(rho=v[0]), [-0.04]),
    "a0_poisson_puro": ([], lambda v: {}, []),
    "b_diag": (["p"], lambda v: dict(p_infl=max(v[0], 0)), [0.03]),
    "b_diag+DC": (["rho", "p"], lambda v: dict(rho=v[0], p_infl=max(v[1], 0)), [-0.03, 0.01]),
    "c_biv": (["c"], lambda v: dict(c_cov=max(v[0], 0)), [0.08]),
    "c_biv+DC": (["rho", "c"], lambda v: dict(rho=v[0], c_cov=max(v[1], 0)), [-0.03, 0.03]),
    "d_nb": (["logr"], lambda v: dict(r_nb=float(np.exp(v[0]))), [3.0]),
    "d_nb+DC": (["rho", "logr"], lambda v: dict(rho=v[0], r_nb=float(np.exp(v[1]))), [-0.03, 3.0]),
}


def fit_layer(name, lh, la, gh, ga, p3=None):
    free, mk, x0 = LAYERS[name]
    if not free:
        return {}
    f = lambda v: C.logloss_score(  # noqa: E731
        C.reconcile(make_matrix(lh, la, mk(v)), p3) if p3 is not None else make_matrix(lh, la, mk(v)), gh, ga)
    x0 = np.array(x0, float)
    steps = np.array([0.02 if n != "logr" else 0.7 for n in free])   # simplex iniziale ampio (il default 5% e' troppo piccolo)
    simplex = np.vstack([x0] + [x0 + np.eye(len(x0))[i] * steps[i] for i in range(len(x0))])
    r = minimize(f, x0, method="Nelder-Mead", options={"initial_simplex": simplex, "xatol": 1e-3, "fatol": 1e-7, "maxiter": 60})
    return mk(r.x)


def draw_calib(m, y):
    """Scarto assoluto medio tra frequenza prevista e osservata dei pareggi per decili di p_pari + celle diagonali."""
    pd_ = C.outcome_probs(m)[:, 1]
    q = np.quantile(pd_, np.linspace(0, 1, 6))
    b = np.clip(np.searchsorted(q, pd_, side="right") - 1, 0, 4)
    gap = np.mean([abs(pd_[b == i].mean() - (y[b == i] == 1).mean()) for i in range(5)])
    return float(gap)


def evaluate(m, d):
    gh, ga = d["target_gol_casa"].to_numpy(), d["target_gol_trasf"].to_numpy()
    cells = {}
    for k in range(4):
        cells[k] = (m[:, k, k].mean(), ((np.minimum(gh, 6) == k) & (np.minimum(ga, 6) == k)).mean())
    return dict(ll_score=C.logloss_score(m, gh, ga), ll_1x2=C.logloss_1x2(C.outcome_probs(m), d["y"]),
                obj=C.objective(m, d), ll_over=C.logloss_over(m[:, C.OVER].sum(1), (gh + ga > 2.5).astype(float)),
                p_pari=C.outcome_probs(m)[:, 1].mean(), pari_oss=float((d["y"] == 1).mean()),
                gap_pari=draw_calib(m, d["y"].to_numpy()), diag=cells)


if __name__ == "__main__":
    import pandas as pd

    from ml.models import alt_lib as L
    src = sys.argv[sys.argv.index("--lambdas") + 1] if "--lambdas" in sys.argv else "lgbm_ref"
    ds = C.load_data(rating=True)
    base = os.path.join(L.CACHE, [x for x in sorted(os.listdir(L.CACHE)) if x.startswith(src + "_")][0])
    cdir = os.path.join(base, os.listdir(base)[0])
    raw = {f[:-4]: dict(np.load(os.path.join(cdir, f))) for f in sorted(os.listdir(cdir)) if f.endswith(".npz")}
    sel = L.stack(raw, C.SELEZIONE)
    d = ds.iloc[sel["idx"]]
    gh, ga = d["target_gol_casa"].to_numpy(), d["target_gol_trasf"].to_numpy()
    seas = d["stagione"].to_numpy()
    lh, la, p3 = sel["lh"], sel["la"], sel["p3"]
    print(f"lambda da {src}: {len(d)} partite di selezione, lh={lh.mean():.3f} la={la.mean():.3f}")
    results, fitted = [], {}
    for rec in (False, True):
        for name in LAYERS:
            pp = p3 if rec else None
            par = fit_layer(name, lh, la, gh, ga, pp)
            m = make_matrix(lh, la, par)
            mm = C.reconcile(m, p3) if rec else m
            ev = evaluate(mm, d)
            # leave-one-season-out: parametri stimati su 3 stagioni, valutati sulla quarta
            ll_loso, parl = 0.0, []
            for s in C.SELEZIONE:
                tr, te = seas != s, seas == s
                pr = fit_layer(name, lh[tr], la[tr], gh[tr], ga[tr], p3[tr] if rec else None)
                parl.append(pr)
                mt = make_matrix(lh[te], la[te], pr)
                mt = C.reconcile(mt, p3[te]) if rec else mt
                ll_loso += C.logloss_score(mt, gh[te], ga[te]) * te.sum()
            ev.update(name=name, riconciliato=rec, ll_score_loso=ll_loso / len(d), params=par)
            results.append(ev)
            fitted[(name, rec)] = par
            print(f"{'REC ' if rec else 'puro'} {name:16s} LLscore {ev['ll_score']:.5f} (LOSO {ev['ll_score_loso']:.5f}) "
                  f"LL1x2 {ev['ll_1x2']:.5f} LLover {ev['ll_over']:.5f} obj {ev['obj']:.5f} "
                  f"p_pari {ev['p_pari']:.4f}/{ev['pari_oss']:.4f} gap5 {ev['gap_pari']:.4f} par={ {k: round(v, 4) for k, v in par.items()} }",
                  flush=True)
    t = pd.DataFrame([{k: v for k, v in r.items() if k not in ("diag", "params")} for r in results])
    best = t[~t["riconciliato"]].sort_values("ll_score_loso").iloc[0]
    best_rec = t[t["riconciliato"]].sort_values("ll_score_loso").iloc[0]
    print("\nmigliore strato puro:", best["name"], " migliore riconciliato:", best_rec["name"])
    print("celle diagonali (prev, oss) per lo strato puro migliore e per a_poisson_DC:")
    for r in results:
        if not r["riconciliato"] and r["name"] in (best["name"], "a_poisson_DC", "a0_poisson_puro"):
            print("  ", r["name"], {k: (round(a, 4), round(b, 4)) for k, (a, b) in r["diag"].items()})
    out = dict(
        nota="Parametri per make_matrix(lh, la, params), stimati su 1415-1718 (lambda LightGBM di riferimento).",
        scelto_puro=dict(name=best["name"], params=fitted[(best["name"], False)]),
        scelto_riconciliato=dict(name=best_rec["name"], params=fitted[(best_rec["name"], True)]),
        tutti=[{**{k: v for k, v in r.items() if k != "diag"}} for r in results])
    # file usato da --matrix bivariate: parametri dello strato migliore (puro se il modello non riconcilia)
    flat = dict(fitted[(best["name"], False)])
    flat["_strato"] = best["name"]
    with open(os.path.join(L.HERE, "bivariate_params.json"), "w") as fh:
        json.dump({**flat, "_dettaglio": out}, fh, indent=1, ensure_ascii=False, default=float)
    print("scritto ml/models/bivariate_params.json")

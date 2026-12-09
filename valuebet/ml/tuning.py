"""Taratura leggera degli iperparametri di LightGBM (ml/models/lgbm.py) e XGBoost v2 (ml/models/xgb_v2.py).

Protocollo v2 (ml/PROTOCOLLO.md): SOLO le 8 finestre walk-forward delle stagioni di selezione 1415-1718
(common.folds, addestramento su tutte le partite precedenti); le stagioni >= 1819 non vengono nemmeno caricate.

Idea per risparmiare tempo: con la riconciliazione la matrice dei punteggi è
    m[i,j] = p_cls(esito) × m_DC(i,j) / m_DC(regione dell'esito)
quindi l'obiettivo comune (common.objective) si scompone esattamente in
    LL1X2 + 0,3 × LL_punteggio = 1,3 × LL1X2(classificatore) + 0,3 × LL_dentro(Poisson, ρ)
dove LL_dentro = -log(probabilità del punteggio esatto dato l'esito) dipende solo dai λ dei regressori Poisson e
da ρ. Classificatore e regressori si tarano quindi con due studi Optuna separati (stesso ottimo dell'obiettivo
congiunto, metà del costo per tentativo).

Per ogni libreria:
1. studio 'cls' (classificatore 1X2) e studio 'pois' (i due regressori Poisson con gli stessi parametri);
   spazio: learning rate, foglie/profondità, min_child, L2, sottocampionamento di righe e colonne, feature set
   (selezione_v2 / tutte_v2 / compatto_v2). Il numero di alberi si sceglie tra ~12 punti di controllo dello
   stesso modello (fino a n_max ∝ 1/learning rate), ρ si stima per ogni tentativo. Pruning (mediana) dopo ogni
   finestra. Primo tentativo = configurazione di riferimento (selezione feature per LightGBM, C+ per XGBoost).
2. conferma: i 3 migliori tentativi di ogni studio con un secondo seme (media delle previsioni di 2 semi);
   si sceglie con media + 0,5 × deviazione standard tra stagioni dello scarto (preferenza per la stabilità).
3. pesi temporali: la configurazione scelta con emivita 3 e 8 anni (solo per confermare "niente pesi"; si adotta
   un'emivita solo se migliora l'obiettivo di oltre 0,5‰, sopra il rumore tra semi).
4. confronto con la configurazione di riferimento e scrittura di ml/models/<nome>_hp.json e
   ml/models/<nome>_trial.csv.
Tutto è riprendibile: studi Optuna in sqlite (ml/models/_cache/tuning_<lib>.db) e previsioni per finestra in
ml/models/_cache/tuning/ (chiave = parametri). Le previsioni finali si fanno poi con python3 -m ml.models.<nome>.

Uso (da valuebet/):  python3 -m ml.tuning --lib lgbm [--trials-cls 20 --trials-pois 15]
                     python3 -m ml.tuning --lib xgb
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[_v] = "2"

import argparse  # noqa: E402
import hashlib  # noqa: E402
import importlib  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.optimize import minimize_scalar  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ml import common as C  # noqa: E402
from ml.models import alt_lib as L  # noqa: E402

CACHE = os.path.join(L.CACHE, "tuning")
LIBS = {"lgbm": "ml.models.lgbm", "xgb": "ml.models.xgb_v2"}
FSETS = ("selezione_v2", "tutte_v2", "compatto_v2")
SEMI = (7, 8)                  # previsioni finali = media di 2 semi
RHO0 = -0.043                  # ρ della selezione delle feature, solo per i valori intermedi del pruning
HL_PROVA = (3, 8)              # emivite (anni) provate per confermare l'assenza di pesi temporali
SOGLIA_HL = 0.0005             # miglioramento minimo dell'obiettivo per adottare un'emivita
PESI = {"cls": 1.3, "pois": 0.3}   # obiettivo = 1,3 × LL1X2 + 0,3 × LL_dentro
assert all(s < "1819" for s in C.SELEZIONE)
T0 = time.time()


def log(s: str) -> None:
    print(f"[{time.time() - T0:6.0f}s] {s}", flush=True)


# =========================================================================== dati e finestre
def carica(solo_selezione: bool = True):
    ds = C.load_data(rating=True, extra=["features_v2.parquet"])
    if solo_selezione:                  # la taratura non vede mai le stagioni di test
        ds = ds[ds["stagione"] < "1819"].reset_index(drop=True)
    sets = {k: list(dict.fromkeys(C.feature_list(ds, k))) for k in FSETS + ("base_v1",)}
    return ds, sets


def finestre(ds, seasons):
    out, prev, k = [], None, 0
    for s, tr, te in C.folds(ds, seasons):
        k = 0 if s != prev else k + 1
        prev = s
        out.append((f"{s}_{k}", s, tr, te))
    return out


def checkpoints(n: int) -> list[int]:
    return sorted({int(x) for x in np.round(np.geomspace(max(20, n / 10), n, 12))})


def _tag(obj) -> str:
    return hashlib.md5(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:12]


# =========================================================================== previsioni per finestra (in cache)
def prev_finestra(lib, kind, hp, fset, feats, ds, fin, seed, ns, hl):
    """Addestra fino a max(ns) alberi e prevede con ognuno dei punti di controllo ns.
    cls → {'p': (K, n, 3)}, pois → {'lh': (K, n), 'la': (K, n)}; più 'idx' (righe di ds)."""
    fid, s, tr, te = fin
    assert s in C.SELEZIONE
    cdir = os.path.join(CACHE, lib.NOME, kind, _tag([hp, fset, seed, list(ns), hl]))
    path = os.path.join(cdir, fid + ".npz")
    if os.path.exists(path):
        z = np.load(path)
        return {k: z[k] for k in z.files}
    os.makedirs(cdir, exist_ok=True)
    if not os.path.exists(os.path.join(cdir, "cfg.json")):
        L.save_json(os.path.join(cdir, "cfg.json"), dict(kind=kind, hp=hp, fset=fset, seed=seed, ns=list(ns), hl=hl))
    w = C.time_weights(ds.loc[tr, "data"], ds.loc[te, "data"].min(), hl * 365.25 if hl else None)
    Xtr, Xte = ds.loc[tr, feats], lib.matrice(ds.loc[te, feats])
    if kind == "cls":
        mod = lib.addestra("cls", Xtr, ds.loc[tr, "y"].to_numpy(), w, hp, max(ns), seed)
        res = {"p": np.stack([lib.prevedi("cls", mod, Xte, n) for n in ns])}
    else:
        res = {}
        for side, col in (("lh", "target_gol_casa"), ("la", "target_gol_trasf")):
            mod = lib.addestra("pois", Xtr, ds.loc[tr, col].to_numpy(float), w, hp, max(ns), seed)
            res[side] = np.stack([lib.prevedi("pois", mod, Xte, n) for n in ns])
    res["idx"] = np.flatnonzero(te)
    np.savez(path + ".tmp.npz", **res)
    os.replace(path + ".tmp.npz", path)
    return res


def prev_ens(lib, kind, hp, fset, sets, ds, fins, semi, ns, hl):
    """Media delle previsioni di più semi, per ogni finestra: lista di (stagione, dict)."""
    out = []
    for fin in fins:
        rs = [prev_finestra(lib, kind, hp, fset, sets[fset], ds, fin, sd, ns, hl) for sd in semi]
        r = {k: np.mean([x[k] for x in rs], 0) for k in rs[0] if k != "idx"}
        r["idx"] = rs[0]["idx"]
        out.append((fin[1], r))
    return out


# =========================================================================== perdite
def ll_dentro(lh, la, rho, gh, ga) -> np.ndarray:
    """-log P(punteggio esatto | esito) per partita, con la matrice Poisson + Dixon-Coles."""
    m = C.score_matrix(lh, la, rho)
    i, j = np.minimum(gh, C.G - 1), np.minimum(ga, C.G - 1)
    o = C.outcome_probs(m)
    reg = np.where(i > j, o[:, 0], np.where(i == j, o[:, 1], o[:, 2]))
    return -np.log(np.clip(m[np.arange(len(m)), i, j] / np.clip(reg, 1e-12, None), 1e-12, None))


def tab_cls(ds, wins):
    """(stagioni, tabella (S, K) della LL1X2 media per stagione a ogni punto di controllo)."""
    y = ds["y"].to_numpy()
    acc = {}
    for s, r in wins:
        yy = y[r["idx"]]
        acc.setdefault(s, []).append(-np.log(np.clip(r["p"][:, np.arange(len(yy)), yy], 1e-12, None)))
    seasons = sorted(acc)
    return seasons, np.stack([np.concatenate(acc[s], 1).mean(1) for s in seasons])


def tab_pois(ds, wins, rho=None):
    """(stagioni, tabella (S, K) della LL_dentro, ρ per punto di controllo). rho=None → stimato (minimo pooled)."""
    gh_all, ga_all = ds["target_gol_casa"].to_numpy().astype(int), ds["target_gol_trasf"].to_numpy().astype(int)
    idx = np.concatenate([r["idx"] for _, r in wins])
    ss = np.concatenate([[s] * len(r["idx"]) for s, r in wins])
    lh = np.concatenate([r["lh"] for _, r in wins], 1)
    la = np.concatenate([r["la"] for _, r in wins], 1)
    gh, ga = gh_all[idx], ga_all[idx]
    seasons = sorted(set(ss))
    tab, rhos = np.zeros((len(seasons), lh.shape[0])), []
    for k in range(lh.shape[0]):
        r_k = rho if rho is not None else float(minimize_scalar(
            lambda x: ll_dentro(lh[k], la[k], x, gh, ga).mean(), bounds=(-0.3, 0.3), method="bounded",
            options={"xatol": 1e-4}).x)
        loss = ll_dentro(lh[k], la[k], r_k, gh, ga)
        tab[:, k] = [loss[ss == s].mean() for s in seasons]
        rhos.append(r_k)
    return seasons, tab, rhos


def obiettivo_esatto(ds, wc, kc, wp, kp, rho) -> pd.DataFrame:
    """Obiettivo per stagione con la matrice riconciliata vera (common.objective), punti di controllo kc / kp."""
    rows = []
    for s in sorted({s for s, _ in wc}):
        rc = [r for ss, r in wc if ss == s]
        rp = [r for ss, r in wp if ss == s]
        idx = np.concatenate([r["idx"] for r in rc])
        assert np.array_equal(idx, np.concatenate([r["idx"] for r in rp]))
        p3 = np.concatenate([r["p"][kc] for r in rc])
        lh, la = np.concatenate([r["lh"][kp] for r in rp]), np.concatenate([r["la"][kp] for r in rp])
        m = C.reconcile(C.score_matrix(lh, la, rho), p3)
        d = ds.iloc[idx]
        ll1 = C.logloss_1x2(C.outcome_probs(m), d["y"])
        lls = C.logloss_score(m, d["target_gol_casa"], d["target_gol_trasf"])
        rows.append(dict(stagione=s, n=len(d), obj=ll1 + 0.3 * lls, ll_1x2=ll1, ll_score=lls))
    t = pd.DataFrame(rows)
    return pd.concat([t, pd.DataFrame([dict(stagione="media", n=t.n.sum(), obj=t.obj.mean(), ll_1x2=t.ll_1x2.mean(),
                                            ll_score=t.ll_score.mean())])], ignore_index=True)


# =========================================================================== Optuna
def studio(lib, kind, ds, sets, fins, n_trials, storage):
    import optuna
    from optuna.trial import TrialState

    optuna.logging.set_verbosity(optuna.logging.WARNING)
    st = optuna.create_study(study_name=f"{lib.NOME}_{kind}", storage=storage, direction="minimize",
                             load_if_exists=True,
                             sampler=optuna.samplers.TPESampler(seed=11 if kind == "cls" else 12, multivariate=True,
                                                                n_startup_trials=8),
                             pruner=optuna.pruners.MedianPruner(n_startup_trials=6, n_warmup_steps=2))
    # tentativi rimasti a metà (riavvio del container): falliti e rimessi in coda con gli stessi parametri
    for t in st.get_trials(deepcopy=False, states=(TrialState.RUNNING,)):
        st._storage.set_trial_state_values(t._trial_id, TrialState.FAIL)
        st.enqueue_trial(t.params)
        log(f"  tentativo {t.number} interrotto: rimesso in coda")
    if len(st.trials) == 0:
        rif = {**lib.RIFERIMENTO[kind], "feature_set": "selezione_v2"}
        st.enqueue_trial(rif)

    def obiettivo(trial):
        t = time.time()
        hp = lib.suggerisci(trial, kind)
        fset = trial.suggest_categorical("feature_set", FSETS)
        ns = checkpoints(lib.n_max(kind, hp))
        wins = []
        for w, fin in enumerate(fins):
            wins.append((fin[1], prev_finestra(lib, kind, hp, fset, sets[fset], ds, fin, SEMI[0], ns, None)))
            if w < len(fins) - 1:
                tab = tab_cls(ds, wins)[1] if kind == "cls" else tab_pois(ds, wins, RHO0)[1]
                trial.report(float(tab.mean(0).min()), w)
                if trial.should_prune():
                    log(f"  {kind} #{trial.number} interrotto dopo {w + 1} finestre ({time.time() - t:.0f}s)")
                    raise optuna.TrialPruned()
        if kind == "cls":
            seasons, tab = tab_cls(ds, wins)
            rhos = [None] * tab.shape[1]
        else:
            seasons, tab, rhos = tab_pois(ds, wins)
        k = int(np.argmin(tab.mean(0)))
        trial.set_user_attr("n_alberi", ns[k])
        trial.set_user_attr("rho", rhos[k])
        trial.set_user_attr("contributo_obiettivo", PESI[kind] * float(tab.mean(0)[k]))
        for s, v in zip(seasons, tab[:, k]):
            trial.set_user_attr(s, float(v))
        log(f"  {kind} #{trial.number} {fset} {hp} → {tab.mean(0)[k]:.5f} con {ns[k]} alberi "
            f"({time.time() - t:.0f}s)")
        return float(tab.mean(0)[k])

    def fatti():
        return sum(t.state in (TrialState.COMPLETE, TrialState.PRUNED) for t in st.get_trials(deepcopy=False))

    while fatti() < n_trials:
        st.optimize(obiettivo, n_trials=n_trials - fatti(), catch=(ValueError,))
    return st


def conferma(lib, kind, st, ds, sets, fins, top=3):
    """I migliori tentativi con 2 semi; scelta stabile tra le stagioni."""
    from optuna.trial import TrialState
    best = sorted([t for t in st.trials if t.state == TrialState.COMPLETE], key=lambda t: t.value)[:top]
    cand = []
    for t in best:
        hp = {k: v for k, v in t.params.items() if k != "feature_set"}
        fset = t.params["feature_set"]
        ns = checkpoints(lib.n_max(kind, hp))
        wins = prev_ens(lib, kind, hp, fset, sets, ds, fins, SEMI, ns, None)
        if kind == "cls":
            seasons, tab = tab_cls(ds, wins)
            rhos = [None] * tab.shape[1]
        else:
            seasons, tab, rhos = tab_pois(ds, wins)
        k = int(np.argmin(tab.mean(0)))
        cand.append(dict(trial=t.number, hp=hp, feature_set=fset, ns=ns, k=k, n_alberi=ns[k], rho=rhos[k],
                         per={s: float(v) for s, v in zip(seasons, tab[:, k])}, media=float(tab.mean(0)[k]),
                         valore_1seme=float(t.value)))
    P = np.array([[c["per"][s] for s in C.SELEZIONE] for c in cand])
    dev = P - P.mean(0, keepdims=True)              # scarto per stagione rispetto alla media dei candidati
    for c, d in zip(cand, dev):
        c["sd_scarto"] = float(d.std())
        c["punteggio"] = c["media"] + 0.5 * c["sd_scarto"]
        log(f"  conferma {kind} #{c['trial']} {c['feature_set']}: 1 seme {c['valore_1seme']:.5f}, 2 semi "
            f"{c['media']:.5f} (sd scarto {c['sd_scarto'] * 1000:.2f}‰) alberi {c['n_alberi']}")
    scelto = min(cand, key=lambda c: c["punteggio"])
    log(f"  scelto {kind}: tentativo #{scelto['trial']}")
    return scelto, cand


def wins_scelto(lib, kind, c, sets, ds, fins, hl=None, semi=SEMI):
    return prev_ens(lib, kind, c["hp"], c["feature_set"], sets, ds, fins, semi, c["ns"], hl)


def prova_emivita(lib, sc, sp, ds, sets, fins):
    base_c = tab_cls(ds, wins_scelto(lib, "cls", sc, sets, ds, fins))[1][:, sc["k"]].mean()
    base_p = tab_pois(ds, wins_scelto(lib, "pois", sp, sets, ds, fins), sp["rho"])[1][:, sp["k"]].mean()
    out = {}
    for hl in HL_PROVA:
        c = tab_cls(ds, wins_scelto(lib, "cls", sc, sets, ds, fins, hl))[1][:, sc["k"]].mean()
        p = tab_pois(ds, wins_scelto(lib, "pois", sp, sets, ds, fins, hl), sp["rho"])[1][:, sp["k"]].mean()
        d = PESI["cls"] * (c - base_c) + PESI["pois"] * (p - base_p)
        out[str(hl)] = dict(delta_ll1x2=float(c - base_c), delta_ll_dentro=float(p - base_p), delta_obiettivo=float(d))
        log(f"  emivita {hl} anni: ΔLL1X2 {1000 * (c - base_c):+.2f}‰, ΔLL_dentro {1000 * (p - base_p):+.2f}‰ "
            f"→ Δobiettivo {1000 * d:+.2f}‰")
    best = min(out, key=lambda h: out[h]["delta_obiettivo"])
    hl = int(best) if out[best]["delta_obiettivo"] < -SOGLIA_HL else None
    return hl, out


def config_riferimento(lib, ds, sets, fins):
    """Configurazione di riferimento a parametri fissi (LightGBM della selezione feature / vecchio C+)."""
    R = lib.RIFERIMENTO
    semi = R.get("semi", list(SEMI))
    fset = R["feature_set"]
    wc = prev_ens(lib, "cls", R["cls"], fset, sets, ds, fins, semi, [R["alberi"]["cls"]], None)
    wp = prev_ens(lib, "pois", R["pois"], fset, sets, ds, fins, semi, [R["alberi"]["pois"]], None)
    rho = R.get("rho")
    if rho is None:
        rho = tab_pois(ds, wp)[2][0]
    return obiettivo_esatto(ds, wc, 0, wp, 0, rho), rho


def tuning_main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--lib", required=True, choices=list(LIBS))
    ap.add_argument("--trials-cls", type=int, default=20)
    ap.add_argument("--trials-pois", type=int, default=15)
    a = ap.parse_args()
    lib = importlib.import_module(LIBS[a.lib])
    ds, sets = carica(True)
    fins = finestre(ds, C.SELEZIONE)
    log(f"{lib.NOME}: {len(ds)} partite (< 1819), {len(fins)} finestre di selezione, "
        f"feature set {', '.join(f'{k}={len(v)}' for k, v in sets.items())}")
    os.makedirs(L.CACHE, exist_ok=True)
    storage = f"sqlite:///{os.path.join(L.CACHE, f'tuning_{a.lib}.db')}"

    log("riferimento a parametri fissi")
    t_rif, rho_rif = config_riferimento(lib, ds, sets, fins)
    log(f"  ρ={rho_rif:.4f}\n{t_rif.round(5).to_string(index=False)}")

    studi, scelte, cands = {}, {}, {}
    for kind, n in (("cls", a.trials_cls), ("pois", a.trials_pois)):
        log(f"studio {kind}: {n} tentativi")
        studi[kind] = studio(lib, kind, ds, sets, fins, n, storage)
        log(f"conferma {kind} (top 3 con 2 semi)")
        scelte[kind], cands[kind] = conferma(lib, kind, studi[kind], ds, sets, fins)
    sc, sp = scelte["cls"], scelte["pois"]

    log("pesi temporali")
    hl, prova_hl = prova_emivita(lib, sc, sp, ds, sets, fins)
    log(f"  emivita adottata: {hl}")
    rho = sp["rho"]
    if hl:     # ρ e alberi restano quelli scelti senza pesi; si ristima solo ρ
        rho = tab_pois(ds, wins_scelto(lib, "pois", sp, sets, ds, fins, hl))[2][sp["k"]]
    wc = wins_scelto(lib, "cls", sc, sets, ds, fins, hl)
    wp = wins_scelto(lib, "pois", sp, sets, ds, fins, hl)
    t_new = obiettivo_esatto(ds, wc, sc["k"], wp, sp["k"], rho)
    log(f"configurazione scelta (2 semi), ρ={rho:.4f}\n{t_new.round(5).to_string(index=False)}")

    rec = lambda t: {r.stagione: dict(obj=r.obj, ll_1x2=r.ll_1x2, ll_score=r.ll_score)  # noqa: E731
                     for r in t.itertuples()}
    hp = {
        "libreria": a.lib, "semi": list(SEMI), "emivita_anni": hl, "rho": rho, "riconciliazione": True,
        "cls": dict(feature_set=sc["feature_set"], params=sc["hp"], n_alberi=sc["n_alberi"], trial=sc["trial"]),
        "pois": dict(feature_set=sp["feature_set"], params=sp["hp"], n_alberi=sp["n_alberi"], trial=sp["trial"]),
        "selezione": rec(t_new),
        "riferimento": dict(descrizione=lib.RIFERIMENTO, rho=rho_rif, selezione=rec(t_rif)),
        "prova_emivita": prova_hl,
        "conferma_top3": {k: [{kk: vv for kk, vv in c.items() if kk not in ("ns", "k")} for c in v]
                          for k, v in cands.items()},
        "tentativi": {k: len(v.trials) for k, v in studi.items()},
        "nota": "scelte solo su 1415-1718 (protocollo v2); obiettivo = LL1X2 + 0,3 LL risultato esatto, media "
                "delle stagioni; classificatore e Poisson tarati separatamente (obiettivo scomponibile)",
    }
    L.save_json(lib.HP_PATH, hp)
    rows = []
    for kind, st in studi.items():
        df = st.trials_dataframe()
        df.insert(0, "studio", kind)
        rows.append(df)
    csv = lib.HP_PATH.replace("_hp.json", "_trial.csv")
    pd.concat(rows, ignore_index=True).to_csv(csv, index=False)
    log(f"scritti {lib.HP_PATH} e {csv}")


# =========================================================================== previsioni finali
def final_main(lib):
    """Previsioni walk-forward 1415-2627 con gli iperparametri del json (chiamata da ml/models/<nome>.py)."""
    hp = json.load(open(lib.HP_PATH))
    ds, sets = carica(False)
    fc, fp = sets[hp["cls"]["feature_set"]], sets[hp["pois"]["feature_set"]]
    hl, semi, rho = hp["emivita_anni"], hp["semi"], hp["rho"]
    nc, npo = hp["cls"]["n_alberi"], hp["pois"]["n_alberi"]
    cdir = os.path.join(L.CACHE, f"{lib.NOME}_final", _tag([hp["cls"], hp["pois"], hl, semi]))
    log(f"{lib.NOME}: 1X2 {hp['cls']['feature_set']} ({len(fc)} feature, {nc} alberi), Poisson "
        f"{hp['pois']['feature_set']} ({len(fp)} feature, {npo} alberi), emivita {hl}, semi {semi}, ρ={rho:.4f}")

    def fit_predict(tr, te, fid):
        w = C.time_weights(ds.loc[tr, "data"], ds.loc[te, "data"].min(), hl * 365.25 if hl else None)
        Xc, Xp = ds.loc[tr, fc], ds.loc[tr, fp]
        Tc, Tp = lib.matrice(ds.loc[te, fc]), lib.matrice(ds.loc[te, fp])
        out, imp = {"lh": 0, "la": 0, "p3": 0}, {}
        for sd in semi:
            mod = lib.addestra("cls", Xc, ds.loc[tr, "y"].to_numpy(), w, hp["cls"]["params"], nc, sd)
            out["p3"] = out["p3"] + lib.prevedi("cls", mod, Tc, nc) / len(semi)
            imp.setdefault("gain_1x2", []).append(lib.importanza(mod))
            for side, col, nm in (("lh", "target_gol_casa", "gain_casa"), ("la", "target_gol_trasf", "gain_trasf")):
                mod = lib.addestra("pois", Xp, ds.loc[tr, col].to_numpy(float), w, hp["pois"]["params"], npo, sd)
                out[side] = out[side] + lib.prevedi("pois", mod, Tp, npo) / len(semi)
                imp.setdefault(nm, []).append(lib.importanza(mod))
        # importanza normalizzata (quota del gain totale), media sui semi
        tab = pd.DataFrame({k: pd.concat([s / s.sum() for s in v], axis=1).fillna(0).mean(1) for k, v in imp.items()})
        tab.fillna(0).to_csv(os.path.join(cdir, f"imp_{fid}.csv"), index_label="feature")
        return out["lh"], out["la"], out["p3"]

    os.makedirs(cdir, exist_ok=True)
    raw = L.run_folds(ds, C.SELEZIONE, fit_predict, cdir, log)
    t = L.metrics_table(ds, raw, C.SELEZIONE, rho, True)       # solo stagioni di selezione
    log("selezione 1415-1718:\n" + t.round(5).to_string(index=False))
    L.final_predictions(ds, None, fit_predict, cdir, lib.NOME, rho, True, log=log)
    fids = [f[0] for f in finestre(ds, C.TUTTE)]
    parti = [pd.read_csv(os.path.join(cdir, f"imp_{f}.csv"), index_col=0) for f in fids]
    imp = pd.concat(parti).fillna(0).groupby(level=0).sum() / len(parti)   # assente in una finestra = 0
    imp["gain_medio"] = imp.mean(1)
    imp = imp.sort_values("gain_medio", ascending=False)
    path = os.path.join(C.PREDS, f"{lib.NOME}_importanza.csv")
    imp.round(6).to_csv(path, index_label="feature")
    log(f"importanza (media su {len(fids)} finestre) in {path}; prime 15:\n{imp.head(15).round(4).to_string()}")


if __name__ == "__main__":
    tuning_main()

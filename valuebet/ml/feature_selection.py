"""Selezione delle feature (protocollo v2): SOLO stagioni di selezione 1415, 1516, 1617, 1718 (common.folds).

Esecuzione (da valuebet/):  python3 -m ml.feature_selection            (tutti i passi, riprendibile)
                            python3 -m ml.feature_selection --report   (solo tabelle dai risultati in cache)

Modello di misura (fisso): LightGBM, due regressori Poisson (gol casa, gol trasferta) + classificatore
multiclasse 1X2; matrice dei punteggi con correzione Dixon-Coles ρ (stimato una volta sulla configurazione
base e poi fisso), riconciliata con l'1X2 del classificatore; obiettivo = log-loss 1X2 + 0,3 × log-loss del
risultato esatto (common.objective). Finestre walk-forward di common.folds (andata e ritorno di ogni stagione,
addestramento su tutte le partite precedenti). Nessuna metrica sulle stagioni >= 1819.
Rumore: con feature_fraction/bagging un solo seme sposta l'obiettivo fino a ~1‰ (anche solo cambiando l'ordine
delle colonne); ogni configurazione è quindi la media delle previsioni di 2 semi, e si misurano come controlli la
stessa base con altri 2 semi e la base + 5 colonne di rumore puro. Le differenze sotto ~0,3-0,5‰ non sono
distinguibili dal rumore.

Passi
1. base_v1: tutte le feature attuali + rating del modello B.
2. base_v1 + una nuova famiglia di ml/data/features_v2.parquet alla volta; tutte_v2 = base + tutte le nuove.
3. Ablazione per famiglia (una alla volta; classifica+motivazione e tiri+angoli+stile accorpate) a partire da
   tutte_v2; pesi temporali con emivita 1, 2, 4 anni.
4. (Opzionale, --greedy: rimozione greedy delle famiglie la cui ablazione migliora. Di default NON si fa: tutte
   le ablazioni hanno |Δ| < 0,5‰, dentro il rumore tra semi.) Ridondanza
   dentro le famiglie con importanza per permutazione a gruppi (stessa statistica per casa/trasferta/diff,
   permutate insieme) sulle finestre di selezione: per ogni statistica si tengono al più 2 finestre e si
   eliminano i gruppi con importanza <= 0.
5. ml/data/feature_sets.json: base_v1, tutte_v2, selezione_v2 (il candidato più piccolo che non peggiora
   tutte_v2 di più di 0,1‰), compatto_v2 (gruppi più importanti fino a ~50 colonne); poi pesi temporali con
   emivita 1, 2, 4 anni su tutte_v2 e ml/data/feature_sets_info.json con l'emivita consigliata.
Le previsioni di ogni configurazione sono in ml/data/cache_v2/sel/ (si riparte da lì dopo un riavvio).
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[_v] = "2"

import glob  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402

import lightgbm as lgb  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.optimize import minimize_scalar  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ml import common as C  # noqa: E402

CACHE = os.path.join(C.DATA, "cache_v2", "sel")
SEL = C.SELEZIONE
assert all(s < "1819" for s in SEL)
PAR = dict(learning_rate=0.05, num_leaves=12, min_child_samples=200, feature_fraction=0.5, bagging_fraction=0.8,
           bagging_freq=1, lambda_l2=5.0, max_bin=63, cat_smooth=50, min_data_per_group=200, num_threads=2,
           verbose=-1, seed=7, deterministic=True, force_col_wise=True)
# Diagnosi su 1516 e 1718 (curve di validazione): con learning rate 0,05 il multiclasse è al minimo dopo ~70
# alberi e a 300 alberi è già peggiore di ~5‰ (sovradattamento → forte varianza tra semi). Il classificatore usa
# quindi learning rate 0,02 con più regolarizzazione (minimo piatto tra 150 e 300 alberi); i Poisson con 0,05
# hanno il minimo verso 120-350 alberi.
PAR_POIS = {}
PAR_CLS = dict(learning_rate=0.02, min_child_samples=400, lambda_l2=20.0)
ALBERI = {"pois": 250, "cls": 200}
SEMI = (7, 8)         # ogni configurazione = media di 2 semi
TOL = 0.0001          # peggioramento tollerato (obiettivo medio) per togliere una famiglia
T0 = time.time()


def log(s: str) -> None:
    print(f"[{time.time() - T0:6.0f}s] {s}", flush=True)


# =========================================================================== famiglie
FINESTRE = ("_stessoruolo_ult10", "_ult5", "_ult10", "_ult20", "_esp", "_stagione")
CLASSIFICA = ("posizione", "posizione_relativa", "punti_classifica", "partite_giocate", "media_punti_classifica",
              "diff_reti_classifica", "punti_dal_primo", "punti_dalla_zona_obiettivo", "punti_sopra_retrocessione",
              "partite_rimanenti")
MOTIVAZIONE = ("lotta_titolo", "lotta_obiettivo", "rischio_retrocessione", "nulla_in_palio")
STAG_PREC = ("livello_stagione_prec", "posizione_rel_stagione_prec", "media_punti_stagione_prec", "neopromossa",
             "retrocessa", "assente_stagione_prec")
RIPOSO = ("giorni_riposo", "partite_ult14g", "partite_ult30g", "partite_totali_nei_dati", "partite_stagione")
STILE = ("precisione_tiro_ult20", "conversione_tiri_porta_ult20", "parate_avversari_ult20", "fortuna_attacco_ult20",
         "fortuna_difesa_ult20")
NUOVE = {"af": "rx_af_", "sos": "rx_sos_", "xr": "rx_xr_", "dc": "dc_", "hfa": "rx_hfa_", "rel": "rx_rel_",
         "dr": "rx_dr_", "mom": "rx_mom_"}


def corpo(c: str) -> str | None:
    m = re.match(r"^(casa|trasf|diff)_(.*)$", c)
    return m.group(2) if m else None


def finestra(c: str) -> str | None:
    b = corpo(c)
    if b is None or b in STILE or b in RIPOSO:
        return None
    for w in FINESTRE:
        if b.endswith(w):
            return w.strip("_")
    return None


def statistica(c: str) -> str | None:
    b = corpo(c)
    w = finestra(c)
    return b[: -len(w) - 1] if (b and w) else None


def famiglie(c: str) -> list[str]:
    """Famiglie (anche sovrapposte) di una colonna, per l'ablazione."""
    for k, p in NUOVE.items():
        if c.startswith(p):
            return [k]
    if c in ("livello_lega", "lega_cat", "paese_cat"):
        return ["categorie"]
    if c.startswith("arbitro_"):
        return ["arbitro"]
    if c.startswith("geo_"):
        return ["geo"]
    if c.startswith("h2h_"):
        return ["h2h"]
    if c.startswith("cal_"):
        return ["calendario"]
    if c.startswith(("lega_", "lg_")):
        return ["lega_stat"]
    if c.startswith(("elo_", "pi_", "glicko_")):
        return ["rating_B"]
    if c in ("livello_lega", "lega_cat", "paese_cat"):
        return ["categorie"]
    b = corpo(c)
    if b in CLASSIFICA:
        return ["classifica"]
    if b in MOTIVAZIONE:
        return ["motivazione"]
    if b in STAG_PREC:
        return ["stagione_prec"]
    if b in RIPOSO:
        return ["riposo"]
    if b in STILE:
        return ["stat_stile"]
    out = []
    w = finestra(c)
    if w:
        out.append("fin_" + w)
        s = statistica(c)
        if s.startswith(("tiri_", "tiri")):
            out.append("stat_tiri")
        elif s.startswith("angoli"):
            out.append("stat_angoli")
        elif s.startswith(("falli", "gialli", "rossi")):
            out.append("stat_disciplina")
        elif s.startswith("xg_"):
            out.append("stat_xg")
        elif s.startswith("gol_1t"):
            out.append("stat_1t")
        elif s.startswith("gol_"):
            out.append("stat_gol")
        else:
            out.append("stat_esiti")
    return out or ["altro"]


def gruppo(c: str) -> str:
    """Gruppo per la permutazione: la stessa grandezza per casa / trasferta / differenza / somma."""
    g = re.sub(r"_(casa|trasf|diff|somma)(?=_|$)", "", "_" + c)[1:]
    g = re.sub(r"^(casa|trasf|diff)_", "", g)
    if c.startswith("elo_") and c != "elo_hfa_lega":
        g = "elo"
    if c.startswith("glicko_") and "rd" not in c:
        g = "glicko"
    if c.startswith("pi_"):
        g = "pi"
    if c.startswith("lg_gol"):
        g = "lg_gol"
    if c.startswith("dc_lam") or c.startswith("dc_p_"):
        g = c                     # uscite DC: ognuna il suo gruppo
    return g


# =========================================================================== addestramento e misura
def _chiave(feats, hl, seed) -> str:
    return hashlib.md5(json.dumps([sorted(feats), hl, seed, PAR, PAR_POIS, PAR_CLS, ALBERI]).encode()).hexdigest()[:10]


def addestra(Xtr, ytr, w):
    dtr = lgb.Dataset(Xtr, label=ytr["target_gol_casa"].to_numpy(float), weight=w, free_raw_data=False,
                      params={k: PAR[k] for k in ("max_bin", "verbose", "min_data_per_group", "cat_smooth")})
    dtr.construct()
    mod = {}
    mod["casa"] = lgb.train({**PAR, **PAR_POIS, "objective": "poisson"}, dtr, ALBERI["pois"])
    dtr.set_label(ytr["target_gol_trasf"].to_numpy(float))
    mod["trasf"] = lgb.train({**PAR, **PAR_POIS, "objective": "poisson"}, dtr, ALBERI["pois"])
    dtr.set_label(ytr["y"].to_numpy())
    mod["1x2"] = lgb.train({**PAR, **PAR_CLS, "objective": "multiclass", "num_class": 3}, dtr, ALBERI["cls"])
    return mod


def prevedi(mod, X):
    return mod["casa"].predict(X), mod["trasf"].predict(X), mod["1x2"].predict(X)


def esegui(ds, nome, feats, hl=None, seed=7) -> pd.DataFrame:
    """Previsioni walk-forward sulle 4 stagioni di selezione (in cache)."""
    os.makedirs(CACHE, exist_ok=True)
    key = _chiave(feats, hl, seed)
    fn = os.path.join(CACHE, f"{nome}__{key}.parquet")
    vecchi = glob.glob(os.path.join(CACHE, f"*__{key}.parquet"))    # stessa configurazione, altro nome
    if vecchi:
        return pd.read_parquet(vecchi[0])
    t = time.time()
    PAR["seed"] = seed
    out = []
    for s, tr, te in C.folds(ds, SEL):
        w = C.time_weights(ds.loc[tr, "data"], ds.loc[te, "data"].min(), hl * 365.25 if hl else None)
        mod = addestra(ds.loc[tr, feats], ds.loc[tr], w)
        lh, la, p = prevedi(mod, ds.loc[te, feats])
        out.append(pd.DataFrame({"match_id": ds.loc[te, "match_id"].to_numpy(), "stagione": s, "lh": lh, "la": la,
                                 "p0": p[:, 0], "p1": p[:, 1], "p2": p[:, 2]}))
    PAR["seed"] = 7
    res = pd.concat(out, ignore_index=True)
    res.to_parquet(fn + ".tmp", index=False)
    os.replace(fn + ".tmp", fn)
    json.dump({"feats": feats, "hl": hl, "seed": seed}, open(fn.replace(".parquet", ".json"), "w"))
    log(f"{nome}: {len(feats)} feature, emivita {hl}, {time.time() - t:.0f}s")
    return res


def esegui_ens(ds, nome, feats, hl=None, semi=None) -> pd.DataFrame:
    """Media delle previsioni (λ e 1X2) di più semi: riduce il rumore dovuto al campionamento casuale di
    colonne e righe di LightGBM (con un solo seme la differenza tra due semi arriva a ~1‰ dell'obiettivo)."""
    ps = [esegui(ds, f"{nome}_s{sd}", feats, hl, sd) for sd in (semi or SEMI)]
    out = ps[0].copy()
    for c in ("lh", "la", "p0", "p1", "p2"):
        out[c] = np.mean([p[c].to_numpy() for p in ps], 0)
    return out


def perdite(pred: pd.DataFrame, ref: pd.DataFrame, rho: float) -> pd.DataFrame:
    """Perdita per partita: ll 1X2, ll punteggio, obiettivo (matrice riconciliata con il classificatore)."""
    r = ref.loc[pred.match_id]
    m = C.reconcile(C.score_matrix(pred.lh, pred.la, rho), pred[["p0", "p1", "p2"]].to_numpy())
    p = C.outcome_probs(m)
    y = r["y"].to_numpy()
    i = np.minimum(r.target_gol_casa.to_numpy().astype(int), C.G - 1)
    j = np.minimum(r.target_gol_trasf.to_numpy().astype(int), C.G - 1)
    l1 = -np.log(np.clip(p[np.arange(len(p)), y], 1e-12, None))
    ls = -np.log(np.clip(m[np.arange(len(m)), i, j], 1e-12, None))
    return pd.DataFrame({"match_id": pred.match_id.to_numpy(), "stagione": pred.stagione.to_numpy(), "ll1x2": l1,
                         "llscore": ls, "obj": l1 + 0.3 * ls})


def stima_rho(pred, ref) -> float:
    r = ref.loc[pred.match_id]
    gh, ga = r.target_gol_casa.to_numpy(), r.target_gol_trasf.to_numpy()
    return float(minimize_scalar(lambda x: C.logloss_score(C.score_matrix(pred.lh, pred.la, x), gh, ga),
                                 bounds=(-0.3, 0.3), method="bounded").x)


class Registro:
    """Raccoglie i risultati: obiettivo per stagione, media e Δ rispetto a un riferimento (con errore standard
    appaiato sulle partite)."""

    def __init__(self, ds):
        self.ref = ds.set_index("match_id")[["y", "target_gol_casa", "target_gol_trasf"]]
        self.rho = None
        self.L = {}
        self.righe = []

    def aggiungi(self, passo, nome, pred, feats, hl, rif=None):
        if self.rho is None:
            self.rho = stima_rho(pred, self.ref)
            log(f"ρ Dixon-Coles stimato sulla configurazione base: {self.rho:.4f} (fisso per tutte)")
        L = perdite(pred, self.ref, self.rho).set_index("match_id")
        self.L[nome] = L
        per = L.groupby("stagione")["obj"].mean()
        riga = {"passo": passo, "config": nome, "n_feat": len(feats), "emivita": hl,
                **{s: per.get(s, np.nan) for s in SEL}, "media": per.mean(),
                "ll1x2": L.groupby("stagione").ll1x2.mean().mean(), "llscore": L.groupby("stagione").llscore.mean().mean()}
        if rif is not None and rif in self.L:
            R = self.L[rif].loc[L.index]
            dd = L.obj - R.obj
            dps = dd.groupby(L.stagione).mean()
            riga.update(rif=rif, delta=dps.mean(), se=dd.std() / np.sqrt(len(dd)),
                        stag_meglio=int((dps < 0).sum()), **{f"d{s}": dps.get(s) for s in SEL})
        self.righe.append(riga)
        msg = f"  {passo:>10} {nome:<32} n={len(feats):3d} media={riga['media']:.5f}"
        if "delta" in riga:
            msg += f"  Δ={riga['delta'] * 1000:+.2f}‰ (se {riga['se'] * 1000:.2f}) meglio in {riga['stag_meglio']}/4"
        log(msg)
        return riga

    def tabella(self) -> pd.DataFrame:
        return pd.DataFrame(self.righe)


# =========================================================================== importanza per permutazione a gruppi
def permutazione(ds, feats, hl, rho, ripetizioni=2) -> pd.DataFrame:
    fn = os.path.join(CACHE, f"perm__{_chiave(feats, hl, 7)}.csv")
    if os.path.exists(fn):
        return pd.read_csv(fn)
    gruppi = {}
    for c in feats:
        gruppi.setdefault(gruppo(c), []).append(c)
    ref = ds.set_index("match_id")
    rng = np.random.default_rng(11)
    acc = {g: [] for g in gruppi}
    pesi = []
    t = time.time()
    for s, tr, te in C.folds(ds, SEL):
        w = C.time_weights(ds.loc[tr, "data"], ds.loc[te, "data"].min(), hl * 365.25 if hl else None)
        mod = addestra(ds.loc[tr, feats], ds.loc[tr], w)
        Xte = ds.loc[te, feats].copy()
        mid = ds.loc[te, "match_id"].to_numpy()

        def obj(X):
            lh, la, p = prevedi(mod, X)
            pr = pd.DataFrame({"match_id": mid, "stagione": s, "lh": lh, "la": la, "p0": p[:, 0], "p1": p[:, 1],
                               "p2": p[:, 2]})
            return perdite(pr, ref, rho).obj.mean()

        base = obj(Xte)
        for g, cols in gruppi.items():
            dl = []
            for _ in range(ripetizioni):
                Xp = Xte.copy()
                perm = rng.permutation(len(Xp))
                for c in cols:
                    Xp[c] = Xte[c].to_numpy()[perm] if not hasattr(Xte[c], "cat") else \
                        pd.Categorical.from_codes(Xte[c].cat.codes.to_numpy()[perm], categories=Xte[c].cat.categories)
                dl.append(obj(Xp) - base)
            acc[g].append(np.mean(dl))
        pesi.append(int(te.sum()))
        log(f"  permutazione {s}: {len(gruppi)} gruppi ({time.time() - t:.0f}s)")
    w = np.array(pesi) / np.sum(pesi)
    res = pd.DataFrame({"gruppo": list(gruppi), "colonne": [";".join(gruppi[g]) for g in gruppi],
                        "n": [len(gruppi[g]) for g in gruppi],
                        "imp": [float(np.dot(w, acc[g])) for g in gruppi],
                        "imp_min_fold": [float(np.min(acc[g])) for g in gruppi]})
    res = res.sort_values("imp", ascending=False)
    res.to_csv(fn, index=False)
    return res


def riduci_finestre(imp: pd.DataFrame, max_fin: int = 2, soglia: float = 0.0) -> list[str]:
    """Per ogni statistica a finestre tiene al più max_fin finestre (le più importanti); elimina i gruppi con
    importanza <= soglia."""
    keep = []
    imp = imp.copy()
    imp["cols"] = imp.colonne.str.split(";")
    imp["stat"] = [statistica(c[0]) if all(finestra(x) for x in c) else None for c in imp.cols]
    for stat, g in imp.groupby(imp.stat.fillna("__no__")):
        g = g[g.imp > soglia].sort_values("imp", ascending=False)
        if stat != "__no__":
            g = g.head(max_fin)
        for cols in g.cols:
            keep += cols
    return keep


# =========================================================================== main
def main():
    ds = C.load_data(rating=True, extra=["features_v2.parquet"])
    ds = ds[ds["stagione"] < "1819"].reset_index(drop=True)      # le stagioni di test non servono
    tutte = list(dict.fromkeys(C.feature_list(ds)))     # (feature_list ripete lega_cat: prefisso "lega_")
    nuove = [c for c in tutte if c.startswith(tuple(NUOVE.values()))]
    base = [c for c in tutte if c not in nuove]
    rng = np.random.default_rng(0)
    for i in range(5):                                  # controllo: colonne di puro rumore
        ds[f"rumore_{i}"] = rng.normal(size=len(ds))
    log(f"{len(ds)} partite (< 1819), feature base {len(base)}, nuove {len(nuove)}")
    fam_of = {c: famiglie(c) for c in tutte}
    R = Registro(ds)
    solo_report = "--report" in sys.argv

    def run(passo, nome, feats, hl=None, rif=None, semi=None):
        semi = semi or SEMI
        if solo_report and not all(glob.glob(os.path.join(CACHE, f"*__{_chiave(feats, hl, sd)}.parquet"))
                                   for sd in semi):
            return None
        return R.aggiungi(passo, nome, esegui_ens(ds, nome, feats, hl, semi), feats, hl, rif)

    # 1. base e controlli di rumore (stesse feature con altri semi; 5 colonne di rumore)
    run("1-base", "base_v1", base)
    run("1-rumore", "base_v1_semi9-10", base, rif="base_v1", semi=(9, 10))
    run("1-rumore", "base+rumore5", base + [f"rumore_{i}" for i in range(5)], rif="base_v1")
    # 2. una famiglia nuova alla volta, poi tutte
    for k, p in NUOVE.items():
        run("2-aggiungi", f"base+{k}", base + [c for c in nuove if c.startswith(p)], rif="base_v1")
    run("2-aggiungi", "tutte_v2", tutte, rif="base_v1")
    # 3. ablazione per famiglia (alcune famiglie piccole accorpate) e pesi temporali
    accorpa = {"classifica": "classifica_motivazione", "motivazione": "classifica_motivazione",
               "stat_tiri": "stile_tiri_angoli", "stat_angoli": "stile_tiri_angoli", "stat_stile": "stile_tiri_angoli"}
    fam_abl = {c: {accorpa.get(f, f) for f in v} for c, v in fam_of.items()}
    fams = sorted({f for v in fam_abl.values() for f in v} - {"altro", "categorie"})
    abl = {}
    for f in fams:
        feats = [c for c in tutte if f not in fam_abl[c]]
        r = run("3-ablazione", f"tutte-{f}", feats, rif="tutte_v2")
        if r:
            abl[f] = r
    if solo_report:
        for hl in (1, 2, 4):
            run("3-emivita", f"tutte_v2_hl{hl}", tutte, hl=hl, rif="tutte_v2")
        for nome in ("sel_fin2", "sel_fin1", "sel_fin2_s", "selezione_v2", "compatto_v2"):
            for f in glob.glob(os.path.join(CACHE, f"{nome}_s7__*.json")):
                ff = json.load(open(f))
                run("4/5", nome, ff["feats"], hl=ff["hl"], rif="tutte_v2")
        return report(R)

    # 4a. rimozione greedy delle famiglie la cui rimozione non peggiora (prima quelle che migliorano di più)
    cand = sorted([f for f, r in abl.items() if r["delta"] <= 0 and r["stag_meglio"] >= 3],
                  key=lambda f: abl[f]["delta"])
    if "--greedy" not in sys.argv:
        # tutte le ablazioni hanno |Δ| <= 0,46‰ con errore standard ~0,16-0,2‰ e la base ripetuta con altri semi
        # si sposta di 0,3‰: una rimozione greedy su differenze di questo ordine sceglierebbe rumore. La riduzione
        # si fa quindi solo con l'importanza per permutazione (passo 4b).
        cand = []
    log(f"famiglie candidate alla rimozione: {[(f, round(abl[f]['delta'] * 1000, 2)) for f in cand]}")
    cur, cur_nome, tolte = list(tutte), "tutte_v2", []
    for f in cand:
        feats = [c for c in cur if f not in fam_abl[c]]
        if len(feats) == len(cur):
            continue
        nome = "rid-" + "-".join(tolte + [f])
        r = run("4-greedy", nome, feats, rif=cur_nome)
        if r["delta"] <= TOL:
            cur, cur_nome = feats, nome
            tolte.append(f)
    log(f"famiglie tolte: {tolte}; restano {len(cur)} feature")
    rid_nome = cur_nome
    # 4b. ridondanza dentro le famiglie: importanza per permutazione a gruppi
    imp = permutazione(ds, cur, None, R.rho)
    print(imp.head(40).to_string(index=False), flush=True)
    imp.to_csv(os.path.join(CACHE, "importanza_permutazione.csv"), index=False)
    cand_sets = {"sel_fin2": riduci_finestre(imp, 2, 0.0), "sel_fin1": riduci_finestre(imp, 1, 0.0),
                 "sel_fin2_s": riduci_finestre(imp, 2, 2e-5)}
    best_nome, best_feats = rid_nome, cur
    best_val = R.L[rid_nome].groupby("stagione")["obj"].mean().mean()
    for nome, feats in cand_sets.items():
        feats = [c for c in cur if c in set(feats)]
        r = run("4-ridond", nome, feats, rif=rid_nome)
        # a parità (entro TOL) si preferisce l'insieme più piccolo
        if r["media"] <= best_val + TOL and len(feats) < len(best_feats):
            best_nome, best_feats, best_val = nome, feats, r["media"]
    log(f"selezione_v2 = {best_nome} ({len(best_feats)} feature)")
    run("5-finale", "selezione_v2", best_feats, rif="tutte_v2")
    # compatto: gruppi più importanti (tra quelli scelti) fino a ~50 colonne
    comp = []
    for cols in imp.colonne.str.split(";"):
        if len(comp) >= 50:
            break
        comp += [c for c in cols if c in set(best_feats) and c not in comp]
    for c in ("lega_cat", "paese_cat"):
        if c not in comp:
            comp.append(c)
    run("5-finale", "compatto_v2", comp, rif="selezione_v2")
    sets = {"base_v1": base, "tutte_v2": tutte, "selezione_v2": best_feats, "compatto_v2": comp}
    fn = os.path.join(C.DATA, "feature_sets.json")
    old = json.load(open(fn)) if os.path.exists(fn) else {}
    old.update(sets)
    json.dump(old, open(fn + ".tmp", "w"), indent=1)
    os.replace(fn + ".tmp", fn)
    log(f"scritto {fn}: " + ", ".join(f"{k}={len(v)}" for k, v in sets.items()))
    # pesi temporali (dopo aver scritto gli insiemi: l'emivita non cambia le liste)
    for hl in (1, 2, 4):
        run("3-emivita", f"tutte_v2_hl{hl}", tutte, hl=hl, rif="tutte_v2")
    T = report(R)
    hl_val = {None: T.loc[T.config == "tutte_v2", "media"].iloc[0]}
    for hl in (1, 2, 4):
        hl_val[hl] = T.loc[T.config == f"tutte_v2_hl{hl}", "media"].iloc[0]
    hl_best = min(hl_val, key=hl_val.get)
    if hl_best:
        run("5-emivita", f"selezione_v2_hl{hl_best}", best_feats, hl=hl_best, rif="selezione_v2")
        T = report(R)
    info = {"emivita_consigliata_anni": hl_best, "obiettivo_tutte_v2_per_emivita": {str(k): v for k, v in hl_val.items()},
            "rho_dc": R.rho, "famiglie_tolte": tolte, "configurazione_selezione": best_nome, "semi": SEMI,
            "lightgbm": PAR, "lightgbm_poisson": PAR_POIS, "lightgbm_1x2": PAR_CLS, "alberi": ALBERI,
            "dimensioni": {k: len(v) for k, v in sets.items()}}
    json.dump(info, open(os.path.join(C.DATA, "feature_sets_info.json"), "w"), indent=1)
    log(f"emivita consigliata: {hl_best}")


def report(R: Registro) -> pd.DataFrame:
    T = R.tabella()
    T.to_csv(os.path.join(CACHE, "risultati.csv"), index=False)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 200)
    cols = ["passo", "config", "n_feat", "emivita"] + SEL + ["media", "ll1x2", "llscore"]
    T2 = T[cols].copy()
    if "delta" in T:
        T2["Δ‰"] = T["delta"] * 1000
        T2["se‰"] = T["se"] * 1000
        T2["meglio/4"] = T["stag_meglio"]
        T2["rif"] = T["rif"]
    print(T2.round(5).to_string(index=False))
    return T


if __name__ == "__main__":
    main()

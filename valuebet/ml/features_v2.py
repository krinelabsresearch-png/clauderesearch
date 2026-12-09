"""Feature v2 per il modello del risultato esatto (tutte strettamente pre-partita).

Esecuzione (da valuebet/):
    python3 -m ml.features_v2                 costruisce ml/data/features_v2.parquet (chiave match_id)
    python3 -m ml.features_v2 --controlli     in più: controlli di leakage (perturbazione dei risultati)
    python3 -m ml.features_v2 --tune          piccola griglia per i passi dei rating sugli xG (stagioni di selezione)

Input: ml/data/dataset.parquet (squadre, date, gol, tiri delle partite GIÀ giocate) e
ml/data/ratings_features.parquet (rating pre-partita del modello B). Non modifica nessun file esistente.
I risultati intermedi costosi (Dixon-Coles walk-forward) sono in ml/data/cache_v2/ (riprendibile).

Regola: per la partita del giorno D si usano solo partite con data < D (le partite dello stesso giorno non si
vedono). Le medie per squadra usano lo shift di una partita (una squadra non gioca mai due volte lo stesso giorno,
verificato), le medie di lega finestre giornaliere chiuse a sinistra, i rating sono aggiornati a fine giornata.

Famiglie (prefisso `rx_`, tranne i Dixon-Coles `dc_`):

a. `rx_af_*` forma aggiustata per l'avversario. Per ogni partita passata della squadra si confronta il risultato
   con quanto ci si aspettava PRIMA di quella partita: punti, differenza reti e differenza xG meno l'atteso da Elo
   (mappa Elo → P(1X2) e gol di scarto stimata solo su 1213-1314), gol fatti/subiti e xG meno le λ di Dixon-Coles
   pre-partita, punti meno i punti attesi da Dixon-Coles. Medie esponenziali (emivita 8 partite; 3 partite per la
   versione "breve"). Versioni casa, trasferta e differenza.
   `rx_sos_*` forza del calendario recente: Elo medio degli avversari nelle ultime 10 partite (assoluto e relativo
   all'Elo della squadra in quel momento).
b. `rx_xr_*` rating sugli xG da tiri (xG = a·tiri in porta + b·tiri fuori, a, b stimati su 1213-1415 come in
   ml/dataset.py; se mancano i tiri di una partita si usano i gol): pi-rating (Constantinou-Fenton, stessi
   parametri del modello B tranne il tasso λ) alimentato dalla differenza xG e un "rating di supremazia"
   (r_casa − r_trasf + vantaggio casa di lega ≈ scarto atteso, aggiornamento lineare sull'errore) sia sugli xG
   sia sui gol. Una scala per paese, neopromosse/nuove squadre e regressione di inizio stagione come nel modello B.
c. `dc_*` Dixon-Coles dinamico del modello A (stesso codice e iperparametri congelati in dixon_coles_hp.json):
   rifit settimanale con partenza a caldo, dal 1314 in poi (1213 = riscaldamento): λ casa/trasferta, probabilità
   1X2 e over 2,5, attacco/difesa delle due squadre, intercetta e vantaggio casa di lega, ρ.
d. `rx_hfa_*` vantaggio casa specifico della squadra: media pesata nel tempo (emivita 1,5 anni, quindi anche le
   stagioni passate) dello scarto reti meno l'atteso Elo, separatamente nelle partite in casa e in trasferta,
   ristretta verso 0 (= media di lega, già nell'atteso Elo) con peso k = 10 partite.
e. `rx_rel_*` versioni relative alla lega: rating / forza della squadra meno la media (e diviso la deviazione
   standard) dei valori pre-partita osservati nella stessa lega nei 365 giorni precedenti (solo giorni passati).
f. `rx_dr_*` orientate al pareggio: |differenza di rating| (Elo con vantaggio casa, pi, Dixon-Coles), P(pari)
   dalla mappa Elo, propensione al pareggio della squadra (pareggi meno attesi, media esponenziale ristretta) e
   della lega (365 giorni, ristretta), tendenza della squadra a partite con pochi gol (gol totali meno la media
   di lega pre-partita), minimo delle due λ Dixon-Coles.
g. `rx_mom_*` momento dei rating: variazione dell'Elo e del pi-rating xG nelle ultime 5 / 10 partite.
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[_v] = "1"     # il Dixon-Coles usa 2 processi da 1 thread

import json  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from multiprocessing import Pool  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.optimize import minimize  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ml.models import dixon_coles as DC  # noqa: E402
from ml.models import ratings as RT  # noqa: E402

DATA = os.path.join(ROOT, "ml", "data")
CACHE = os.path.join(DATA, "cache_v2")
OUT = os.path.join(DATA, "features_v2.parquet")
DC_DA = "1314"                       # prima stagione con previsioni Dixon-Coles (1213 = riscaldamento)
XG_STAGIONI = ("1213", "1314", "1415")   # coefficienti xG come in ml/dataset.py
MAPPA_STAGIONI = ("1213", "1314")        # mappa Elo → esiti attesi, solo riscaldamento

# passi dei rating sugli xG (scelti con --tune sulle stagioni di selezione, poi congelati)
# (--tune: errore quadratico dello scarto reti su 1415-1718; λ pi-xG 0,03 meglio di 0,012-0,11; supremazia
#  k = 0,025 e k_h = 0,002 migliori sia sugli xG sia sui gol)
P_XPI = dict(RT.P_PI, lam=0.03)
P_SUP = dict(k=0.025, k_h=0.002, hfa0=0.35, reg=0.15, off=0.35, new_off=0.15)
P_SUP_GOL = dict(P_SUP)


# =========================================================================== dati
def carica() -> pd.DataFrame:
    cols = ["match_id", "lega", "paese", "livello_lega", "stagione", "data", "squadra_casa", "squadra_trasf",
            "target_gol_casa", "target_gol_trasf", "post_casa_tiri", "post_casa_tiri_porta", "post_trasf_tiri",
            "post_trasf_tiri_porta", "casa_punti_esp", "trasf_punti_esp", "casa_xg_stimati_fatti_esp",
            "trasf_xg_stimati_fatti_esp", "casa_xg_stimati_subiti_esp", "trasf_xg_stimati_subiti_esp"]
    d = pd.read_parquet(os.path.join(DATA, "dataset.parquet"), columns=cols)
    rf = pd.read_parquet(os.path.join(DATA, "ratings_features.parquet"))
    d = d.merge(rf, on="match_id", how="left")
    return d.sort_values(["data", "match_id"], kind="stable").reset_index(drop=True)


def coeff_xg(d: pd.DataFrame) -> tuple[float, float]:
    w = d[d["stagione"].isin(XG_STAGIONI)]
    X, y = [], []
    for s in ("casa", "trasf"):
        ok = w[f"post_{s}_tiri"].notna() & w[f"post_{s}_tiri_porta"].notna()
        sot = w.loc[ok, f"post_{s}_tiri_porta"].to_numpy(float)
        X.append(np.c_[sot, w.loc[ok, f"post_{s}_tiri"].to_numpy(float) - sot])
        y.append(w.loc[ok, f"target_gol_{s}"].to_numpy(float))
    a, b = np.linalg.lstsq(np.vstack(X), np.concatenate(y), rcond=None)[0]
    return float(a), float(b)


def xg_partita(d: pd.DataFrame, ab) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """xG casa/trasferta della partita (solo per costruire feature delle partite SUCCESSIVE); gol se mancano i tiri."""
    a, b = ab
    xh = a * d.post_casa_tiri_porta + b * (d.post_casa_tiri - d.post_casa_tiri_porta)
    xa = a * d.post_trasf_tiri_porta + b * (d.post_trasf_tiri - d.post_trasf_tiri_porta)
    ok = (xh.notna() & xa.notna()).to_numpy()
    return (np.where(ok, xh, d.target_gol_casa).astype(float), np.where(ok, xa, d.target_gol_trasf).astype(float), ok)


# =========================================================================== mappa Elo → esiti attesi
def mappa_elo(d: pd.DataFrame):
    """Multinomiale (H, D, A) e scarto reti lineare in x = (Elo casa − Elo trasf + vantaggio lega)/100,
    stimati solo sulle stagioni di riscaldamento."""
    x = ((d.elo_casa - d.elo_trasf + d.elo_hfa_lega) / 100.0).to_numpy()
    gd = (d.target_gol_casa - d.target_gol_trasf).to_numpy(float)
    y = np.where(gd > 0, 0, np.where(gd == 0, 1, 2))
    w = d["stagione"].isin(MAPPA_STAGIONI).to_numpy()
    lr = LogisticRegression(C=1e4, max_iter=1000).fit(x[w, None], y[w])
    beta = np.polyfit(x[w], gd[w], 1)
    P = lr.predict_proba(x[:, None])
    return x, P, np.polyval(beta, x)


# =========================================================================== Dixon-Coles walk-forward (famiglia c)
def _dc_paese(args):
    """Come DC.lavora_paese ma salva anche attacco/difesa/intercetta/vantaggio casa/ρ usati per ogni partita."""
    P, refit_days, d_ini, d_fin, hp = args
    H = hp["emivita"] * 365.25
    nt, nl = P.nt, P.nl
    th = np.zeros(2 * nt + 2 * nl + 1)
    th[2 * nt:2 * nt + nl] = np.log(1.3)
    th[2 * nt + nl:2 * nt + 2 * nl] = 0.2
    th[-1] = -0.05
    bounds = [(None, None)] * (2 * nt + 2 * nl) + [(-0.3, 0.3)]
    out = []
    D = d_ini
    while D < d_fin:
        lo = np.searchsorted(P.day, D, side="left")          # partite passate: indice < lo (data < D)
        hi = np.searchsorted(P.day, min(D + refit_days, d_fin), side="left")
        if hi > lo:
            ini = np.searchsorted(P.day, D - 3.5 * H, side="left")
            ii = np.arange(ini, lo)
            w = np.exp(-np.log(2) * (D - P.day[ii]) / H)
            yh = (1 - hp["wx"]) * P.yh[ii] + hp["wx"] * P.xh[ii]
            ya = (1 - hp["wx"]) * P.ya[ii] + hp["wx"] * P.xa[ii]
            m = DC.prior_medio(P, lo, D, hp)
            nuovo = np.ones(nt, bool)
            nuovo[P.h[:lo]] = False
            nuovo[P.a[:lo]] = False
            th[:nt] = np.where(nuovo, m, th[:nt])
            th[nt:2 * nt] = np.where(nuovo, m, th[nt:2 * nt])
            if len(ii):
                th = minimize(DC.fun_grad, th, args=(P, ii, w, yh, ya, m, hp["k"]), jac=True, method="L-BFGS-B",
                              bounds=bounds, options=dict(maxiter=80, ftol=1e-10, gtol=1e-6)).x
            jj = np.arange(lo, hi)
            att, de = th[:nt], th[nt:2 * nt]
            mu, ha = th[2 * nt:2 * nt + nl], th[2 * nt + nl:2 * nt + 2 * nl]
            h, a, lg = P.h[jj], P.a[jj], P.lg[jj]
            out.append(np.c_[jj, np.exp(mu[lg] + ha[lg] + att[h] - de[a]), np.exp(mu[lg] + att[a] - de[h]),
                             att[h], de[h], att[a], de[a], mu[lg], ha[lg], np.full(len(jj), th[-1])])
        D += refit_days
    o = np.vstack(out) if out else np.zeros((0, 10))
    res = pd.DataFrame(o[:, 1:], columns=["dc_lam_casa", "dc_lam_trasf", "dc_att_casa", "dc_def_casa",
                                          "dc_att_trasf", "dc_def_trasf", "dc_mu_lega", "dc_ha_lega", "dc_rho"])
    res.insert(0, "idx", P.idx_df[o[:, 0].astype(int)])
    return res


def dixon_coles_wf(d_dc: pd.DataFrame, da: str = DC_DA, a: str | None = None, cache: bool = True,
                   paesi: list[str] | None = None, processi: int = 2) -> pd.DataFrame:
    """Previsioni Dixon-Coles walk-forward per le stagioni >= da (indici di d_dc). Cache per paese."""
    hp = json.load(open(DC.HP_FILE))
    ab = DC.stima_xg(d_dc)
    f = lambda t: float((t - pd.Timestamp("2000-01-01")).days)  # noqa: E731
    t0 = d_dc.loc[d_dc.stagione >= da, "data"].min()
    t1 = (d_dc.loc[d_dc.stagione <= a, "data"].max() if a else d_dc["data"].max()) + pd.Timedelta(days=1)
    os.makedirs(CACHE, exist_ok=True)
    risultati, lavori = [], []
    for c, g in d_dc.groupby("paese"):
        if paesi and c not in paesi:
            continue
        fn = os.path.join(CACHE, f"dc_{c}.parquet")
        if cache and os.path.exists(fn):
            risultati.append(pd.read_parquet(fn))
        else:
            lavori.append((c, (DC.Paese(g, ab), 7, f(t0), f(t1), hp)))
    lavori.sort(key=lambda x: -x[1][0].n)        # prima i paesi grandi
    if lavori:
        with Pool(processi) as pool:
            for c, r in zip([x[0] for x in lavori], pool.imap(_dc_paese, [x[1] for x in lavori])):
                r = r.copy()
                r["match_id"] = d_dc.loc[r["idx"], "match_id"].to_numpy()
                if cache:
                    r.to_parquet(os.path.join(CACHE, f"dc_{c}.parquet"), index=False)
                print(f"  Dixon-Coles {c}: {len(r)} partite", flush=True)
                risultati.append(r)
    res = pd.concat(risultati, ignore_index=True).drop(columns="idx")
    M = DC.matrice_punteggi(res.dc_lam_casa.to_numpy(), res.dc_lam_trasf.to_numpy(), res.dc_rho.to_numpy())
    Hh, Aa = np.meshgrid(np.arange(7), np.arange(7), indexing="ij")
    res["dc_p_casa"] = M[:, Hh > Aa].sum(1)
    res["dc_p_pari"] = M[:, Hh == Aa].sum(1)
    res["dc_p_trasf"] = M[:, Hh < Aa].sum(1)
    res["dc_p_over25"] = M[:, (Hh + Aa) >= 3].sum(1)
    res["dc_lam_tot"] = res.dc_lam_casa + res.dc_lam_trasf
    res["dc_lam_diff"] = res.dc_lam_casa - res.dc_lam_trasf
    res["dc_forza_diff"] = (res.dc_att_casa + res.dc_def_casa) - (res.dc_att_trasf + res.dc_def_trasf)
    return res


# =========================================================================== rating sugli xG (famiglia b)
def run_xpi(A, xh, xa, p):
    """pi-rating con la differenza xG al posto della differenza reti."""
    n = A["n"]
    rh = np.zeros(A["nteam"]); ra = np.zeros(A["nteam"])  # noqa: E702
    bk = RT.Book(A, [rh, ra], lambda l: -p["off"] * (l - 1), p["reg"], p["new_off"])
    o = np.zeros((4, n))
    th, ta, lvl, stag = A["th"], A["ta"], A["lvl"], A["stag"]
    lam, gam = p["lam"], p["gam"]
    for s, e in zip(A["starts"], A["ends"]):
        for i in range(s, e):
            bk.touch(th[i], lvl[i], stag[i]); bk.touch(ta[i], lvl[i], stag[i])  # noqa: E702
            h, a = th[i], ta[i]
            o[0, i] = rh[h]; o[1, i] = ra[h]; o[2, i] = rh[a]; o[3, i] = ra[a]  # noqa: E702
        for i in range(s, e):
            h, a = th[i], ta[i]
            err = (xh[i] - xa[i]) - (RT._pig(rh[h]) - RT._pig(ra[a]))
            psi = RT.PI_C * np.log10(1.0 + abs(err)) * (1.0 if err >= 0 else -1.0)
            rh[h] += psi * lam; ra[h] += gam * psi * lam  # noqa: E702
            ra[a] -= psi * lam; rh[a] -= gam * psi * lam  # noqa: E702
    return o


def run_sup(A, y, p):
    """Rating di supremazia: scarto atteso = r_casa − r_trasf + hfa_lega; r += k·errore (scala in gol/xG)."""
    n = A["n"]
    r = np.zeros(A["nteam"])
    bk = RT.Book(A, [r], lambda l: -p["off"] * (l - 1), p["reg"], p["new_off"])
    hfa = np.full(A["nlega"], p["hfa0"])
    oh, oa, of = np.zeros(n), np.zeros(n), np.zeros(n)
    th, ta, lvl, stag, lega = A["th"], A["ta"], A["lvl"], A["stag"], A["lega"]
    k, kh = p["k"], p["k_h"]
    for s, e in zip(A["starts"], A["ends"]):
        for i in range(s, e):
            bk.touch(th[i], lvl[i], stag[i]); bk.touch(ta[i], lvl[i], stag[i])  # noqa: E702
            oh[i], oa[i], of[i] = r[th[i]], r[ta[i]], hfa[lega[i]]
        for i in range(s, e):
            h, a, l = th[i], ta[i], lega[i]
            err = y[i] - (r[h] - r[a] + hfa[l])
            r[h] += k * err; r[a] -= k * err  # noqa: E702
            hfa[l] += kh * err
    return oh, oa, of


def prepara_rating(d: pd.DataFrame):
    dr = d[["match_id", "lega", "paese", "livello_lega", "stagione", "data", "squadra_casa", "squadra_trasf",
            "target_gol_casa", "target_gol_trasf"]]
    return RT.prepara(dr)


def rating_xg(d, A, xh, xa) -> pd.DataFrame:
    o = run_xpi(A, xh, xa, P_XPI)
    sh, sa, sf = run_sup(A, xh - xa, P_SUP)
    gh, ga, gf = run_sup(A, (d.target_gol_casa - d.target_gol_trasf).to_numpy(float), P_SUP_GOL)
    return pd.DataFrame({
        "rx_xr_pi_casa_home": o[0], "rx_xr_pi_casa_away": o[1], "rx_xr_pi_trasf_home": o[2],
        "rx_xr_pi_trasf_away": o[3], "rx_xr_pi_atteso": RT._pig(o[0]) - RT._pig(o[3]),
        "rx_xr_sup_xg_casa": sh, "rx_xr_sup_xg_trasf": sa, "rx_xr_sup_xg_atteso": sh - sa + sf,
        "rx_xr_sup_xg_hfa_lega": sf, "rx_xr_sup_gol_casa": gh, "rx_xr_sup_gol_trasf": ga,
        "rx_xr_sup_gol_atteso": gh - ga + gf}, index=d.index)


def tune_xg(d, A, xh, xa):
    """Griglia piccola sui passi: errore quadratico dello scarto reti VERO previsto, stagioni di selezione."""
    sel = d["stagione"].isin(["1415", "1516", "1617", "1718"]).to_numpy()
    gd = (d.target_gol_casa - d.target_gol_trasf).to_numpy(float)
    for lam in (0.03, 0.045, 0.06, 0.08, 0.11):
        o = run_xpi(A, xh, xa, dict(RT.P_PI, lam=lam))
        e = RT._pig(o[0]) - RT._pig(o[3])
        b = np.polyfit(e[sel], gd[sel], 1)
        print(f"xpi lam={lam}: mse={np.mean((gd[sel] - np.polyval(b, e[sel])) ** 2):.5f}", flush=True)
    for nome, y in (("xg", xh - xa), ("gol", gd)):
        for k in (0.015, 0.025, 0.035, 0.05, 0.07):
            for kh in (0.002, 0.004, 0.008):
                sh, sa, sf = run_sup(A, y, dict(P_SUP, k=k, k_h=kh))
                e = sh - sa + sf
                b = np.polyfit(e[sel], gd[sel], 1)
                print(f"sup {nome} k={k} k_h={kh}: mse={np.mean((gd[sel] - np.polyval(b, e[sel])) ** 2):.5f}",
                      flush=True)


# =========================================================================== strumenti per squadra
def ewm_pre(team: np.ndarray, v: np.ndarray, hl: float, k: float = 0.0, giorni: np.ndarray | None = None,
            mask: np.ndarray | None = None) -> np.ndarray:
    """Media pesata PRE-partita (righe ordinate per squadra e data): S/(W+k) prima di aggiornare con la riga.
    hl in partite (giorni=None) o in giorni. NaN o mask False = nessun aggiornamento (solo decadimento)."""
    out = np.full(len(v), np.nan)
    S = W = 0.0
    last_t, last_d = None, 0.0
    f_m = 0.5 ** (1.0 / hl)
    for i in range(len(v)):
        if team[i] != last_t:
            S = W = 0.0
            last_t = team[i]
            last_d = giorni[i] if giorni is not None else 0.0
        if giorni is not None:
            f = 0.5 ** ((giorni[i] - last_d) / hl)
            S *= f; W *= f  # noqa: E702
            last_d = giorni[i]
        if W > 0 or k > 0:
            out[i] = S / (W + k) if (W + k) > 0 else np.nan
        x = v[i]
        if x == x and (mask is None or mask[i]):
            if giorni is None:
                S = S * f_m + x; W = W * f_m + 1.0  # noqa: E702
            else:
                S += x; W += 1.0  # noqa: E702
    return out


def roll_pre(tl: pd.DataFrame, col: str, w: int) -> np.ndarray:
    sh = tl.groupby("squadra", sort=False)[col].shift(1)
    return sh.groupby(tl["squadra"], sort=False).rolling(w, min_periods=1).mean().reset_index(
        level=0, drop=True).reindex(tl.index).to_numpy()


def lega_pre(d: pd.DataFrame, valori: dict[str, np.ndarray], finestra: str = "365D") -> pd.DataFrame:
    """Somme e somme dei quadrati per lega nei giorni [D − finestra, D) (chiuso a sinistra: niente stesso giorno).
    valori: nome → array (n, 2) (lato casa e lato trasferta, NaN ignorati)."""
    base = pd.DataFrame({"lega": d.lega.to_numpy(), "data": d.data.to_numpy()})
    cols = []
    for k, v in valori.items():
        v = np.asarray(v, float).reshape(len(d), -1)
        base[k + "_s"] = np.nansum(v, 1)
        base[k + "_q"] = np.nansum(v ** 2, 1)
        base[k + "_n"] = np.isfinite(v).sum(1)
        cols += [k + "_s", k + "_q", k + "_n"]
    daily = base.groupby(["lega", "data"])[cols].sum().reset_index()
    res = []
    for lg, g in daily.groupby("lega"):
        r = g.set_index("data").sort_index()[cols].rolling(finestra, closed="left").sum()
        r["lega"] = lg
        res.append(r.reset_index())
    r = pd.concat(res)
    out = base[["lega", "data"]].merge(r, on=["lega", "data"], how="left")
    assert len(out) == len(d)
    return out


# =========================================================================== costruzione
def build(d: pd.DataFrame, dc: pd.DataFrame | None, A=None, verbose: bool = True) -> pd.DataFrame:
    t0 = time.time()
    log = (lambda s: print(f"  {s} ({time.time() - t0:.0f}s)", flush=True)) if verbose else (lambda s: None)
    n = len(d)
    ab = coeff_xg(d)
    xh, xa, xok = xg_partita(d, ab)
    x_elo, P_elo, gd_elo = mappa_elo(d)
    F = pd.DataFrame({"match_id": d.match_id.to_numpy()}, index=d.index)
    if dc is not None:
        dcm = d[["match_id"]].merge(dc, on="match_id", how="left")
        dcm.index = d.index
        for c in dc.columns:
            if c != "match_id":
                F[c] = dcm[c].to_numpy()
    log("Dixon-Coles uniti")

    # ---- famiglia b: rating sugli xG
    if A is None:
        A = prepara_rating(d)
    xr = rating_xg(d, A, xh, xa)
    F = pd.concat([F, xr], axis=1)
    log("rating xG")

    # ---- tabella lunga (una riga per squadra e partita) con atteso pre-partita e risultato
    gh = d.target_gol_casa.to_numpy(float)
    ga = d.target_gol_trasf.to_numpy(float)
    has_dc = dc is not None
    parts = []
    for lato in ("casa", "trasf"):
        c = lato == "casa"
        gf, gs = (gh, ga) if c else (ga, gh)
        xf, xs = (xh, xa) if c else (xa, xh)
        pw, pd_ = (P_elo[:, 0] if c else P_elo[:, 2]), P_elo[:, 1]
        t = pd.DataFrame({
            "riga": np.arange(n), "lato": lato, "data": d.data.to_numpy(), "lega": d.lega.to_numpy(),
            "squadra": (d.paese + "|" + d[f"squadra_{lato}"]).to_numpy(),
            "elo": d[f"elo_{lato}"].to_numpy(), "elo_avv": d["elo_trasf" if c else "elo_casa"].to_numpy(),
            "xpi": (xr.rx_xr_pi_casa_home + xr.rx_xr_pi_casa_away).to_numpy() / 2 if c else
                   (xr.rx_xr_pi_trasf_home + xr.rx_xr_pi_trasf_away).to_numpy() / 2,
            "pts": np.where(gf > gs, 3.0, np.where(gf == gs, 1.0, 0.0)), "pari": (gf == gs).astype(float),
            "gd": gf - gs, "xgd": xf - xs, "gol_tot": gf + gs,
            "lg_tot": (d.lg_gol_casa + d.lg_gol_trasf).to_numpy(),
            "atteso_pts_elo": 3 * pw + pd_, "atteso_pari_elo": pd_, "atteso_gd_elo": gd_elo if c else -gd_elo,
        })
        if has_dc:
            lf, ls = (F.dc_lam_casa, F.dc_lam_trasf) if c else (F.dc_lam_trasf, F.dc_lam_casa)
            t["r_gf_dc"] = gf - lf.to_numpy()
            t["r_ga_dc"] = gs - ls.to_numpy()
            t["r_xgf_dc"] = xf - lf.to_numpy()
            t["r_xga_dc"] = xs - ls.to_numpy()
            t["r_pts_dc"] = t["pts"] - (3 * F["dc_p_casa" if c else "dc_p_trasf"].to_numpy() + F.dc_p_pari.to_numpy())
        parts.append(t)
    tl = pd.concat(parts, ignore_index=True).sort_values(["squadra", "data"], kind="stable").reset_index(drop=True)
    tl["r_pts_elo"] = tl.pts - tl.atteso_pts_elo
    tl["r_gd_elo"] = tl.gd - tl.atteso_gd_elo
    tl["r_xgd_elo"] = tl.xgd - tl.atteso_gd_elo
    tl["r_pari_elo"] = tl.pari - tl.atteso_pari_elo
    tl["r_gol_tot"] = tl.gol_tot - tl.lg_tot
    tl["avv_rel"] = tl.elo_avv - tl.elo
    team = pd.factorize(tl.squadra)[0]
    giorni = (tl.data - pd.Timestamp("2000-01-01")).dt.days.to_numpy(float)
    G = {}   # nome → valori sulla tabella lunga

    # ---- famiglia a: forma aggiustata e forza del calendario
    for c in ["r_pts_elo", "r_gd_elo", "r_xgd_elo"] + (["r_gf_dc", "r_ga_dc", "r_xgf_dc", "r_xga_dc", "r_pts_dc"]
                                                       if has_dc else []):
        G[f"af_{c[2:]}"] = ewm_pre(team, tl[c].to_numpy(), 8)
    for c in ("r_pts_elo", "r_xgd_elo"):
        G[f"af_{c[2:]}_breve"] = ewm_pre(team, tl[c].to_numpy(), 3)
    G["sos_avv_elo_ult10"] = roll_pre(tl, "elo_avv", 10)
    G["sos_avv_rel_ult10"] = roll_pre(tl, "avv_rel", 10)
    log("forma aggiustata")

    # ---- famiglia d: vantaggio casa della squadra (tempo, emivita 1,5 anni, ristretto k=10)
    casa = (tl.lato == "casa").to_numpy()
    r = tl.r_gd_elo.to_numpy()
    G["hfa_res_casa"] = ewm_pre(team, r, 1.5 * 365.25, k=10, giorni=giorni, mask=casa)
    G["hfa_res_trasf"] = ewm_pre(team, r, 1.5 * 365.25, k=10, giorni=giorni, mask=~casa)
    G["hfa_eccesso"] = G["hfa_res_casa"] - G["hfa_res_trasf"]
    # ---- famiglia f (parte per squadra): propensione al pareggio, partite con pochi gol
    G["dr_prop_pari"] = ewm_pre(team, tl.r_pari_elo.to_numpy(), 20, k=8)
    G["dr_gol_tot_rel"] = ewm_pre(team, tl.r_gol_tot.to_numpy(), 10, k=3)
    # ---- famiglia g: momento dei rating
    sh = tl.groupby("squadra", sort=False)
    for kk in (5, 10):
        G[f"mom_elo{kk}"] = (tl.elo - sh.elo.shift(kk)).to_numpy()
    G["mom_xpi5"] = (tl.xpi - sh.xpi.shift(5)).to_numpy()
    log("vantaggio casa, pareggi, momento")

    # ritorno alla tabella per partita: rx_<fam>_<lato>_<stat>
    for k, v in G.items():
        fam, stat = k.split("_", 1)
        for lato in ("casa", "trasf"):
            m = (tl.lato == lato).to_numpy()
            col = np.full(n, np.nan)
            col[tl.riga.to_numpy()[m]] = v[m]
            F[f"rx_{fam}_{lato}_{stat}"] = col
    for stat in ["pts_elo", "gd_elo", "xgd_elo", "pts_elo_breve", "xgd_elo_breve"] + (
            ["pts_dc"] if has_dc else []):
        F[f"rx_af_diff_{stat}"] = F[f"rx_af_casa_{stat}"] - F[f"rx_af_trasf_{stat}"]
    if has_dc:
        F["rx_af_diff_netto_dc"] = (F.rx_af_casa_gf_dc - F.rx_af_casa_ga_dc) - (F.rx_af_trasf_gf_dc
                                                                              - F.rx_af_trasf_ga_dc)
        F["rx_af_diff_xnetto_dc"] = (F.rx_af_casa_xgf_dc - F.rx_af_casa_xga_dc) - (F.rx_af_trasf_xgf_dc
                                                                                 - F.rx_af_trasf_xga_dc)
    F["rx_sos_diff_avv_elo_ult10"] = F.rx_sos_casa_avv_elo_ult10 - F.rx_sos_trasf_avv_elo_ult10
    # vantaggio casa atteso della partita: rendimento in casa della squadra di casa − in trasferta dell'ospite
    F["rx_hfa_atteso"] = F.rx_hfa_casa_res_casa - F.rx_hfa_trasf_res_trasf
    keep = [c for c in F.columns if not c.startswith("rx_hfa_") or c in (
        "rx_hfa_casa_res_casa", "rx_hfa_trasf_res_trasf", "rx_hfa_casa_eccesso", "rx_hfa_trasf_eccesso",
        "rx_hfa_atteso")]
    F = F[keep].copy()
    F["rx_dr_somma_prop_pari"] = F.rx_dr_casa_prop_pari + F.rx_dr_trasf_prop_pari
    F["rx_dr_somma_gol_tot_rel"] = F.rx_dr_casa_gol_tot_rel + F.rx_dr_trasf_gol_tot_rel
    F["rx_mom_diff_elo5"] = F.rx_mom_casa_elo5 - F.rx_mom_trasf_elo5
    F["rx_mom_diff_elo10"] = F.rx_mom_casa_elo10 - F.rx_mom_trasf_elo10

    # ---- famiglia f (parte di partita e di lega)
    F["rx_dr_abs_elo"] = np.abs(x_elo) * 100
    F["rx_dr_abs_pi"] = np.abs(d.pi_atteso_gd.to_numpy())
    F["rx_dr_abs_xpi"] = np.abs(F.rx_xr_pi_atteso)
    F["rx_dr_p_pari_elo"] = P_elo[:, 1]
    if has_dc:
        F["rx_dr_abs_dc"] = np.abs(F.dc_lam_diff)
        F["rx_dr_min_lam_dc"] = np.minimum(F.dc_lam_casa, F.dc_lam_trasf)
    pari = (gh == ga).astype(float)
    L = lega_pre(d, {"rp": pari - P_elo[:, 1]})
    F["rx_dr_lega_prop_pari"] = (L.rp_s / (L.rp_n + 50.0)).to_numpy()
    log("pareggi")

    # ---- famiglia e: relative alla lega (365 giorni precedenti, valori pre-partita di entrambi i lati)
    rel = {"elo": ("elo_casa", "elo_trasf"), "glicko": ("glicko_casa", "glicko_trasf"),
           "pi": ("pi_casa_home", "pi_trasf_away"), "punti_esp": ("casa_punti_esp", "trasf_punti_esp"),
           "xgf_esp": ("casa_xg_stimati_fatti_esp", "trasf_xg_stimati_fatti_esp"),
           "xga_esp": ("casa_xg_stimati_subiti_esp", "trasf_xg_stimati_subiti_esp"),
           "xr_sup": ("rx_xr_sup_xg_casa", "rx_xr_sup_xg_trasf")}
    src = pd.concat([d, F[["rx_xr_sup_xg_casa", "rx_xr_sup_xg_trasf"]]], axis=1)
    L = lega_pre(d, {k: np.c_[src[a].to_numpy(float), src[b].to_numpy(float)] for k, (a, b) in rel.items()})
    for k, (a, b) in rel.items():
        nn = L[k + "_n"].to_numpy()
        mu = L[k + "_s"].to_numpy() / np.where(nn > 0, nn, np.nan)
        sd = np.sqrt(np.maximum(L[k + "_q"].to_numpy() / np.where(nn > 0, nn, np.nan) - mu ** 2, 1e-9))
        ok = nn >= 30
        for lato, cc in (("casa", a), ("trasf", b)):
            F[f"rx_rel_{lato}_{k}"] = np.where(ok, src[cc].to_numpy(float) - mu, np.nan)
            F[f"rx_rel_{lato}_{k}_z"] = np.where(ok, (src[cc].to_numpy(float) - mu) / sd, np.nan)
        if k in ("elo", "xr_sup"):
            F[f"rx_rel_diff_{k}_z"] = F[f"rx_rel_casa_{k}_z"] - F[f"rx_rel_trasf_{k}_z"]
    log("relative alla lega")
    F = F.drop(columns=[c for c in F.columns if c.endswith("_z") and "_diff_" not in c and "elo" not in c
                        and "xr_sup" not in c])
    F = F.astype({c: "float32" for c in F.columns if c != "match_id"})
    return F.reset_index(drop=True)


# =========================================================================== controlli di leakage
FAMIGLIE = {"af": "rx_af_", "sos": "rx_sos_", "xr": "rx_xr_", "dc": "dc_", "hfa": "rx_hfa_", "rel": "rx_rel_",
            "dr": "rx_dr_", "mom": "rx_mom_"}


def famiglia(c: str) -> str:
    for k, p in FAMIGLIE.items():
        if c.startswith(p):
            return k
    return "?"


def perturba(d: pd.DataFrame, giorno: pd.Timestamp, rng) -> pd.DataFrame:
    """Copia di d con risultati e tiri casuali per tutte le partite del giorno e successive."""
    p = d.copy()
    m = (p.data >= giorno).to_numpy()
    k = int(m.sum())
    p.loc[m, "target_gol_casa"] = rng.integers(0, 6, k).astype(float)
    p.loc[m, "target_gol_trasf"] = rng.integers(0, 6, k).astype(float)
    for c in ("post_casa_tiri", "post_trasf_tiri"):
        p.loc[m, c] = rng.integers(5, 25, k).astype(float)
    for c in ("post_casa_tiri_porta", "post_trasf_tiri_porta"):
        p.loc[m, c] = rng.integers(0, 5, k).astype(float)
    return p


def controlli(d: pd.DataFrame, F: pd.DataFrame, dc: pd.DataFrame) -> None:
    print("\n== controlli di leakage ==", flush=True)
    feats = [c for c in F.columns if c != "match_id"]
    # 1) correlazione con lo scarto reti della partita (deve essere plausibile, |r| < 0,4)
    gd = (d.target_gol_casa - d.target_gol_trasf).to_numpy(float)
    sel = (d.stagione >= "1415").to_numpy()
    cor = {c: pd.Series(F[c].to_numpy()[sel]).corr(pd.Series(gd[sel])) for c in feats}
    cs = pd.Series(cor).sort_values(key=np.abs, ascending=False)
    print("correlazioni più alte con lo scarto reti (stagioni >= 1415):")
    print(cs.head(12).round(3).to_string())
    print("riferimento: elo_diff", round(np.corrcoef(d.elo_diff[sel], gd[sel])[0, 1], 3),
          " pi_atteso_gd", round(np.corrcoef(d.pi_atteso_gd[sel], gd[sel])[0, 1], 3))
    assert cs.abs().max() < 0.4, "correlazione sospetta con il risultato"

    # 2) perturbazione: si cambiano i risultati (e i tiri) dal giorno G in poi, si ricalcola tutto (anche i rating
    #    del modello B e un Dixon-Coles su un paese) e le feature fino al giorno G compreso devono restare identiche.
    rng = np.random.default_rng(0)
    giorno = pd.Timestamp("2016-02-13")
    p = perturba(d, giorno, rng)
    A = prepara_rating(p)
    Fr = RT.tutti_rating(A)
    for k, v in Fr.items():
        p[k] = v
    p["pi_atteso_gd"] = RT._pig(p.pi_casa_home) - RT._pig(p.pi_trasf_away)
    p["elo_diff"] = p.elo_casa - p.elo_trasf
    p["glicko_diff"] = p.glicko_casa - p.glicko_trasf
    # le uscite Dixon-Coles delle partite DOPO il giorno G possono dipendere dai risultati perturbati:
    # nel ricalcolo delle feature rx_ si sostituiscono con valori casuali (controllo più severo). Quelle del giorno
    # G restano vere (sono pre-partita, verificato sotto); i risultati del giorno G invece sono perturbati.
    # (le colonne rx_rel_*_esp usano le medie esponenziali di ml/dataset.py, che qui non si ricalcolano)
    dcr = dc.copy()
    dgi = d.set_index("match_id").loc[dcr.match_id, "data"].to_numpy()
    num = [c for c in dcr.columns if c != "match_id"]
    mm = dgi > np.datetime64(giorno)
    dcr.loc[mm, num] = dcr.loc[mm, num].to_numpy() * rng.uniform(0.5, 1.5, (int(mm.sum()), len(num)))
    Fp = build(p, dcr, A=A, verbose=False)
    prima = (d.data <= giorno).to_numpy()
    dopo = (d.data > giorno).to_numpy()
    bad, cambia = [], []
    for c in feats:
        if c.startswith("dc_"):
            continue
        a, b = F[c].to_numpy(), Fp[c].to_numpy()
        if not np.allclose(np.nan_to_num(a[prima], nan=-999), np.nan_to_num(b[prima], nan=-999), atol=1e-4):
            bad.append(c)
        if not np.allclose(np.nan_to_num(a[dopo], nan=-999), np.nan_to_num(b[dopo], nan=-999), atol=1e-4):
            cambia.append(c)
    # Dixon-Coles: walk-forward su due paesi (stagione 1516) con dati veri e con dati perturbati
    t0 = time.time()
    dv = DC.carica().set_index("match_id").loc[d.match_id].reset_index()
    dp = dv.copy()
    for c in ("target_gol_casa", "target_gol_trasf", "post_casa_tiri", "post_trasf_tiri", "post_casa_tiri_porta",
              "post_trasf_tiri_porta"):
        dp[c] = p[c].to_numpy()
    dcv = dixon_coles_wf(dv, da="1516", a="1516", cache=False, paesi=["GRE", "POR"], processi=2)
    dcp = dixon_coles_wf(dp, da="1516", a="1516", cache=False, paesi=["GRE", "POR"], processi=2)
    print(f"Dixon-Coles di controllo (GRE, POR, 1516): {time.time() - t0:.0f}s", flush=True)
    mv = dcv.set_index("match_id")
    mp = dcp.set_index("match_id").loc[mv.index]
    giorni_dc = d.set_index("match_id").loc[mv.index, "data"]
    pre = (giorni_dc <= giorno).to_numpy()
    post = ~pre
    dc_cols = [c for c in mv.columns if c.startswith("dc_")]
    dc_ok = np.allclose(mv.loc[pre, dc_cols].to_numpy(), mp.loc[pre, dc_cols].to_numpy(), atol=1e-6)
    print(f"Dixon-Coles: {pre.sum()} partite fino al {giorno:%d/%m/%Y} identiche: {dc_ok}; "
          f"dopo cambiano: {not np.allclose(mv.loc[post, dc_cols].to_numpy(), mp.loc[post, dc_cols].to_numpy())}")
    # coerenza con la cache completa (stesso codice, finestre diverse: solo correlazione)
    mc = dc.set_index("match_id").loc[mv.index]
    print("correlazione dc_lam_casa controllo vs completo:",
          round(np.corrcoef(mv.dc_lam_casa, mc.dc_lam_casa)[0, 1], 4))
    # le partite del giorno G stesso: devono essere identiche (lo stesso giorno non si vede)
    print(f"feature non-DC cambiate per partite con data <= {giorno:%d/%m/%Y}: {bad if bad else 'nessuna'}")
    nc = [c for c in feats if not c.startswith("dc_") and c not in cambia]
    print(f"feature che (giustamente) cambiano dopo il {giorno:%d/%m/%Y}: {len(cambia)} su "
          f"{len([c for c in feats if not c.startswith('dc_')])}; invariate: {nc}")
    assert not bad and dc_ok, "LEAKAGE"

    # 3) sequenze di esempio
    pd.set_option("display.width", 220)
    for sq in ("ENG|Leicester", "ITA|Juventus"):
        nome = sq.split("|")[1]
        m = ((d.squadra_casa == nome) | (d.squadra_trasf == nome)) & d.paese.eq(sq[:3]) & (d.stagione == "1516")
        idx = np.flatnonzero(m.to_numpy())[:10]
        casa = d.squadra_casa.to_numpy()[idx] == nome
        lato = np.where(casa, "casa", "trasf")
        tab = pd.DataFrame({
            "data": d.data.to_numpy()[idx], "lato": lato,
            "gol": [f"{int(a)}-{int(b)}" for a, b in zip(d.target_gol_casa.to_numpy()[idx],
                                                          d.target_gol_trasf.to_numpy()[idx])],
            "elo": [d[f"elo_{l}"].to_numpy()[i] for i, l in zip(idx, lato)],
            "af_pts_elo": [F[f"rx_af_{l}_pts_elo"].to_numpy()[i] for i, l in zip(idx, lato)],
            "af_gf_dc": [F[f"rx_af_{l}_gf_dc"].to_numpy()[i] for i, l in zip(idx, lato)],
            "xpi_home": [F[f"rx_xr_pi_{l}_home"].to_numpy()[i] for i, l in zip(idx, lato)],
            "dc_att": [F[f"dc_att_{l}"].to_numpy()[i] for i, l in zip(idx, lato)],
            "mom_elo5": [F[f"rx_mom_{l}_elo5"].to_numpy()[i] for i, l in zip(idx, lato)]})
        print(f"\n{sq} 2015/16 (valori PRIMA della partita; devono cambiare solo dopo il risultato):")
        print(tab.round(3).to_string(index=False))


# =========================================================================== main
def main() -> None:
    t0 = time.time()
    d = carica()
    print(f"{len(d)} partite; coefficienti xG (a·SOT + b·fuori) = {coeff_xg(d)}", flush=True)
    if "--tune" in sys.argv:
        A = prepara_rating(d)
        xh, xa, _ = xg_partita(d, coeff_xg(d))
        tune_xg(d, A, xh, xa)
        return
    print("Dixon-Coles walk-forward dal", DC_DA, "(cache in ml/data/cache_v2)...", flush=True)
    dd = DC.carica().set_index("match_id").loc[d.match_id].reset_index()
    dc = dixon_coles_wf(dd)
    print(f"Dixon-Coles: {len(dc)} partite ({time.time() - t0:.0f}s)", flush=True)
    F = build(d, dc)
    assert F.match_id.is_unique and len(F) == len(d)
    F.to_parquet(OUT + ".tmp", index=False)
    os.replace(OUT + ".tmp", OUT)
    cov = F.drop(columns="match_id").notna()[(d.stagione >= "1415").to_numpy()].mean()
    print(f"scritto {OUT}: {F.shape[1] - 1} feature; copertura media dal 1415 {cov.mean():.0%}, "
          f"minima {cov.min():.0%} ({cov.idxmin()})")
    print(pd.Series([famiglia(c) for c in F.columns if c != "match_id"]).value_counts().to_string())
    if "--controlli" in sys.argv:
        controlli(d, F, dc)
    print(f"tempo totale {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()

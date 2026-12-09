"""Modello B: sistemi di rating (Elo, pi-rating, Glicko) + logit ordinato + Poisson sui rating.

Esecuzione (da valuebet/):  python3 -m ml.models.ratings          (previsioni con iperparametri congelati)
                            python3 -m ml.models.ratings --tune   (ri-tuning su 1415-1516, stampa i parametri)

Struttura
---------
1. Tre sistemi di rating online, calcolati in sequenza su tutte le partite dal 1213, aggiornati dopo ogni
   giornata (le partite dello stesso giorno non si vedono: prima si registrano le feature pre-partita di tutte
   le partite del giorno, poi si aggiornano i rating).
   - Elo: moltiplicatore sulla differenza reti (1+|gd|)^p, vantaggio casa per lega che si adatta online,
     regressione di inizio stagione verso la base del livello della divisione.
   - pi-rating (Constantinou & Fenton): rating casa/trasferta separati, errore sulla differenza reti con
     rendimenti decrescenti (c*log10(1+|e|)), tassi lambda/gamma.
   - Glicko (versione 1, con RD che cresce col tempo di inattivita'): rating + incertezza; il punteggio puo'
     includere una componente di margine (parametro `mov`).
   Chiave squadra = paese|nome, una sola scala per paese (tutte le divisioni): promosse/retrocesse portano il
   loro rating. Squadre viste per la prima volta: nella prima stagione base(livello) = valore - off*(livello-1);
   dopo, media corrente delle squadre dello stesso livello nel paese meno un offset `new_off`.
   Si salvano anche le medie gol casa/trasferta della lega (decadimento esponenziale, solo passato).
2. Strato di regressione, rifittato a inizio stagione (1 luglio) e a gennaio (1 gennaio) usando SOLO partite con
   data strettamente precedente, finestra di `win` anni, escluso il 1213 (riscaldamento dei rating):
   - logit ordinato (implementazione propria, L-BFGS, gradiente analitico) per l'1X2;
   - due Poisson (sklearn, penalita' L2) per i gol casa/trasferta;
   - matrice 7x7 (Poisson indipendenti + correzione Dixon-Coles tau con rho, cella 6 = 6 o piu' gol per lato);
   - riconciliazione 1X2 (`recon`): 'direct' (1X2 della matrice), 'ordered' (si scalano le regioni
     casa/pari/trasferta della matrice per ottenere l'1X2 del logit ordinato) o 'blend' (media 50/50 dei due).
   Over 2,5 e' derivato dalla matrice finale (coerente: ogni cella con un lato=6 ha gia' >= 6 gol).
3. Iperparametri scelti SOLO su 1415-1516:
   - rating: Nelder-Mead sulla log-loss 1X2 di un logit ordinato (fit su 1314, valutato su 1415-1516) con la
     sola differenza di rating + dummy di lega;
   - strato di regressione (finestra, alpha Poisson, rho, recon): griglia sulla pipeline walk-forward completa,
     obiettivo = LL(1X2) + 0.3*LL(risultato esatto).
   Poi tutto congelato per 1617+.
"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("MKL_NUM_THREADS", "2")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
import sys
import time
import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import poisson
from sklearn.linear_model import PoissonRegressor

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "ml" / "data" / "dataset.parquet"
OUT_PRED = ROOT / "ml" / "preds" / "ratings.parquet"
OUT_FEAT = ROOT / "ml" / "data" / "ratings_features.parquet"
SCRATCH = Path(__file__).resolve().parent / "tuning"  # risultati di --tune (da copiare nelle costanti P_*)

# ---------------------------------------------------------------------------------------------
# Iperparametri (congelati dopo il tuning su 1415-1516; vedi --tune)
# ---------------------------------------------------------------------------------------------
P_ELO = {'K': 6.223864016176247, 'hfa0': 77.3112892322192, 'gd_pow': 1.2550668446085893, 'eta_h': 0.6165776512527864, 'reg': 0.17560951930220575, 'off': 167.82138961981798, 'new_off': 50.72085594705405}
P_PI = {'lam': 0.03415143233775258, 'gam': 1.0284052868747389, 'reg': 0.07378127975415832, 'off': 0.4146039692930748, 'new_off': 0.21114955384278672}
P_GL = {'c': 2.6027885072425234, 'rd0': 85.70256841557861, 'rd_max': 211.44421383488648, 'hfa': 75.79074374996527, 'mov': 0.7254199185039737, 'reg': 0.10628070284082704, 'off': 90.59357316514964, 'new_off': 58.21782526377798}
P_LAYER = dict(win=3, alpha=0.1, rho=-0.05, recon="direct", l2=1e-3)

FIRST_SEASON = "1213"
TRAIN_FROM = "1314"          # i primi dati (1213) servono solo a riscaldare i rating
VAL_SEASONS = ["1415", "1516"]
TEST_SEASONS_FROM = "1617"
G = 7                        # celle 0..6


# ---------------------------------------------------------------------------------------------
# Dati
# ---------------------------------------------------------------------------------------------
def carica():
    cols = ["match_id", "lega", "paese", "livello_lega", "stagione", "data", "squadra_casa", "squadra_trasf",
            "target_gol_casa", "target_gol_trasf", "mkt_pin_ch_casa", "mkt_pin_ch_pari", "mkt_pin_ch_trasf"]
    for tentativo in range(5):
        try:
            d = pd.read_parquet(DATA, columns=cols)
            break
        except Exception:
            time.sleep(10)
    else:
        raise RuntimeError("dataset non leggibile")
    d = d.sort_values(["data", "match_id"], kind="stable").reset_index(drop=True)
    return d


def prepara(d):
    A = {}
    A["n"] = len(d)
    k_h = (d.paese + "|" + d.squadra_casa).values
    k_a = (d.paese + "|" + d.squadra_trasf).values
    allk, _ = pd.factorize(np.concatenate([k_h, k_a]))
    A["th"], A["ta"] = allk[:len(d)], allk[len(d):]
    nteam = allk.max() + 1
    A["nteam"] = nteam
    pa = d.paese.astype("category")
    A["paese_codes"] = pa.cat.codes.values
    tc = np.zeros(nteam, dtype=int)
    tc[A["th"]] = A["paese_codes"]
    tc[A["ta"]] = A["paese_codes"]
    A["tcountry"] = tc
    lg = d.lega.astype("category")
    A["lega_names"] = list(lg.cat.categories)
    A["lega"] = lg.cat.codes.values
    A["nlega"] = len(A["lega_names"])
    A["lvl"] = d.livello_lega.values.astype(int)
    A["stag"] = d.stagione.values.astype(str)
    A["day"] = d.data.values.astype("datetime64[D]").astype(np.int64)
    A["gh"] = d.target_gol_casa.values.astype(float)
    A["ga"] = d.target_gol_trasf.values.astype(float)
    ch = (A["gh"] > A["ga"]).astype(int)
    ca = (A["gh"] < A["ga"]).astype(int)
    A["y"] = np.where(ch == 1, 2, np.where(ca == 1, 0, 1))      # 0 trasf, 1 pari, 2 casa
    # gruppi per giornata (stesso giorno)
    day = A["day"]
    cut = np.flatnonzero(np.diff(day)) + 1
    A["starts"] = np.concatenate([[0], cut])
    A["ends"] = np.concatenate([cut, [len(day)]])
    return A


# ---------------------------------------------------------------------------------------------
# Gestione squadre nuove / regressione di stagione (comune ai tre sistemi)
# ---------------------------------------------------------------------------------------------
class Book:
    def __init__(self, A, vals, base_fn, reg, new_off):
        self.A = A
        self.vals = vals                 # lista di array (uno per componente di rating)
        self.base_fn = base_fn
        self.reg = reg
        self.new_off = new_off
        n = A["nteam"]
        self.seen = np.zeros(n, bool)
        self.level = np.zeros(n, int)
        self.lastseason = [None] * n
        self.team_list = {}
        for t, c in enumerate(A["tcountry"]):
            self.team_list.setdefault(c, []).append(t)

    def touch(self, t, lvl, season):
        v = self.vals
        if not self.seen[t]:
            self.seen[t] = True
            if season == FIRST_SEASON:
                for a in v:
                    a[t] = self.base_fn(lvl)
            else:
                mates = [u for u in self.team_list[self.A["tcountry"][t]]
                         if self.seen[u] and u != t and self.level[u] == lvl]
                for a in v:
                    if mates:
                        a[t] = np.mean([a[u] for u in mates]) - self.new_off
                    else:
                        a[t] = self.base_fn(lvl) - self.new_off
            self.level[t] = lvl
            self.lastseason[t] = season
        elif self.lastseason[t] != season:
            b = self.base_fn(lvl)
            for a in v:
                a[t] = b + (1.0 - self.reg) * (a[t] - b)
            self.level[t] = lvl
            self.lastseason[t] = season


# ---------------------------------------------------------------------------------------------
# Elo
# ---------------------------------------------------------------------------------------------
def run_elo(A, p, n=None):
    n = n or A["n"]
    elo = np.full(A["nteam"], 1500.0)
    base = lambda l: 1500.0 - p["off"] * (l - 1)
    bk = Book(A, [elo], base, p["reg"], p["new_off"])
    hfa = np.full(A["nlega"], p["hfa0"])
    out_h = np.zeros(n); out_a = np.zeros(n); out_hfa = np.zeros(n)
    th, ta, lvl, stag, lega = A["th"], A["ta"], A["lvl"], A["stag"], A["lega"]
    gh, ga = A["gh"], A["ga"]
    K, gp, eta = p["K"], p["gd_pow"], p["eta_h"]
    for s, e in zip(A["starts"], A["ends"]):
        if s >= n:
            break
        for i in range(s, e):
            bk.touch(th[i], lvl[i], stag[i]); bk.touch(ta[i], lvl[i], stag[i])
            out_h[i] = elo[th[i]]; out_a[i] = elo[ta[i]]; out_hfa[i] = hfa[lega[i]]
        for i in range(s, e):
            h, a, l = th[i], ta[i], lega[i]
            d = elo[h] - elo[a] + hfa[l]
            E = 1.0 / (1.0 + 10.0 ** (-d / 400.0))
            g = gh[i] - ga[i]
            S = 1.0 if g > 0 else (0.0 if g < 0 else 0.5)
            delta = K * (1.0 + abs(g)) ** gp * (S - E)
            elo[h] += delta; elo[a] -= delta
            hfa[l] += eta * (S - E)
    return dict(elo_casa=out_h, elo_trasf=out_a, elo_hfa_lega=out_hfa)


# ---------------------------------------------------------------------------------------------
# pi-rating
# ---------------------------------------------------------------------------------------------
PI_C = 3.0


def _pig(R):
    return np.sign(R) * (10.0 ** (abs(R) / PI_C) - 1.0)


def run_pi(A, p, n=None):
    n = n or A["n"]
    rh = np.zeros(A["nteam"]); ra = np.zeros(A["nteam"])
    base = lambda l: -p["off"] * (l - 1)
    bk = Book(A, [rh, ra], base, p["reg"], p["new_off"])
    o = np.zeros((4, n))     # casa_home, casa_away, trasf_home, trasf_away
    th, ta, lvl, stag = A["th"], A["ta"], A["lvl"], A["stag"]
    gh, ga = A["gh"], A["ga"]
    lam, gam = p["lam"], p["gam"]
    for s, e in zip(A["starts"], A["ends"]):
        if s >= n:
            break
        for i in range(s, e):
            bk.touch(th[i], lvl[i], stag[i]); bk.touch(ta[i], lvl[i], stag[i])
            h, a = th[i], ta[i]
            o[0, i] = rh[h]; o[1, i] = ra[h]; o[2, i] = rh[a]; o[3, i] = ra[a]
        for i in range(s, e):
            h, a = th[i], ta[i]
            exp = _pig(rh[h]) - _pig(ra[a])
            err = (gh[i] - ga[i]) - exp
            psi = PI_C * np.log10(1.0 + abs(err)) * (1.0 if err >= 0 else -1.0)
            dh = psi * lam                    # variazione rating casa (in casa)
            da = -psi * lam                   # variazione rating trasferta (in trasferta)
            rh[h] += dh; ra[h] += gam * dh
            ra[a] += da; rh[a] += gam * da
    return dict(pi_casa_home=o[0], pi_casa_away=o[1], pi_trasf_home=o[2], pi_trasf_away=o[3])


# ---------------------------------------------------------------------------------------------
# Glicko (versione 1)
# ---------------------------------------------------------------------------------------------
_Q = np.log(10.0) / 400.0


def _gf(rd):
    return 1.0 / np.sqrt(1.0 + 3.0 * _Q * _Q * rd * rd / np.pi ** 2)


def run_glicko(A, p, n=None):
    n = n or A["n"]
    r = np.full(A["nteam"], 1500.0)
    rd = np.full(A["nteam"], p["rd0"])
    last = np.full(A["nteam"], -1, dtype=np.int64)
    base = lambda l: 1500.0 - p["off"] * (l - 1)
    bk = Book(A, [r], base, p["reg"], p["new_off"])
    o_rh = np.zeros(n); o_ra = np.zeros(n); o_dh = np.zeros(n); o_da = np.zeros(n)
    th, ta, lvl, stag, day = A["th"], A["ta"], A["lvl"], A["stag"], A["day"]
    gh, ga = A["gh"], A["ga"]
    c2, rdmax, hfa, mov = p["c"] ** 2, p["rd_max"], p["hfa"], p["mov"]
    for s, e in zip(A["starts"], A["ends"]):
        if s >= n:
            break
        for i in range(s, e):
            bk.touch(th[i], lvl[i], stag[i]); bk.touch(ta[i], lvl[i], stag[i])
            for t, oa, od in ((th[i], o_rh, o_dh), (ta[i], o_ra, o_da)):
                if last[t] >= 0:
                    rd[t] = min(np.sqrt(rd[t] ** 2 + c2 * (day[i] - last[t])), rdmax)
                    last[t] = day[i]
                else:
                    last[t] = day[i]
            o_rh[i] = r[th[i]]; o_ra[i] = r[ta[i]]; o_dh[i] = rd[th[i]]; o_da[i] = rd[ta[i]]
        for i in range(s, e):
            h, a = th[i], ta[i]
            g = gh[i] - ga[i]
            S0 = 1.0 if g > 0 else (0.0 if g < 0 else 0.5)
            S = (1 - mov) * S0 + mov * (0.5 + 0.5 * np.tanh(0.6 * g))
            gA, gH = _gf(rd[a]), _gf(rd[h])
            d = r[h] + hfa - r[a]
            Eh = 1.0 / (1.0 + 10.0 ** (-gA * d / 400.0))
            Ea = 1.0 / (1.0 + 10.0 ** (gH * d / 400.0))
            ih = _Q * _Q * gA * gA * Eh * (1 - Eh)
            ia = _Q * _Q * gH * gH * Ea * (1 - Ea)
            vh = 1.0 / (1.0 / rd[h] ** 2 + ih)
            va = 1.0 / (1.0 / rd[a] ** 2 + ia)
            r[h] += _Q * vh * gA * (S - Eh)
            r[a] += _Q * va * gH * ((1 - S) - Ea)
            rd[h] = np.sqrt(vh); rd[a] = np.sqrt(va)
    return dict(glicko_casa=o_rh, glicko_trasf=o_ra, glicko_rd_casa=o_dh, glicko_rd_trasf=o_da)


# ---------------------------------------------------------------------------------------------
# Medie gol di lega (solo passato)
# ---------------------------------------------------------------------------------------------
def run_lega(A, n=None, decay=1 / 1000.0, prior_n=150.0):
    n = n or A["n"]
    sh = np.full(A["nlega"], 1.45 * prior_n); sa = np.full(A["nlega"], 1.12 * prior_n)
    w = np.full(A["nlega"], prior_n)
    oh = np.zeros(n); oa = np.zeros(n)
    lega, gh, ga = A["lega"], A["gh"], A["ga"]
    for s, e in zip(A["starts"], A["ends"]):
        if s >= n:
            break
        for i in range(s, e):
            l = lega[i]
            oh[i] = sh[l] / w[l]; oa[i] = sa[l] / w[l]
        for i in range(s, e):
            l = lega[i]
            f = 1.0 - decay
            sh[l] = sh[l] * f + gh[i]; sa[l] = sa[l] * f + ga[i]; w[l] = w[l] * f + 1.0
    return dict(lg_gol_casa=oh, lg_gol_trasf=oa)


def tutti_rating(A, n=None, pe=None, pp=None, pg=None):
    F = {}
    F.update(run_elo(A, pe or P_ELO, n))
    F.update(run_pi(A, pp or P_PI, n))
    F.update(run_glicko(A, pg or P_GL, n))
    F.update(run_lega(A, n))
    return F


# ---------------------------------------------------------------------------------------------
# Matrice di feature per lo strato di regressione
# ---------------------------------------------------------------------------------------------
def costruisci_X(A, F, sistema, idx=None):
    """Ritorna (X, n_continue): prima le colonne continue (da standardizzare), poi le dummy di lega."""
    cols = []
    if sistema in ("elo", "all"):
        cols += [(F["elo_casa"] - F["elo_trasf"]) / 100.0]
    if sistema in ("pi", "all"):
        e = _pig(F["pi_casa_home"]) - _pig(F["pi_trasf_away"])
        cols += [e, F["pi_casa_home"], F["pi_trasf_away"], F["pi_casa_away"], F["pi_trasf_home"]]
    if sistema in ("glicko", "all"):
        cols += [(F["glicko_casa"] - F["glicko_trasf"]) / 100.0,
                 F["glicko_rd_casa"] / 100.0, F["glicko_rd_trasf"] / 100.0]
    cols += [np.log(F["lg_gol_casa"]), np.log(F["lg_gol_trasf"]), A["lvl"].astype(float)]
    if sistema in ("elo", "all"):
        cols += [F["elo_hfa_lega"] / 100.0]
    C = np.column_stack(cols)
    D = np.zeros((A["n"] if len(C) == A["n"] else len(C), A["nlega"]))
    D[np.arange(len(D)), A["lega"][:len(D)]] = 1.0
    return np.hstack([C, D]), C.shape[1]


# ---------------------------------------------------------------------------------------------
# Logit ordinato (0 = trasferta, 1 = pari, 2 = casa)
# ---------------------------------------------------------------------------------------------
def _ord_probs(eta, c1, c2):
    s1 = expit(c1 - eta); s2 = expit(c2 - eta)
    return s1, s2, np.column_stack([s1, s2 - s1, 1.0 - s2])


def fit_ordered(X, y, l2=1e-3):
    k = X.shape[1]
    N = len(y)

    def f(th):
        beta, c1, dd = th[:k], th[k], th[k + 1]
        c2 = c1 + np.exp(dd)
        eta = X @ beta
        s1, s2, P = _ord_probs(eta, c1, c2)
        p = np.clip(P[np.arange(N), y], 1e-12, None)
        ll = np.log(p).sum()
        w1 = s1 * (1 - s1); w2 = s2 * (1 - s2)
        d_eta = np.where(y == 0, -w1, np.where(y == 1, -w2 + w1, w2)) / p
        d_c1 = np.where(y == 0, w1, np.where(y == 1, -w1, 0.0)) / p
        d_c2 = np.where(y == 0, 0.0, np.where(y == 1, w2, -w2)) / p
        g = np.concatenate([X.T @ d_eta, [d_c1.sum(), (d_c2.sum()) * np.exp(dd)]])
        # dc2/dd = exp(dd); dc2 contributes also via c1: c2=c1+exp(dd) -> d/dc1 gets d_c2 too
        g[k] += d_c2.sum()
        pen = 0.5 * l2 * N * (beta @ beta)
        g[:k] -= l2 * N * beta
        return -(ll - pen), -g

    th0 = np.zeros(k + 2); th0[k] = -0.85; th0[k + 1] = np.log(1.05)
    res = minimize(f, th0, jac=True, method="L-BFGS-B", options=dict(maxiter=300))
    return res.x


def pred_ordered(th, X):
    k = X.shape[1]
    beta, c1, dd = th[:k], th[k], th[k + 1]
    return _ord_probs(X @ beta, c1, c1 + np.exp(dd))[2]


# ---------------------------------------------------------------------------------------------
# Matrice dei punteggi
# ---------------------------------------------------------------------------------------------
def matrice_punteggi(lh, la, rho):
    k = np.arange(G - 1)
    ph = poisson.pmf(k[None, :], lh[:, None]); ph = np.column_stack([ph, 1.0 - ph.sum(1)])
    pa = poisson.pmf(k[None, :], la[:, None]); pa = np.column_stack([pa, 1.0 - pa.sum(1)])
    M = ph[:, :, None] * pa[:, None, :]
    if rho != 0.0:
        M[:, 0, 0] *= np.clip(1.0 - lh * la * rho, 1e-6, None)
        M[:, 0, 1] *= np.clip(1.0 + lh * rho, 1e-6, None)
        M[:, 1, 0] *= np.clip(1.0 + la * rho, 1e-6, None)
        M[:, 1, 1] *= np.clip(1.0 - rho, 1e-6, None)
        M /= M.sum(axis=(1, 2), keepdims=True)
    return M


_HI, _AI = np.meshgrid(np.arange(G), np.arange(G), indexing="ij")
_MASK_H = (_HI > _AI); _MASK_D = (_HI == _AI); _MASK_A = (_HI < _AI)
_MASK_O = (_HI + _AI) >= 3


def p1x2_matrice(M):
    return np.column_stack([(M * _MASK_A).sum((1, 2)), (M * _MASK_D).sum((1, 2)), (M * _MASK_H).sum((1, 2))])


def riconcilia(M, Pord, recon):
    """M: matrice (n,7,7); Pord: 1X2 logit ordinato come [trasf, pari, casa]."""
    if recon == "direct":
        return M
    Pm = p1x2_matrice(M)
    tgt = Pord if recon == "ordered" else 0.5 * (Pord + Pm)
    f = tgt / Pm
    S = np.where(_MASK_A, f[:, 0, None, None], np.where(_MASK_D, f[:, 1, None, None], f[:, 2, None, None]))
    M2 = M * S
    return M2 / M2.sum((1, 2), keepdims=True)


# ---------------------------------------------------------------------------------------------
# Strato walk-forward
# ---------------------------------------------------------------------------------------------
def anno_inizio(s):
    return 2000 + int(s[:2])


def periodi(stagioni_test):
    """Lista di (inizio, fine) datetime64[D] come interi giorno: [1 luglio, 1 gennaio) e [1 gennaio, 1 luglio)."""
    out = []
    for s in stagioni_test:
        y = anno_inizio(s)
        a = np.datetime64(f"{y}-07-01").astype(np.int64)
        b = np.datetime64(f"{y + 1}-01-01").astype(np.int64)
        c = np.datetime64(f"{y + 1}-07-01").astype(np.int64)
        out += [(a, b, s), (b, c, s)]
    return out


def walk_forward(A, F, sistema, stagioni_test, P, cache=None):
    """Ritorna dict con indici dei test, lam, p1x2 del logit ordinato, e lista dei fit (per cache)."""
    X, nc = costruisci_X(A, F, sistema)
    day, stag, y = A["day"], A["stag"], A["y"]
    idx_all, LH, LA, PO = [], [], [], []
    for (a, b, s) in periodi(stagioni_test):
        te = np.flatnonzero((day >= a) & (day < b) & (stag == s)) if False else np.flatnonzero((day >= a) & (day < b))
        # le partite sono assegnate al periodo per data; la stagione di test e' quella dell'anno di inizio
        if len(te) == 0:
            continue
        tr = np.flatnonzero((day < a) & (day >= a - int(P["win"] * 365)) & (stag >= TRAIN_FROM))
        mu = X[tr, :nc].mean(0); sd = X[tr, :nc].std(0) + 1e-9
        Z = X.copy() if False else None
        def std(rows):
            Xr = X[rows].copy()
            Xr[:, :nc] = (Xr[:, :nc] - mu) / sd
            return Xr
        Xtr, Xte = std(tr), std(te)
        th = fit_ordered(Xtr, y[tr], P["l2"])
        po = pred_ordered(th, Xte)
        rh = PoissonRegressor(alpha=P["alpha"], max_iter=300, tol=1e-7).fit(Xtr, A["gh"][tr])
        ra = PoissonRegressor(alpha=P["alpha"], max_iter=300, tol=1e-7).fit(Xtr, A["ga"][tr])
        idx_all.append(te); PO.append(po)
        LH.append(rh.predict(Xte)); LA.append(ra.predict(Xte))
    return dict(idx=np.concatenate(idx_all), po=np.vstack(PO), lh=np.concatenate(LH), la=np.concatenate(LA))


def finalizza(W, P):
    M = matrice_punteggi(W["lh"], W["la"], P["rho"])
    M = riconcilia(M, W["po"], P["recon"])
    return M


# ---------------------------------------------------------------------------------------------
# Metriche
# ---------------------------------------------------------------------------------------------
def metriche(P1, M, y, gh, ga, over, base_mask=None):
    """P1: (n,3) [trasf, pari, casa]; M: (n,7,7) o None."""
    n = len(y)
    r = {}
    r["ll1x2"] = -np.mean(np.log(np.clip(P1[np.arange(n), y], 1e-12, None)))
    cum = np.cumsum(P1, axis=1)[:, :2]
    obs = np.cumsum(np.eye(3)[y], axis=1)[:, :2]
    r["rps"] = np.mean(((cum - obs) ** 2).sum(1) / 2.0)
    if M is not None:
        hi = np.minimum(gh, 6).astype(int); ai = np.minimum(ga, 6).astype(int)
        r["llscore"] = -np.mean(np.log(np.clip(M[np.arange(n), hi, ai], 1e-12, None)))
        po = (M * _MASK_O).sum((1, 2))
        r["llover"] = -np.mean(np.where(over == 1, np.log(np.clip(po, 1e-12, None)), np.log(np.clip(1 - po, 1e-12, None))))
    return r


def tabella_stagioni(nome, idx, P1, M, A, stagioni):
    righe = []
    for s in stagioni:
        m = A["stag"][idx] == s
        if m.sum() == 0:
            continue
        r = metriche(P1[m], None if M is None else M[m], A["y"][idx][m], A["gh"][idx][m], A["ga"][idx][m],
                     ((A["gh"] + A["ga"])[idx][m] > 2.5).astype(int))
        r["stag"] = s; r["modello"] = nome; r["n"] = int(m.sum())
        righe.append(r)
    return righe


# ---------------------------------------------------------------------------------------------
# Tuning dei rating (solo 1415-1516)
# ---------------------------------------------------------------------------------------------
def proxy_rating(A, F, sistema, tr, va):
    X, nc = costruisci_X(A, F, sistema)
    # per il proxy: solo le feature del sistema (senza lg/livello) + dummy di lega
    keep = {"elo": [0], "pi": [0], "glicko": [0, 1, 2]}[sistema]
    Xp = np.hstack([X[:, keep], X[:, nc:]])
    mu = Xp[tr][:, :len(keep)].mean(0); sd = Xp[tr][:, :len(keep)].std(0) + 1e-9
    Xp[:, :len(keep)] = (Xp[:, :len(keep)] - mu) / sd
    th = fit_ordered(Xp[tr], A["y"][tr], 1e-3)
    P1 = pred_ordered(th, Xp[va])
    return -np.mean(np.log(np.clip(P1[np.arange(len(va)), A["y"][va]], 1e-12, None)))


def tuning_rating(A):
    day = A["day"]
    fine = np.datetime64("2016-07-01").astype(np.int64)
    n = int(np.searchsorted(day, fine))
    stag = A["stag"][:n]
    tr = np.flatnonzero(stag == "1314"); va = np.flatnonzero((stag == "1415") | (stag == "1516"))
    A2 = A
    res = {}

    def nm(nome, runner, base, keys, lo, hi, ref, sistema, iters):
        x0 = np.array([base[k] for k in keys], float)
        lo = np.array(lo, float); hi = np.array(hi, float)
        scale = np.maximum(np.abs(x0), 1e-3)

        def obj(z):
            x = np.clip(x0 + z * scale, lo, hi)
            p = dict(ref); p.update({k: v for k, v in zip(keys, x)})
            F = runner(A2, p, n)
            F = {kk: np.pad(v, (0, A["n"] - n)) for kk, v in F.items()}
            F.update({"lg_gol_casa": np.ones(A["n"]), "lg_gol_trasf": np.ones(A["n"])})
            F["pi_casa_away"] = F.get("pi_casa_away", F.get("pi_casa_home")); F["pi_trasf_home"] = F.get("pi_trasf_home", F.get("pi_trasf_away"))
            for kk in ("elo_casa", "elo_trasf", "elo_hfa_lega", "glicko_casa", "glicko_trasf", "glicko_rd_casa",
                       "glicko_rd_trasf", "pi_casa_home", "pi_trasf_away"):
                F.setdefault(kk, np.zeros(A["n"]))
            return proxy_rating(A2, F, sistema, tr, va)

        k = len(keys)
        simplex = np.vstack([np.zeros(k), 0.25 * np.eye(k)])
        r = minimize(obj, np.zeros(k), method="Nelder-Mead",
                     options=dict(maxfev=iters, xatol=0.01, fatol=1e-5, initial_simplex=simplex))
        x = np.clip(x0 + r.x * scale, lo, hi)
        p = dict(ref); p.update({k: float(v) for k, v in zip(keys, x)})
        print(nome, "LL proxy", round(r.fun, 5), "(partenza", round(obj(np.zeros(len(keys))), 5), ")", p, flush=True)
        res[nome] = p

    nm("elo", run_elo, P_ELO, ["K", "hfa0", "gd_pow", "eta_h", "reg", "off", "new_off"],
       [3, 0, 0, 0, 0, 0, 0], [80, 150, 1.5, 10, 0.8, 250, 150], P_ELO, "elo", 120)
    nm("pi", run_pi, P_PI, ["lam", "gam", "reg", "off", "new_off"],
       [0.005, 0.0, 0.0, 0.0, 0.0], [0.3, 1.5, 0.8, 1.0, 0.6], P_PI, "pi", 100)
    nm("glicko", run_glicko, P_GL, ["c", "rd0", "rd_max", "hfa", "mov", "reg", "off", "new_off"],
       [0.5, 60, 100, 0, 0, 0, 0, 0], [40, 350, 450, 150, 1, 0.8, 250, 150], P_GL, "glicko", 140)
    return res


def tuning_layer(A, F):
    stag = A["stag"]
    best = None
    grid = []
    for win in (2, 3, 4):
        for alpha in (1e-4, 1e-3, 1e-2):
            P = dict(P_LAYER); P.update(win=win, alpha=alpha)
            t0 = time.time()
            W = walk_forward(A, F, "all", VAL_SEASONS, P)
            for rho in (0.0, -0.05, -0.1, -0.15):
                for recon in ("direct", "ordered", "blend"):
                    P2 = dict(P); P2.update(rho=rho, recon=recon)
                    M = finalizza(W, P2)
                    idx = W["idx"]
                    val = np.isin(stag[idx], VAL_SEASONS)
                    r = metriche(p1x2_matrice(M)[val] if recon == "direct" else (
                        W["po"][val] if recon == "ordered" else p1x2_matrice(M)[val]),
                        M[val], A["y"][idx][val], A["gh"][idx][val], A["ga"][idx][val],
                        ((A["gh"] + A["ga"])[idx][val] > 2.5).astype(int))
                    obj = r["ll1x2"] + 0.3 * r["llscore"]
                    grid.append((obj, win, alpha, rho, recon, r))
            print("win", win, "alpha", alpha, "(%.0fs)" % (time.time() - t0), flush=True)
    grid.sort(key=lambda t: t[0])
    for g in grid[:12]:
        print("obj %.5f win=%d alpha=%g rho=%g recon=%s  ll1x2=%.5f llscore=%.5f llover=%.5f" % (
            g[0], g[1], g[2], g[3], g[4], g[5]["ll1x2"], g[5]["llscore"], g[5]["llover"]))
    return grid[0]


# ---------------------------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------------------------
def pin_probs(d_idx, dd):
    P = dd[["mkt_pin_ch_trasf", "mkt_pin_ch_pari", "mkt_pin_ch_casa"]].values[d_idx]
    return P


def main():
    t00 = time.time()
    tune = "--tune" in sys.argv
    d = carica()
    A = prepara(d)
    print("partite", A["n"], "squadre", A["nteam"], flush=True)

    global P_ELO, P_PI, P_GL, P_LAYER
    if tune:
        print("== tuning rating (1415-1516) ==", flush=True)
        res = tuning_rating(A)
        P_ELO, P_PI, P_GL = res["elo"], res["pi"], res["glicko"]
        SCRATCH.mkdir(exist_ok=True)
        json.dump(res, open(SCRATCH / "tuned_rating.json", "w"))
        F = tutti_rating(A)
        print("== tuning strato (1415-1516) ==", flush=True)
        best = tuning_layer(A, F)
        P_LAYER.update(win=best[1], alpha=best[2], rho=best[3], recon=best[4])
        print("PARAMETRI SCELTI:\nP_ELO =", P_ELO, "\nP_PI =", P_PI, "\nP_GL =", P_GL, "\nP_LAYER =", P_LAYER)
        SCRATCH.mkdir(exist_ok=True)
        json.dump(dict(P_ELO=P_ELO, P_PI=P_PI, P_GL=P_GL, P_LAYER=P_LAYER), open(SCRATCH / "tuned_all.json", "w"))
        print("tempo tuning %.0fs" % (time.time() - t00))
        return

    F = tutti_rating(A)
    print("rating calcolati (%.0fs)" % (time.time() - t00), flush=True)

    # --- feature pre-partita per tutte le stagioni
    feat = pd.DataFrame({"match_id": d.match_id.values})
    for k, v in F.items():
        feat[k] = v
    feat["pi_atteso_gd"] = _pig(F["pi_casa_home"]) - _pig(F["pi_trasf_away"])
    feat["elo_diff"] = F["elo_casa"] - F["elo_trasf"]
    feat["glicko_diff"] = F["glicko_casa"] - F["glicko_trasf"]
    OUT_FEAT.parent.mkdir(parents=True, exist_ok=True)
    feat.to_parquet(OUT_FEAT, index=False)
    print("feature salvate", OUT_FEAT, feat.shape, flush=True)

    # --- walk-forward per validazione (diagnostica) e test
    stagioni = sorted(set(A["stag"]))
    test_seasons = [s for s in stagioni if s >= TEST_SEASONS_FROM]
    all_seasons = VAL_SEASONS + [s for s in stagioni if s >= "1617"]
    risultati = {}
    for sist in ("elo", "pi", "glicko", "all"):
        t0 = time.time()
        W = walk_forward(A, F, sist, all_seasons, P_LAYER)
        M = finalizza(W, P_LAYER)
        risultati[sist] = (W, M)
        print("walk-forward", sist, "%.0fs" % (time.time() - t0), flush=True)

    W, M = risultati["all"]
    idx = W["idx"]
    # 1X2 finale = dalla matrice finale (coerente con la riconciliazione scelta)
    P1 = p1x2_matrice(M)
    # --- scrittura previsioni (solo stagione >= 1617)
    sel = A["stag"][idx] >= TEST_SEASONS_FROM
    ii = idx[sel]; Ms = M[sel]; Ps = P1[sel]
    out = pd.DataFrame({"match_id": d.match_id.values[ii],
                        "p_casa": Ps[:, 2], "p_pari": Ps[:, 1], "p_trasf": Ps[:, 0],
                        "p_over25": (Ms * _MASK_O).sum((1, 2)),
                        "lam_casa": W["lh"][sel], "lam_trasf": W["la"][sel]})
    sc = {f"p_s_{h}_{a}": Ms[:, h, a] for h in range(G) for a in range(G)}
    out = pd.concat([out, pd.DataFrame(sc)], axis=1)
    # righe attese: tutte le partite con stagione >= 1617
    att = set(d.match_id.values[A["stag"] >= TEST_SEASONS_FROM])
    assert set(out.match_id) == att, (len(att), len(out))
    OUT_PRED.parent.mkdir(parents=True, exist_ok=True)
    out.to_parquet(OUT_PRED, index=False)
    print("previsioni salvate", OUT_PRED, out.shape, flush=True)

    # --- sanity
    pc = out[["p_casa", "p_pari", "p_trasf"]].values
    sc_cols = [f"p_s_{h}_{a}" for h in range(G) for a in range(G)]
    assert not out.isna().any().any()
    assert np.allclose(pc.sum(1), 1, atol=1e-9) and np.allclose(out[sc_cols].values.sum(1), 1, atol=1e-9)
    assert (out[sc_cols[0]] > 0).all() and (out[["p_casa", "p_pari", "p_trasf", "p_over25"]].values > 0).all()
    assert (out[["p_casa", "p_pari", "p_trasf", "p_over25"]].values < 1).all()
    Sm = out[sc_cols].values.reshape(-1, G, G)
    assert np.allclose(p1x2_matrice(Sm), pc[:, [2, 1, 0]], atol=1e-9)
    assert np.allclose((Sm * _MASK_O).sum((1, 2)), out.p_over25.values, atol=1e-9)
    print("sanity ok: nessun NaN, righe sommano a 1, 1X2/over coerenti con la matrice")

    # --- valutazione
    pin = pin_probs(np.arange(A["n"]), d)
    base_rows = []
    righe = []
    for sist, (Wk, Mk) in risultati.items():
        nome = {"all": "FINALE(all)"}.get(sist, sist + " da solo")
        # 1X2 'da solo': come per il finale, dalla matrice riconciliata
        righe += tabella_stagioni(nome, Wk["idx"], p1x2_matrice(Mk), Mk, A, all_seasons)
    # Pinnacle e base rate
    idx = risultati["all"][0]["idx"]
    for s in all_seasons:
        m = (A["stag"][idx] == s)
        ii = idx[m]
        pp = pin[ii]
        ok = ~np.isnan(pp).any(1)
        if ok.sum() > 0:
            r = metriche(pp[ok], None, A["y"][ii][ok], A["gh"][ii][ok], A["ga"][ii][ok], None)
            r.update(stag=s, modello="Pinnacle chiusura", n=int(ok.sum()))
            righe.append(r)
            Mm = p1x2_matrice(risultati["all"][1][m])[ok]
            r = metriche(Mm, None, A["y"][ii][ok], A["gh"][ii][ok], A["ga"][ii][ok], None)
            r.update(stag=s, modello="FINALE su righe con Pin", n=int(ok.sum()))
            righe.append(r)
        # base rate: frequenze di tutte le partite precedenti alla stagione
        y0 = A["stag"] < s
        y0 = y0 & (A["stag"] >= FIRST_SEASON)
        f1 = np.bincount(A["y"][y0], minlength=3) / y0.sum()
        hi = np.minimum(A["gh"][y0], 6).astype(int); ai = np.minimum(A["ga"][y0], 6).astype(int)
        cm = np.zeros((G, G)); np.add.at(cm, (hi, ai), 1); cm /= cm.sum()
        nn = m.sum()
        Mb = np.broadcast_to(cm, (nn, G, G))
        r = metriche(np.broadcast_to(f1, (nn, 3)), Mb, A["y"][ii], A["gh"][ii], A["ga"][ii],
                     ((A["gh"] + A["ga"])[ii] > 2.5).astype(int))
        r.update(stag=s, modello="base rate", n=int(nn))
        righe.append(r)
    T = pd.DataFrame(righe)
    pd.set_option("display.width", 200); pd.set_option("display.max_rows", 500)
    for met in ("ll1x2", "rps", "llscore", "llover"):
        print("\n==", met, "(per stagione; 1415-1516 = validazione) ==")
        print(T.pivot(index="stag", columns="modello", values=met).round(4).to_string())
    print("\nmedia su 1617-2526 (pesata per partite):")
    Tt = T[(T.stag >= "1617") & (T.stag <= "2526")]
    for met in ("ll1x2", "rps", "llscore", "llover"):
        g = Tt.dropna(subset=[met]).groupby("modello").apply(lambda x: np.average(x[met], weights=x.n))
        print(met, g.round(4).to_dict())
    print("tempo totale %.0fs" % (time.time() - t00))


if __name__ == "__main__":
    main()

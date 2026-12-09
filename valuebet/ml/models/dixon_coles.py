"""Modello A: Dixon-Coles dinamico con shrinkage gaussiano (MAP) e xG opzionali.

Esecuzione:  cd valuebet && python3 -m ml.models.dixon_coles          (tuning + previsioni finali)
             python3 -m ml.models.dixon_coles --solo-finale            (salta il tuning, usa HP salvati)

Specifica
---------
  log lam_casa  = mu_lega + ha_lega + att_casa - def_trasf
  log lam_trasf = mu_lega           + att_trasf - def_casa
  P(h,a) = Poisson(h;lam_c) Poisson(a;lam_t) tau(h,a;rho)       (correzione Dixon-Coles sui punteggi bassi)

* Una stima per paese: tutte le divisioni di un paese condividono la scala dei rating (le squadre
  sono chiavi `paese|nome`), ogni lega ha propria intercetta mu e vantaggio casa ha. rho e' per paese.
* Dinamico: ogni 7 giorni si rifa' il fit su sole partite con data STRETTAMENTE precedente al giorno
  di refit, con pesi esponenziali exp(-ln2 * eta / emivita) (eta in giorni dal refit); si scartano le
  partite con peso < ~9% (eta > 3.5 emivite). Partenza a caldo dai parametri del refit precedente.
  Le partite della settimana [D, D+7) sono tutte previste con il fit di D (le partite dello stesso
  giorno non si vedono tra loro).
* Shrinkage (MAP di un modello gerarchico): penalita' ridge 0.5*k*sum((att-m_i)^2+(def-m_i)^2).
  Il prior medio m_i per squadra e' m_i = -s*(livello-1) - p*[squadra "nuova" nel livello],
  dove livello = divisione della squadra nella stagione da prevedere (l'appartenenza alle
  divisioni e' nota prima della stagione: promozioni/retrocessioni, non sono risultati) e "nuova"
  = meno di 10 partite passate in quel livello (neopromossa o squadra mai vista): prior sotto la
  media. Cosi' una neopromossa parte debole e i dati la correggono; l'intercetta mu_lega e' libera
  e il ridge fissa il livello medio di ogni divisione a -s*(livello-1), collegando le divisioni
  tramite le squadre che si muovono.
* xG: bersaglio osservato y = (1-wx)*gol + wx*xG, con xG = a*tiri_porta + b*tiri_fuori (a,b stimati
  con OLS solo su partite 1213-1314, quindi passate), quando i tiri esistono (altrimenti gol). La
  verosimiglianza di Poisson accetta y non intero (quasi-verosimiglianza); il termine rho usa i gol veri.
  I tiri usati sono solo quelli di partite gia' giocate (data < refit).
* Ottimizzazione: L-BFGS-B con gradiente analitico, rho in [-0.3, 0.3].
* Iperparametri (emivita, k, wx, s, p) scelti SOLO su 1415-1516 (log-loss 1X2 + punteggio esatto)
  con discesa per coordinate su griglia, poi congelati per 1617+.
* Distribuzione punteggi: 7x7, celle 6 = ">=6 gol" di quel lato, rinormalizzata; 1X2 e over2.5 sono
  derivati dalla matrice.
"""
import os
for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[_v] = "2"
import sys
import time
import json
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import poisson
from multiprocessing import Pool

RADICE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATI = os.path.join(RADICE, "ml", "data", "dataset.parquet")
USCITA = os.path.join(RADICE, "ml", "preds", "dixon_coles.parquet")
HP_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dixon_coles_hp.json")
MAXG = 6
HP0 = dict(emivita=1.2, k=8.0, wx=0.3, s=0.15, p=0.15)   # emivita in anni
NUOVA_SOGLIA = 10
COEFF_XG = None


# ----------------------------------------------------------------------------- dati
def carica():
    cols = ["match_id", "lega", "paese", "livello_lega", "stagione", "data", "squadra_casa", "squadra_trasf",
            "target_gol_casa", "target_gol_trasf", "post_casa_tiri", "post_casa_tiri_porta",
            "post_trasf_tiri", "post_trasf_tiri_porta", "mkt_pin_ch_casa", "mkt_pin_ch_pari", "mkt_pin_ch_trasf"]
    for tentativo in range(5):
        try:
            d = pd.read_parquet(DATI, columns=cols)
            break
        except Exception:
            time.sleep(10)
    else:
        raise RuntimeError("lettura dataset fallita")
    return d.sort_values(["data", "match_id"], kind="stable").reset_index(drop=True)


def stima_xg(d):
    """a,b di xG = a*SOT + b*(tiri-SOT) con OLS su partite < 1415 (solo passato)."""
    m = d[(d.stagione < "1415")]
    X, y = [], []
    for s in ("casa", "trasf"):
        ok = m[f"post_{s}_tiri"].notna()
        sot = m.loc[ok, f"post_{s}_tiri_porta"].values
        off = m.loc[ok, f"post_{s}_tiri"].values - sot
        X.append(np.c_[sot, off])
        y.append(m.loc[ok, "target_gol_casa" if s == "casa" else "target_gol_trasf"].values)
    X = np.vstack(X)
    y = np.concatenate(y)
    return np.linalg.lstsq(X, y, rcond=None)[0]


class Paese:
    """Array per un paese (ordinati per data)."""

    def __init__(self, d, ab):
        self.n = len(d)
        self.idx_df = d.index.values
        teams = pd.unique(pd.concat([d.squadra_casa, d.squadra_trasf]))
        tmap = {t: i for i, t in enumerate(teams)}
        self.nt = len(teams)
        self.h = d.squadra_casa.map(tmap).values.astype(np.int64)
        self.a = d.squadra_trasf.map(tmap).values.astype(np.int64)
        leghe = sorted(d.lega.unique())
        lmap = {l: i for i, l in enumerate(leghe)}
        self.nl = len(leghe)
        self.lg = d.lega.map(lmap).values.astype(np.int64)
        self.liv_lega = np.array([d.loc[d.lega == l, "livello_lega"].iloc[0] for l in leghe])
        self.liv = d.livello_lega.values.astype(np.int64)
        self.day = ((d.data - pd.Timestamp("2000-01-01")).dt.days).values.astype(np.float64)
        self.yh = d.target_gol_casa.values.astype(float)
        self.ya = d.target_gol_trasf.values.astype(float)
        a, b = ab
        xh = a * d.post_casa_tiri_porta + b * (d.post_casa_tiri - d.post_casa_tiri_porta)
        xa = a * d.post_trasf_tiri_porta + b * (d.post_trasf_tiri - d.post_trasf_tiri_porta)
        ok = (xh.notna() & xa.notna()).values
        self.xh = np.where(ok, xh.values, self.yh)
        self.xa = np.where(ok, xa.values, self.ya)
        stag = d.stagione.values
        self.stag = stag
        sl = sorted(set(stag))
        smap = {s: i for i, s in enumerate(sl)}
        self.si = np.array([smap[s] for s in stag])
        self.ns = len(sl)
        # livello di ogni squadra in ogni stagione (appartenenza nota a inizio stagione)
        self.liv_ts = -np.ones((self.ns, self.nt), dtype=np.int64)
        self.liv_ts[self.si, self.h] = self.liv
        self.liv_ts[self.si, self.a] = self.liv


# ----------------------------------------------------------------------------- fit
def fun_grad(th, P, ii, w, yh, ya, m, k):
    nt, nl = P.nt, P.nl
    att, de = th[:nt], th[nt:2 * nt]
    mu, ha = th[2 * nt:2 * nt + nl], th[2 * nt + nl:2 * nt + 2 * nl]
    rho = th[-1]
    h, a, lg = P.h[ii], P.a[ii], P.lg[ii]
    eh = mu[lg] + ha[lg] + att[h] - de[a]
    ea = mu[lg] + att[a] - de[h]
    lh, la = np.exp(eh), np.exp(ea)
    # parte poissoniana (y eventualmente frazionario)
    f = np.sum(w * (yh * eh - lh + ya * ea - la))
    gh = w * (yh - lh)
    ga = w * (ya - la)
    # correzione DC sui punteggi veri
    gh0, ga0 = P.yh[ii], P.ya[ii]
    tau = np.ones_like(lh)
    dth = np.zeros_like(lh)
    dta = np.zeros_like(lh)
    dr = np.zeros_like(lh)
    c00 = (gh0 == 0) & (ga0 == 0)
    c01 = (gh0 == 0) & (ga0 == 1)
    c10 = (gh0 == 1) & (ga0 == 0)
    c11 = (gh0 == 1) & (ga0 == 1)
    tau[c00] = 1 - lh[c00] * la[c00] * rho
    tau[c01] = 1 + lh[c01] * rho
    tau[c10] = 1 + la[c10] * rho
    tau[c11] = 1 - rho
    tau = np.maximum(tau, 1e-6)
    dth[c00] = -lh[c00] * la[c00] * rho
    dta[c00] = dth[c00]
    dth[c01] = lh[c01] * rho
    dta[c10] = la[c10] * rho
    dr[c00] = -lh[c00] * la[c00]
    dr[c01] = lh[c01]
    dr[c10] = la[c10]
    dr[c11] = -1.0
    f += np.sum(w * np.log(tau))
    gh = gh + w * dth / tau
    ga = ga + w * dta / tau
    grho = np.sum(w * dr / tau)
    g = np.zeros_like(th)
    g[:nt] = np.bincount(h, gh, nt) + np.bincount(a, ga, nt)
    g[nt:2 * nt] = -np.bincount(a, gh, nt) - np.bincount(h, ga, nt)
    g[2 * nt:2 * nt + nl] = np.bincount(lg, gh + ga, nl)
    g[2 * nt + nl:2 * nt + 2 * nl] = np.bincount(lg, gh, nl)
    g[-1] = grho
    # ridge
    da, dd = att - m, de - m
    f -= 0.5 * k * (da @ da + dd @ dd)
    g[:nt] -= k * da
    g[nt:2 * nt] -= k * dd
    return -f, -g


def prior_medio(P, fine, giorno_ref, hp):
    """Prior medio per squadra: -s*(liv-1) - p*[nuova]. fine = indice (esclusivo) delle partite passate."""
    j = np.searchsorted(P.day, giorno_ref, side="left")
    j = min(j, P.n - 1)
    sidx = P.si[j]
    lev = P.liv_ts[sidx].copy()
    # squadre assenti dalla stagione: ultimo livello passato (o 1)
    past_h, past_a, past_l = P.h[:fine], P.a[:fine], P.liv[:fine]
    ult = -np.ones(P.nt, dtype=np.int64)
    ult[past_h] = past_l
    ult[past_a] = past_l
    lev = np.where(lev >= 0, lev, np.where(ult >= 0, ult, 1))
    cnt = np.zeros((P.nt, 6))
    np.add.at(cnt, (past_h, past_l), 1)
    np.add.at(cnt, (past_a, past_l), 1)
    n_liv = cnt[np.arange(P.nt), lev]
    nuova = (n_liv < NUOVA_SOGLIA).astype(float)
    return -hp["s"] * (lev - 1) - hp["p"] * nuova


def matrice_punteggi(lh, la, rho):
    n = len(lh)
    r = np.arange(MAXG)
    ph = poisson.pmf(r[None, :], lh[:, None])
    pa = poisson.pmf(r[None, :], la[:, None])
    th = np.c_[ph, np.maximum(1 - ph.sum(1), 0)]   # >=6 in cella 6 ; shape n x 7
    ta = np.c_[pa, np.maximum(1 - pa.sum(1), 0)]
    M = th[:, :, None] * ta[:, None, :]
    M[:, 0, 0] *= 1 - lh * la * rho
    M[:, 0, 1] *= 1 + lh * rho
    M[:, 1, 0] *= 1 + la * rho
    M[:, 1, 1] *= 1 - rho
    M = np.maximum(M, 1e-12)
    M /= M.sum((1, 2), keepdims=True)
    return M


def lavora_paese(args):
    """Walk-forward di un paese. Restituisce (indici df, lam_h, lam_a, M [n,7,7])."""
    P, refit_days, d_ini, d_fin, hp = args
    H = hp["emivita"] * 365.25
    nt, nl = P.nt, P.nl
    th = np.zeros(2 * nt + 2 * nl + 1)
    th[2 * nt:2 * nt + nl] = np.log(1.3)
    th[2 * nt + nl:2 * nt + 2 * nl] = 0.2
    th[-1] = -0.05
    bounds = [(None, None)] * (2 * nt + 2 * nl) + [(-0.3, 0.3)]
    out_i, out_lh, out_la, out_rho = [], [], [], []
    D = d_ini
    visti = np.zeros(nt, bool)
    primo = True
    while D < d_fin:
        lo = np.searchsorted(P.day, D, side="left")          # partite passate: indice < lo
        hi = np.searchsorted(P.day, min(D + refit_days, d_fin), side="left")
        if hi > lo:
            ini = np.searchsorted(P.day, D - 3.5 * H, side="left")
            ii = np.arange(ini, lo)
            eta = D - P.day[ii]
            w = np.exp(-np.log(2) * eta / H)
            wx = hp["wx"]
            yh = (1 - wx) * P.yh[ii] + wx * P.xh[ii]
            ya = (1 - wx) * P.ya[ii] + wx * P.xa[ii]
            m = prior_medio(P, lo, D, hp)
            nuovo = np.ones(nt, bool)
            nuovo[P.h[:lo]] = False
            nuovo[P.a[:lo]] = False
            th[:nt] = np.where(nuovo, m, th[:nt])
            th[nt:2 * nt] = np.where(nuovo, m, th[nt:2 * nt])
            res = minimize(fun_grad, th, args=(P, ii, w, yh, ya, m, hp["k"]), jac=True, method="L-BFGS-B",
                           bounds=bounds, options=dict(maxiter=80, ftol=1e-10, gtol=1e-6))
            th = res.x
            jj = np.arange(lo, hi)
            att, de = th[:nt], th[nt:2 * nt]
            mu, ha = th[2 * nt:2 * nt + nl], th[2 * nt + nl:2 * nt + 2 * nl]
            h, a, lg = P.h[jj], P.a[jj], P.lg[jj]
            # squadre mai viste in passato: rating = prior (th gia' inizializzato al prior e ridge li tiene li')
            out_i.append(jj)
            out_lh.append(np.exp(mu[lg] + ha[lg] + att[h] - de[a]))
            out_la.append(np.exp(mu[lg] + att[a] - de[h]))
            out_rho.append(np.full(len(jj), th[-1]))
        D += refit_days
    if not out_i:
        return P.idx_df[:0], np.array([]), np.array([]), np.zeros((0, 7, 7))
    ii = np.concatenate(out_i)
    lh, la, rho = np.concatenate(out_lh), np.concatenate(out_la), np.concatenate(out_rho)
    return P.idx_df[ii], lh, la, matrice_punteggi(lh, la, rho)


# ----------------------------------------------------------------------------- esecuzione
class Runner:
    def __init__(self):
        self.d = carica()
        self.ab = stima_xg(self.d)
        self.P = {c: Paese(g, self.ab) for c, g in self.d.groupby("paese")}
        self.pool = Pool(2)

    def run(self, hp, stag_ini, stag_fin, passo):
        """Previsioni walk-forward per stagioni in [stag_ini, stag_fin]. Restituisce DataFrame di previsioni."""
        d = self.d
        t0 = d.loc[d.stagione >= stag_ini, "data"].min()
        t1 = d.loc[d.stagione <= stag_fin, "data"].max() + pd.Timedelta(days=1)
        f = lambda t: (t - pd.Timestamp("2000-01-01")).days
        # allinea D iniziale alla prima data del range
        args = [(P, passo, float(f(t0)), float(f(t1)), hp) for P in self.P.values()]
        res = sorted(zip(args, self.pool.map(lavora_paese, args)), key=lambda x: -x[0][0].n)
        idx = np.concatenate([r[1][0] for r in res])
        lh = np.concatenate([r[1][1] for r in res])
        la = np.concatenate([r[1][2] for r in res])
        M = np.concatenate([r[1][3] for r in res])
        return costruisci(d, idx, lh, la, M)


def costruisci(d, idx, lh, la, M):
    n = len(idx)
    H, A = np.meshgrid(np.arange(7), np.arange(7), indexing="ij")
    p_casa = M[:, H > A].sum(1)
    p_pari = M[:, H == A].sum(1)
    p_trasf = M[:, H < A].sum(1)
    p_over = M[:, (H + A) >= 3].sum(1)
    out = pd.DataFrame({"match_id": d.loc[idx, "match_id"].values, "p_casa": p_casa, "p_pari": p_pari,
                        "p_trasf": p_trasf, "p_over25": p_over, "lam_casa": lh, "lam_trasf": la})
    sc = pd.DataFrame(M.reshape(n, 49), columns=[f"p_s_{h}_{a}" for h in range(7) for a in range(7)])
    out = pd.concat([out, sc], axis=1)
    out.index = idx
    return out.sort_index()


def metriche(d, pr, con_mercato=True):
    """Log-loss per stagione: 1X2, punteggio esatto, over2.5 (+ Pinnacle chiusura, baseline)."""
    m = d.loc[pr.index]
    gh, ga = m.target_gol_casa.values, m.target_gol_trasf.values
    y = np.where(gh > ga, 0, np.where(gh == ga, 1, 2))
    P3 = pr[["p_casa", "p_pari", "p_trasf"]].values
    ll1 = -np.log(P3[np.arange(len(y)), y])
    S = pr[[f"p_s_{h}_{a}" for h in range(7) for a in range(7)]].values
    cell = np.minimum(gh, 6).astype(int) * 7 + np.minimum(ga, 6).astype(int)
    lls = -np.log(S[np.arange(len(y)), cell])
    ov = ((gh + ga) >= 3).astype(float)
    po = pr.p_over25.values
    llo = -(ov * np.log(po) + (1 - ov) * np.log(1 - po))
    df = pd.DataFrame({"stagione": m.stagione.values, "ll1x2": ll1, "llscore": lls, "llover": llo, "y": y, "ov": ov})
    pin = m[["mkt_pin_ch_casa", "mkt_pin_ch_pari", "mkt_pin_ch_trasf"]].values
    ok = ~np.isnan(pin).any(1)
    df["pin"] = np.where(ok, -np.log(np.where(ok, pin[np.arange(len(y)), y], 1.0)), np.nan)
    df["mod_su_pin"] = np.where(ok, ll1, np.nan)
    # baseline: frequenze di 1X2 / over di tutte le partite precedenti alla stagione 1213-1516 (solo passato)
    return df


def baseline(d, df):
    """Baseline di tasso base (frequenze 1X2 e over su 1213-1516) e uniforme 1/3."""
    tr = d[d.stagione <= "1516"]
    yy = np.where(tr.target_gol_casa > tr.target_gol_trasf, 0, np.where(tr.target_gol_casa == tr.target_gol_trasf, 1, 2))
    fr = np.bincount(yy, minlength=3) / len(yy)
    fo = ((tr.target_gol_casa + tr.target_gol_trasf) >= 3).mean()
    df["bl1x2"] = -np.log(fr[df.y.values])
    df["bl_over"] = -(df.ov * np.log(fo) + (1 - df.ov) * np.log(1 - fo))
    return df


def tabella(df):
    g = df.groupby("stagione")
    t = pd.DataFrame({
        "n": g.size(),
        "ll1x2": g.ll1x2.mean(), "pin_ch": g.pin.mean(), "mod_su_righe_pin": g.mod_su_pin.mean(),
        "base1x2": g.bl1x2.mean(), "uniforme": np.log(3),
        "ll_score": g.llscore.mean(), "ll_over": g.llover.mean(), "base_over": g.bl_over.mean()})
    tot = pd.DataFrame({"n": [len(df)], "ll1x2": [df.ll1x2.mean()], "pin_ch": [df.pin.mean()],
                        "mod_su_righe_pin": [df.mod_su_pin.mean()], "base1x2": [df.bl1x2.mean()],
                        "uniforme": [np.log(3)], "ll_score": [df.llscore.mean()], "ll_over": [df.llover.mean()],
                        "base_over": [df.bl_over.mean()]}, index=["TOT"])
    return pd.concat([t, tot])


GRIGLIA = dict(emivita=[0.7, 1.0, 1.4, 2.0, 3.0], k=[3.0, 6.0, 12.0, 24.0], wx=[0.0, 0.25, 0.5, 0.75],
               s=[0.0, 0.1, 0.2, 0.35], p=[0.0, 0.1, 0.25, 0.4])


def tuning(R, passo=7):
    hp = dict(HP0)
    cache = {}

    def val(h):
        key = tuple(sorted(h.items()))
        if key not in cache:
            pr = R.run(h, "1415", "1516", passo)
            df = metriche(R.d, pr)
            cache[key] = (df.ll1x2.mean() + df.llscore.mean(), df.ll1x2.mean(), df.llscore.mean())
            print(f"  {h} -> obj={cache[key][0]:.5f} 1x2={cache[key][1]:.5f} score={cache[key][2]:.5f}", flush=True)
        return cache[key][0]

    best = val(hp)
    for giro in range(2):
        mod = False
        for nome in ["emivita", "k", "wx", "s", "p"]:
            for v in GRIGLIA[nome]:
                if v == hp[nome]:
                    continue
                h = dict(hp)
                h[nome] = v
                o = val(h)
                if o < best - 1e-5:
                    best, hp, mod = o, h, True
        print(f"giro {giro}: migliore {hp} obj={best:.5f}", flush=True)
        if not mod:
            break
    return hp


def main():
    t0 = time.time()
    R = Runner()
    print("coefficienti xG (a*SOT + b*off):", R.ab, flush=True)
    if "--solo-finale" in sys.argv and os.path.exists(HP_FILE):
        hp = json.load(open(HP_FILE))
    else:
        hp = tuning(R)
        json.dump(hp, open(HP_FILE, "w"))
    print("iperparametri scelti su 1415-1516:", hp, f"(tuning {time.time() - t0:.0f}s)", flush=True)
    t1 = time.time()
    pr = R.run(hp, "1617", "2627", 7)
    d = R.d
    # una riga per partita con stagione >= 1617
    att = d.index[d.stagione >= "1617"]
    mancanti = set(att) - set(pr.index)
    print("partite 1617+ attese:", len(att), "previste:", len(pr), "mancanti:", len(mancanti), flush=True)
    pr = pr.loc[pr.index.isin(att)]
    # controlli
    S = pr[[f"p_s_{h}_{a}" for h in range(7) for a in range(7)]].values
    assert np.isfinite(pr.drop(columns="match_id").values).all()
    assert (S > 0).all() and (S < 1).all()
    assert np.allclose(S.sum(1), 1) and np.allclose(pr[["p_casa", "p_pari", "p_trasf"]].sum(1), 1)
    os.makedirs(os.path.dirname(USCITA), exist_ok=True)
    pr.reset_index(drop=True).to_parquet(USCITA, index=False)
    df = baseline(d, metriche(d, pr))
    pd.set_option("display.width", 200)
    print(tabella(df).round(4), flush=True)
    print(f"tempo finale {time.time() - t1:.0f}s, totale {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()

"""Modelli: rimozione del margine (devig) e modello gol Dixon-Coles con decadimento temporale,
xG, regressione verso la media e prior per le neopromosse. Solo libreria standard."""
from __future__ import annotations

import math
from dataclasses import dataclass

from .data import Match


# --------------------------------------------------------------------------- devig
def overround(odds) -> float:
    return sum(1.0 / o for o in odds)


def devig_multiplicative(odds) -> list[float]:
    s = overround(odds)
    return [1.0 / o / s for o in odds]


def devig_power(odds) -> list[float]:
    """Metodo "power": p_i = (1/o_i)^k con k tale che sum p_i = 1.
    Corregge il favourite-longshot bias meglio del metodo proporzionale."""
    q = [1.0 / o for o in odds]
    lo, hi = 0.2, 5.0
    for _ in range(100):
        k = (lo + hi) / 2
        s = sum(x ** k for x in q)
        if s > 1.0:
            lo = k
        else:
            hi = k
    k = (lo + hi) / 2
    p = [x ** k for x in q]
    s = sum(p)
    return [x / s for x in p]


def devig_shin(odds) -> list[float]:
    """Metodo di Shin: z (quota di "insider") trovato per bisezione in modo che sum p_i = 1."""
    q = [1.0 / o for o in odds]
    s = sum(q)
    if s <= 1.0:
        return [x / s for x in q]

    def probs(z):
        return [(math.sqrt(z * z + 4 * (1 - z) * x * x / s) - z) / (2 * (1 - z)) for x in q]

    lo, hi = 0.0, 0.5
    for _ in range(100):
        z = (lo + hi) / 2
        if sum(probs(z)) > 1.0:
            lo = z
        else:
            hi = z
    p = probs((lo + hi) / 2)
    t = sum(p)
    return [x / t for x in p]


def fair_probs(odds, method: str = "power") -> list[float]:
    return {"power": devig_power, "shin": devig_shin, "mult": devig_multiplicative}[method](odds)


# --------------------------------------------------------------------------- Dixon-Coles
@dataclass
class Ratings:
    attack: dict
    defence: dict
    gamma: float          # gol medi per squadra (scala)
    home: float           # vantaggio casa (moltiplicativo)
    rho: float            # correzione Dixon-Coles per i punteggi bassi
    priors: dict
    n_matches: int

    def rates(self, home: str, away: str) -> tuple[float, float]:
        a0h, d0h = self.priors.get(home, (1.0, 1.0))
        a0a, d0a = self.priors.get(away, (1.0, 1.0))
        ah, dh = self.attack.get(home, a0h), self.defence.get(home, d0h)
        aa, da = self.attack.get(away, a0a), self.defence.get(away, d0a)
        return self.gamma * self.home * ah * da, self.gamma * aa * dh


def _tau(x: int, y: int, lam: float, mu: float, rho: float) -> float:
    if x == 0 and y == 0:
        return 1 - lam * mu * rho
    if x == 0 and y == 1:
        return 1 + lam * rho
    if x == 1 and y == 0:
        return 1 + mu * rho
    if x == 1 and y == 1:
        return 1 - rho
    return 1.0


def fit_league(matches: list[Match], ref_time, mcfg: dict, priors: dict | None = None,
               warm: Ratings | None = None) -> Ratings:
    """Stima di massima verosimiglianza (Poisson pesata) con aggiornamenti a punto fisso.
    Peso di ogni partita = 0.5 ** (età_giorni / half_life). Gol "efficaci" = mix gol reali / xG."""
    half_life = float(mcfg["half_life_days"])
    xw = float(mcfg["xg_weight"])
    k = float(mcfg["shrink_k"])
    priors = priors or {}
    data = []
    for m in matches:
        if not m.played or m.kickoff >= ref_time:
            continue
        age = (ref_time - m.kickoff).total_seconds() / 86400.0
        w = 0.5 ** (age / half_life)
        if w < 1e-4:
            continue
        gh, ga = float(m.fthg), float(m.ftag)
        if m.hxg is not None and m.axg is not None:
            gh = (1 - xw) * gh + xw * m.hxg
            ga = (1 - xw) * ga + xw * m.axg
        data.append((w, m.home, m.away, gh, ga, m.fthg, m.ftag))
    teams = sorted({t for d in data for t in (d[1], d[2])} | set(priors))
    if not data:
        return Ratings({}, {}, 1.35, 1.25, -0.05, priors, 0)

    def prior(t):
        return priors.get(t, (1.0, 1.0))

    if warm:
        att = {t: warm.attack.get(t, prior(t)[0]) for t in teams}
        dfn = {t: warm.defence.get(t, prior(t)[1]) for t in teams}
        gamma, home = warm.gamma, warm.home
    else:
        att = {t: prior(t)[0] for t in teams}
        dfn = {t: prior(t)[1] for t in teams}
        sw = sum(d[0] for d in data)
        gamma = sum(d[0] * (d[3] + d[4]) for d in data) / (2 * sw)
        home = 1.25
    max_it = int(mcfg.get("max_iterations", 200))
    tol = float(mcfg.get("tolerance", 1e-7))
    for _ in range(max_it):
        # attacchi
        num = {t: k * prior(t)[0] for t in teams}
        den = {t: k for t in teams}
        for w, h, a, gh, ga, _, _ in data:
            num[h] += w * gh
            den[h] += w * gamma * home * dfn[a]
            num[a] += w * ga
            den[a] += w * gamma * dfn[h]
        new_att = {t: num[t] / den[t] for t in teams}
        # difese
        num = {t: k * prior(t)[1] for t in teams}
        den = {t: k for t in teams}
        for w, h, a, gh, ga, _, _ in data:
            num[a] += w * gh
            den[a] += w * gamma * home * new_att[h]
            num[h] += w * ga
            den[h] += w * gamma * new_att[a]
        new_dfn = {t: num[t] / den[t] for t in teams}
        # scala e vantaggio casa
        sh = sum(w * gh for w, _, _, gh, _, _, _ in data)
        eh = sum(w * new_att[h] * new_dfn[a] for w, h, a, *_ in data)
        sa = sum(w * ga for w, _, _, _, ga, _, _ in data)
        ea = sum(w * new_att[a] * new_dfn[h] for w, h, a, *_ in data)
        new_home = (sh / eh) / (sa / ea) if eh > 0 and ea > 0 and sa > 0 else home
        new_gamma = (sh + sa) / (new_home * eh + ea)
        delta = max(max(abs(new_att[t] - att[t]) for t in teams),
                    max(abs(new_dfn[t] - dfn[t]) for t in teams),
                    abs(new_home - home), abs(new_gamma - gamma))
        att, dfn, home, gamma = new_att, new_dfn, new_home, new_gamma
        if delta < tol:
            break
    r = Ratings(att, dfn, gamma, home, 0.0, priors, len(data))
    r.rho = _fit_rho(data, r)
    return r


def _fit_rho(data, r: Ratings) -> float:
    """rho per massima verosimiglianza della correzione sui punteggi 0-0, 1-0, 0-1, 1-1 (golden section)."""
    low = [(w, *r.rates(h, a), hg, ag) for w, h, a, _, _, hg, ag in data if hg <= 1 and ag <= 1]
    if not low:
        return 0.0

    def ll(rho):
        s = 0.0
        for w, lam, mu, x, y in low:
            t = _tau(x, y, lam, mu, rho)
            if t <= 0:
                return -1e18
            s += w * math.log(t)
        return s

    a, b = -0.25, 0.15
    g = (math.sqrt(5) - 1) / 2
    c, d = b - g * (b - a), a + g * (b - a)
    fc, fd = ll(c), ll(d)
    for _ in range(40):
        if fc > fd:
            b, d, fd = d, c, fc
            c = b - g * (b - a)
            fc = ll(c)
        else:
            a, c, fc = c, d, fd
            d = a + g * (b - a)
            fd = ll(d)
    return (a + b) / 2


def _pois(k: int, lam: float) -> float:
    return math.exp(-lam + k * math.log(lam) - math.lgamma(k + 1)) if lam > 0 else (1.0 if k == 0 else 0.0)


def score_matrix(r: Ratings, home: str, away: str, max_goals: int = 10) -> list[list[float]]:
    lam, mu = r.rates(home, away)
    ph = [_pois(i, lam) for i in range(max_goals + 1)]
    pa = [_pois(j, mu) for j in range(max_goals + 1)]
    mat = [[ph[i] * pa[j] * _tau(i, j, lam, mu, r.rho) for j in range(max_goals + 1)] for i in range(max_goals + 1)]
    s = sum(map(sum, mat))
    return [[x / s for x in row] for row in mat]


def predict_markets(r: Ratings, home: str, away: str, max_goals: int = 10) -> dict:
    mat = score_matrix(r, home, away, max_goals)
    n = len(mat)
    ph = sum(mat[i][j] for i in range(n) for j in range(n) if i > j)
    pd = sum(mat[i][i] for i in range(n))
    pa = 1.0 - ph - pd
    over = sum(mat[i][j] for i in range(n) for j in range(n) if i + j >= 3)
    return {"1X2": (ph, pd, pa), "OU25": (over, 1.0 - over)}


def promoted_priors(current: list[Match], history: list[Match], mcfg: dict) -> dict:
    """Le squadre presenti in questa stagione ma non nella precedente partono con un prior più debole."""
    if not history:
        return {}
    prev = {t for m in history for t in (m.home, m.away)}
    cur = {t for m in current for t in (m.home, m.away)}
    pa, pd = float(mcfg["promoted_attack"]), float(mcfg["promoted_defence"])
    return {t: (pa, pd) for t in cur - prev}

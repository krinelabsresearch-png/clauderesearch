"""Costruisce il dataset per i modelli statistici del calcio (una riga per partita).

Fonte: football-data.co.uk, 22 campionati, stagioni 2012/13 → 2026/27 (cache in valuebet/cache/).
Regola fondamentale: ogni feature usa SOLO informazioni disponibili prima del calcio d'inizio.
Le statistiche della partita stessa (tiri, angoli, cartellini...) stanno solo nelle colonne `post_*`
e nei target: non vanno mai usate come feature.

Gruppi di colonne (dettaglio in ml/data/DIZIONARIO.md):
  id/contesto   match_id, lega, paese, livello_lega, stagione, data, ora, squadra_casa, squadra_trasf, arbitro
  target_*      gol e risultato (finale e primo tempo)
  post_*        statistiche della partita (solo per costruire feature di partite successive o modelli dei tiri)
  mkt_*         quote di mercato senza margine (power): SOLO per valutazione / confronto, MAI come feature
  casa_* trasf_*  forma, stile, classifica, storia, riposo della squadra di casa / in trasferta
  diff_*        casa meno trasferta per le principali
  h2h_*         scontri diretti precedenti
  arbitro_*     tendenze dell'arbitro nelle partite precedenti (solo Inghilterra e Scozia)
  lega_*        livello medio del campionato nell'ultimo anno
  cal_*         calendario
  geo_*         distanza della trasferta, derby

Uso:  cd valuebet && python3 -m ml.dataset          (scrive ml/data/dataset.parquet e DIZIONARIO.md)
"""
from __future__ import annotations

import io
import math
import os
import sys
from collections import defaultdict, deque

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from vbengine.data import _decode  # noqa: E402

CACHE = os.path.join(ROOT, "cache")
OUT = os.path.join(ROOT, "ml", "data")
SEASONS = [f"{y:02d}{y + 1:02d}" for y in range(12, 27)]

# paese, livello (1 = massima serie), posti retrocessione diretta, "posto obiettivo" alto (Europa / promozione)
LEAGUES = {
    "E0": ("ENG", 1, 3, 4), "E1": ("ENG", 2, 3, 2), "E2": ("ENG", 3, 4, 2), "E3": ("ENG", 4, 2, 3),
    "EC": ("ENG", 5, 4, 1), "SC0": ("SCO", 1, 1, 2), "SC1": ("SCO", 2, 1, 1), "SC2": ("SCO", 3, 1, 1),
    "SC3": ("SCO", 4, 1, 1), "D1": ("GER", 1, 2, 4), "D2": ("GER", 2, 2, 2), "I1": ("ITA", 1, 3, 4),
    "I2": ("ITA", 2, 3, 2), "SP1": ("ESP", 1, 3, 4), "SP2": ("ESP", 2, 4, 2), "F1": ("FRA", 1, 2, 3),
    "F2": ("FRA", 2, 2, 2), "N1": ("NED", 1, 2, 2), "B1": ("BEL", 1, 1, 1), "P1": ("POR", 1, 2, 2),
    "T1": ("TUR", 1, 3, 2), "G1": ("GRE", 1, 2, 1),
}
STATS = {  # nome feature: (colonna casa, colonna trasferta)
    "gol": ("FTHG", "FTAG"), "gol_1t": ("HTHG", "HTAG"), "tiri": ("HS", "AS"), "tiri_porta": ("HST", "AST"),
    "angoli": ("HC", "AC"), "falli": ("HF", "AF"), "gialli": ("HY", "AY"), "rossi": ("HR", "AR"),
}


# =========================================================================== lettura
def devig_power(odds: np.ndarray) -> np.ndarray:
    """Margine tolto col metodo power, vettoriale: p_i = (1/o_i)^k, con k tale che la somma sia 1."""
    with np.errstate(invalid="ignore", divide="ignore"):
        q = 1.0 / odds
        lo, hi = np.full(len(q), 0.2), np.full(len(q), 5.0)
        for _ in range(60):
            k = (lo + hi) / 2
            s = np.nansum(q ** k[:, None], axis=1)
            big = s > 1
            lo = np.where(big, k, lo)
            hi = np.where(big, hi, k)
        p = q ** ((lo + hi) / 2)[:, None]
        p = p / p.sum(axis=1, keepdims=True)
    ok = np.isfinite(odds).all(axis=1) & (odds > 1).all(axis=1)
    p[~ok] = np.nan
    return p


def _num(df, col):
    return pd.to_numeric(df[col], errors="coerce") if col in df.columns else pd.Series(np.nan, index=df.index)


def load_raw() -> pd.DataFrame:
    frames = []
    for s in SEASONS:
        for lg in LEAGUES:
            p = os.path.join(CACHE, f"{s}_{lg}.csv")
            if not os.path.exists(p):
                continue
            df = pd.read_csv(io.StringIO(_decode(open(p, "rb").read())), on_bad_lines="skip", dtype=str)
            df.columns = [c.strip().lstrip("﻿") for c in df.columns]
            df = df[df["HomeTeam"].notna() & df["AwayTeam"].notna() & df["Date"].notna()].copy()
            df["lega"], df["stagione"] = lg, s
            frames.append(df)
    raw = pd.concat(frames, ignore_index=True)
    d = pd.to_datetime(raw["Date"], format="%d/%m/%Y", errors="coerce")
    d2 = pd.to_datetime(raw["Date"], format="%d/%m/%y", errors="coerce")
    raw["data"] = d.fillna(d2)
    raw = raw[raw["data"].notna()].copy()
    return raw


def base_table(raw: pd.DataFrame) -> pd.DataFrame:
    m = pd.DataFrame(index=raw.index)
    m["lega"] = raw["lega"]
    m["paese"] = raw["lega"].map(lambda x: LEAGUES[x][0])
    m["livello_lega"] = raw["lega"].map(lambda x: LEAGUES[x][1])
    m["stagione"] = raw["stagione"]
    m["data"] = raw["data"]
    m["ora"] = raw["Time"] if "Time" in raw else np.nan
    fix = {"\x92": "'", "\u2019": "'"}   # apostrofi Windows-1252 letti come latin-1
    norm = lambda s: s.str.strip().replace(fix, regex=True)  # noqa: E731
    m["squadra_casa"] = norm(raw["HomeTeam"])
    m["squadra_trasf"] = norm(raw["AwayTeam"])
    m["arbitro"] = norm(raw["Referee"]) if "Referee" in raw else np.nan
    for name, (hc, ac) in STATS.items():
        m[f"post_casa_{name}"] = _num(raw, hc)
        m[f"post_trasf_{name}"] = _num(raw, ac)
    m["target_gol_casa"] = m.pop("post_casa_gol")
    m["target_gol_trasf"] = m.pop("post_trasf_gol")
    m["target_gol_casa_1t"] = m.pop("post_casa_gol_1t")
    m["target_gol_trasf_1t"] = m.pop("post_trasf_gol_1t")
    m = m[m["target_gol_casa"].notna() & m["target_gol_trasf"].notna()].copy()
    diff = m["target_gol_casa"] - m["target_gol_trasf"]
    m["target_esito"] = np.where(diff > 0, "H", np.where(diff < 0, "A", "D"))
    m["target_gol_totali"] = m["target_gol_casa"] + m["target_gol_trasf"]
    m["target_over25"] = (m["target_gol_totali"] > 2.5).astype(int)
    # ---- mercato (solo valutazione)
    r = raw.loc[m.index]
    books = {"pin_ap": ("PSH", "PSD", "PSA"), "pin_ch": ("PSCH", "PSCD", "PSCA"),
             "bfe_ap": ("BFEH", "BFED", "BFEA"), "bfe_ch": ("BFECH", "BFECD", "BFECA"),
             "media_ap": ("AvgH", "AvgD", "AvgA"), "media_ch": ("AvgCH", "AvgCD", "AvgCA"),
             "b365_ap": ("B365H", "B365D", "B365A"), "b365_ch": ("B365CH", "B365CD", "B365CA")}
    for tag, cols in books.items():
        o = np.column_stack([_num(r, c).to_numpy(float) for c in cols])
        if tag == "media_ap":   # nelle stagioni più vecchie la media si chiama BbAv
            o2 = np.column_stack([_num(r, c).to_numpy(float) for c in ("BbAvH", "BbAvD", "BbAvA")])
            o = np.where(np.isfinite(o), o, o2)
        p = devig_power(o)
        for i, sel in enumerate(("casa", "pari", "trasf")):
            m[f"mkt_{tag}_{sel}"] = p[:, i]
        with np.errstate(invalid="ignore", divide="ignore"):
            m[f"mkt_{tag}_margine"] = (1 / o).sum(axis=1) - 1
    for tag, cols in {"pin_ap": ("P>2.5", "P<2.5"), "pin_ch": ("PC>2.5", "PC<2.5"),
                      "media_ch": ("AvgC>2.5", "AvgC<2.5")}.items():
        o = np.column_stack([_num(r, c).to_numpy(float) for c in cols])
        m[f"mkt_{tag}_over25"] = devig_power(o)[:, 0]
    m["mkt_ah_linea_ap"] = _num(r, "AHh")
    m["mkt_ah_linea_ch"] = _num(r, "AHCh")
    m["match_id"] = (m["lega"] + "_" + m["stagione"] + "_" + m["data"].dt.strftime("%Y%m%d") + "_"
                     + m["squadra_casa"].str.replace(r"\W+", "", regex=True) + "_"
                     + m["squadra_trasf"].str.replace(r"\W+", "", regex=True))
    m = m.drop_duplicates("match_id").sort_values(["data", "lega"]).reset_index(drop=True)
    return m


# =========================================================================== forma per squadra
def xg_coefficients(m: pd.DataFrame) -> tuple[float, float]:
    """xG stimati dai tiri: gol ≈ a·tiri_in_porta + b·tiri_fuori. Coefficienti stimati SOLO su 2012/13-2014/15
    (stagioni di riscaldamento, mai usate per la verifica dei modelli)."""
    w = m[m["stagione"].isin(["1213", "1314", "1415"])]
    rows = []
    for side in ("casa", "trasf"):
        rows.append(pd.DataFrame({"g": w[f"target_gol_{side}"], "sot": w[f"post_{side}_tiri_porta"],
                                  "off": w[f"post_{side}_tiri"] - w[f"post_{side}_tiri_porta"]}))
    d = pd.concat(rows).dropna()
    a, b = np.linalg.lstsq(d[["sot", "off"]].to_numpy(float), d["g"].to_numpy(float), rcond=None)[0]
    return float(a), float(b)


def team_long(m: pd.DataFrame, xa: float, xb: float) -> pd.DataFrame:
    parts = []
    for side, opp in (("casa", "trasf"), ("trasf", "casa")):
        t = pd.DataFrame({
            "match_id": m["match_id"], "data": m["data"], "stagione": m["stagione"], "lega": m["lega"],
            "squadra": m["paese"] + "|" + m[f"squadra_{side}"], "in_casa": int(side == "casa"),
            "gol_fatti": m[f"target_gol_{side}"], "gol_subiti": m[f"target_gol_{opp}"],
            "gol_1t_fatti": m[f"target_gol_{side}_1t"], "gol_1t_subiti": m[f"target_gol_{opp}_1t"],
        })
        for st in ("tiri", "tiri_porta", "angoli"):
            t[f"{st}_fatti"] = m[f"post_{side}_{st}"].to_numpy()
            t[f"{st}_subiti"] = m[f"post_{opp}_{st}"].to_numpy()
        for st in ("falli", "gialli", "rossi"):
            t[f"{st}_commessi"] = m[f"post_{side}_{st}"].to_numpy()
            t[f"{st}_subiti"] = m[f"post_{opp}_{st}"].to_numpy()
        t["xg_stimati_fatti"] = xa * t["tiri_porta_fatti"] + xb * (t["tiri_fatti"] - t["tiri_porta_fatti"])
        t["xg_stimati_subiti"] = xa * t["tiri_porta_subiti"] + xb * (t["tiri_subiti"] - t["tiri_porta_subiti"])
        gd = t["gol_fatti"] - t["gol_subiti"]
        t["punti"] = np.where(gd > 0, 3, np.where(gd == 0, 1, 0)).astype(float)
        t["vittoria"] = (gd > 0).astype(float)
        t["pareggio"] = (gd == 0).astype(float)
        t["senza_subire"] = (t["gol_subiti"] == 0).astype(float)
        t["over25"] = ((t["gol_fatti"] + t["gol_subiti"]) > 2.5).astype(float)
        t["fortuna_attacco"] = t["gol_fatti"] - t["xg_stimati_fatti"]
        t["fortuna_difesa"] = t["gol_subiti"] - t["xg_stimati_subiti"]
        parts.append(t)
    return pd.concat(parts, ignore_index=True).sort_values(["squadra", "data"]).reset_index(drop=True)


ROLL = ["gol_fatti", "gol_subiti", "xg_stimati_fatti", "xg_stimati_subiti", "tiri_fatti", "tiri_subiti",
        "tiri_porta_fatti", "tiri_porta_subiti", "angoli_fatti", "angoli_subiti", "falli_commessi", "falli_subiti",
        "gialli_commessi", "gialli_subiti", "rossi_commessi", "punti", "vittoria", "pareggio", "senza_subire",
        "over25", "gol_1t_fatti", "gol_1t_subiti"]
ONLY10 = {"rossi_commessi", "over25", "senza_subire", "gol_1t_fatti", "gol_1t_subiti", "vittoria", "pareggio",
          "falli_subiti", "gialli_subiti"}
EWM = ("gol_fatti", "gol_subiti", "xg_stimati_fatti", "xg_stimati_subiti", "tiri_porta_fatti", "tiri_porta_subiti",
       "punti")


def _roll(values: pd.Series, keys: list, w: int, minp: int = 1) -> pd.Series:
    r = values.groupby(keys, sort=False).rolling(w, min_periods=minp).mean()
    return r.reset_index(level=list(range(len(keys))), drop=True).reindex(values.index)


def form_features(tl: pd.DataFrame) -> pd.DataFrame:
    """Medie mobili PRIMA della partita (shift di 1): ultime 5/10/20 partite, media esponenziale,
    solo partite in casa / in trasferta, stagione in corso."""
    f = tl[["match_id", "squadra", "in_casa"]].copy()
    team = tl["squadra"]
    g = tl.groupby("squadra", sort=False)
    for c in ROLL:
        sh = g[c].shift(1)
        for w in ((10,) if c in ONLY10 else (5, 10, 20)):
            f[f"{c}_ult{w}"] = _roll(sh, [team], w)
        if c in EWM:
            f[f"{c}_esp"] = sh.groupby(team, sort=False).transform(
                lambda s: s.ewm(halflife=8, min_periods=1).mean())
    gv = tl.groupby(["squadra", "in_casa"], sort=False)
    for c in EWM:
        sh = gv[c].shift(1)
        f[f"{c}_stessoruolo_ult10"] = _roll(sh, [team, tl["in_casa"]], 10)
    gs = tl.groupby(["squadra", "stagione"], sort=False)
    for c in ("punti", "gol_fatti", "gol_subiti", "xg_stimati_fatti", "xg_stimati_subiti"):
        sh = gs[c].shift(1)
        f[f"{c}_stagione"] = sh.groupby([team, tl["stagione"]], sort=False).transform(
            lambda s: s.expanding().mean())
    f["partite_stagione"] = gs.cumcount()
    sums = {}
    for c in ("gol_fatti", "tiri_fatti", "tiri_porta_fatti", "fortuna_attacco", "fortuna_difesa", "gol_subiti",
              "tiri_porta_subiti"):
        sh = g[c].shift(1)
        sums[c] = sh.groupby(team, sort=False).rolling(20, min_periods=5).sum().reset_index(
            level=0, drop=True).reindex(tl.index)
    with np.errstate(invalid="ignore", divide="ignore"):
        f["precisione_tiro_ult20"] = sums["tiri_porta_fatti"] / sums["tiri_fatti"]
        f["conversione_tiri_porta_ult20"] = sums["gol_fatti"] / sums["tiri_porta_fatti"]
        f["parate_avversari_ult20"] = 1 - sums["gol_subiti"] / sums["tiri_porta_subiti"]
    f["fortuna_attacco_ult20"] = sums["fortuna_attacco"] / 20
    f["fortuna_difesa_ult20"] = sums["fortuna_difesa"] / 20
    prev = g["data"].shift(1)
    f["giorni_riposo"] = (tl["data"] - prev).dt.days.clip(upper=60)
    # partite negli ultimi 14 / 30 giorni (escluse quelle del giorno stesso)
    for days in (14, 30):
        vals = np.zeros(len(tl))
        for _, idx in tl.groupby("squadra", sort=False).indices.items():
            d = tl["data"].to_numpy()[idx].astype("datetime64[D]").astype(np.int64)
            lo = np.searchsorted(d, d - days, side="left")
            vals[idx] = np.arange(len(d)) - lo
        f[f"partite_ult{days}g"] = vals
    f["partite_totali_nei_dati"] = g.cumcount()
    return f


# =========================================================================== classifica e storia
def standings(m: pd.DataFrame) -> pd.DataFrame:
    """Classifica PRIMA di ogni partita (le partite dello stesso giorno non si vedono tra loro)."""
    out, final = {}, {}
    for (lg, s), ms in m.groupby(["lega", "stagione"], sort=False):
        _, lvl, n_rel, n_top = LEAGUES[lg]
        teams = sorted(set(ms["squadra_casa"]) | set(ms["squadra_trasf"]))
        n = len(teams)
        tot_games = 2 * (n - 1)
        pts, gf, ga, pl = (defaultdict(int) for _ in range(4))
        for _, day in ms.groupby("data", sort=True):
            table = sorted(teams, key=lambda t: (-pts[t], -(gf[t] - ga[t]), -gf[t], t))
            pos = {t: i + 1 for i, t in enumerate(table)}
            leader = pts[table[0]]
            top = pts[table[min(n_top, n) - 1]]
            rel_line = pts[table[n - n_rel]] if n_rel < n else 0   # primo posto in zona retrocessione
            for r in day.itertuples():
                for side, t in (("casa", r.squadra_casa), ("trasf", r.squadra_trasf)):
                    rem = max(tot_games - pl[t], 0)
                    out[(r.match_id, side)] = {
                        "posizione": pos[t] if pl[t] else np.nan,
                        "posizione_relativa": (pos[t] - 1) / max(n - 1, 1) if pl[t] else np.nan,
                        "punti_classifica": pts[t], "partite_giocate": pl[t],
                        "media_punti_classifica": pts[t] / pl[t] if pl[t] else np.nan,
                        "diff_reti_classifica": gf[t] - ga[t],
                        "punti_dal_primo": leader - pts[t], "punti_dalla_zona_obiettivo": top - pts[t],
                        "punti_sopra_retrocessione": pts[t] - rel_line, "partite_rimanenti": rem,
                        "lotta_titolo": int(leader - pts[t] <= 3 * rem and pl[t] >= 5),
                        "lotta_obiettivo": int(top - pts[t] <= 3 * rem and pos[t] > n_top),
                        "rischio_retrocessione": int(pts[t] - rel_line <= 3 and pl[t] >= 5),
                        "nulla_in_palio": int(pl[t] >= 10 and top - pts[t] > 3 * rem
                                              and pts[t] - rel_line > 3 * rem),
                    }
            for r in day.itertuples():
                h, a, hg, ag = r.squadra_casa, r.squadra_trasf, int(r.target_gol_casa), int(r.target_gol_trasf)
                gf[h] += hg; ga[h] += ag; gf[a] += ag; ga[a] += hg  # noqa: E702
                pl[h] += 1; pl[a] += 1  # noqa: E702
                pts[h] += 3 if hg > ag else (1 if hg == ag else 0)
                pts[a] += 3 if ag > hg else (1 if hg == ag else 0)
        table = sorted(teams, key=lambda t: (-pts[t], -(gf[t] - ga[t]), -gf[t], t))
        for i, t in enumerate(table):
            final[(LEAGUES[lg][0], t, s)] = (lvl, i / max(n - 1, 1), pts[t] / max(pl[t], 1))
    rows = []
    for r in m.itertuples():
        row = {"match_id": r.match_id}
        si = SEASONS.index(r.stagione)
        prev = SEASONS[si - 1] if si > 0 else None
        for side, t in (("casa", r.squadra_casa), ("trasf", r.squadra_trasf)):
            for k, v in out[(r.match_id, side)].items():
                row[f"{side}_{k}"] = v
            pf = final.get((r.paese, t, prev)) if prev else None
            row[f"{side}_livello_stagione_prec"] = pf[0] if pf else np.nan
            row[f"{side}_posizione_rel_stagione_prec"] = pf[1] if pf else np.nan
            row[f"{side}_media_punti_stagione_prec"] = pf[2] if pf else np.nan
            row[f"{side}_neopromossa"] = int(bool(pf) and pf[0] > r.livello_lega)
            row[f"{side}_retrocessa"] = int(bool(pf) and pf[0] < r.livello_lega)
            row[f"{side}_assente_stagione_prec"] = int(prev is not None and not pf)
        rows.append(row)
    return pd.DataFrame(rows)


# =========================================================================== scontri diretti, arbitro, lega
def h2h_features(m: pd.DataFrame, n_last: int = 6) -> pd.DataFrame:
    hist = defaultdict(lambda: deque(maxlen=n_last))
    rows = []
    for _, day in m.groupby("data", sort=True):
        for r in day.itertuples():
            past = hist[(r.paese, frozenset((r.squadra_casa, r.squadra_trasf)))]
            row = {"match_id": r.match_id, "h2h_partite": len(past)}
            if past:
                gd = [(hg - ag) if h == r.squadra_casa else (ag - hg) for h, a, hg, ag in past]
                same = [(hg - ag) for h, a, hg, ag in past if h == r.squadra_casa]
                row.update({"h2h_diff_gol_media_casa": float(np.mean(gd)),
                            "h2h_media_punti_casa": float(np.mean([3 if x > 0 else (1 if x == 0 else 0)
                                                                   for x in gd])),
                            "h2h_gol_totali_media": float(np.mean([hg + ag for _, _, hg, ag in past])),
                            "h2h_diff_gol_media_stesso_campo": float(np.mean(same)) if same else np.nan})
            rows.append(row)
        for r in day.itertuples():
            hist[(r.paese, frozenset((r.squadra_casa, r.squadra_trasf)))].append(
                (r.squadra_casa, r.squadra_trasf, r.target_gol_casa, r.target_gol_trasf))
    return pd.DataFrame(rows)


def referee_features(m: pd.DataFrame, k: float = 10.0) -> pd.DataFrame:
    """Tendenze dell'arbitro nelle sue partite PRECEDENTI, regolarizzate verso la media del paese (peso k partite)."""
    keys = ("gialli", "rossi", "falli", "gol", "vitt_casa", "pareggi", "diff_gialli_casa_trasf")
    ref = defaultdict(lambda: defaultdict(float))
    country = defaultdict(lambda: defaultdict(float))
    rows = []
    for _, day in m.groupby("data", sort=True):
        todo = []
        for r in day.itertuples():
            row = {"match_id": r.match_id}
            name = r.arbitro if isinstance(r.arbitro, str) and r.arbitro.strip() else None
            if name:
                st, cs = ref[(r.paese, name)], country[r.paese]
                row["arbitro_partite_precedenti"] = st["n"]
                for kk in keys:
                    if not cs["n_" + kk]:
                        continue
                    cm = cs[kk] / cs["n_" + kk]
                    row[f"arbitro_{kk}_media"] = (st[kk] + k * cm) / (st["n_" + kk] + k)
                    row[f"arbitro_{kk}_vs_media_paese"] = row[f"arbitro_{kk}_media"] - cm
            rows.append(row)
            todo.append((r, name))
        for r, name in todo:
            if not name:
                continue
            obs = {"gol": r.target_gol_casa + r.target_gol_trasf,
                   "vitt_casa": float(r.target_gol_casa > r.target_gol_trasf),
                   "pareggi": float(r.target_gol_casa == r.target_gol_trasf)}
            if not (np.isnan(r.post_casa_gialli) or np.isnan(r.post_trasf_gialli)):
                obs["gialli"] = r.post_casa_gialli + r.post_trasf_gialli
                obs["diff_gialli_casa_trasf"] = r.post_casa_gialli - r.post_trasf_gialli
            if not (np.isnan(r.post_casa_rossi) or np.isnan(r.post_trasf_rossi)):
                obs["rossi"] = r.post_casa_rossi + r.post_trasf_rossi
            if not (np.isnan(r.post_casa_falli) or np.isnan(r.post_trasf_falli)):
                obs["falli"] = r.post_casa_falli + r.post_trasf_falli
            for store in (ref[(r.paese, name)], country[r.paese]):
                store["n"] += 1
                for kk, v in obs.items():
                    store[kk] += v
                    store["n_" + kk] += 1
    rename = {"arbitro_vitt_casa_media": "arbitro_perc_vittorie_casa", "arbitro_pareggi_media": "arbitro_perc_pareggi",
              "arbitro_vitt_casa_vs_media_paese": "arbitro_perc_vittorie_casa_vs_media_paese",
              "arbitro_pareggi_vs_media_paese": "arbitro_perc_pareggi_vs_media_paese"}
    return pd.DataFrame(rows).rename(columns=rename)


def league_features(m: pd.DataFrame) -> pd.DataFrame:
    """Livello medio del campionato negli ultimi 365 giorni (esclusi i giorni della partita e successivi)."""
    d = m[["match_id", "lega", "data"]].copy()
    d["vc"] = (m["target_gol_casa"] > m["target_gol_trasf"]).astype(float)
    d["pa"] = (m["target_gol_casa"] == m["target_gol_trasf"]).astype(float)
    d["gt"] = m["target_gol_casa"] + m["target_gol_trasf"]
    d["dg"] = m["target_gol_casa"] - m["target_gol_trasf"]
    d["ov"] = (d["gt"] > 2.5).astype(float)
    d["n"] = 1.0
    daily = d.groupby(["lega", "data"])[["vc", "pa", "gt", "dg", "ov", "n"]].sum().reset_index()
    res = []
    for lg, g in daily.groupby("lega"):
        g = g.set_index("data").sort_index()
        r = g[["vc", "pa", "gt", "dg", "ov", "n"]].rolling("365D", closed="left").sum()
        r["lega"] = lg
        res.append(r.reset_index())
    r = pd.concat(res)
    for c, name in (("vc", "lega_perc_vittorie_casa"), ("pa", "lega_perc_pareggi"), ("gt", "lega_media_gol"),
                    ("dg", "lega_vantaggio_casa_gol"), ("ov", "lega_perc_over25")):
        r[name] = r[c] / r["n"]
    r["lega_partite_ultimo_anno"] = r["n"]
    cols = [c for c in r.columns if c.startswith("lega_")]
    out = d[["match_id", "lega", "data"]].merge(r[["lega", "data"] + cols], on=["lega", "data"], how="left")
    return out.drop(columns=["lega", "data"])


# =========================================================================== geografia
def geo_features(m: pd.DataFrame) -> pd.DataFrame:
    path = os.path.join(OUT, "squadre_coordinate.csv")
    if not os.path.exists(path):
        print("[avviso] manca ml/data/squadre_coordinate.csv (python3 -m ml.geo): niente distanze", file=sys.stderr)
        return pd.DataFrame({"match_id": m["match_id"]})
    g = pd.read_csv(path).dropna(subset=["lat", "lon"])
    pos = {(r.paese, r.squadra): (r.lat, r.lon) for r in g.itertuples()}

    def dist(a, b):
        if a is None or b is None:
            return np.nan
        la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
        h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
        return 2 * 6371 * math.asin(math.sqrt(h))

    km = [dist(pos.get((r.paese, r.squadra_casa)), pos.get((r.paese, r.squadra_trasf))) for r in m.itertuples()]
    out = pd.DataFrame({"match_id": m["match_id"], "geo_distanza_km": km})
    out["geo_derby"] = np.where(out["geo_distanza_km"].notna(), (out["geo_distanza_km"] < 30).astype(float), np.nan)
    return out


# =========================================================================== assemblaggio
DIFF = ["gol_fatti_ult10", "gol_subiti_ult10", "xg_stimati_fatti_ult10", "xg_stimati_subiti_ult10",
        "tiri_porta_fatti_ult10", "tiri_porta_subiti_ult10", "punti_ult10", "punti_esp", "gol_fatti_esp",
        "gol_subiti_esp", "xg_stimati_fatti_esp", "xg_stimati_subiti_esp", "punti_stagione", "posizione_relativa",
        "media_punti_classifica", "media_punti_stagione_prec", "giorni_riposo", "fortuna_attacco_ult20",
        "fortuna_difesa_ult20", "angoli_fatti_ult10"]
FEATURE_PREFIXES = ("casa_", "trasf_", "diff_", "h2h_", "arbitro_", "lega_", "cal_", "geo_")


def feature_columns(ds: pd.DataFrame) -> list[str]:
    return [c for c in ds.columns if c.startswith(FEATURE_PREFIXES)] + ["livello_lega"]


def build() -> pd.DataFrame:
    print("lettura file...")
    m = base_table(load_raw())
    print(f"partite: {len(m)}")
    xa, xb = xg_coefficients(m)
    print(f"xG stimati = {xa:.3f}·tiri in porta + {xb:.3f}·tiri fuori")
    tl = team_long(m, xa, xb)
    print("forma squadre...")
    f = form_features(tl)
    fc = f[f["in_casa"] == 1].drop(columns=["in_casa", "squadra"]).set_index("match_id").add_prefix("casa_")
    ft = f[f["in_casa"] == 0].drop(columns=["in_casa", "squadra"]).set_index("match_id").add_prefix("trasf_")
    print("classifiche...")
    st = standings(m)
    print("scontri diretti, arbitri, lega, geografia...")
    ds = m.set_index("match_id").join(fc).join(ft)
    for p in (st, h2h_features(m), referee_features(m), league_features(m), geo_features(m)):
        ds = ds.join(p.set_index("match_id"))
    ds = ds.reset_index()
    diff = {f"diff_{c}": ds[f"casa_{c}"] - ds[f"trasf_{c}"] for c in DIFF if f"casa_{c}" in ds and f"trasf_{c}" in ds}
    ds = pd.concat([ds, pd.DataFrame(diff)], axis=1)
    ds["cal_giorno_settimana"] = ds["data"].dt.dayofweek
    ds["cal_mese"] = ds["data"].dt.month
    ds["cal_ora_inizio"] = pd.to_numeric(ds["ora"].astype(str).str.slice(0, 2), errors="coerce")
    tot = ds.groupby(["lega", "stagione"])["casa_partite_giocate"].transform("max") + 1
    ds["cal_frazione_stagione"] = ((ds["casa_partite_giocate"] + ds["trasf_partite_giocate"]) / 2) / tot
    ds = ds.sort_values(["data", "lega", "match_id"]).reset_index(drop=True)
    ds.attrs["xg_coef"] = (xa, xb)
    return ds


DESCR = [  # (prefisso o nome, descrizione) per il dizionario
    ("match_id", "identificativo partita: lega_stagione_data_casa_trasferta"),
    ("lega", "codice campionato football-data (E0 Premier, I1 Serie A, ...)"), ("paese", "paese"),
    ("livello_lega", "1 = massima serie, 2 = seconda serie, ..."), ("stagione", "es. 2324 = 2023/24"),
    ("data", "data della partita"), ("ora", "ora di inizio UK (dal 2019/20)"),
    ("arbitro", "nome arbitro (solo Inghilterra e Scozia)"),
    ("target_", "RISULTATO della partita (da prevedere): gol casa/trasferta, primo tempo, esito H/D/A, over 2,5"),
    ("post_", "statistiche DELLA partita (tiri, tiri in porta, angoli, falli, cartellini): NON usare come feature"),
    ("mkt_", "mercato senza margine (power): pin = Pinnacle, bfe = Betfair Exchange, media = media bookmaker, "
             "b365 = bet365; ap = apertura, ch = chiusura. SOLO valutazione, MAI feature"),
    ("_ult5 / _ult10 / _ult20", "media sulle ultime 5 / 10 / 20 partite precedenti (anche stagioni precedenti e "
                                "altre divisioni)"),
    ("_esp", "media esponenziale delle partite precedenti (peso dimezzato ogni 8 partite)"),
    ("_stessoruolo_ult10", "media delle ultime 10 partite giocate nello stesso ruolo (casa per chi gioca in casa)"),
    ("_stagione", "media nella stagione in corso, partite precedenti"),
    ("xg_stimati", "gol attesi stimati dai tiri: a·tiri in porta + b·tiri fuori (coefficienti dal 2012-15)"),
    ("fortuna_attacco", "gol fatti meno xG stimati (positivo = ha segnato più del previsto: tende a calare)"),
    ("fortuna_difesa", "gol subiti meno xG stimati subiti (positivo = ha subito più del previsto)"),
    ("precisione_tiro", "tiri in porta / tiri"), ("conversione_tiri_porta", "gol / tiri in porta"),
    ("parate_avversari", "1 - gol subiti / tiri in porta subiti (rendimento del portiere)"),
    ("senza_subire", "quota di partite senza subire gol"), ("over25", "quota di partite con più di 2,5 gol"),
    ("giorni_riposo", "giorni dalla partita di campionato precedente (max 60)"),
    ("partite_ult14g / partite_ult30g", "partite di campionato negli ultimi 14 / 30 giorni"),
    ("posizione", "posizione in classifica prima della partita (relativa: 0 primo, 1 ultimo)"),
    ("punti_dal_primo", "punti di distacco dalla capolista"),
    ("punti_dalla_zona_obiettivo", "punti di distacco dall'ultimo posto 'obiettivo' (Europa o promozione)"),
    ("punti_sopra_retrocessione", "punti di vantaggio sul primo posto in zona retrocessione (negativo = dentro)"),
    ("lotta_titolo", "1 se il primo posto è ancora matematicamente raggiungibile"),
    ("lotta_obiettivo", "1 se la zona obiettivo è ancora raggiungibile (e la squadra non c'è già)"),
    ("rischio_retrocessione", "1 se è a 3 punti o meno dalla zona retrocessione"),
    ("nulla_in_palio", "1 se non può più raggiungere l'obiettivo né retrocedere"),
    ("_stagione_prec", "stagione precedente: livello della lega, posizione relativa finale, punti medi"),
    ("neopromossa / retrocessa", "1 se la stagione precedente giocava in una divisione inferiore / superiore"),
    ("assente_stagione_prec", "1 se la stagione precedente non era in nessun campionato dei dati"),
    ("partite_totali_nei_dati", "partite precedenti della squadra nei dati"),
    ("diff_", "valore casa meno valore trasferta"),
    ("h2h_", "ultimi 6 scontri diretti (qualsiasi campo), dal punto di vista della squadra di casa"),
    ("arbitro_", "medie dell'arbitro nelle partite precedenti, regolarizzate verso la media del paese "
                 "(10 partite di peso); _vs_media_paese = differenza dalla media"),
    ("lega_", "valori medi del campionato negli ultimi 365 giorni"),
    ("cal_", "calendario: giorno della settimana (0 = lunedì), mese, ora di inizio, frazione di stagione"),
    ("geo_", "distanza in km tra le città delle due squadre; derby = meno di 30 km"),
]


def write_dictionary(ds: pd.DataFrame, path: str) -> None:
    xa, xb = ds.attrs["xg_coef"]
    lines = ["# Dizionario del dataset", "",
             f"{len(ds)} partite, {ds.shape[1]} colonne, {ds['data'].min():%d/%m/%Y} → {ds['data'].max():%d/%m/%Y}.",
             f"xG stimati = {xa:.3f} × tiri in porta + {xb:.3f} × tiri fuori.", "", "## Regole", "",
             "- Feature = colonne `casa_*`, `trasf_*`, `diff_*`, `h2h_*`, `arbitro_*`, `lega_*`, `cal_*`, `geo_*`, "
             "più `livello_lega` (e `lega`/`paese` come categorie).",
             "- Mai come feature: `target_*` (risultato), `post_*` (statistiche della partita), `mkt_*` (mercato).",
             "- Tutte le feature usano solo partite precedenti (nessuna informazione dal futuro).", "",
             "## Significato dei gruppi e dei suffissi", ""]
    lines += [f"- `{k}`: {v}" for k, v in DESCR]
    lines += ["", "## Colonne (copertura = quota di righe non vuote)", "", "| colonna | copertura |", "|---|---|"]
    lines += [f"| `{c}` | {ds[c].notna().mean():.0%} |" for c in ds.columns]
    with open(path, "w") as fh:
        fh.write("\n".join(lines) + "\n")


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    ds = build()
    path = os.path.join(OUT, "dataset.parquet")
    ds.to_parquet(path + ".tmp", index=False)
    os.replace(path + ".tmp", path)   # scrittura atomica: chi legge in parallelo non vede file a metà
    write_dictionary(ds, os.path.join(OUT, "DIZIONARIO.md"))
    print(f"scritto {path}: {len(ds)} partite, {ds.shape[1]} colonne, {len(feature_columns(ds))} feature")


if __name__ == "__main__":
    main()

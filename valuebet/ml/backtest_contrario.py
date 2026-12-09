"""Backtest dell'ipotesi "quando Pinnacle va contro il modello, Pinnacle sa qualcosa che il modello non sa".

Due modi di sfruttarla, sempre con le regole del motore (ml/backtest_modelli.py) e quote dei bookmaker soft:

- X(x) "disaccordo": scommessa del motore (EV >= 1% contro Pinnacle di apertura senza margine) solo sugli esiti
  dove Pinnacle dà almeno x punti percentuali in più del modello (Pinnacle − modello >= x).
- N(λ) "estrapolazione": probabilità = Pinnacle + λ · (Pinnacle − modello), cioè ci si sposta OLTRE Pinnacle nella
  direzione opposta al modello (equivale a una fusione con peso negativo sul modello); poi EV >= 1%.

Protocollo: i parametri (x, λ) si scelgono solo su 2016/17–2017/18 (massimo ROI a puntata fissa con un minimo di
scommesse) e si verificano su 2018/19–2026/27; si riportano comunque tutti i valori della griglia, per vedere se
l'effetto cresce con l'intensità del disaccordo (come dovrebbe, se l'ipotesi è vera).

Uso (da valuebet/):  OMP_NUM_THREADS=1 python3 -m ml.backtest_contrario [--modello stack_v2]
"""
from __future__ import annotations

import argparse
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ml import backtest_conferma as BC  # noqa: E402
from ml import backtest_modelli as B  # noqa: E402

TUNE, TEST, ALL = B.TUNE, B.TEST, B.SEASONS
XS = [0.0, 0.01, 0.02, 0.03, 0.05]
LAMS = [0.05, 0.1, 0.2, 0.3, 0.5]
MIN_BETS = {"adm": 150, "ampio": 300}  # minimo di scommesse in taratura per poter scegliere un parametro
COUNTRY = {"E": "Inghilterra", "D": "Germania", "I": "Italia", "F": "Francia", "N": "Olanda",
           "B": "Belgio", "P": "Portogallo", "T": "Turchia", "G": "Grecia"}


def country(lg: str) -> str:
    return "Spagna" if lg.startswith("SP") else "Scozia" if lg.startswith("SC") else COUNTRY.get(lg[0], lg)


def run(T, mod, profile, seasons, cfg, kind, par):
    """kind: 'P' (nessun filtro), 'X' (disaccordo >= par), 'K' (accordo: modello >= Pinnacle), 'N' (λ = par)."""
    T = T[T["season"].isin(seasons)].copy()
    P = T[[f"pm_{i}" for i in range(3)]].to_numpy()
    M = T[[f"m_{mod}_{i}" for i in range(3)]].to_numpy()
    PR = T[[f"pr_{profile}_{i}" for i in range(3)]].to_numpy(dtype=float)
    if kind == "X":
        PR = np.where(P - M >= par - 1e-12, PR, np.nan) if par > 0 else np.where(M < P, PR, np.nan)
    elif kind == "K":
        PR = np.where(M >= P, PR, np.nan)
    for i in range(3):
        T[f"pr_{profile}_{i}"] = PR[:, i]
    if kind == "N":
        A = np.clip(P + par * (P - M), 1e-4, 0.9999)
        A = A / np.nansum(A, axis=1, keepdims=True)
        for i in range(3):
            T[f"m_anti_{i}"] = A[:, i]
        s = B.strat("N", "anti", None, "lin", 1.0, 0.01)
    else:
        s = B.strat(kind, mod, None, None, 0.0, 0.01)
    b = B.select(T, s, profile)
    if kind == "N":  # per le analisi: probabilità del modello vero (approssimata invertendo la trasformazione)
        b["p_model"] = b["p_market"] - (b["p_final"] - b["p_market"]) / par
    b, kinfo = B.kelly_sim(b, cfg)
    return b, B.metrics(b, kinfo)


def row(name, m):
    if m["n"] == 0:
        return [name, 0] + ["–"] * 6
    return [name, m["n"], B.pct(m["clv"]), B.pct(m["roi_flat"], 1), B.pct(m["se_roi"], 1, sign=False),
            B.num(m["pnl_flat"]), B.pct(m.get("roi_kelly"), 1), B.num(m.get("final_bank"), 0) + " €"]


HDR = ["strategia", "scommesse", "CLV medio", "ROI flat", "± ES", "P/L flat (u)", "ROI Kelly", "conto finale"]


def label(kind, par):
    return {"P": "P · solo distanza da Pinnacle", "K": "K · solo dove il modello concorda",
            "X": f"X · Pinnacle − modello ≥ {par * 100:.0f} pp" if par else "X · Pinnacle > modello",
            "N": f"N · Pinnacle + {par}·(Pinnacle − modello)"}[kind]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--modello", default="stack_v2")
    ap.add_argument("--cache", default=B.DEFAULT_CACHE)
    ap.add_argument("--boot", type=int, default=2000)
    ap.add_argument("--out", default=os.path.join(ROOT, "ml", "backtest_report", "tabelle_contrario.md"))
    a = ap.parse_args(argv)
    mod = a.modello
    profiles = {p: B.profile_config(p) for p in ("adm", "ampio")}
    T, _ = B.build_all(a.cache, profiles)
    T = B.add_extra_models(T, [mod])
    T = T[T[f"m_{mod}_0"].notna()].reset_index(drop=True)
    grid = [("P", None), ("K", None)] + [("X", x) for x in XS] + [("N", lam) for lam in LAMS]
    TU, VE = "taratura 2016/17–2017/18", "verifica 2018/19–2026/27"
    L = [f"# Backtest: quando Pinnacle va contro il modello ({mod})", "",
         "Tabelle generate da `ml/backtest_contrario.py`. ROI flat = profitto medio per scommessa da 1 unità; "
         "Kelly = conto da 10.000 € (Kelly 1/4, max 2%). Parametri scelti solo su 2016/17–2017/18.", ""]
    for p in ("adm", "ampio"):
        cfg = profiles[p]
        L += [f"## Portafoglio {p} ({', '.join(cfg.bettable)})", ""]
        res = {}
        for per, seas in ((TU, TUNE), (VE, TEST)):
            rows = []
            for kind, par in grid:
                b, m = run(T, mod, p, seas, cfg, kind, par)
                res[(per, kind, par)] = (b, m)
                rows.append(row(label(kind, par), m))
            L += [f"### {p}: {per} (tutta la griglia)", ""] + B.table(HDR, rows) + [""]
        # scelta dei parametri sulla sola taratura
        chosen = {}
        for fam in ("X", "N"):
            ok = [(res[(TU, k, par)][1]["roi_flat"], par) for k, par in grid
                  if k == fam and res[(TU, k, par)][1]["n"] >= MIN_BETS[p]]
            chosen[fam] = max(ok)[1] if ok else None
        rows = []
        for kind, par in [("P", None), ("K", None), ("X", chosen["X"]), ("N", chosen["N"])]:
            if kind in ("X", "N") and par is None:
                continue
            mt, mv = res[(TU, kind, par)][1], res[(VE, kind, par)][1]
            rows.append([label(kind, par), mt["n"], B.pct(mt["roi_flat"], 1), mv["n"], B.pct(mv["clv"]),
                         B.pct(mv["roi_flat"], 1), B.pct(mv["se_roi"], 1, sign=False),
                         B.num(mv.get("final_bank"), 0) + " €"])
        L += [f"### {p}: parametri scelti sulla taratura e loro verifica", ""]
        L += B.table(["strategia", "tar.: n", "tar.: ROI", "ver.: n", "ver.: CLV", "ver.: ROI", "ver.: ± ES",
                      "ver.: conto finale"], rows) + [""]
        bP, bX, bK = res[(VE, "P", None)][0], res[(VE, "X", 0.0)][0], res[(VE, "K", None)][0]
        # bootstrap: X(0) − P e X(0) − K
        for lab, b2 in (("P", bP), ("K", bK)):
            bs = BC.block_bootstrap(b2, bX, a.boot)
            L += [f"### {p}: differenza X (Pinnacle > modello) − {lab}, bootstrap a blocchi (verifica)", ""]
            L += B.table(["misura", "media", "IC 95%", "P(X meglio)"],
                         [["ROI flat", B.pct(bs["roi"][0], 1), f"[{B.pct(bs['roi'][1], 1)}; {B.pct(bs['roi'][2], 1)}]",
                           B.pct(bs["roi"][3], 0, sign=False)],
                          ["P/L flat (u)", B.num(bs["pl"][0]), f"[{B.num(bs['pl'][1])}; {B.num(bs['pl'][2])}]",
                           B.pct(bs["pl"][3], 0, sign=False)]]) + [""]
        # per stagione
        show = list(dict.fromkeys([("P", None), ("K", None), ("X", 0.0)]
                                  + [(f, chosen[f]) for f in ("X", "N") if chosen[f] is not None]))
        hdr = ["strategia"] + [f"{s[:2]}/{s[2:]}" for s in ALL] + ["verifica: stagioni > 0"]
        rows = []
        for kind, par in show:
            b = pd.concat([res[(TU, kind, par)][0], res[(VE, kind, par)][0]])
            vals = [b.loc[b["season"] == s, "pnl_flat"].mean() for s in ALL]
            pos = sum(v > 0 for v, s in zip(vals, ALL) if s in TEST)
            rows.append([label(kind, par)] + [f"{B.pct(v, 0)} ({int((b['season'] == s).sum())})" for v, s in zip(vals, ALL)]
                        + [f"{pos}/{len(TEST)}"])
        L += [f"### {p}: ROI flat per stagione (tra parentesi le scommesse; 16/17 e 17/18 = taratura)", ""]
        L += B.table(hdr, rows) + [""]
        # confondimento: a parità di fascia di quota e di esito, X(0) contro K
        rows = []
        groups = (("quota < 2,0", lambda b: b["odds"] < 2),
                  ("quota 2,0–3,5", lambda b: (b["odds"] >= 2) & (b["odds"] < 3.5)),
                  ("quota ≥ 3,5", lambda b: b["odds"] >= 3.5),
                  ("1X2: casa", lambda b: (b["market"] == "1X2") & (b["sel"] == 0)),
                  ("1X2: pareggio", lambda b: (b["market"] == "1X2") & (b["sel"] == 1)),
                  ("1X2: trasferta", lambda b: (b["market"] == "1X2") & (b["sel"] == 2)),
                  ("over/under 2,5", lambda b: b["market"] == "OU25"))
        for lab, f in groups:
            mx, mk = B.metrics(bX[f(bX)].reset_index(drop=True)), B.metrics(bK[f(bK)].reset_index(drop=True))
            rows.append([lab, mx["n"], B.pct(mx.get("roi_flat"), 1), B.pct(mx.get("se_roi"), 1, sign=False),
                         mk["n"], B.pct(mk.get("roi_flat"), 1), B.pct(mk.get("se_roi"), 1, sign=False)])
        L += [f"### {p}: X (Pinnacle > modello) contro K (modello concorda) a parità di quota e di esito (verifica)", ""]
        L += B.table(["gruppo", "X: n", "X: ROI", "X: ± ES", "K: n", "K: ROI", "K: ± ES"], rows) + [""]
        # per paese
        rows = []
        for c, g in bX.assign(paese=bX["league"].map(country)).groupby("paese"):
            m = B.metrics(g.reset_index(drop=True))
            rows.append([c, m["n"], B.pct(m["clv"]), B.pct(m["roi_flat"], 1), B.pct(m["se_roi"], 1, sign=False)])
        pos = sum(r[3].startswith("+") for r in rows)
        L += [f"### {p}: X (Pinnacle > modello) per paese (verifica): ROI positivo in {pos}/{len(rows)} paesi", ""]
        L += B.table(["paese", "scommesse", "CLV medio", "ROI flat", "± ES"], rows) + [""]
        # chi aveva ragione: probabilità medie sull'esito scommesso
        rows = []
        for lab, b in (("X · Pinnacle > modello", bX), ("K · modello concorda", bK), ("P · tutte", bP)):
            c = b.dropna(subset=["clv"])
            pclose = (c["clv"] + 1) / c["odds"]
            rows.append([lab, len(c), B.pct(c["p_model"].mean(), 2, sign=False),
                         B.pct(c["p_market"].mean(), 2, sign=False), B.pct(pclose.mean(), 2, sign=False),
                         B.pct(c["won"].mean(), 2, sign=False), B.pct(c["won"].mean() - c["p_market"].mean(), 2),
                         B.pct(c["won"].mean() - pclose.mean(), 2)])
        L += [f"### {p}: chi aveva ragione? probabilità medie sull'esito scommesso (verifica)", "",
              "Se Pinnacle sa qualcosa, la frequenza osservata deve essere vicina (o superiore) alla probabilità di "
              "apertura di Pinnacle e lontana da quella del modello.", ""]
        L += B.table(["gruppo", "scommesse", "modello", "Pinnacle apertura", "Pinnacle chiusura",
                      "frequenza osservata", "osservata − apertura", "osservata − chiusura"], rows) + [""]
    with open(a.out, "w") as f:
        f.write("\n".join(L) + "\n")
    B.log(f"scritto {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

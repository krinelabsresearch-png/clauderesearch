"""Backtest: "solo distanza da Pinnacle" contro "distanza da Pinnacle + conferma del modello (stacking v2)".

Domanda: scommettere quando la quota del bookmaker supera la probabilità Pinnacle di apertura senza margine
(EV >= 1%) dà gli stessi risultati che farlo solo quando anche il modello combinato v2 è d'accordo?

Stesse regole del motore e stesso universo di partite di ml/backtest_modelli.py (cache condivisa): riferimento
sharp senza margine, quote 1,30-7,00, al massimo una scommessa per partita e mercato, Kelly 1/4 con i limiti di
config.toml, blocchi lun-mer / gio-dom, conto continuo da 10.000 €.

Le varianti di conferma sono fissate a priori (nessuna taratura): sono tutte riportate, così si vede se il
risultato dipende dalla variante scelta. Il modello stack_v2 ha previsioni fuori campione dal 2016/17.

Uso (da valuebet/):  OMP_NUM_THREADS=1 python3 -m ml.backtest_conferma [--modello stack_v2] [--boot 2000]
"""
from __future__ import annotations

import argparse
import math
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ml import backtest_modelli as B  # noqa: E402

ALL = B.SEASONS            # 1617-2627: tutte fuori campione per lo stacking (pesi stimati solo sul passato)
TEST = B.TEST              # 1819-2627: periodo di verifica del protocollo v2


def strategies() -> list[dict]:
    """conf: None = nessuna conferma (solo Pinnacle); accordo / ev_modello / fusione / contrario."""
    return [
        dict(nome="P · solo distanza da Pinnacle", conf=None),
        dict(nome="K1 · conferma: modello ≥ Pinnacle sull'esito", conf="accordo", x=0.0),
        dict(nome="K2 · conferma forte: modello ≥ Pinnacle + 1 pp", conf="accordo", x=0.01),
        dict(nome="K3 · conferma molto forte: modello ≥ Pinnacle + 2 pp", conf="accordo", x=0.02),
        dict(nome="K4 · doppio valore: EV ≥ 1% anche col modello", conf="ev_modello", x=0.01),
        dict(nome="F1 · probabilità 95% Pinnacle + 5% modello", conf="fusione", w=0.05),
        dict(nome="F2 · probabilità 90% Pinnacle + 10% modello", conf="fusione", w=0.10),
        dict(nome="X · controllo: solo scommesse dove il modello NON concorda", conf="contrario"),
    ]


def run_strategy(T: pd.DataFrame, st: dict, mod: str, profile: str, seasons: list[str], cfg):
    """Applica la conferma oscurando le quote degli esiti non confermati (come il filtro del motore: si sceglie
    l'esito con EV più alto tra quelli confermati), poi le regole e il Kelly del backtest comune."""
    T = T[T["season"].isin(seasons)].copy()
    P = T[[f"pm_{i}" for i in range(3)]].to_numpy()
    M = T[[f"m_{mod}_{i}" for i in range(3)]].to_numpy()
    PR = T[[f"pr_{profile}_{i}" for i in range(3)]].to_numpy(dtype=float)
    keep = np.ones_like(PR, dtype=bool)
    if st["conf"] == "accordo":
        keep = (M - P >= st["x"]) if st["x"] > 0 else (M >= P)
    elif st["conf"] == "ev_modello":
        keep = M * PR - 1 >= st["x"]
    elif st["conf"] == "contrario":
        keep = M < P
    PR = np.where(keep, PR, np.nan)
    for i in range(3):
        T[f"pr_{profile}_{i}"] = PR[:, i]
    fus = "lin" if st["conf"] == "fusione" else None
    s = B.strat(st["nome"], mod, None, fus, st.get("w", 0.0), 0.01)
    b = B.select(T, s, profile)
    b, kinfo = B.kelly_sim(b, cfg)
    return b, B.metrics(b, kinfo)


def block_bootstrap(bp: pd.DataFrame, bk: pd.DataFrame, reps: int, seed: int = 1) -> dict:
    """Differenza K − P ricampionando i blocchi (lun-mer / gio-dom) con reinserimento: tiene conto della
    correlazione tra scommesse dello stesso blocco e del fatto che le due strategie condividono le partite."""
    blocks = np.array(sorted(set(bp["block"]) | set(bk["block"])))
    agg = lambda b, col: (b.dropna(subset=[col]).groupby("block")[col].agg(["sum", "count"])  # noqa: E731
                          .reindex(blocks, fill_value=0))
    gp, gk, cp, ck = agg(bp, "pnl_flat"), agg(bk, "pnl_flat"), agg(bp, "clv"), agg(bk, "clv")
    rng = np.random.default_rng(seed)
    ratio = lambda g, i: g["sum"].values[i].sum() / max(g["count"].values[i].sum(), 1)  # noqa: E731
    d_roi, d_pl, d_clv = [], [], []
    for _ in range(reps):
        i = rng.integers(0, len(blocks), len(blocks))
        d_roi.append(ratio(gk, i) - ratio(gp, i))
        d_pl.append(gk["sum"].values[i].sum() - gp["sum"].values[i].sum())
        d_clv.append(ratio(ck, i) - ratio(cp, i))
    q = lambda a: (np.mean(a), np.percentile(a, 2.5), np.percentile(a, 97.5), np.mean(np.array(a) > 0))  # noqa: E731
    return {"roi": q(d_roi), "pl": q(d_pl), "clv": q(d_clv)}


def split_metrics(df: pd.DataFrame) -> dict:
    m = B.metrics(df.reset_index(drop=True))
    m["se_roi_cl"] = B.cluster_se(df["pnl_flat"].to_numpy(), df["block"].to_numpy()) if m["n"] > 1 else float("nan")
    return m


def fmt_row(name, m):
    if m["n"] == 0:
        return [name, 0] + ["–"] * 9
    return [name, m["n"], B.pct(m["clv"]), B.num(m["z_clv"], 1), B.pct(m["roi_flat"], 1),
            B.pct(m["se_roi"], 1, sign=False), B.num(m["pnl_flat"]), B.num(m["dd_flat"]),
            B.pct(m.get("roi_kelly"), 1), B.num(m.get("final_bank"), 0) + " €", B.pct(m.get("max_dd"), 1, sign=False)]


HDR = ["strategia", "scommesse", "CLV medio", "z CLV", "ROI flat", "± ES", "P/L flat (u)", "maxDD flat (u)",
       "ROI Kelly", "conto finale", "maxDD Kelly"]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--modello", default="stack_v2")
    ap.add_argument("--cache", default=B.DEFAULT_CACHE)
    ap.add_argument("--boot", type=int, default=2000)
    ap.add_argument("--out", default=os.path.join(ROOT, "ml", "backtest_report", "tabelle_conferma.md"))
    a = ap.parse_args(argv)
    mod = a.modello
    profiles = {p: B.profile_config(p) for p in ("adm", "ampio")}
    T, _ = B.build_all(a.cache, profiles)
    T = B.add_extra_models(T, [mod])
    T = T[T[f"m_{mod}_0"].notna()].reset_index(drop=True)  # universo: partite con previsione del modello
    B.log(f"righe mercato con previsione {mod}: {len(T)}")
    L = [f"# Backtest: solo Pinnacle contro Pinnacle + conferma di {mod}", "",
         "Tabelle generate da `ml/backtest_conferma.py`. ROI flat = profitto medio per scommessa da 1 unità; "
         "± ES = errore standard semplice; Kelly = conto continuo da 10.000 € (Kelly 1/4, max 2% a scommessa).", ""]
    names = [st["nome"] for st in strategies()]
    plots = {}
    for p in ("adm", "ampio"):
        cfg = profiles[p]
        L += [f"## Portafoglio {p} ({', '.join(cfg.bettable)})", ""]
        res = {}
        for per_name, seas in (("verifica 2018/19–2026/27", TEST), ("tutto 2016/17–2026/27", ALL)):
            rows = []
            for st in strategies():
                b, m = run_strategy(T, st, mod, p, seas, cfg)
                res[(per_name, st["nome"])] = (b, m)
                rows.append(fmt_row(st["nome"], m))
            L += [f"### {p}: {per_name}", ""] + B.table(HDR, rows) + [""]
        per = "verifica 2018/19–2026/27"
        bP, bK = res[(per, names[0])][0], res[(per, names[1])][0]
        plots[p] = (bP, bK)
        # 1) scomposizione: le scommesse di P confermate e non confermate dal modello
        conf = (bP["p_model"] >= bP["p_market"]).to_numpy()
        mc, mn = split_metrics(bP[conf]), split_metrics(bP[~conf])
        d, se = mc["roi_flat"] - mn["roi_flat"], math.sqrt(mc["se_roi_cl"] ** 2 + mn["se_roi_cl"] ** 2)
        dc, sec = mc["clv"] - mn["clv"], math.sqrt(mc["se_clv"] ** 2 + mn["se_clv"] ** 2)
        L += [f"### {p}: le scommesse di P divise in confermate / non confermate dal modello (verifica)", ""]
        L += B.table(["gruppo", "scommesse", "quota media", "EV medio", "CLV medio", "ROI flat", "± ES (blocchi)"],
                     [[lab, m["n"], B.num(m["odds"], 2), B.pct(m["ev"]), B.pct(m["clv"]), B.pct(m["roi_flat"], 1),
                       B.pct(m["se_roi_cl"], 1, sign=False)] for lab, m in (("confermate", mc), ("non confermate", mn))])
        L += ["", f"Differenza confermate − non confermate: ROI {B.pct(d, 1)} (z = {B.num(d / se, 1)}), "
                  f"CLV {B.pct(dc)} (z = {B.num(dc / sec, 1)}).", ""]
        # 2) bootstrap a blocchi della differenza K1 − P
        bs = block_bootstrap(bP, bK, a.boot)
        L += [f"### {p}: differenza K1 − P, bootstrap a blocchi ({a.boot} ricampionamenti, verifica)", ""]
        L += B.table(["misura", "media", "IC 95%", "P(K1 meglio di P)"],
                     [["ROI flat", B.pct(bs["roi"][0], 1), f"[{B.pct(bs['roi'][1], 1)}; {B.pct(bs['roi'][2], 1)}]",
                       B.pct(bs["roi"][3], 0, sign=False)],
                      ["P/L flat (u)", B.num(bs["pl"][0]), f"[{B.num(bs['pl'][1])}; {B.num(bs['pl'][2])}]",
                       B.pct(bs["pl"][3], 0, sign=False)],
                      ["CLV medio", B.pct(bs["clv"][0]), f"[{B.pct(bs['clv'][1])}; {B.pct(bs['clv'][2])}]",
                       B.pct(bs["clv"][3], 0, sign=False)]])
        L.append("")
        # 3) per stagione (P, K1, conferma molto forte, fusione 5%)
        show = [names[0], names[1], names[3], names[5]]
        hdr = ["strategia"] + [f"{s[:2]}/{s[2:]}" for s in ALL]
        for title, fn in (("ROI flat, tra parentesi le scommesse",
                           lambda b, s: f"{B.pct(b.loc[b['season'] == s, 'pnl_flat'].mean(), 0)} "
                                        f"({int((b['season'] == s).sum())})"),
                          ("CLV medio", lambda b, s: B.pct(b.loc[b["season"] == s, "clv"].mean(), 1))):
            rows = [[nm] + [fn(res[("tutto 2016/17–2026/27", nm)][0], s) for s in ALL] for nm in show]
            L += [f"### {p}: per stagione ({title}; tutto il periodo)", ""] + B.table(hdr, rows) + [""]
        # 4) per mercato e per fascia di quota (P vs K1, verifica)
        rows = []
        for nm, b in ((names[0], bP), (names[1], bK)):
            for lab, mask in (("1X2", b["market"] == "1X2"), ("over/under 2,5", b["market"] == "OU25"),
                              ("quota < 2,0", b["odds"] < 2), ("quota 2,0–3,5", (b["odds"] >= 2) & (b["odds"] < 3.5)),
                              ("quota ≥ 3,5", b["odds"] >= 3.5)):
                m = B.metrics(b[mask].reset_index(drop=True))
                rows.append([nm, lab, m["n"], B.pct(m.get("clv")), B.pct(m.get("roi_flat"), 1),
                             B.pct(m.get("se_roi"), 1, sign=False)])
        L += [f"### {p}: per mercato e fascia di quota (verifica)", ""]
        L += B.table(["strategia", "gruppo", "scommesse", "CLV medio", "ROI flat", "± ES"], rows) + [""]
        # 5) per bookmaker (P vs K1, verifica)
        rows = []
        for nm, b in ((names[0], bP), (names[1], bK)):
            for bk, g in b.groupby("book"):
                if len(g) >= 100:
                    m = B.metrics(g.reset_index(drop=True))
                    rows.append([nm, bk, m["n"], B.pct(m["clv"]), B.pct(m["roi_flat"], 1),
                                 B.pct(m["se_roi"], 1, sign=False)])
        L += [f"### {p}: per bookmaker con almeno 100 scommesse (verifica)", ""]
        L += B.table(["strategia", "bookmaker", "scommesse", "CLV medio", "ROI flat", "± ES"], rows) + [""]
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w") as f:
        f.write("\n".join(L) + "\n")
    B.log(f"scritto {a.out}")
    try:  # grafico accessorio: P/L cumulato a puntata fissa, verifica
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), dpi=150)
        for ax, (p, (bP, bK)) in zip(axes, plots.items()):
            for b, lab, col in ((bP, "P · solo distanza da Pinnacle", "#2a6fdb"),
                                (bK, "K1 · con conferma del modello", "#e07b39")):
                b = b.sort_values("block", kind="stable")
                ax.plot(b["block"].to_numpy(), np.cumsum(b["pnl_flat"].to_numpy()), label=lab, color=col, lw=1.6)
            ax.axhline(0, color="#999", lw=0.8)
            ax.set_title(f"Portafoglio {p}: P/L cumulato a puntata fissa (unità), 2018/19–2026/27", fontsize=9)
            ax.spines[["top", "right"]].set_visible(False)
            ax.grid(axis="y", color="#eee")
            ax.legend(frameon=False, fontsize=8)
        fig.tight_layout()
        png = os.path.join(os.path.dirname(a.out), "conferma_pl.png")
        fig.savefig(png)
        B.log(f"scritto {png}")
    except Exception as e:  # noqa: BLE001
        B.log(f"[avviso] grafico non creato: {e}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

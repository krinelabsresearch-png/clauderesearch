"""Valutazione dei modelli del calcio contro i risultati e contro Pinnacle.

Legge tutte le previsioni in ml/preds/*.parquet (formato in ml/PROTOCOLLO.md) e confronta, sulle STESSE partite:
- log-loss 1X2, RPS, Brier, log-loss over 2,5, log-loss del risultato esatto, calibrazione (ECE);
- distanza da Pinnacle (KL dalla chiusura);
- test di combinazione: un "pool log-lineare" p ∝ pin^a · modello^b stimato sulle stagioni precedenti
  (walk-forward) migliora Pinnacle da solo? Se sì il modello contiene informazione che il mercato non ha;
- Diebold-Mariano tra coppie di modelli (differenza media delle log-loss per partita, errore standard per giornata);
- movimento del mercato: la differenza modello − Pinnacle apertura prevede lo spostamento apertura → chiusura?

Uso:  cd valuebet && python3 -m ml.evaluate [--dal 1819] [--modelli a b c] [--out file.md]
      (default: tutte le previsioni in ml/preds, scrive ml/RISULTATI_MODELLI.md)
"""
from __future__ import annotations

import glob
import os
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
DATA = os.path.join(ROOT, "ml", "data")
PREDS = os.path.join(ROOT, "ml", "preds")
OUT = os.path.join(ROOT, "ml", "RISULTATI_MODELLI.md")
G = 7
NAMES = {"motore_dc": "0 · Dixon-Coles del motore (precedente)", "dixon_coles": "A · Dixon-Coles dinamico", "ratings": "B · Rating + logit ordinato",
         "gbm": "C · XGBoost", "gbm_rating": "C+ · XGBoost con rating", "media_abc": "Media A+B+C",
         "pin_ap": "Pinnacle apertura", "pin_ch": "Pinnacle chiusura", "bfe_ch": "Betfair chiusura"}


# ------------------------------------------------------------------------- metriche
def ll(p, y):
    return -np.log(np.clip(p[np.arange(len(p)), y], 1e-12, None))


def rps(p, y):
    o = np.zeros_like(p)
    o[np.arange(len(p)), y] = 1
    return ((np.cumsum(p, 1)[:, :2] - np.cumsum(o, 1)[:, :2]) ** 2).sum(1) / 2


def brier(p, y):
    o = np.zeros_like(p)
    o[np.arange(len(p)), y] = 1
    return ((p - o) ** 2).sum(1)


def ll_bin(p, y):
    p = np.clip(p, 1e-12, 1 - 1e-12)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def ece(p, y, bins=10):
    """Errore di calibrazione medio sulle tre uscite (pesato per numerosità dei gruppi)."""
    err = 0.0
    for j in range(3):
        q = np.clip((p[:, j] * bins).astype(int), 0, bins - 1)
        for b in range(bins):
            s = q == b
            if s.any():
                err += s.sum() * abs(p[s, j].mean() - (y[s] == j).mean())
    return err / (3 * len(p))


def kl(p, q):
    p, q = np.clip(p, 1e-12, None), np.clip(q, 1e-12, None)
    return (p * np.log(p / q)).sum(1)


# ------------------------------------------------------------------------- dati
def load():
    ds = pd.read_parquet(os.path.join(DATA, "dataset.parquet"))
    keep = ["match_id", "data", "stagione", "lega", "paese", "target_gol_casa", "target_gol_trasf", "target_esito",
            "target_over25"] + [c for c in ds.columns if c.startswith("mkt_")]
    ds = ds[keep].copy()
    ds["y"] = ds["target_esito"].map({"H": 0, "D": 1, "A": 2}).to_numpy()
    models = {}
    for f in sorted(glob.glob(os.path.join(PREDS, "*.parquet"))):
        if f.endswith("_importanza.parquet"):
            continue
        models[os.path.basename(f)[:-8]] = pd.read_parquet(f).set_index("match_id")
    return ds, models


def market(ds, tag):
    p = ds[[f"mkt_{tag}_casa", f"mkt_{tag}_pari", f"mkt_{tag}_trasf"]].to_numpy(float)
    ov = ds[f"mkt_{tag}_over25"].to_numpy(float) if f"mkt_{tag}_over25" in ds else np.full(len(ds), np.nan)
    return p, ov


def model_arrays(df: pd.DataFrame, ids):
    d = df.reindex(ids)
    cells = [f"p_s_{h}_{a}" for h in range(G) for a in range(G)]
    sc = d[cells].to_numpy(float) if all(c in d for c in cells) else None
    return d[["p_casa", "p_pari", "p_trasf"]].to_numpy(float), d["p_over25"].to_numpy(float), sc


def score_ll(sc, gh, ga):
    i, j = np.minimum(gh.astype(int), G - 1), np.minimum(ga.astype(int), G - 1)
    return -np.log(np.clip(sc[np.arange(len(sc)), i * G + j], 1e-12, None))


# ------------------------------------------------------------------------- test
def pool(ps, w):
    lp = sum(wi * np.log(np.clip(p, 1e-12, None)) for wi, p in zip(w, ps))
    e = np.exp(lp - lp.max(1, keepdims=True))
    return e / e.sum(1, keepdims=True)


def fit_pool(ps, y):
    res = minimize(lambda w: ll(pool(ps, w), y).mean(), np.ones(len(ps)) / len(ps), method="Nelder-Mead",
                   options={"xatol": 1e-4, "fatol": 1e-7, "maxiter": 2000})
    return res.x


def combination_test(e, ref, mp, seasons):
    """Walk-forward: per ogni stagione dalla terza in poi, pesi stimati sulle stagioni precedenti."""
    y, rows = e["y"].to_numpy(), []
    for k, s in enumerate(seasons[2:], start=2):
        tr = e["stagione"].isin(seasons[:k]).to_numpy()
        te = (e["stagione"] == s).to_numpy()
        w_ref = fit_pool([ref[tr]], y[tr])
        w = fit_pool([ref[tr], mp[tr]], y[tr])
        a = ll(pool([ref[te]], w_ref), y[te])
        b = ll(pool([ref[te], mp[te]], w), y[te])
        rows.append((s, w[0], w[1], b - a))
    d = np.concatenate([r[3] for r in rows])
    return rows, d.mean(), d.std(ddof=1) / np.sqrt(len(d))


def dm_test(la, lb, dates):
    """Differenza media delle log-loss e z; errore standard calcolato sulle somme per giornata (correlazione)."""
    diff = la - lb
    g = pd.Series(diff).groupby(np.asarray(dates)).sum()
    se = g.std(ddof=1) * np.sqrt(len(g)) / len(diff)
    return diff.mean(), diff.mean() / se


def movement(pin_ap, pin_ch, mp):
    """Regressione (chiusura − apertura) ~ (modello − apertura) su probabilità vittoria casa e trasferta."""
    x = np.concatenate([mp[:, 0] - pin_ap[:, 0], mp[:, 2] - pin_ap[:, 2]])
    y = np.concatenate([pin_ch[:, 0] - pin_ap[:, 0], pin_ch[:, 2] - pin_ap[:, 2]])
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    b = (x * y).sum() / (x * x).sum()
    r = y - b * x
    se = np.sqrt((r * r).sum() / (len(x) - 1) / (x * x).sum())
    return b, b / se, np.corrcoef(x, y)[0, 1]


def table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return "\n".join(out + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows])


# ------------------------------------------------------------------------- report
def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--dal", default=None, help="prima stagione valutata, es. 1819 (test del protocollo v2)")
    ap.add_argument("--modelli", nargs="*", default=None, help="sottoinsieme dei file in ml/preds")
    ap.add_argument("--out", default=None, help="file markdown di uscita")
    args = ap.parse_args()
    global OUT
    OUT = args.out or OUT
    ds, models = load()
    if args.dal:
        ds = ds[ds["stagione"] >= args.dal]
    if args.modelli:
        models = {k: v for k, v in models.items() if k in args.modelli}
    if not models:
        print("nessuna previsione in ml/preds/")
        return
    ids = sorted(set.intersection(*[set(m.index) for m in models.values()]) & set(ds["match_id"]))
    base = ["dixon_coles", "ratings", "gbm"]
    if all(b in models for b in base):   # media semplice dei tre modelli
        models["media_abc"] = sum(models[b].loc[ids, models["gbm"].columns] for b in base) / 3
    e = ds[ds["match_id"].isin(ids)].sort_values(["data", "match_id"]).reset_index(drop=True)
    y, mid = e["y"].to_numpy(), e["match_id"].to_numpy()
    gh, ga, yo = e["target_gol_casa"].to_numpy(), e["target_gol_trasf"].to_numpy(), e["target_over25"].to_numpy()
    pin_ap, pin_ap_o = market(e, "pin_ap")
    pin_ch, pin_ch_o = market(e, "pin_ch")
    bfe_ch, _ = market(e, "bfe_ch")
    has_pin = np.isfinite(pin_ch).all(1) & np.isfinite(pin_ap).all(1)
    preds = {k: model_arrays(v, mid) for k, v in models.items()}
    order = [k for k in ["motore_dc", "dixon_coles", "ratings", "gbm", "gbm_rating", "media_abc"] if k in preds]
    order += [k for k in preds if k not in order]
    lines = ["# Risultati dei modelli statistici (calcio)", "",
             f"Partite valutate: {len(e)} (stagioni {e['stagione'].min()}–{e['stagione'].max()}, 22 campionati), "
             f"di cui {has_pin.sum()} con quote Pinnacle di apertura e chiusura.",
             "Tutte le metriche: più basso è meglio. Le previsioni sono walk-forward (mai dati futuri).", ""]

    # 1. confronto generale sulle partite con Pinnacle
    s, rows = has_pin, []
    for k in order:
        p, ov, sc = preds[k]
        rows.append([NAMES.get(k, k), f"{ll(p[s], y[s]).mean():.4f}", f"{rps(p[s], y[s]).mean():.4f}",
                     f"{brier(p[s], y[s]).mean():.4f}", f"{ll_bin(ov[s], yo[s]).mean():.4f}",
                     f"{score_ll(sc[s], gh[s], ga[s]).mean():.4f}" if sc is not None else "–",
                     f"{ece(p[s], y[s]):.4f}", f"{kl(pin_ch[s], p[s]).mean():.4f}"])
    for tag, p, ov in (("pin_ap", pin_ap, pin_ap_o), ("pin_ch", pin_ch, pin_ch_o)):
        ovs = s & np.isfinite(ov)
        rows.append([NAMES[tag], f"{ll(p[s], y[s]).mean():.4f}", f"{rps(p[s], y[s]).mean():.4f}",
                     f"{brier(p[s], y[s]).mean():.4f}", f"{ll_bin(ov[ovs], yo[ovs]).mean():.4f}*", "–",
                     f"{ece(p[s], y[s]):.4f}", f"{kl(pin_ch[s], p[s]).mean():.4f}"])
    br = np.tile(np.bincount(y[s], minlength=3) / s.sum(), (s.sum(), 1))
    rows.append(["Frequenze medie (riferimento)", f"{ll(br, y[s]).mean():.4f}", f"{rps(br, y[s]).mean():.4f}",
                 f"{brier(br, y[s]).mean():.4f}", "–", "–", "–", f"{kl(pin_ch[s], br).mean():.4f}"])
    lines += ["## 1. Confronto generale (partite con Pinnacle)", "",
              table(["modello", "log-loss 1X2", "RPS", "Brier", "log-loss over 2,5", "log-loss risultato esatto",
                     "calibrazione (ECE)", "KL da Pinnacle chiusura"], rows), "",
              "\\* over 2,5 di Pinnacle solo sulle partite dove la quota esiste.", ""]

    # 2. per stagione
    rows = []
    for st in sorted(e["stagione"].unique()):
        m = (e["stagione"] == st).to_numpy()
        mp, mb = m & has_pin, m & np.isfinite(bfe_ch).all(1)
        rows.append([st, m.sum()] + [f"{ll(preds[k][0][m], y[m]).mean():.4f}" for k in order]
                    + [f"{ll(pin_ch[mp], y[mp]).mean():.4f}" if mp.any() else "–",
                       f"{ll(bfe_ch[mb], y[mb]).mean():.4f}" if mb.any() else "–"])
    lines += ["## 2. Log-loss 1X2 per stagione (tutte le partite; Pinnacle e Betfair dove presenti)", "",
              table(["stagione", "partite"] + [NAMES.get(k, k) for k in order] + ["Pinnacle ch", "Betfair ch"], rows),
              ""]

    # 3. per paese
    rows = []
    for pa in sorted(e["paese"].unique()):
        m = (e["paese"] == pa).to_numpy() & has_pin
        rows.append([pa, m.sum()] + [f"{ll(preds[k][0][m], y[m]).mean():.4f}" for k in order]
                    + [f"{ll(pin_ch[m], y[m]).mean():.4f}"])
    lines += ["## 3. Log-loss 1X2 per paese (partite con Pinnacle)", "",
              table(["paese", "partite"] + [NAMES.get(k, k) for k in order] + ["Pinnacle ch"], rows), ""]

    # 4. combinazione con Pinnacle
    ep, sp = e[has_pin].reset_index(drop=True), sorted(e.loc[has_pin, "stagione"].unique())
    rows = []
    for ref_name, ref in (("apertura", pin_ap[has_pin]), ("chiusura", pin_ch[has_pin])):
        for k in order:
            res, dmean, dse = combination_test(ep, ref, preds[k][0][has_pin], sp)
            rows.append([f"Pinnacle {ref_name}", NAMES.get(k, k), f"{dmean * 1000:+.2f}", f"{dmean / dse:+.1f}",
                         f"{np.mean([r[1] for r in res]):.2f}", f"{np.mean([r[2] for r in res]):.2f}"])
    lines += ["## 4. Il modello aggiunge informazione a Pinnacle?", "",
              "Pool log-lineare p ∝ Pinnacle^a · modello^b: pesi stimati sulle stagioni precedenti e applicati alla "
              "successiva (dalla terza stagione in poi). Il confronto è con lo stesso pool fatto col solo Pinnacle, "
              "che ne corregge la calibrazione. Δ < 0 con |z| > 2 = il modello migliora Pinnacle.", "",
              table(["riferimento", "modello", "Δ log-loss ×1000", "z", "peso Pinnacle", "peso modello"], rows), ""]

    # 5. Diebold-Mariano
    rows = []
    for i, a in enumerate(order):
        for b in order[i + 1:]:
            d, z = dm_test(ll(preds[a][0], y), ll(preds[b][0], y), e["data"].to_numpy())
            rows.append([NAMES.get(a, a), NAMES.get(b, b), f"{d * 1000:+.2f}", f"{z:+.1f}"])
    lines += ["## 5. Confronto tra modelli (Diebold-Mariano, log-loss 1X2, tutte le partite)", "",
              "Δ = log-loss del primo − log-loss del secondo (×1000): negativo = vince il primo; |z| > 2 = differenza "
              "significativa.", "", table(["primo", "secondo", "Δ ×1000", "z"], rows), ""]

    # 6. movimento del mercato
    rows = []
    for k in order:
        b, t, r = movement(pin_ap[has_pin], pin_ch[has_pin], preds[k][0][has_pin])
        rows.append([NAMES.get(k, k), f"{b:.3f}", f"{t:.1f}", f"{r:.3f}"])
    lines += ["## 6. Il modello anticipa il movimento di Pinnacle (apertura → chiusura)?", "",
              "Regressione (chiusura − apertura) = β · (modello − apertura) sulle probabilità di vittoria casa e "
              "trasferta. β > 0 significativo = quando il modello si discosta dall'apertura, la quota si muove "
              "nella sua direzione.", "", table(["modello", "β", "t", "correlazione"], rows), ""]

    text = "\n".join(lines) + "\n"
    with open(OUT, "w") as fh:
        fh.write(text)
    print(text)


if __name__ == "__main__":
    main()

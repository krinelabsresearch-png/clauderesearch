"""Interfaccia a riga di comando. Esegui dalla cartella valuebet/:

    python3 -m vbengine init [--force]    # crea la simulazione per ogni portafoglio di config.toml
    python3 -m vbengine cycle             # un ciclo: regola le chiuse, piazza le nuove, aggiorna i report
    python3 -m vbengine status            # riepilogo breve (JSON) di tutti i portafogli
    python3 -m vbengine report            # rigenera i report e stampa state/RIEPILOGO.md
    python3 -m vbengine scan              # prova a secco: value bet attuali, senza registrarle
    python3 -m vbengine backtest --season 2526 [--profile adm] [--grid] [--leagues E0,I1]

Opzione globale --profile NOME per lavorare su un solo portafoglio.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys

from . import engine
from .data import ROOT, UK, UTC, load_config, load_fixtures


def _now(s: str | None) -> dt.datetime:
    if not s:
        return dt.datetime.now(UTC)
    t = dt.datetime.fromisoformat(s)
    return t if t.tzinfo else t.replace(tzinfo=UTC)


def _status(c) -> dict | None:
    sim = engine.load_sim(c)
    if not sim:
        return None
    ledger = engine.load_ledger(c)
    s = engine.summarize(ledger)
    s.update(profile=c.profile, bankroll=round(engine.bankroll_now(sim, ledger), 2),
             start=sim["start"], end=sim["end"])
    return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items()}


def write_overview(cfgs, now: dt.datetime) -> str:
    L = ["# Riepilogo simulazione value betting", "",
         f"_Aggiornato: {now.astimezone(UK):%d/%m/%Y %H:%M} (UK)_", "",
         "| Portafoglio | Conto iniziale | Conto attuale | P/L realizzato | ROI | Scommesse (chiuse/aperte) | "
         "CLV medio | Profitto atteso ±1σ |", "|---|---|---|---|---|---|---|---|"]
    for c in cfgs:
        sim = engine.load_sim(c)
        if not sim:
            continue
        ledger = engine.load_ledger(c)
        s = engine.summarize(ledger)
        L.append(f"| **{c.profile or 'base'}** | {engine._eur(float(sim['bankroll']))} | "
                 f"{engine._eur(engine.bankroll_now(sim, ledger))} | {engine._eur(s['pnl'])} | {engine._pct(s['roi'])} | "
                 f"{s['n']} ({s['settled']}/{s['open']}) | {engine._pct(s['avg_clv'])} | "
                 f"{engine._eur(s['expected_pnl'])} ± {engine._eur(s['sd'])} |")
    L += ["", "Dettagli: `state/<portafoglio>/report.md` · registro: `state/<portafoglio>/ledger.csv`", ""]
    for c in cfgs:
        if c.profile:
            L.append(f"- **{c.profile}**: {c.profiles[c.profile].get('description', '')}")
    text = "\n".join(L) + "\n"
    os.makedirs(os.path.join(ROOT, "state"), exist_ok=True)
    with open(os.path.join(ROOT, "state", "RIEPILOGO.md"), "w") as f:
        f.write(text)
    return text


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="vbengine")
    ap.add_argument("--config", help="percorso di config.toml alternativo")
    ap.add_argument("--profile", help="lavora su un solo portafoglio")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init")
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("cycle")
    p.add_argument("--now", help="(solo test) istante simulato ISO-8601")
    sub.add_parser("status")
    sub.add_parser("report")
    p = sub.add_parser("scan")
    p.add_argument("--now")
    p = sub.add_parser("tennis", help="analisi completa del tennis (data/tennis/*.xlsx)")
    p.add_argument("--polymarket", action="store_true", help="aggiunge il confronto con Polymarket")
    p.add_argument("--pm-lead", type=float, default=2.0, help="ore prima dell'inizio previsto per il prezzo PM")
    p = sub.add_parser("backtest")
    p.add_argument("--season", default="2526")
    p.add_argument("--leagues", help="lista separata da virgole (default: tutte quelle di config.toml)")
    p.add_argument("--grid", action="store_true", help="prova una griglia di parametri")
    p.add_argument("--polymarket", action="store_true",
                   help="aggiunge i prezzi Polymarket e confronta i riferimenti sulle partite coperte")
    p.add_argument("--pm-shift", type=float, default=0.0,
                   help="(verifica) legge il prezzo Polymarket N ore prima dello snapshot delle quote")
    a = ap.parse_args(argv)
    base = load_config(a.config)
    cfgs = [base.for_profile(a.profile)] if a.profile else base.all_profiles()

    if a.cmd == "init":
        now = dt.datetime.now(UTC)
        for c in cfgs:
            sim = engine.init_sim(c, now=now, force=a.force)
            print(f"[{c.profile}] simulazione creata: conto {sim['bankroll']:.2f} €, "
                  f"finestra {sim['start']} → {sim['end']}")
        write_overview(cfgs, now)
    elif a.cmd == "cycle":
        now = _now(a.now)
        out = {}
        for c in cfgs:
            out[c.profile or "base"] = engine.run_cycle(c, now)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        print(write_overview(cfgs, now))
    elif a.cmd == "status":
        print(json.dumps([_status(c) for c in cfgs], ensure_ascii=False, indent=2))
    elif a.cmd == "report":
        now = dt.datetime.now(UTC)
        for c in cfgs:
            if engine.load_sim(c):
                engine.write_report(c, now)
        print(write_overview(cfgs, now))
    elif a.cmd == "scan":
        now = _now(a.now)
        fixtures, snap, _ = load_fixtures(base)
        print(f"Snapshot quote: {snap} · partite nel file: {len(fixtures)}")
        for c in cfgs:
            cands, audit = engine.scan(c, fixtures, now, now + dt.timedelta(days=c.days))
            print(f"\n[{c.profile}] esiti valutati: {len(audit)} · value bet trovate: {len(cands)}")
            for x in sorted(cands, key=lambda x: -x["ev"]):
                print(f"  {x['league']:4s} {x['home']} - {x['away']} | {x['market']} {x['selection']:9s} @ "
                      f"{x['odds']:.2f} {x['book']:5s} p {x['p_final']:.3f} (mercato {x['p_market']:.3f}, "
                      f"modello {(x['p_model'] or 0):.3f}) EV {x['ev'] * 100:+.1f}%")
    elif a.cmd == "tennis":
        from . import tennis
        tennis.report(cfgs[0], polymarket=a.polymarket, pm_lead=a.pm_lead)
    elif a.cmd == "backtest":
        from . import backtest as bt
        c = cfgs[0]
        leagues = a.leagues.split(",") if a.leagues else c.leagues
        print(f"Backtest stagione {a.season}, portafoglio {c.profile}, {len(leagues)} campionati "
              f"(download e stima, qualche minuto)...")
        if a.polymarket:
            from .polymarket import SERIES
            leagues = [lg for lg in leagues if lg in SERIES]
        rows = bt.build_dataset(c, a.season, leagues, polymarket=a.polymarket, pm_shift_h=a.pm_shift)
        if a.polymarket:
            sub = bt.pm_subset(rows)
            print(f"\nPartite con prezzo Polymarket allo snapshot: {len(sub)} su {len(rows)}")
            print("Log-loss 1X2 (più basso = meglio), stesse partite per tutti:")
            for name, lo, lc, no, nc in bt.pm_calibration(c, sub):
                print(f"  {name:12s} apertura {lo:.4f} (n={no})   chiusura "
                      f"{'n/d' if lc is None else f'{lc:.4f}'} (n={nc})")
            print("Strategia sulle partite coperte (CLV contro chiusura PS+BFE | contro chiusura PS+BFE+PM):")
            for name, ra, rb in bt.pm_compare(c, sub):
                clv_b = "n/d" if rb["avg_clv"] is None else f"{rb['avg_clv'] * 100:+.2f}%"
                print(f"  {name:22s} " + bt.fmt_row(ra) + f" | {clv_b}")
            return 0
        print("\nQualità delle probabilità 1X2 (log-loss medio, più basso = meglio):")
        for k, (v, n) in bt.calibration(c, rows).items():
            print(f"  {k:18s} {'n/d' if v is None else f'{v:.4f}'}  (n={n})")
        print("\nParametri di config.toml:")
        print("  " + bt.fmt_row(bt.simulate(c, rows)))
        if a.grid:
            print("\nGriglia (media di mercato / accordo modello / peso mercato / EV minimo), ordinata per CLV:")
            for g in sorted(bt.grid(c, rows), key=lambda g: -(g["avg_clv"] if g["avg_clv"] is not None else -1)):
                print(f"  cons={str(g['consensus']):5s} agree={str(g['agree']):5s} w={g['w_market']:.2f} "
                      f"ev>={g['min_ev']:.2f}  " + bt.fmt_row(g))
    return 0


if __name__ == "__main__":
    sys.exit(main())

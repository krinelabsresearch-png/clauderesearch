"""Tennis ATP/WTA (file di tennis-data.co.uk in data/tennis/): efficienza del mercato e backtest value betting,
con e senza Polymarket.

Dati: per ogni partita vincitore/perdente, superficie, turno, classifiche e le quote finali (prima dell'inizio) di
bet365 (B365), Pinnacle (PS), massimo e media di mercato (Max, Avg) e, dal 2025, Betfair Exchange (BFE).
Le quote sono "di chiusura": non c'è una quota di apertura, quindi niente CLV; l'EV contro la chiusura Pinnacle è
già una misura "contro la chiusura". Le partite non completate (ritiro, walkover) sono considerate annullate.

Ogni scelta usa solo informazioni disponibili prima della partita: si valutano sempre entrambi i giocatori allo
stesso modo, senza sapere chi ha vinto; l'Elo si aggiorna solo dopo la partita.
"""
from __future__ import annotations

import datetime as dt
import difflib
import glob
import math
import os
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from itertools import groupby

from . import model as mdl
from .data import ROOT, UTC, Config
from .engine import allocate

DATA_DIR = os.path.join(ROOT, "data", "tennis")
BOOKS = ["B365", "PS", "Max", "Avg", "BFE"]
EXCHANGES = {"BFE"}            # quota netta = 1 + (quota - 1) * (1 - commissione)
_M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


# =========================================================================== lettura xlsx (solo stdlib)
def _col(ref: str) -> int:
    n = 0
    for ch in ref:
        if not ch.isalpha():
            break
        n = n * 26 + ord(ch.upper()) - 64
    return n - 1


def read_xlsx(path: str) -> list[dict]:
    """Primo foglio di un file .xlsx come lista di dizionari (intestazioni dalla prima riga)."""
    with zipfile.ZipFile(path) as z:
        ss = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(f"{_M}si"):
                ss.append("".join(t.text or "" for t in si.iter(f"{_M}t")))
        sheet = sorted(n for n in z.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n))[0]
        root = ET.fromstring(z.read(sheet))
    rows = []
    for r in root.iter(f"{_M}row"):
        vals = {}
        for c in r.iter(f"{_M}c"):
            t = c.get("t")
            if t == "inlineStr":
                text = "".join(x.text or "" for x in c.iter(f"{_M}t"))
            else:
                v = c.find(f"{_M}v")
                if v is None or v.text is None:
                    continue
                text = ss[int(v.text)] if t == "s" else v.text
            vals[_col(c.get("r"))] = text
        if vals:
            rows.append(vals)
    hdr = rows[0]
    names = [hdr.get(i, "").strip() for i in range(max(hdr) + 1)]
    return [{h: r.get(i, "") for i, h in enumerate(names) if h} for r in rows[1:]]


# =========================================================================== partite
@dataclass
class TMatch:
    tour: str
    date: dt.date
    tournament: str
    level: str
    surface: str
    round: str
    best_of: int
    winner: str
    loser: str
    wrank: int | None
    lrank: int | None
    comment: str
    idx: int
    odds: dict = field(default_factory=dict)   # book -> (quota vincitore, quota perdente)

    @property
    def completed(self) -> bool:
        return self.comment.lower().startswith("compl")

    @property
    def key(self) -> str:
        return f"{self.tour}|{self.date}|{self.winner}|{self.loser}"


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _date(x) -> dt.date | None:
    v = _num(x)
    if v is not None:
        return dt.date(1899, 12, 30) + dt.timedelta(days=int(v))
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return dt.datetime.strptime(str(x)[:10], fmt).date()
        except ValueError:
            pass
    return None


def load_matches(data_dir: str = DATA_DIR) -> list[TMatch]:
    out = []
    for path in sorted(glob.glob(os.path.join(data_dir, "*.xlsx"))):
        rows = read_xlsx(path)
        if not rows:
            continue
        tour = "ATP" if "ATP" in rows[0] else "WTA"
        for r in rows:
            d = _date(r.get("Date"))
            if not d or not r.get("Winner") or not r.get("Loser"):
                continue
            rk = [_num(r.get("WRank")), _num(r.get("LRank"))]
            m = TMatch(tour, d, r.get("Tournament", ""), r.get("Series") or r.get("Tier") or "", r.get("Surface", ""),
                       r.get("Round", ""), int(_num(r.get("Best of")) or 3), r["Winner"].strip(), r["Loser"].strip(),
                       int(rk[0]) if rk[0] else None, int(rk[1]) if rk[1] else None,
                       (r.get("Comment") or "").strip(), len(out))
            for b in BOOKS:
                w, lo = _num(r.get(b + "W")), _num(r.get(b + "L"))
                if w and lo and w > 1.0 and lo > 1.0:
                    m.odds[b] = (w, lo)
            out.append(m)
    out.sort(key=lambda m: (m.date, m.idx))
    return out


# =========================================================================== Elo per superficie
class Elo:
    """Elo con K decrescente (stile FiveThirtyEight) e rating di superficie; nuovi giocatori: prior dalla classifica."""

    def __init__(self, surface_weight: float = 0.5, k_num: float = 250.0, k_off: float = 5.0, k_shape: float = 0.4):
        self.w, self.k_num, self.k_off, self.k_shape = surface_weight, k_num, k_off, k_shape
        self.r, self.n, self.rs, self.ns = {}, {}, {}, {}

    @staticmethod
    def prior(rank: int | None) -> float:
        return 2000.0 - 110.0 * math.log(rank) if rank and rank > 0 else 1450.0

    def _ensure(self, p: str, surf: str, rank):
        if p not in self.r:
            self.r[p], self.n[p] = self.prior(rank), 0
        if (p, surf) not in self.rs:
            self.rs[(p, surf)], self.ns[(p, surf)] = self.r[p], 0

    def rating(self, p: str, surf: str, rank=None) -> float:
        self._ensure(p, surf, rank)
        return (1 - self.w) * self.r[p] + self.w * self.rs[(p, surf)]

    def prob(self, a: str, b: str, surf: str, ra=None, rb=None) -> float:
        return 1.0 / (1.0 + 10 ** ((self.rating(b, surf, rb) - self.rating(a, surf, ra)) / 400.0))

    def _k(self, n: int) -> float:
        return self.k_num / (n + self.k_off) ** self.k_shape

    def update(self, w: str, l: str, surf: str, rw=None, rl=None):
        self._ensure(w, surf, rw)
        self._ensure(l, surf, rl)
        po = 1.0 / (1.0 + 10 ** ((self.r[l] - self.r[w]) / 400.0))
        ps = 1.0 / (1.0 + 10 ** ((self.rs[(l, surf)] - self.rs[(w, surf)]) / 400.0))
        kw, kl = self._k(self.n[w]), self._k(self.n[l])
        self.r[w] += kw * (1 - po)
        self.r[l] -= kl * (1 - po)
        kws, kls = self._k(self.ns[(w, surf)]), self._k(self.ns[(l, surf)])
        self.rs[(w, surf)] += kws * (1 - ps)
        self.rs[(l, surf)] -= kls * (1 - ps)
        for d, k in ((self.n, w), (self.n, l), (self.ns, (w, surf)), (self.ns, (l, surf))):
            d[k] += 1


def add_elo(matches: list[TMatch], **kw) -> dict:
    """Probabilità Elo pre-partita (vincitore, perdente) per ogni partita, aggiornando dopo ogni giornata."""
    elo, out = Elo(**kw), {}
    for _, day in groupby(matches, key=lambda m: m.date):
        day = list(day)
        for m in day:
            p = elo.prob(m.winner, m.loser, m.surface, m.wrank, m.lrank)
            out[m.key] = (p, 1 - p)
        for m in day:
            if "walkover" not in m.comment.lower():
                elo.update(m.winner, m.loser, m.surface, m.wrank, m.lrank)
    return out


# =========================================================================== riferimenti e strategia
@dataclass
class Strat:
    bettable: tuple = ("B365",)
    refs: tuple = ("PS", "BFE")        # fonti della quota giusta (media delle probabilità senza margine)
    ref_mode: str = "any"              # "any": media delle fonti presenti; "all": servono tutte
    confirm: tuple = ()                # EV >= 0 richiesto anche contro queste fonti
    min_ev: float = 0.01
    agree: bool = True                 # l'Elo deve dare al giocatore almeno la probabilità del mercato
    min_odds: float = 1.30
    max_odds: float = 7.0
    max_outlier: float = 1.20          # quota > 20% sopra la media di mercato = sospetta
    max_over: float = 1.06             # margine massimo di una fonte di riferimento
    commission: float = 0.05           # commissione exchange sulle vincite


def fair(m: TMatch, src: str, max_over: float = 9.0):
    o = m.odds.get(src)
    if not o or mdl.overround(o) > max_over:
        return None
    return mdl.fair_probs(o)


def reference(m: TMatch, refs, max_over: float, mode: str = "any"):
    ps = [p for p in (fair(m, s, max_over) for s in refs) if p]
    if not ps or (mode == "all" and len(ps) != len(refs)):
        return None
    return [sum(p[i] for p in ps) / len(ps) for i in (0, 1)]


def net_price(book: str, price: float, s: Strat) -> float:
    return 1 + (price - 1) * (1 - s.commission) if book in EXCHANGES else price


def candidates(m: TMatch, p_elo, s: Strat) -> list[dict]:
    ref = reference(m, s.refs, s.max_over, s.ref_mode)
    if not ref:
        return []
    conf = [fair(m, c) for c in s.confirm]
    if any(c is None for c in conf):
        return []
    best = None
    for side in (0, 1):
        if s.agree and p_elo is not None and p_elo[side] < ref[side]:
            continue
        for b in s.bettable:
            o = m.odds.get(b)
            if not o or b in s.refs and fair(m, b, s.max_over):   # mai puntare sul proprio riferimento
                continue
            price = net_price(b, o[side], s)
            if not (s.min_odds <= price <= s.max_odds):
                continue
            avg = m.odds.get("Avg")
            if avg and o[side] / avg[side] > s.max_outlier:
                continue
            if any(c[side] * price < 1 for c in conf):
                continue
            ev = ref[side] * price - 1
            if ev >= s.min_ev and (best is None or ev > best["ev"]):
                best = dict(event_key=m.key, side=side, book=b, odds=price, p_final=ref[side], ev=ev, m=m)
    return [best] if best else []


def simulate(cfg: Config, matches: list[TMatch], elo: dict, s: Strat) -> dict:
    bank = peak = cfg.bankroll
    max_dd = 0.0
    bets = []
    for _, day in groupby(matches, key=lambda m: m.date):
        cands = [c for m in day for c in candidates(m, elo.get(m.key), s)]
        for c, stake in allocate(cands, bank, 0.0, {}, cfg):
            m = c["m"]
            if not m.completed:
                bets.append({**c, "stake": stake, "pnl": 0.0, "void": True})
                continue
            won = c["side"] == 0
            bets.append({**c, "stake": stake, "pnl": stake * (c["odds"] - 1) if won else -stake, "won": won,
                         "void": False})
            bank += bets[-1]["pnl"]
        peak = max(peak, bank)
        max_dd = max(max_dd, (peak - bank) / peak)
    return summarize(bets, bank, max_dd)


def summarize(bets: list[dict], bank: float, max_dd: float) -> dict:
    live = [b for b in bets if not b["void"]]
    staked = sum(b["stake"] for b in live)
    pnl = sum(b["pnl"] for b in live)
    # a puntata fissa (1 unità): meno dipendente dalla sequenza; z = profitto / deviazione standard attesa
    flat = sum((b["odds"] - 1) if b["won"] else -1 for b in live)
    var = sum(b["odds"] ** 2 * b["p_final"] * (1 - b["p_final"]) for b in live)
    return {"bets": len(live), "void": len(bets) - len(live), "staked": staked, "pnl": pnl,
            "roi": pnl / staked if staked else 0.0, "final": bank, "max_dd": max_dd,
            "flat_roi": flat / len(live) if live else 0.0, "z": flat / math.sqrt(var) if var else 0.0,
            "avg_ev": sum(b["ev"] for b in live) / len(live) if live else 0.0,
            "avg_odds": sum(b["odds"] for b in live) / len(live) if live else 0.0}


def fmt(r: dict) -> str:
    return (f"scommesse {r['bets']:5d}  EV medio {r['avg_ev'] * 100:+5.2f}%  ROI {r['roi'] * 100:+6.2f}%  "
            f"ROI fisso {r['flat_roi'] * 100:+6.2f}% (z {r['z']:+5.2f})  P/L {r['pnl']:+9.0f}  "
            f"finale {r['final']:8.0f}  maxDD {r['max_dd'] * 100:4.1f}%")


# =========================================================================== analisi del mercato
def overround_table(matches: list[TMatch]) -> list[tuple]:
    out = []
    for tour in ("ATP", "WTA"):
        ms = [m for m in matches if m.tour == tour]
        for b in BOOKS:
            ov = [mdl.overround(m.odds[b]) for m in ms if b in m.odds]
            out.append((tour, b, len(ov), sum(ov) / len(ov) if ov else float("nan")))
    return out


def logloss_table(matches: list[TMatch], elo: dict, sources=("PS", "B365", "Avg"), extra=None) -> dict:
    """Log-loss (più basso = meglio) sulle partite completate in cui tutte le fonti sono presenti."""
    srcs = list(sources) + (list(extra) if extra else [])
    acc = {s: [] for s in srcs + ["Elo"]}
    for m in matches:
        if not m.completed:
            continue
        ps = {s: fair(m, s) for s in srcs}
        if any(p is None for p in ps.values()):
            continue
        for s, p in ps.items():
            acc[s].append(-math.log(max(p[0], 1e-9)))
        acc["Elo"].append(-math.log(max(elo[m.key][0], 1e-9)))
    return {s: (sum(v) / len(v) if v else None, len(v)) for s, v in acc.items()}


BUCKETS = [0.0, 0.15, 0.30, 0.45, 0.55, 0.70, 0.85, 1.01]


def longshot_table(matches: list[TMatch], ref: str = "PS", books=("B365", "PS", "Max")) -> list[tuple]:
    """Per fascia di probabilità (Pinnacle senza margine): frequenza reale di vittoria e ROI puntando 1 su tutti."""
    rows = []
    for lo, hi in zip(BUCKETS, BUCKETS[1:]):
        n = wins = 0
        psum = 0.0
        roi = {b: [0.0, 0] for b in books}
        for m in matches:
            if not m.completed:
                continue
            p = fair(m, ref)
            if not p:
                continue
            for side in (0, 1):
                if not (lo <= p[side] < hi):
                    continue
                won = side == 0
                n += 1
                wins += won
                psum += p[side]
                for b in books:
                    if b in m.odds:
                        roi[b][0] += (m.odds[b][side] - 1) if won else -1
                        roi[b][1] += 1
        rows.append((lo, min(hi, 1.0), n, psum / n if n else 0, wins / n if n else 0,
                     {b: (v[0] / v[1] if v[1] else None) for b, v in roi.items()}))
    return rows


# =========================================================================== Polymarket (solo lettura)
def parse_pm_event(e: dict) -> dict | None:
    from .polymarket import _parse_list
    mls = [m for m in e.get("markets") or [] if m.get("sportsMarketType") == "moneyline"]
    if len(mls) != 1:
        return None
    mk = mls[0]
    outs, ids = _parse_list(mk.get("outcomes")), _parse_list(mk.get("clobTokenIds"))
    start = mk.get("gameStartTime") or e.get("startTime")
    if len(outs) != 2 or len(ids) != 2 or not start:
        return None
    start = start.strip().replace(" ", "T").replace("Z", "+00:00")
    if re.search(r"[+-]\d\d$", start):
        start += ":00"
    try:
        t = dt.datetime.fromisoformat(start).astimezone(UTC)
    except ValueError:
        return None
    return {"id": e.get("id"), "title": e.get("title") or "", "names": outs, "tokens": ids, "start": t}


def _compact(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]", "", s)


def surname(td_name: str) -> str:
    """'Auger-Aliassime F.' -> 'augeraliassime'; 'Wang Xiy.' -> 'wang'; 'Cerundolo J.M.' -> 'cerundolo'."""
    toks = td_name.split()
    while len(toks) > 1 and toks[-1].endswith("."):
        toks.pop()
    return _compact(" ".join(toks))


def name_sim(td_name: str, pm_label: str) -> float:
    a = surname(td_name)
    best = 0.0
    for b in {_compact(pm_label), _compact(pm_label.split()[-1]) if pm_label.split() else ""}:
        if not a or not b:
            continue
        if a == b:
            return 1.0
        if min(len(a), len(b)) >= 4 and (a in b or b in a):
            best = max(best, 0.9)
        best = max(best, difflib.SequenceMatcher(None, a, b).ratio())
    return best


def match_pm(matches: list[TMatch], events: list[dict], min_sim: float = 0.85) -> dict:
    """key partita -> (evento, orientamento): 0 se il primo nome Polymarket è il vincitore."""
    by_date = {}
    for m in matches:
        by_date.setdefault(m.date, []).append(m)
    out = {}
    for ev in events:
        d0 = ev["start"].date()
        scored = []
        for d in (d0 - dt.timedelta(days=1), d0, d0 + dt.timedelta(days=1)):
            for m in by_date.get(d, []):
                s0 = min(name_sim(m.winner, ev["names"][0]), name_sim(m.loser, ev["names"][1]))
                s1 = min(name_sim(m.winner, ev["names"][1]), name_sim(m.loser, ev["names"][0]))
                scored.append((max(s0, s1), 0 if s0 >= s1 else 1, m))
        if not scored:
            continue
        scored.sort(key=lambda x: -x[0])
        s, orient, m = scored[0]
        second = scored[1][0] if len(scored) > 1 else 0.0
        if s >= min_sim and second < min_sim and m.key not in out:
            out[m.key] = (ev, orient)
    return out


def attach_pm(cfg: Config, matches: list[TMatch], lead_h: float = 2.0, workers: int = 8,
              verbose: bool = True) -> dict:
    """Prezzo Polymarket `lead_h` ore prima dell'orario d'inizio previsto -> m.odds['PM'] = (1/p_v, 1/p_p).
    L'orario d'inizio del tennis è indicativo (dipende dalle partite precedenti): un anticipo di qualche ora evita
    di leggere prezzi a partita già iniziata."""
    from .polymarket import list_events, price_at, price_history
    stats = {}
    for tour in ("ATP", "WTA"):
        ms = [m for m in matches if m.tour == tour]
        events = list_events(cfg, tour, closed=True, parser=parse_pm_event)
        pairs = match_pm(ms, events)
        by_key = {m.key: m for m in ms}

        def work(item):
            key, (ev, orient) = item
            t = ev["start"]
            try:
                hs = [price_history(cfg, tok, t - dt.timedelta(hours=30), t) for tok in ev["tokens"]]
            except Exception as e:  # noqa: BLE001 - un errore su una partita non ferma l'analisi
                print(f"[avviso] Polymarket {ev['title']}: {e}", file=sys.stderr)
                return key, None
            pa, pb = (price_at(h, t - dt.timedelta(hours=lead_h), 6) for h in hs)
            if pa is None or pb is None or not (0.95 <= pa + pb <= 1.05) or min(pa, pb) < 0.02:
                return key, None
            pa, pb = pa / (pa + pb), pb / (pa + pb)
            return key, ((pa, pb) if orient == 0 else (pb, pa))

        n = 0
        with ThreadPoolExecutor(max_workers=workers) as ex:
            for key, p in ex.map(work, pairs.items()):
                by_key[key].odds.pop("PM", None)
                if p:
                    by_key[key].odds["PM"] = (1 / p[0], 1 / p[1])
                    n += 1
        span = [m.date for m in ms if "PM" in m.odds]
        stats[tour] = (len(events), len(pairs), n, min(span) if span else None, max(span) if span else None)
        if verbose:
            print(f"  {tour}: eventi Polymarket {len(events)}, abbinati {len(pairs)}, con prezzo {n}"
                  + (f" ({min(span)} → {max(span)})" if span else ""))
    return stats


# =========================================================================== rapporto completo
# 2023-25: riferimento Pinnacle; 2026: tennis-data non ha più Pinnacle, il riferimento è Betfair Exchange
PERIODS = [("taratura 2023-24", 2023, 2024), ("verifica 2025", 2025, 2025), ("verifica 2026", 2026, 2026)]


def _period(matches, y0, y1, tour=None):
    return [m for m in matches if y0 <= m.date.year <= y1 and (tour is None or m.tour == tour)]


def report(cfg: Config, polymarket: bool = False, pm_lead: float = 2.0) -> None:
    ms = load_matches()
    elo = add_elo(ms)
    print(f"Partite: {len(ms)} ({ms[0].date} → {ms[-1].date}); completate {sum(m.completed for m in ms)}")
    for tour in ("ATP", "WTA"):
        by_y = {}
        for m in ms:
            if m.tour == tour:
                by_y[m.date.year] = by_y.get(m.date.year, 0) + 1
        print(f"  {tour}: " + ", ".join(f"{y} {n}" for y, n in sorted(by_y.items())))

    print("\n1) Margine medio dei bookmaker (somma 1/quota - 1)")
    for tour, b, n, ov in overround_table(ms):
        if n:
            print(f"  {tour} {b:5s} n={n:5d}  margine {(ov - 1) * 100:5.2f}%")

    print("\n2) Qualità delle probabilità (log-loss, più basso = meglio; Elo stimato solo sul passato)")
    for name, y0, y1 in PERIODS[:2]:
        for tour in ("ATP", "WTA"):
            t = logloss_table(_period(ms, y0, y1, tour), elo)
            print(f"  {name:17s} {tour}: " + "  ".join(f"{k} {v:.4f}" for k, (v, n) in t.items() if v) +
                  f"  (n={next(iter(t.values()))[1]})")
    for tour in ("ATP", "WTA"):
        t = logloss_table(_period(ms, 2026, 2026, tour), elo, sources=("BFE", "B365", "Avg"))
        if t["BFE"][1]:
            print(f"  2026 (Betfair)    {tour}: " + "  ".join(f"{k} {v:.4f}" for k, (v, n) in t.items() if v) +
                  f"  (n={t['BFE'][1]})")

    print("\n3) Favorito/sfavorito: per fascia di probabilità Pinnacle, vittorie reali e ROI puntando 1 su tutti")
    for lo, hi, n, pm_, wr, roi in longshot_table(ms):
        cells = "  ".join(f"{b} {v * 100:+6.2f}%" for b, v in roi.items() if v is not None)
        print(f"  p {lo:.2f}-{hi:.2f}: n={n:5d}  prob. media {pm_:.3f}  vittorie {wr:.3f}  ROI {cells}")

    print("\n4) Strategia value (riferimento Pinnacle, o Betfair Exchange se manca; Kelly 1/4; 10.000 € per periodo)")
    grid = []
    for bet in (("B365",), ("BFE",), ("Max",)):
        for agree in (True, False):
            for ev in (0.0, 0.01, 0.02, 0.03, 0.05):
                grid.append(Strat(bettable=bet, agree=agree, min_ev=ev))
    for name, y0, y1 in PERIODS:
        sub = _period(ms, y0, y1)
        print(f"  --- {name}")
        for s in grid:
            r = simulate(cfg, sub, elo, s)
            if r["bets"]:
                print(f"  {'+'.join(s.bettable):5s} Elo={'sì' if s.agree else 'no'} EV>={s.min_ev:.2f}  " + fmt(r))

    if not polymarket:
        return
    print(f"\n5) Polymarket (prezzo {pm_lead:g} h prima dell'orario previsto)")
    attach_pm(cfg, ms, lead_h=pm_lead)
    sub = [m for m in ms if "PM" in m.odds and ("PS" in m.odds or "BFE" in m.odds)]
    print(f"  Partite con Polymarket e un riferimento sharp: {len(sub)}")
    for sharp in ("PS", "BFE"):
        for tour in ("ATP", "WTA"):
            t = logloss_table([m for m in sub if m.tour == tour], elo, sources=(sharp, "PM", "B365"))
            n = t[sharp][1]
            if n:
                print(f"  log-loss {tour} (con {sharp}): " +
                      "  ".join(f"{k} {v:.4f}" for k, (v, _) in t.items() if v) + f"  (n={n})")
    variants = [("sharp (PS/BFE)", dict(refs=("PS", "BFE"))), ("sharp+PM", dict(refs=("PS", "BFE", "PM"))),
                ("solo PM", dict(refs=("PM",))), ("sharp, PM conferma", dict(refs=("PS", "BFE"), confirm=("PM",)))]
    only_sharp = [m for m in sub]
    for bet in (("B365",), ("Max",)):
        for agree in (True, False):
            print(f"  --- su {'+'.join(bet)}, Elo {'sì' if agree else 'no'}, EV >= 1%")
            for name, kw in variants:
                r = simulate(cfg, only_sharp, elo, Strat(bettable=bet, agree=agree, min_ev=0.01, **kw))
                print(f"  {name:22s} " + fmt(r))

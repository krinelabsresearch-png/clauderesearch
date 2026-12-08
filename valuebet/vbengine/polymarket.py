"""Prezzi pubblici di Polymarket (solo lettura, per analisi) come ulteriore riferimento di mercato.

Una partita su Polymarket = 3 mercati sì/no ("vince casa", "pareggio", "vince trasferta"). Il prezzo del "sì"
è una probabilità; i tre prezzi normalizzati a somma 1 danno la quota giusta 1X2. I prezzi storici (orari) si
leggono da clob.polymarket.com/prices-history; l'elenco delle partite da gamma-api.polymarket.com/events.
Nessuna operazione di gioco: si leggono solo dati pubblici.
"""
from __future__ import annotations

import datetime as dt
import difflib
import gzip
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from .data import UK, UTC, Config, Match, _ssl_context

GAMMA = "https://gamma-api.polymarket.com"
CLOB = "https://clob.polymarket.com"
BOOK = "PM"   # chiave con cui i prezzi Polymarket entrano in Match.odds / Match.close

# campionato football-data -> serie Polymarket (da gamma-api /sports)
SERIES = {
    "E0": 10188, "E1": 10355, "E2": 11435, "E3": 11436, "EC": 11445, "SC0": 10674,
    "D1": 10194, "D2": 10670, "I1": 10203, "I2": 10676, "SP1": 10193, "SP2": 10672,
    "F1": 10195, "F2": 10675, "N1": 10286, "B1": 12351, "P1": 10330, "T1": 10292, "G1": 12356,
}
TENNIS_SERIES = {"ATP": 10365, "WTA": 10366}


# --------------------------------------------------------------------------- HTTP con cache
def _get_json(url: str, cache_path: str | None, max_age_s: float = 10 * 365 * 86400):
    if cache_path and os.path.exists(cache_path) and time.time() - os.path.getmtime(cache_path) < max_age_s:
        with open(cache_path) as f:
            return json.load(f)
    # /events con limit > 50 viene servito solo compresso: serve Accept-Encoding: gzip
    req = urllib.request.Request(url, headers={"User-Agent": "vbengine/1.0 (research)", "Accept": "application/json",
                                               "Accept-Encoding": "gzip"})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=60, context=_ssl_context()) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding", "").lower() == "gzip" or raw[:2] == b"\x1f\x8b":
                    raw = gzip.decompress(raw)
                data = json.loads(raw.decode("utf-8"))
            break
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < 4:
                time.sleep(2 ** attempt)
                continue
            raise
        except (urllib.error.URLError, TimeoutError, OSError):
            if attempt < 4:
                time.sleep(2 ** attempt)
                continue
            raise
    if cache_path:
        os.makedirs(os.path.dirname(cache_path), exist_ok=True)
        with open(cache_path, "w") as f:
            json.dump(data, f)
    return data


# --------------------------------------------------------------------------- partite
def _parse_list(x):
    return json.loads(x) if isinstance(x, str) else (x or [])


def parse_event(e: dict) -> dict | None:
    """Estrae da un evento Polymarket: squadre, inizio, token "sì" per casa / pareggio / trasferta."""
    mls = [m for m in e.get("markets") or [] if m.get("sportsMarketType") == "moneyline"]
    title = e.get("title") or ""
    if len(mls) != 3 or " vs. " not in title:
        return None
    home, away = (s.strip() for s in title.split(" vs. ", 1))
    tokens = {}
    for m in mls:
        outs, ids = _parse_list(m.get("outcomes")), _parse_list(m.get("clobTokenIds"))
        if "Yes" not in outs or len(ids) != len(outs):
            return None
        tok = ids[outs.index("Yes")]
        git = (m.get("groupItemTitle") or "").strip()
        if git.lower().startswith("draw"):
            tokens["X"] = tok
        elif git == home:
            tokens["1"] = tok
        elif git == away:
            tokens["2"] = tok
    if set(tokens) != {"1", "X", "2"}:
        return None
    start = e.get("startTime") or mls[0].get("gameStartTime")
    if not start:
        return None
    start = start.strip().replace(" ", "T").replace("Z", "+00:00")
    if start.endswith("+00"):
        start += ":00"
    ko = dt.datetime.fromisoformat(start).astimezone(UTC)
    vol = e.get("volume")
    return {"id": str(e.get("id")), "home": home, "away": away, "kickoff": ko, "tokens": tokens,
            "volume": float(vol) if vol else 0.0}


def list_events(cfg: Config, league: str, closed: bool = True, max_age_s: float = 6 * 3600,
                parser=None) -> list[dict]:
    """Eventi di una serie Polymarket. parser: funzione evento -> dict o None (default: partite di calcio 1X2)."""
    parser = parser or parse_event
    sid = SERIES.get(league) or TENNIS_SERIES.get(league)
    if not sid:
        return []
    # paginazione a cursore (/events/keyset): la paginazione con offset si ferma a ~2000 eventi
    out, cursor, n = [], None, 0
    cdir = os.path.join(cfg.cache_dir, "pm", "events")
    while True:
        params = {"series_id": sid, "closed": str(closed).lower(), "limit": 100}
        if cursor:
            params["after_cursor"] = cursor
        page = _get_json(f"{GAMMA}/events/keyset?{urllib.parse.urlencode(params)}",
                         os.path.join(cdir, f"ks_{league}_{int(closed)}_{n}.json"), max_age_s)
        events = page.get("events") or []
        out += [p for p in (parser(e) for e in events) if p]
        cursor = page.get("next_cursor")
        n += 1
        if not events or not cursor or len(events) < 100:
            break
    return out


# --------------------------------------------------------------------------- abbinamento nomi
_STOP = {"fc", "afc", "cf", "sc", "ac", "acf", "ssc", "ss", "us", "as", "calcio", "club", "de", "del", "la", "cd",
         "ud", "sd", "rc", "rcd", "real", "sporting", "sv", "vfb", "vfl", "tsg", "fsv", "bv", "1", "fk", "sk",
         "bk", "if", "aif", "the", "town", "city", "united", "utd", "football", "hotspur", "albion", "and", "of",
         "1899", "1909", "1904", "1846", "04", "05", "96", "1913", "1907", "1908", "1910"}


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]", " ", s)


def _tokens(s: str) -> set[str]:
    t = set(_norm(s).split())
    core = t - _STOP
    return core or t


def name_score(a: str, b: str) -> float:
    """Somiglianza 0-1 tra due nomi di squadra scritti in modo diverso ("Inter" / "FC Internazionale Milano",
    "Man United" / "Manchester United", "Nott'm Forest" / "Nottingham Forest")."""
    ta, tb = _tokens(a), _tokens(b)
    jacc = len(ta & tb) / len(ta | tb) if ta | tb else 0.0
    seq = difflib.SequenceMatcher(None, " ".join(sorted(ta)), " ".join(sorted(tb))).ratio()
    pref = max((difflib.SequenceMatcher(None, x, y).ratio() for x in ta for y in tb), default=0.0)
    # abbreviazioni: una parola è l'inizio dell'altra (inter/internazionale, man/manchester, ath/athletic)
    start = 0.9 if any(len(min(x, y, key=len)) >= 3 and (x.startswith(y) or y.startswith(x))
                       for x in ta for y in tb) else 0.0
    return max(jacc, seq, pref, start)


def match_events(fd_matches: list[Match], pm_events: list[dict], max_hours: float = 3.0) -> dict:
    """event_key football-data -> evento Polymarket. Tra le partite dello stesso campionato con inizio entro ±3h
    sceglie quella con i nomi più simili (media casa/trasferta), se è abbastanza simile e nettamente la migliore."""
    out = {}
    for ev in pm_events:
        scored = []
        for m in fd_matches:
            if abs((m.kickoff - ev["kickoff"]).total_seconds()) > max_hours * 3600:
                continue
            sh, sa = name_score(m.home, ev["home"]), name_score(m.away, ev["away"])
            scored.append(((sh + sa) / 2, max(sh, sa), m))
        if not scored:
            continue
        scored.sort(key=lambda x: -x[0])
        avg, top, m = scored[0]
        second = scored[1][0] if len(scored) > 1 else 0.0
        if avg >= 0.55 and top >= 0.75 and avg - second >= 0.1 and m.event_key not in out:
            out[m.event_key] = ev
    return out


# --------------------------------------------------------------------------- prezzi
def price_history(cfg: Config, token: str, start: dt.datetime, end: dt.datetime) -> list[tuple[int, float]]:
    s, e = int(start.timestamp()), int(end.timestamp())
    q = urllib.parse.urlencode({"market": token, "startTs": s, "endTs": e, "fidelity": 60})
    path = os.path.join(cfg.cache_dir, "pm", "prices", f"{token[-24:]}_{s}_{e}.json")
    d = _get_json(f"{CLOB}/prices-history?{q}", path)
    return sorted((int(x["t"]), float(x["p"])) for x in (d.get("history") or []))


def price_at(hist: list[tuple[int, float]], t: dt.datetime, max_lag_h: float) -> float | None:
    ts = t.timestamp()
    best = None
    for tt, p in hist:
        if tt <= ts:
            best = (tt, p)
        else:
            break
    if best is None or ts - best[0] > max_lag_h * 3600:
        return None
    return best[1]


def snapshot_time(kickoff: dt.datetime) -> dt.datetime:
    """Quando football-data raccoglie le quote "di apertura": venerdì pomeriggio per le partite ven-lun,
    martedì pomeriggio per quelle mar-gio (circa le 15:00 UK). Mai dopo il calcio d'inizio meno 1 ora."""
    ko_uk = kickoff.astimezone(UK)
    wd = ko_uk.weekday()  # lun=0
    back = (wd - 4) % 7 if wd in (4, 5, 6, 0) else (wd - 1)
    day = (ko_uk - dt.timedelta(days=back)).replace(hour=15, minute=0, second=0, microsecond=0)
    return min(day.astimezone(UTC), kickoff - dt.timedelta(hours=1))


def probs_from_prices(ph: float, pd: float, pa: float, lo: float = 0.97, hi: float = 1.06):
    s = ph + pd + pa
    if not (lo <= s <= hi) or min(ph, pd, pa) <= 0.005:
        return None
    return (ph / s, pd / s, pa / s)


def attach(cfg: Config, league: str, matches: list[Match], workers: int = 8, verbose: bool = True,
           open_shift_h: float = 0.0) -> dict:
    """Aggiunge a ogni partita giocata i prezzi Polymarket allo snapshot (m.odds['1X2']['PM']) e alla chiusura
    (m.close['1X2']['PM']), come "quote" 1/p (margine ~0). Ritorna statistiche di copertura.
    open_shift_h > 0 legge il prezzo PM quelle ore PRIMA dello snapshot di football-data: serve a verificare che un
    eventuale vantaggio non venga dal fatto che il prezzo PM sia più recente delle quote dei bookmaker."""
    played = [m for m in matches if m.played]
    if not played or league not in SERIES:
        return {"league": league, "matches": len(played), "pm_events": 0, "matched": 0, "with_open": 0}
    events = list_events(cfg, league, closed=True)
    pairs = match_events(played, events)
    by_key = {m.event_key: m for m in played}

    def work(item):
        key, ev = item
        m = by_key[key]
        t_snap = snapshot_time(m.kickoff)
        t_open = t_snap - dt.timedelta(hours=open_shift_h)
        start = t_snap - dt.timedelta(hours=12)  # stessa finestra (e cache) qualunque sia lo spostamento
        try:
            hs = {k: price_history(cfg, tok, start, m.kickoff) for k, tok in ev["tokens"].items()}
        except Exception as e:  # noqa: BLE001 - un errore su una partita non deve fermare il backtest
            print(f"[avviso] Polymarket {league} {m.home}-{m.away}: {e}", file=sys.stderr)
            return key, None, None, ev
        op = [price_at(hs[k], t_open, 6) for k in ("1", "X", "2")]
        cl = [price_at(hs[k], m.kickoff, 2) for k in ("1", "X", "2")]
        po = probs_from_prices(*op) if None not in op else None
        pc = probs_from_prices(*cl) if None not in cl else None
        return key, po, pc, ev

    n_open = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for key, po, pc, ev in ex.map(work, pairs.items()):
            m = by_key[key]
            if po:
                m.odds.setdefault("1X2", {})[BOOK] = tuple(1.0 / p for p in po)
                n_open += 1
            if pc:
                m.close.setdefault("1X2", {})[BOOK] = tuple(1.0 / p for p in pc)
    st = {"league": league, "matches": len(played), "pm_events": len(events), "matched": len(pairs),
          "with_open": n_open}
    if verbose:
        print(f"  {league}: partite {st['matches']}, eventi PM {st['pm_events']}, abbinate {st['matched']}, "
              f"con prezzo allo snapshot {n_open}")
    return st

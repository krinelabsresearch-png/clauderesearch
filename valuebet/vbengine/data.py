"""Configurazione e accesso ai dati di football-data.co.uk (solo libreria standard).

Fonti:
  - {base}/fixtures.csv                 partite in programma + quote (snapshot ~2 volte a settimana)
  - {base}/mmz4281/{season}/{lg}.csv    risultati, xG, quote di apertura e di chiusura
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import json
import os
import ssl
import sys
import time
import tomllib
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo

UK = ZoneInfo("Europe/London")
UTC = dt.timezone.utc
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # .../valuebet

# Nelle colonne O/U Pinnacle è "P", nelle 1X2 è "PS".
OU_ALIAS = {"P": "PS"}


# --------------------------------------------------------------------------- config
class Config:
    def __init__(self, raw: dict):
        self.raw = raw
        s, d, b, m, v, k = (raw[x] for x in ("simulation", "data", "books", "model", "value", "staking"))
        self.bankroll = float(s["bankroll"])
        self.days = int(s["days"])
        self.base_url = d["base_url"].rstrip("/")
        self.current_season = d["current_season"]
        self.history_seasons = int(d["history_seasons"])
        self.leagues = list(d["leagues"])
        self.max_snapshot_age_h = float(d["max_snapshot_age_hours"])
        self.min_minutes_before = float(d["min_minutes_before_kickoff"])
        self.bettable = list(b["bettable"])
        self.sharp = list(b["sharp"])
        self.aggregates = list(b["aggregates"])
        self.max_sharp_overround = float(b["max_sharp_overround"])
        # fonti usate solo come riferimento: mai scommettibili, non contano tra i bookmaker (es. Polymarket)
        self.reference_only = list(b.get("reference_only", ["PM"]))
        # riferimenti di conferma: si scommette solo se l'EV è >= 0 anche contro ciascuno di essi (se presente)
        self.confirm = list(b.get("confirm", []))
        # mai scommettibili, anche con bettable = ["*"] (oltre ai riferimenti sharp attivi)
        self.not_bettable = list(b.get("not_bettable", ["PS", "BFE"]))
        self.model = m
        self.markets = list(v["markets"])
        self.w_sharp = float(v["w_market_sharp"])
        self.w_consensus = float(v["w_market_consensus"])
        self.min_ev_sharp = float(v["min_ev_sharp"])
        self.min_ev_consensus = float(v["min_ev_consensus"])
        self.require_agreement = bool(v["require_model_agreement"])
        self.use_consensus = bool(v.get("use_consensus", False))
        self.min_odds = float(v["min_odds"])
        self.max_odds = float(v["max_odds"])
        self.min_books = {mk: int(v.get(f"min_books_{mk}", 3)) for mk in self.markets}
        self.max_outlier_ratio = float(v["max_outlier_ratio"])
        self.kelly_fraction = float(k["kelly_fraction"])
        self.max_stake_pct = float(k["max_stake_pct"])
        self.max_event_pct = float(k["max_event_pct"])
        self.max_open_pct = float(k["max_open_exposure_pct"])
        self.min_stake = float(k["min_stake"])
        self.round_to = float(k["round_to"])
        self.cache_dir = os.path.join(ROOT, "cache")
        self.state_dir = os.path.join(ROOT, "state")
        self.profiles = dict(raw.get("profiles", {}))
        self.profile = None

    def for_profile(self, name: str) -> "Config":
        """Portafoglio: stesse regole, propri bookmaker e propria cartella di stato (state/<nome>)."""
        p = self.profiles[name]
        return self.copy_with(profile=name, bettable=list(p["bettable"]),
                              state_dir=os.path.join(ROOT, "state", name))

    def all_profiles(self) -> list["Config"]:
        return [self.for_profile(n) for n in self.profiles] or [self]

    def copy_with(self, **overrides) -> "Config":
        c = Config(self.raw)
        c.__dict__.update({k: v for k, v in self.__dict__.items() if k != "raw"})
        c.__dict__.update(overrides)
        return c


def load_config(path: str | None = None) -> Config:
    with open(path or os.path.join(ROOT, "config.toml"), "rb") as f:
        return Config(tomllib.load(f))


def prev_season(season: str) -> str:
    a = int(season[:2])
    return f"{a - 1:02d}{a:02d}"


# --------------------------------------------------------------------------- model of a match
@dataclass
class Match:
    league: str
    kickoff: dt.datetime            # timezone-aware, UTC
    home: str
    away: str
    fthg: int | None = None
    ftag: int | None = None
    hxg: float | None = None
    axg: float | None = None
    referee: str = ""
    odds: dict = field(default_factory=dict)    # market -> book -> tuple of decimal odds (pre-match snapshot)
    close: dict = field(default_factory=dict)   # market -> book -> tuple (closing odds)

    @property
    def played(self) -> bool:
        return self.fthg is not None and self.ftag is not None

    @property
    def event_key(self) -> str:
        return f"{self.league}|{self.kickoff.astimezone(UK).date().isoformat()}|{self.home}|{self.away}"


# --------------------------------------------------------------------------- download with cache
def _ssl_context() -> ssl.SSLContext:
    for var in ("SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE"):
        p = os.environ.get(var)
        if p and os.path.exists(p):
            return ssl.create_default_context(cafile=p)
    return ssl.create_default_context()


def fetch(url: str, cache_name: str, cache_dir: str, max_age_s: float) -> tuple[str | None, dt.datetime | None]:
    """Scarica url (seguendo i redirect) con cache su disco. Ritorna (testo, Last-Modified).
    (None, None) se il file non esiste (404). Se la rete fallisce usa la copia in cache, se c'è."""
    os.makedirs(cache_dir, exist_ok=True)
    path = os.path.join(cache_dir, cache_name)
    meta_path = path + ".meta.json"

    def read_cache():
        with open(path, "rb") as f:
            raw = f.read()
        lm = None
        if os.path.exists(meta_path):
            with open(meta_path) as f:
                s = json.load(f).get("last_modified")
            lm = dt.datetime.fromisoformat(s) if s else None
        return _decode(raw), lm

    if os.path.exists(path) and time.time() - os.path.getmtime(path) < max_age_s:
        return read_cache()
    req = urllib.request.Request(url, headers={"User-Agent": "vbengine/1.0 (research; paper trading)"})
    try:
        with urllib.request.urlopen(req, timeout=60, context=_ssl_context()) as r:
            raw = r.read()
            lm_h = r.headers.get("Last-Modified")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None, None
        if os.path.exists(path):
            print(f"[avviso] {url}: HTTP {e.code}, uso la cache", file=sys.stderr)
            return read_cache()
        raise
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        if os.path.exists(path):
            print(f"[avviso] {url}: {e}, uso la cache", file=sys.stderr)
            return read_cache()
        raise
    lm = parsedate_to_datetime(lm_h).astimezone(UTC) if lm_h else None
    with open(path, "wb") as f:
        f.write(raw)
    with open(meta_path, "w") as f:
        json.dump({"url": url, "last_modified": lm.isoformat() if lm else None,
                   "fetched_at": dt.datetime.now(UTC).isoformat()}, f)
    return _decode(raw), lm


def _decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


# --------------------------------------------------------------------------- CSV parsing
def _num(x: str | None) -> float | None:
    if x is None:
        return None
    x = x.strip()
    if not x:
        return None
    try:
        return float(x)
    except ValueError:
        return None


def _odds(row: dict, cols: tuple) -> tuple | None:
    vals = [_num(row.get(c)) for c in cols]
    if any(v is None or v <= 1.0 for v in vals):
        return None
    return tuple(vals)


def detect_books(header: list[str]) -> dict:
    """Ritorna {market: [(book, is_closing, (col, col, ...)), ...]} riconoscendo i prefissi dalle colonne."""
    cols = set(header)
    p1x2 = [c[:-1] for c in header if c.endswith("H") and len(c) > 1
            and c[:-1] + "D" in cols and c[:-1] + "A" in cols]
    pou = [c[:-4] for c in header if c.endswith(">2.5") and c[:-4] + "<2.5" in cols]
    out = {"1X2": [], "OU25": []}
    s1 = set(p1x2)
    for p in p1x2:
        closing = p.endswith("C") and p[:-1] in s1
        book = p[:-1] if closing else p
        out["1X2"].append((book, closing, (p + "H", p + "D", p + "A")))
    s2 = set(pou)
    for p in pou:
        closing = p.endswith("C") and p[:-1] in s2
        book = p[:-1] if closing else p
        out["OU25"].append((OU_ALIAS.get(book, book), closing, (p + ">2.5", p + "<2.5")))
    return out


def _parse_date(d: str, t: str | None) -> dt.datetime | None:
    d = (d or "").strip()
    if not d:
        return None
    day = None
    for fmt in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            day = dt.datetime.strptime(d, fmt)
            break
        except ValueError:
            continue
    if day is None:
        return None
    hh, mm = 15, 0
    if t and ":" in t:
        try:
            hh, mm = (int(x) for x in t.strip().split(":")[:2])
        except ValueError:
            pass
    return day.replace(hour=hh, minute=mm, tzinfo=UK).astimezone(UTC)


def parse_csv(text: str, league_hint: str | None = None) -> list[Match]:
    reader = csv.DictReader(io.StringIO(text))
    header = [h.strip() for h in (reader.fieldnames or [])]
    reader.fieldnames = header
    books = detect_books(header)
    out = []
    for row in reader:
        home, away = (row.get("HomeTeam") or "").strip(), (row.get("AwayTeam") or "").strip()
        ko = _parse_date(row.get("Date"), row.get("Time"))
        if not home or not away or ko is None:
            continue
        hg, ag = _num(row.get("FTHG")), _num(row.get("FTAG"))
        m = Match(league=(row.get("Div") or league_hint or "").strip(), kickoff=ko, home=home, away=away,
                  fthg=int(hg) if hg is not None else None, ftag=int(ag) if ag is not None else None,
                  hxg=_num(row.get("HxG")), axg=_num(row.get("AxG")),
                  referee=(row.get("Referee") or "").strip())
        for market, lst in books.items():
            for book, closing, cols in lst:
                o = _odds(row, cols)
                if o:
                    (m.close if closing else m.odds).setdefault(market, {})[book] = o
        out.append(m)
    return out


# --------------------------------------------------------------------------- high-level loaders
def load_results(cfg: Config, season: str, league: str, max_age_s: float = 3600) -> list[Match]:
    # le stagioni passate non cambiano più: cache lunga
    if season != cfg.current_season:
        max_age_s = 30 * 86400
    text, _ = fetch(f"{cfg.base_url}/mmz4281/{season}/{league}.csv", f"{season}_{league}.csv",
                    cfg.cache_dir, max_age_s)
    return parse_csv(text, league) if text else []


def load_history(cfg: Config, league: str, season: str | None = None) -> tuple[list[Match], list[Match]]:
    """(partite della stagione, partite delle stagioni precedenti) per un campionato."""
    season = season or cfg.current_season
    cur = load_results(cfg, season, league)
    hist, s = [], season
    for _ in range(cfg.history_seasons):
        s = prev_season(s)
        hist += load_results(cfg, s, league)
    return cur, hist


def load_fixtures(cfg: Config, max_age_s: float = 1800) -> tuple[list[Match], dt.datetime | None, str | None]:
    text, lm = fetch(f"{cfg.base_url}/fixtures.csv", "fixtures.csv", cfg.cache_dir, max_age_s)
    return (parse_csv(text) if text else []), lm, text

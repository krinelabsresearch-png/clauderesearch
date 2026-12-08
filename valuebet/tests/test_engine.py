"""Test del motore (solo libreria standard). Esegui da valuebet/:  python3 -m unittest discover -s tests"""
import datetime as dt
import os
import random
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from vbengine import engine, model as mdl  # noqa: E402
from vbengine.data import UTC, Match, detect_books, load_config, parse_csv  # noqa: E402

CSV = """Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,HxG,AxG,B365H,B365D,B365A,BFEH,BFED,BFEA,MaxH,MaxD,MaxA,B365>2.5,B365<2.5,P>2.5,P<2.5,B365CH,B365CD,B365CA,BFECH,BFECD,BFECA,PC>2.5,PC<2.5
I1,05/12/2026,14:00,Alfa,Beta,2,1,1.8,0.9,2.10,3.40,3.60,2.12,3.50,3.80,2.20,3.60,3.90,1.90,1.95,1.92,1.98,2.00,3.40,3.90,2.04,3.55,4.00,1.88,2.02
I1,06/12/2026,19:45,Gamma,Delta,,,,,1.80,3.60,4.50,1.82,3.70,4.80,1.85,3.75,4.90,1.70,2.15,1.72,2.20,,,,,,,,
"""


def cfg_for(tmp=None, **kw):
    c = load_config()
    over = dict(bettable=["B365"], sharp=["PS", "BFE"], min_books={"1X2": 2, "OU25": 2},
                require_agreement=False, w_sharp=1.0, min_ev_sharp=0.0, min_odds=1.01, max_odds=50.0,
                max_outlier_ratio=10.0)
    if tmp:
        over["state_dir"] = tmp
    over.update(kw)
    return c.copy_with(**over)


class TestParsing(unittest.TestCase):
    def test_detect_books_opening_and_closing(self):
        hdr = CSV.splitlines()[0].split(",")
        b = detect_books(hdr)
        x12 = {(bk, cl) for bk, cl, _ in b["1X2"]}
        self.assertIn(("B365", False), x12)
        self.assertIn(("B365", True), x12)
        self.assertIn(("BFE", True), x12)
        ou = {(bk, cl) for bk, cl, _ in b["OU25"]}
        self.assertIn(("PS", False), ou)   # "P" nelle O/U = Pinnacle
        self.assertIn(("PS", True), ou)

    def test_parse_rows(self):
        ms = parse_csv(CSV)
        self.assertEqual(len(ms), 2)
        a, b = ms
        self.assertTrue(a.played)
        self.assertEqual((a.fthg, a.ftag), (2, 1))
        self.assertEqual(a.odds["1X2"]["B365"], (2.10, 3.40, 3.60))
        self.assertEqual(a.close["1X2"]["BFE"], (2.04, 3.55, 4.00))
        self.assertEqual(a.kickoff, dt.datetime(2026, 12, 5, 14, 0, tzinfo=UTC))  # ora UK = UTC in inverno
        self.assertFalse(b.played)
        self.assertNotIn("1X2", b.close)


class TestDevig(unittest.TestCase):
    def test_methods_sum_to_one_and_keep_order(self):
        odds = (1.50, 4.20, 7.00)
        for f in (mdl.devig_power, mdl.devig_shin, mdl.devig_multiplicative):
            p = f(odds)
            self.assertAlmostEqual(sum(p), 1.0, places=9)
            self.assertTrue(p[0] > p[1] > p[2])

    def test_power_shifts_mass_from_longshot(self):
        odds = (1.30, 5.0, 10.0)
        pm, pp = mdl.devig_multiplicative(odds), mdl.devig_power(odds)
        self.assertGreater(pp[0], pm[0])
        self.assertLess(pp[2], pm[2])


class TestModel(unittest.TestCase):
    def test_fit_recovers_stronger_team(self):
        random.seed(1)
        rates = {"Forte": 2.2, "Media": 1.3, "Debole": 0.7}
        teams = list(rates)
        start = dt.datetime(2026, 1, 1, tzinfo=UTC)
        matches = []

        def pois(lam):
            lim, k, p = pow(2.718281828, -lam), 0, 1.0
            while True:
                p *= random.random()
                if p < lim:
                    return k
                k += 1

        for d in range(300):
            h, a = random.sample(teams, 2)
            matches.append(Match("X", start + dt.timedelta(days=d), h, a,
                                 pois(rates[h] * 1.2 / rates[a] ** 0.3), pois(rates[a] / rates[h] ** 0.3)))
        r = mdl.fit_league(matches, start + dt.timedelta(days=301), load_config().model)
        self.assertGreater(r.attack["Forte"], r.attack["Media"])
        self.assertGreater(r.attack["Media"], r.attack["Debole"])
        p = mdl.predict_markets(r, "Forte", "Debole")
        self.assertAlmostEqual(sum(p["1X2"]), 1.0, places=9)
        self.assertGreater(p["1X2"][0], 0.6)
        self.assertAlmostEqual(sum(p["OU25"]), 1.0, places=9)


class TestValueAndStaking(unittest.TestCase):
    def _match(self, b365=(2.30, 3.40, 3.20)):
        m = Match("I1", dt.datetime(2026, 12, 12, 14, tzinfo=UTC), "Alfa", "Beta")
        m.odds["1X2"] = {"B365": b365, "BFE": (2.10, 3.50, 3.90), "BW": (2.05, 3.40, 3.70)}
        return m

    def test_value_found_vs_sharp(self):
        c = cfg_for()
        cs = engine.candidates_for_match(self._match(), None, c)
        self.assertEqual(len(cs), 1)
        self.assertEqual(cs[0]["selection"], "1")      # 2.30 contro quota giusta ~2.13
        fair = mdl.fair_probs((2.10, 3.50, 3.90))[0]
        self.assertAlmostEqual(cs[0]["ev"], fair * 2.30 - 1, places=9)

    def test_model_agreement_filter(self):
        c = cfg_for(require_agreement=True)
        disagree = {"1X2": (0.40, 0.30, 0.30)}
        agree = {"1X2": (0.55, 0.25, 0.20)}
        self.assertEqual(engine.candidates_for_match(self._match(), disagree, c), [])
        self.assertEqual(len(engine.candidates_for_match(self._match(), agree, c)), 1)

    def test_outlier_is_rejected(self):
        c = cfg_for(max_outlier_ratio=1.20)
        self.assertEqual(engine.candidates_for_match(self._match((3.50, 3.40, 3.20)), None, c), [])

    def test_wildcard_bettable_excludes_sharp(self):
        c = cfg_for(bettable=["*"])
        m = self._match()
        self.assertEqual(sorted(engine.bettable_books(m.odds["1X2"], c)), ["B365", "BW"])

    def test_staking_caps(self):
        c = cfg_for(kelly_fraction=1.0, max_stake_pct=0.02, max_event_pct=0.03, max_open_pct=0.30,
                    min_stake=5, round_to=1)
        cand = dict(event_key="e1", p_final=0.6, odds=2.5, ev=0.5)
        (_, stake), = engine.allocate([cand], 10000, 0, {}, c)
        self.assertEqual(stake, 200)                       # limitata al 2%
        two = [dict(cand), dict(cand, ev=0.4)]
        stakes = [s for _, s in engine.allocate(two, 10000, 0, {}, c)]
        self.assertEqual(sum(stakes), 300)                 # limite del 3% per partita
        self.assertEqual(engine.allocate([cand], 10000, 2996, {}, c), [])  # restano 4 € < puntata minima 5 €
        (_, s), = engine.allocate([cand], 10000, 2995, {}, c)
        self.assertEqual(s, 5)                             # restano esattamente 5 €


class TestLedgerCycle(unittest.TestCase):
    def test_settlement_and_clv(self):
        with tempfile.TemporaryDirectory() as tmp:
            c = cfg_for(tmp)
            engine.init_sim(c, now=dt.datetime(2026, 12, 1, tzinfo=UTC))
            ko = dt.datetime(2026, 12, 5, 14, tzinfo=UTC)
            ledger = [{"bet_id": "B0001", "league": "I1", "kickoff": ko.isoformat(), "home": "Alfa",
                       "away": "Beta", "market": "1X2", "selection": "1", "book": "B365", "odds": "2.10",
                       "stake": "100.00", "ev": "0.02", "p_final": "0.49", "status": "open", "pnl": ""}]
            res = parse_csv(CSV)
            orig = engine.load_results
            engine.load_results = lambda *a, **k: res
            try:
                n = engine.settle_open(c, ledger, dt.datetime(2026, 12, 8, tzinfo=UTC))
            finally:
                engine.load_results = orig
            self.assertEqual(n, 1)
            r = ledger[0]
            self.assertEqual(r["status"], "won")
            self.assertAlmostEqual(float(r["pnl"]), 110.0)
            p_close = mdl.fair_probs((2.04, 3.55, 4.00))[0]
            self.assertAlmostEqual(float(r["clv"]), 2.10 * p_close - 1, places=3)
            engine.save_ledger(c, ledger)
            sim = engine.load_sim(c)
            self.assertAlmostEqual(engine.bankroll_now(sim, engine.load_ledger(c)), c.bankroll + 110.0)
            self.assertIn("Simulazione value betting", engine.write_report(c))


class TestTennis(unittest.TestCase):
    def _m(self, **odds):
        from vbengine.tennis import TMatch
        m = TMatch("ATP", dt.date(2025, 5, 1), "X", "ATP250", "Clay", "1st Round", 3, "Alfa A.", "Beta B.",
                   10, 50, "Completed", 0)
        m.odds.update(odds)
        return m

    def test_names(self):
        from vbengine.tennis import name_sim, surname
        self.assertEqual(surname("Auger-Aliassime F."), "augeraliassime")
        self.assertEqual(surname("Cerundolo J.M."), "cerundolo")
        self.assertEqual(name_sim("De Minaur A.", "de Minaur"), 1.0)
        self.assertLess(name_sim("Sinner J.", "Alcaraz"), 0.5)

    def test_value_side_and_reference(self):
        from vbengine.tennis import Strat, candidates
        m = self._m(PS=(1.50, 2.70), B365=(1.45, 3.00), Avg=(1.45, 2.80))
        (c,) = candidates(m, None, Strat(agree=False, min_ev=0.0))
        self.assertEqual((c["side"], c["book"]), (1, "B365"))   # 3.00 contro quota giusta ~2.8
        # senza Pinnacle si usa Betfair; il riferimento non è mai scommettibile
        m2 = self._m(BFE=(1.50, 2.70), B365=(1.45, 3.00), Avg=(1.45, 2.80))
        self.assertEqual(candidates(m2, None, Strat(bettable=("BFE",), agree=False, min_ev=0.0)), [])
        self.assertEqual(len(candidates(m2, None, Strat(agree=False, min_ev=0.0))), 1)

    def test_symmetric_in_winner(self):
        """Scambiare vincitore e perdente non deve cambiare la scelta (niente informazione sul risultato)."""
        from vbengine.tennis import Strat, candidates
        a = self._m(PS=(1.50, 2.70), B365=(1.45, 3.00), Avg=(1.45, 2.80))
        b = self._m(PS=(2.70, 1.50), B365=(3.00, 1.45), Avg=(2.80, 1.45))
        ca, cb = candidates(a, None, Strat(agree=False)), candidates(b, None, Strat(agree=False))
        self.assertEqual((ca[0]["side"], cb[0]["side"]), (1, 0))
        self.assertAlmostEqual(ca[0]["ev"], cb[0]["ev"])


if __name__ == "__main__":
    unittest.main()

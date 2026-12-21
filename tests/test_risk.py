import hashlib
import unittest
from dataclasses import replace
import numpy as np

from repo_risk.curves import GRID, NODES, discount_factors, prices
from repo_risk.engine import ROOT, DecisionBook, book, load_case, scenarios
from repo_risk.policy import evaluate, term_sheets
from repo_risk.validation import HORIZON, WINDOW, backtest, forecast, summarize


class CurveTests(unittest.TestCase):
    def test_flat_curve_matches_closed_form(self):
        flat = np.full(9, 0.045)
        self.assertTrue(
            np.allclose(discount_factors(flat), (1 + 0.045 / 2) ** (-GRID * 2))
        )
        expected = sum(0.045 / 2 / (1.025) ** i for i in range(1, 61)) + 1.025**-60
        self.assertAlmostEqual(
            prices(flat, np.full(9, 0.005), [30])[0], expected, places=12
        )

    def test_every_par_bond_reprices_to_one(self):
        y = np.array([0.04, 0.041, 0.035, 0.034, 0.038, 0.039, 0.043, 0.047, 0.048])
        df = discount_factors(y)
        interpolated = np.interp(GRID, NODES, y)
        np.testing.assert_allclose(df + interpolated / 2 * np.cumsum(df), np.ones(60))

    def test_negative_yields_are_supported(self):
        discounts = discount_factors(np.full(9, -0.001))
        self.assertGreater(discounts[-1], 1)

    def test_invalid_input_rejected(self):
        with self.assertRaises(ValueError):
            discount_factors(np.array([0.01] * 8 + [np.nan]))


class CloseoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case, cls.dates, cls.rates = load_case()
        cls.sc = scenarios(cls.case, cls.dates, cls.rates)
        cls.p = book(cls.case, cls.sc)
        terms, cls.families = evaluate(cls.case, cls.sc, cls.p, cls.rates[-1])
        cls.terms = {x["option"]: x for x in terms}

    def test_frozen_market_data(self):
        path = ROOT / "data" / "treasury.csv"
        # Normalize CRLF for Git for Windows checkouts.
        canonical = path.read_bytes().replace(b"\r\n", b"\n")
        self.assertEqual(
            hashlib.sha256(canonical).hexdigest(),
            "0196ca0fdf38ef0b6c02379d81208f08db8b12033668932a8efe238e4c40e947",
        )
        self.assertEqual(len(self.dates), 2750)

    def test_historical_shape_and_calendar_interest(self):
        n = len(self.dates)
        self.assertEqual(
            len(self.sc.names), (n - 5) + (n - 10) + len(self.case["scenarios"])
        )
        i = 0
        self.assertEqual(
            self.sc.days[i], int((self.dates[5] - self.dates[0]).astype(int))
        )
        self.assertAlmostEqual(
            self.sc.claim_factors[i], 1 + 0.045 * self.sc.days[i] / 360
        )
        j = self.sc.family.index("Disorderly steepener")
        self.assertEqual(self.sc.days[j], 14)

    def test_distinct_agreements_analytic_example(self):
        def arr(x):
            return np.array([x], dtype=float)

        p = DecisionBook(arr(-2), arr(0), arr(-6), arr(1), arr(0.9), arr(0.995))
        # 100 cash, 90 proceeds, two local surplus; separate agreement has six surplus.
        self.assertAlmostEqual(p.exposure(100, 0)[0], 8)
        self.assertAlmostEqual(p.pooled(100, 0)[0], 2)
        p.other_positive = arr(3)
        self.assertAlmostEqual(p.exposure(0, 0)[0], 3)

    def test_exposure_per_scenario_is_reconciled_from_individual_positions(self):
        t = self.case["ticket"]
        pos = [*self.case["positions"], t]
        balances = {}
        for p in pos:
            col = self.case["cost_tenors"].index(p["tenor_years"])
            principal = p["cash_mm"]
            proceeds = (
                principal / (1 - p["haircut_pct"] / 100)
            ) * self.sc.sale_factors[:, col]
            key = p["agreement"]
            balances[key] = (
                balances.get(key, 0) + principal * self.sc.claim_factors - proceeds
            )
        direct = sum(np.clip(x, 0, None) for x in balances.values())
        np.testing.assert_allclose(self.p.exposure(150, 0.02), direct, atol=1e-10)

    def test_wrong_netting_flips_hard_limit_decision(self):
        self.assertLess(self.p.pooled(150, 0.02).max(), 8)
        self.assertGreater(self.p.exposure(150, 0.02).max(), 8)
        self.assertTrue(
            np.all(self.p.pooled(150, 0.02) <= self.p.exposure(150, 0.02) + 1e-12)
        )

    def test_quote_boundaries(self):
        for name, limit in [("Committee quote", 6.8), ("Hard-limit floor", 8)]:
            h = self.terms[name]["haircut_pct"] / 100
            self.assertLessEqual(self.p.exposure(150, h).max(), limit)
            self.assertGreater(self.p.exposure(150, h - 0.0025).max(), limit)
        size = self.terms["Resize ticket"]["cash_mm"]
        self.assertLessEqual(self.p.exposure(size, 0.02).max(), 6.8)
        self.assertGreater(self.p.exposure(size + 1, 0.02).max(), 6.8)
        w = self.terms["Substitute collateral"]["short_share_pct"] / 100
        self.assertLessEqual(self.p.exposure(150, 0.02, w).max(), 6.8)
        self.assertGreater(self.p.exposure(150, 0.02, w - 0.01).max(), 6.8)

    def test_shock_boundary_matches_independent_bump(self):
        bp = self.terms["Desk request"]["parallel_boundary_bp"]
        for delta, expected in [(-0.01, False), (0.01, True)]:
            yields = self.rates[-1]
            factors = prices(
                yields, np.full(9, (bp + delta) / 10000), self.case["cost_tenors"]
            )
            factors *= 1 - np.array(self.case["historical_sale_cost_bp"]) / 10000
            net = {}
            for p in [*self.case["positions"], self.case["ticket"]]:
                col = self.case["cost_tenors"].index(p["tenor_years"])
                bal = p["cash_mm"] * (
                    1 + 0.045 * 14 / 360 - factors[col] / (1 - p["haircut_pct"] / 100)
                )
                net[p["agreement"]] = net.get(p["agreement"], 0) + bal
            self.assertEqual(sum(max(0, x) for x in net.values()) > 8, expected)

    def test_unavailable_quote_is_not_offered(self):
        case = dict(self.case, origination_target_pct_of_limit=1)
        # An uncancellable residual in the other agreement exceeds the soft target.
        portfolio = replace(self.p, other_positive=self.p.other_positive + 1)
        terms = term_sheets(case, portfolio)
        self.assertNotIn("Committee quote", [x[0] for x in terms])

    def test_reject_invalid_terms(self):
        with self.assertRaises(ValueError):
            self.p.exposure(150, 1)
        with self.assertRaises(ValueError):
            self.p.exposure(150, 0.02, 1.1)


class CoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, cls.dates, cls.y = load_case()

    def test_training_window_and_no_future_leakage(self):
        end = WINDOW + HORIZON + 20
        dates, y = self.dates[:end], self.y[:end].copy()
        a = backtest(dates, y)
        y[WINDOW + HORIZON :] += 0.01
        b = backtest(dates, y)
        self.assertEqual(a[0]["hs_var"], b[0]["hs_var"])
        self.assertEqual(a[0]["ewma_var"], b[0]["ewma_var"])
        self.assertNotEqual(a[0]["realized_loss"], b[0]["realized_loss"])
        self.assertEqual(a[0]["end"], a[1]["origin"])
        self.assertEqual(a[0]["origin"], str(dates[WINDOW + HORIZON - 1]))

    def test_historical_quantile_recomputed(self):
        history = self.y[: WINDOW + HORIZON]
        with self.assertRaises(ValueError):
            forecast(history[:-1])
        losses = (
            1 - prices(history[-1], history[HORIZON:] - history[:-HORIZON], [30])[:, 0]
        )
        self.assertAlmostEqual(forecast(history)[0], np.sort(losses)[495])

    def test_quantile_loss_penalizes_underforecast(self):
        r = [{"realized_loss": 0.02, "hs_var": 0.01, "ewma_var": 0.03}]
        hs, other = summarize(r)
        self.assertAlmostEqual(hs["pinball_bp"], 99)
        self.assertAlmostEqual(other["pinball_bp"], 1)

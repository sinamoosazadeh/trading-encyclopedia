"""Stdlib unittest suite: `python3 -m unittest discover -s tests -v`.

No network and no third-party packages required.
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from classifier import classify  # noqa: E402
from config import CATEGORIES  # noqa: E402
from utils import deduplicate, get_access_level  # noqa: E402


class TestClassifyRelevanceGate(unittest.TestCase):
    def test_biomedical_prediction_leakage_dropped(self):
        self.assertEqual(
            classify("Highly accurate protein structure prediction with AlphaFold."),
            [],
        )

    def test_biomedical_accumulation_dropped(self):
        self.assertEqual(
            classify("Obesity is associated with macrophage accumulation in adipose tissue."),
            [],
        )

    def test_chemical_distribution_dropped(self):
        self.assertEqual(
            classify("The distribution and chemical composition of lipoproteins"),
            [],
        )

    def test_weather_forecast_optimization_dropped(self):
        self.assertNotIn(
            "A03_Prediction_Forecasting",
            classify("Weather forecast optimization for renewable energy grids"),
        )

    def test_method_paper_without_finance_word_kept(self):
        self.assertIn("A01_Optimization",
                      classify("Random search for hyper-parameter optimization"))

    def test_econometrics_unit_root_kept(self):
        cats = classify(
            "Distribution of the Estimators for Autoregressive Time Series "
            "with a Unit Root")
        self.assertIn("A05_Probability_Statistics_Econometrics", cats)
        self.assertNotIn("F03_Wyckoff_VSA", cats)

    def test_finance_forecasting_kept(self):
        cats = classify("Forecasting stock market volatility with GARCH models")
        self.assertIn("A03_Prediction_Forecasting", cats)
        self.assertIn("A05_Probability_Statistics_Econometrics", cats)

    def test_limit_order_book_deep_learning(self):
        cats = classify(
            "Deep learning for limit order book prediction "
            "in high frequency trading")
        self.assertIn("C01_Market_Microstructure_LOB", cats)

    def test_market_profile(self):
        self.assertIn("F01_MarketProfile_AuctionTheory",
                      classify("Market profile TPO and value area concepts"))


class TestDeduplicate(unittest.TestCase):
    def test_same_doi_dropped(self):
        items = [
            {"title": "Paper One", "doi": "10.1000/xyz"},
            {"title": "Paper One (publisher version)", "doi": "10.1000/XYZ"},
        ]
        self.assertEqual(len(deduplicate(items)), 1)

    def test_long_titles_sharing_80_char_prefix_both_kept(self):
        # Regression: the old [:80] title key silently dropped the second.
        prefix = "empirical study of trading systems and market behaviour "
        items = [
            {"title": (prefix * 4) + "alpha variant results", "doi": ""},
            {"title": (prefix * 4) + "beta variant results", "doi": ""},
        ]
        self.assertEqual(len(deduplicate(items)), 2)


class TestAccessLevel(unittest.TestCase):
    def test_arxiv_host_open(self):
        item = {"url": "https://arxiv.org/abs/2401.00001", "open_access": False}
        self.assertEqual(get_access_level(item), "OPEN")

    def test_doi_unknown_without_oa_flag(self):
        item = {"url": "https://doi.org/10.1000/xyz", "open_access": False}
        self.assertEqual(get_access_level(item), "UNKNOWN")

    def test_sciencedirect_partial(self):
        item = {"url": "https://www.sciencedirect.com/science/article/pii/S1",
                "open_access": False}
        self.assertEqual(get_access_level(item), "PARTIAL")

    def test_host_suffix_trick_not_open(self):
        item = {"url": "https://arxiv.org.evil.example/abs/1",
                "open_access": False}
        self.assertNotEqual(get_access_level(item), "OPEN")

    def test_query_string_trick_not_open(self):
        item = {"url": "https://evil.example/?u=https://arxiv.org/abs/1",
                "open_access": False}
        self.assertNotEqual(get_access_level(item), "OPEN")


class TestConfigTaxonomy(unittest.TestCase):
    def test_fifty_categories_1661_queries(self):
        self.assertEqual(len(CATEGORIES), 50)
        self.assertEqual(sum(len(v) for v in CATEGORIES.values()), 1661)


class TestImportSafety(unittest.TestCase):
    def test_utils_imports_with_fresh_home(self):
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, HOME=home)
            proc = subprocess.run(
                [sys.executable, "-c", "import utils; print('ok')"],
                cwd=str(Path(__file__).resolve().parent.parent),
                env=env, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("ok", proc.stdout)


if __name__ == "__main__":
    unittest.main()

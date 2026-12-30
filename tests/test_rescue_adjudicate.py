"""Unit tests for blind adjudication layer 1/2 (no network, no big files)."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import rescue_adjudicate as adj  # noqa: E402


class TestDomainJudge(unittest.TestCase):
    def test_clearly_relevant(self):
        v, fin, off = adj.domain_judge(
            "Momentum and volatility in the stock market",
            "We study a portfolio of equities ranked by momentum; "
            "transaction cost and liquidity affect the strategy.",
            "Journal of Finance")
        self.assertEqual(v, "RELEVANT")
        self.assertGreaterEqual(fin, 3)
        self.assertEqual(off, 0)

    def test_clearly_irrelevant(self):
        v, fin, off = adj.domain_judge(
            "Protein folding prediction with deep learning",
            "We evaluate a method on protein sequences; enzyme and "
            "antibody interactions are modeled with a novel architecture.",
            "Nature")
        self.assertEqual(v, "IRRELEVANT")
        self.assertEqual(fin, 0)
        self.assertGreaterEqual(off, 3)

    def test_borderline_on_mixed_or_weak(self):
        v, _fin, _off = adj.domain_judge(
            "A study of river flow", "We analyze seasonal patterns.", "")
        self.assertEqual(v, "BORDERLINE")
        v2, _f2, _o2 = adj.domain_judge(
            "Stock and protein arrays",
            "market and enzyme in one abstract", "")
        self.assertEqual(v2, "BORDERLINE")


class TestDispositions(unittest.TestCase):
    def test_no_evidence_never_rejected(self):
        res = adj.adjudicate_record({
            "evidence_level": "metadata_only",
            "title": "Protein folding in cells",
            "abstract": None, "venue": "Cell", "source_used": "Crossref"})
        self.assertEqual(res["disposition"], "HOLD_NO_EVIDENCE")

    def test_fetch_failed_never_rejected(self):
        res = adj.adjudicate_record({
            "evidence_level": "fetch_failed",
            "title": "", "abstract": None, "venue": "", "source_used": None})
        self.assertEqual(res["disposition"], "HOLD_NO_EVIDENCE")

    def test_irrelevant_with_abstract_rejected(self):
        res = adj.adjudicate_record({
            "evidence_level": "abstract",
            "title": "Protein folding prediction",
            "abstract": "protein enzyme antibody peptide folding method",
            "venue": "Nature", "source_used": "OpenAlex"})
        self.assertEqual(res["disposition"], "REJECT_FINAL")

    def test_borderline_held(self):
        res = adj.adjudicate_record({
            "evidence_level": "abstract",
            "title": "Seasonal patterns",
            "abstract": "we analyze seasonal patterns in a dataset",
            "venue": "", "source_used": "OpenAlex"})
        self.assertEqual(res["disposition"], "HOLD_BORDERLINE_DOMAIN")


class TestCategoryAssignment(unittest.TestCase):
    TAX = {
        "X01_Test": ["momentum trading strategy portfolio ranking",
                       "mean reversion stock trading"],
        "X02_Other": ["protein folding prediction method"],
    }

    def test_witness_match(self):
        tax = adj.build_taxonomy_index(self.TAX)
        got = adj.assign_category(
            "Momentum trading strategy",
            "a momentum trading strategy portfolio ranking approach", tax)
        self.assertIsNotNone(got)
        cat, query, matched, score = got
        self.assertEqual(cat, "X01_Test")
        self.assertGreaterEqual(score, 0.5)
        self.assertIn("momentum", matched)

    def test_no_match_returns_none(self):
        tax = adj.build_taxonomy_index(self.TAX)
        self.assertIsNone(adj.assign_category("zzz", "unrelated words here", tax))

    def test_accept_requires_witness(self):
        tax = adj.build_taxonomy_index(self.TAX)
        res = adj.adjudicate_with_taxonomy({
            "evidence_level": "abstract", "source_used": "OpenAlex",
            "title": "Momentum in stock market portfolios",
            "abstract": "stock market portfolio momentum dividend yield "
                        "investor behavior and market liquidity study",
            "venue": "Journal of Finance"}, tax)
        self.assertIn(res["disposition"],
                      ("ACCEPT_RESCUED", "HOLD_RELEVANT_NO_CATEGORY"))


if __name__ == "__main__":
    unittest.main()

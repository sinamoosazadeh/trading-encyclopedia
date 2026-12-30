"""Phase-5 promotion unit tests (stdlib only, no network)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import promote_phase5 as pp  # noqa: E402


CAND10 = ["Title X", "Author A", "2020", "12", "Journal Y", "42",
          "Crossref", "OPEN", "some query", "[LINK](https://doi.org/10.1/abc)"]


class TestConvertRow(unittest.TestCase):
    def test_drops_pages_venue_access(self):
        self.assertEqual(
            pp.convert_row(CAND10),
            ["Title X", "Author A", "2020", "42", "Crossref", "some query",
             "[LINK](https://doi.org/10.1/abc)"])


class TestCitedValue(unittest.TestCase):
    def test_numbers_and_placeholders(self):
        self.assertEqual(pp.cited_value("1,275"), 1275)
        self.assertEqual(pp.cited_value("-"), 0)
        self.assertEqual(pp.cited_value(""), 0)


class TestPlanPromotion(unittest.TestCase):
    def test_live_gated_promoted_dead_excluded_already_skipped(self):
        cand = {
            "https://a/1": ("C1", CAND10),
            "https://a/2": ("C1", CAND10),
            "https://a/3": ("C2", CAND10),
            "https://a/4": ("C2", CAND10),
            "https://a/5": ("C2", CAND10),
        }
        verdicts = {"https://a/1": "LIVE", "https://a/2": "GATED",
                    "https://a/3": "DEAD", "https://a/4": "TIMEOUT",
                    "https://a/5": "LIVE"}
        promote, skip, excluded = pp.plan_promotion(
            cand, verdicts, {"https://a/5"})
        self.assertEqual(sorted(promote), ["https://a/1", "https://a/2"])
        self.assertEqual(skip, ["https://a/5"])
        self.assertEqual(dict(excluded), {"DEAD": 1, "TIMEOUT": 1})

    def test_missing_verdict_excluded(self):
        cand = {"https://a/1": ("C1", CAND10)}
        promote, skip, excluded = pp.plan_promotion(cand, {}, set())
        self.assertEqual(promote, {})
        self.assertEqual(dict(excluded), {"NO_VERDICT": 1})


class TestSplitExistingFile(unittest.TestCase):
    def test_separator_with_colon_stays_in_head(self):
        import tempfile
        content = ("# C1\n\n> note | Items: **1** |\n\n"
                   "| Title | Authors | Year | Cited | Src | Query | Link |\n"
                   "|-------|---------|------|------:|-----|-------|------|\n"
                   "| T | A | 2000 | 5 | Crossref | q | [LINK](https://x/1) |\n")
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False,
                                         encoding="utf-8") as fh:
            fh.write(content)
            path = fh.name
        head, data = pp.split_existing_file(path)
        self.assertEqual(len(data), 1)
        self.assertEqual(len(head), 6)


if __name__ == "__main__":
    unittest.main()

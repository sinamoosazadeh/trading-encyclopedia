"""Unit tests for Phase-5 candidate builder repairs (no network)."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import build_phase5 as bp  # noqa: E402


class TestRepairs(unittest.TestCase):
    def test_src_expanded(self):
        cells = ["T", "A", "1995", "-", "V", "10", "Cros", "?"]
        fixed, repairs = bp.repair_record(cells, {})
        self.assertEqual(fixed[6], "Crossref")
        self.assertTrue(any(r.startswith("src_expanded") for r in repairs))

    def test_truncated_title_repaired_and_logged(self):
        cells = ["Controlling the False Discovery Rate: A Practical",
                 "Benjamini", "1995", "12", "JRSS", "96727", "Crossref", "?"]
        fetched = {"title": "Controlling the False Discovery Rate: "
                            "A Practical and Powerful Approach"}
        fixed, repairs = bp.repair_record(cells, fetched)
        self.assertEqual(fixed[0], fetched["title"])
        self.assertTrue(any(r.startswith("title_untruncated") for r in repairs))

    def test_healthy_values_untouched(self):
        cells = ["Exact Title Here", "Auth", "2001", "-", "Venue", "5",
                 "OpenAlex", "OPEN"]
        fixed, repairs = bp.repair_record(
            cells, {"title": "Different Fetched Title", "year": 1999})
        self.assertEqual(fixed[0], "Exact Title Here")
        self.assertEqual(fixed[2], "2001")
        self.assertEqual(repairs, [])

    def test_placeholder_year_filled(self):
        cells = ["T", "A", "-", "-", "V", "-", "arXiv", "?"]
        fixed, repairs = bp.repair_record(cells, {"year": 2020, "cited": 7})
        self.assertEqual(fixed[2], "2020")
        self.assertEqual(fixed[5], "7")
        self.assertEqual(len(repairs), 2)


class TestPickRow(unittest.TestCase):
    def test_prefers_assigned_category(self):
        occ = {"rows": {
            "A01_X": ["t1", "a", "2000", "-", "v", "999", "Crossref", "?"],
            "B02_Y": ["t2", "a", "2001", "-", "v", "1", "Crossref", "?"],
        }, "old_categories": ["A01_X", "B02_Y"]}
        self.assertEqual(bp.pick_stored_row(occ, "B02_Y")[0], "t2")

    def test_fallback_most_cited(self):
        occ = {"rows": {
            "A01_X": ["t1", "a", "2000", "-", "v", "999", "Crossref", "?"],
            "B02_Y": ["t2", "a", "2001", "-", "v", "1", "Crossref", "?"],
        }, "old_categories": ["A01_X", "B02_Y"]}
        self.assertEqual(bp.pick_stored_row(occ, "ZZZ")[0], "t1")

    def test_md_cell_strips_carriage_returns_and_pipes(self):
        self.assertEqual(bp.md_cell("a\rb\nc|d"), "a b c-d")


if __name__ == "__main__":
    unittest.main()

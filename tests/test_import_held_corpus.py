"""Unit tests for import_held_corpus.fill_record (synthetic records only)."""
import sys
import pathlib
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import import_held_corpus as ih
import rescue_adjudicate as ra

TAXONOMY = ra.build_taxonomy_index({
    "X01_Test": ["alpha beta gamma trading", "delta epsilon zeta markets"],
})

OLD = ["Old Title", "Jane Doe; John Roe", "2019", "1-9", "Some Venue",
       "42", "Crossref", "-", "[LINK](https://example.org/x)"]


class TestFillRecord(unittest.TestCase):
    def test_evidence_wins_for_title_year_cited(self):
        ev = {"title": "Fresh Title", "abstract": "alpha beta gamma",
              "year": 2021, "cited": 7, "evidence_level": "abstract",
              "source_used": "OpenAlex"}
        cells, srcs, cat, query, score = ih.fill_record(
            "https://example.org/x", OLD, ev, TAXONOMY)
        self.assertEqual(cells[0], "Fresh Title")
        self.assertEqual(cells[2], "2021")
        self.assertEqual(cells[3], "7")
        self.assertEqual(srcs["title"], "evidence")
        self.assertEqual(srcs["year"], "evidence")
        self.assertEqual(srcs["cited"], "evidence")

    def test_old_fallback_and_placeholders(self):
        old = ["Old Title", "-", "-", "1-9", "V", "-", "-", "-",
               "[LINK](https://example.org/y)"]
        cells, srcs, cat, query, score = ih.fill_record(
            "https://example.org/y", old, None, TAXONOMY)
        self.assertEqual(cells[0], "Old Title")
        self.assertEqual(cells[1], "-")   # authors genuinely absent -> '-'
        self.assertEqual(cells[2], "-")
        self.assertEqual(cells[3], "0")   # cited last-resort default
        self.assertEqual(cells[4], "-")
        self.assertEqual(srcs["authors"], "-")

    def test_src_truncation_expanded(self):
        old = list(OLD)
        old[6] = "Cros"
        cells, srcs, *_ = ih.fill_record(
            "https://example.org/x", old, None, TAXONOMY)
        self.assertEqual(cells[4], "Crossref")
        self.assertEqual(srcs["src"], "old")

    def test_matcher_assigns_strong_witness(self):
        ev = {"title": "alpha beta gamma", "abstract": "trading systems",
              "evidence_level": "abstract"}
        _cells, _s, cat, query, score = ih.fill_record(
            "https://example.org/x", OLD, ev, TAXONOMY)
        self.assertEqual(cat, "X01_Test")
        self.assertEqual(query, "alpha beta gamma trading")

    def test_no_witness_goes_to_other(self):
        ev = {"title": "quantum chromatic polynomials", "abstract": "graphs",
              "evidence_level": "abstract"}
        _cells, _s, cat, query, _score = ih.fill_record(
            "https://example.org/z", OLD, ev, TAXONOMY)
        self.assertEqual(cat, ih.OTHER)
        self.assertEqual(query, "-")

    def test_link_cell_verbatim_and_sanitised_title(self):
        old = list(OLD)
        old[0] = "Bad | Title\rwith CR"
        cells, *_ = ih.fill_record(
            "https://example.org/x?a=1&b=2", old, None, TAXONOMY)
        self.assertEqual(cells[6], "[LINK](https://example.org/x?a=1&b=2)")
        self.assertNotIn("|", cells[0])
        self.assertNotIn("\r", cells[0])


if __name__ == "__main__":
    unittest.main()

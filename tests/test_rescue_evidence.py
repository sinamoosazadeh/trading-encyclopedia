"""Unit tests for Phase-5 rescue extractors (no network)."""
import os
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import rescue_evidence as ev  # noqa: E402


class TestExtractors(unittest.TestCase):
    def test_doi_from_doi_org(self):
        self.assertEqual(
            ev.extract_doi("https://doi.org/10.2139/ssrn.2964248"),
            "10.2139/ssrn.2964248")

    def test_doi_from_publisher_pdfdirect(self):
        self.assertEqual(
            ev.extract_doi(
                "https://onlinelibrary.wiley.com/doi/pdfdirect/"
                "10.1111/j.1540-6261.1991.tb03747.x"),
            "10.1111/j.1540-6261.1991.tb03747.x")

    def test_arxiv_ids(self):
        self.assertEqual(ev.extract_arxiv("https://arxiv.org/pdf/1312.0876v1"),
                         "1312.0876")
        self.assertEqual(ev.extract_arxiv("https://arxiv.org/abs/2107.03701"),
                         "2107.03701")

    def test_no_doi_in_core_download(self):
        self.assertIsNone(ev.extract_doi("https://core.ac.uk/download/123.pdf"))

    def test_strip_jats(self):
        self.assertEqual(ev.strip_jats("<jats:p>Hello <jats:italic>x</jats:italic></jats:p>"),
                         "Hello x")
        self.assertIsNone(ev.strip_jats(""))

    def test_inverted_index_reconstruction(self):
        inv = {"this": [0], "is": [1], "finance": [2]}
        self.assertEqual(ev.inv_index_to_text(inv), "this is finance")

    def test_load_dotenv_does_not_override(self):
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / ".env"
            p.write_text("RESCUE_TEST_KEY=abc123\n", encoding="utf-8")
            os.environ.pop("RESCUE_TEST_KEY", None)
            ev.load_dotenv(str(p))
            self.assertEqual(os.environ.get("RESCUE_TEST_KEY"), "abc123")
            del os.environ["RESCUE_TEST_KEY"]

    def test_title_contained_truncated(self):
        self.assertTrue(ev.title_contained(
            "Uniform approximation of the Cox-Ingersoll-Ross process",
            "Uniform approximation of the Cox-Ingersoll-Ross process in practice"))
        self.assertFalse(ev.title_contained(
            "Uniform approximation of the Cox-Ingersoll-Ross process",
            "Deep learning for image segmentation"))

    def test_arxiv_doi(self):
        self.assertEqual(ev.arxiv_doi("1312.0876"), "10.48550/arXiv.1312.0876")

    def test_no_identifier_no_title(self):
        r = ev.fetch_evidence("https://example.org/some/landing", "", "", 1)
        self.assertEqual(r["evidence_level"], "fetch_failed")
        self.assertEqual(r["errors"], ["no_identifier_or_title"])

    def test_throttle_slots_increase(self):
        ev._last.pop("api.openalex.org", None)
        ev._throttle("api.openalex.org")
        first = ev._last["api.openalex.org"]
        ev._throttle("api.openalex.org")
        self.assertGreaterEqual(ev._last["api.openalex.org"] - first, 0.14)

    def test_prefer_abstract_fallback(self):
        import unittest.mock as mock
        meta = {"title": "T", "abstract": None, "venue": "V",
                "year": 2020, "cited": 1}
        abstr = {"title": "T", "abstract": "Real abstract text.",
                 "venue": "V", "year": 2020, "cited": 2}
        url = "https://doi.org/10.1000/test123"
        with mock.patch.object(ev, "ev_crossref", return_value=dict(meta)), \
             mock.patch.object(ev, "ev_openalex", return_value=dict(abstr)):
            r1 = ev.fetch_evidence(url, "Crossref", "", 1)
            self.assertEqual(r1["evidence_level"], "metadata_only")
            self.assertEqual(r1["source_used"], "Crossref")
            r2 = ev.fetch_evidence(url, "Crossref", "", 1,
                                   prefer_abstract=True)
            self.assertEqual(r2["evidence_level"], "abstract")
            self.assertEqual(r2["source_used"], "OpenAlex")


if __name__ == "__main__":
    unittest.main()

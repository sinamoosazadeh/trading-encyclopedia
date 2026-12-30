"""Phase-3 link checker unit tests (stdlib only, no network)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import link_checker as lc  # noqa: E402


class TestClassifyStatus(unittest.TestCase):
    def test_live_codes(self):
        for code in (200, 201, 204, 301, 302, 307):
            self.assertEqual(lc.classify_status(code), "LIVE")

    def test_dead_codes(self):
        self.assertEqual(lc.classify_status(404), "DEAD")
        self.assertEqual(lc.classify_status(410), "DEAD")

    def test_gated_codes(self):
        self.assertEqual(lc.classify_status(401), "GATED")
        self.assertEqual(lc.classify_status(403), "GATED")

    def test_rate_limited_and_server_error(self):
        self.assertEqual(lc.classify_status(429), "RATE_LIMITED")
        self.assertEqual(lc.classify_status(500), "SERVER_ERROR")
        self.assertEqual(lc.classify_status(503), "SERVER_ERROR")

    def test_other_client_and_none(self):
        self.assertEqual(lc.classify_status(422), "CLIENT_ERROR")
        self.assertEqual(lc.classify_status(None), "UNREACHABLE")


class TestClassifyException(unittest.TestCase):
    def test_timeout(self):
        self.assertEqual(lc.classify_exception(TimeoutError("timed out")), "TIMEOUT")

    def test_unknown_defaults_unreachable(self):
        self.assertEqual(lc.classify_exception(ValueError("boom")), "UNREACHABLE")


class TestSuggest(unittest.TestCase):
    def test_non_dead_has_no_suggestion(self):
        self.assertEqual(lc.suggest("https://github.com/x/y", "LIVE"), "")

    def test_github_dead_suggests_api(self):
        s = lc.suggest("https://github.com/someowner/somerepo", "DEAD")
        self.assertIn("api.github.com/repos/someowner/somerepo", s)

    def test_doi_dead_suggests_crossref(self):
        s = lc.suggest("https://doi.org/10.1000/xyz123", "DEAD")
        self.assertIn("api.crossref.org/works/10.1000/xyz123", s)


class TestReadUrlsFile(unittest.TestCase):
    def test_comments_blanks_and_dupes(self):
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False,
                                         encoding="utf-8") as fh:
            fh.write("# comment\n\nhttps://a.example/1\nhttps://a.example/1\n")
            fh.write("  https://b.example/2  \n# trailing\n")
            path = fh.name
        self.assertEqual(lc.read_urls_file(path),
                         ["https://a.example/1", "https://b.example/2"])

    def test_collect_file_targets_shape(self):
        t = lc.collect_file_targets(["https://a.example/1"])
        self.assertEqual(t["https://a.example/1"]["src"], "urls-file")
        self.assertEqual(t["https://a.example/1"]["cats"], [])


if __name__ == "__main__":
    unittest.main()

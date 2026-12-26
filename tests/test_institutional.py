"""Phase-2 institutional registry tests (stdlib only, no network).

Run: python3 -m unittest discover -s tests -v
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import institutional_registry as reg  # noqa: E402
from config import CATEGORIES  # noqa: E402
from utils import is_valid_url  # noqa: E402


class TestRegistryIntegrity(unittest.TestCase):
    def test_entries_nonempty_with_valid_urls(self):
        self.assertGreaterEqual(len(reg.ENTRIES), 50)
        for e in reg.ENTRIES:
            self.assertTrue(is_valid_url(e["url"]), e["id"])
            self.assertIn(e["access_level"], ("OPEN", "PARTIAL", "GATED"))
            self.assertTrue(e["categories"], e["id"])

    def test_entry_categories_exist(self):
        for e in reg.ENTRIES:
            for cat in e["categories"]:
                self.assertIn(cat, CATEGORIES, "%s -> %s" % (e["id"], cat))

    def test_pinned_queries_exist_in_taxonomy(self):
        all_queries = {q for qs in CATEGORIES.values() for q in qs}
        for e in reg.ENTRIES:
            for q in e.get("queries") or []:
                self.assertIn(q, all_queries, "%s -> %r" % (e["id"], q))

    def test_no_duplicate_entry_ids_or_urls(self):
        ids = [e["id"] for e in reg.ENTRIES]
        urls = [e["url"] for e in reg.ENTRIES]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(urls), len(set(urls)))


class TestRegistryMatching(unittest.TestCase):
    def test_itch_query_matches_nasdaq(self):
        hits = reg.entries_for("NASDAQ ITCH 5.0 full depth stream",
                               category="H05_MarketData_Feeds_Architecture")
        self.assertTrue(any(h["id"] == "nasdaq-itch-5.0" for h in hits))

    def test_spoofing_query_matches_sec(self):
        hits = reg.entries_for("spoofing layering enforcement action",
                               category="H03_Regulation_Compliance_Integrity")
        self.assertTrue(any(h["source"].startswith("U.S. SEC") for h in hits))

    def test_span_query_matches_cme(self):
        hits = reg.entries_for("SPAN margin methodology CME",
                               category="C06_Trade_Lifecycle_Clearing")
        self.assertTrue(any(h["id"] == "cme-span-methodology" for h in hits))

    def test_mica_query_matches_regulation(self):
        hits = reg.entries_for("MiCA regulation crypto markets EU",
                               category="H01_Crypto_DeFi_OnChain")
        self.assertTrue(any(h["id"] == "mica-regulation" for h in hits))

    def test_unrelated_query_returns_nothing(self):
        # A query with no institutional vocabulary must not force a match.
        hits = reg.entries_for("quantum chromodynamics lattice simulation",
                               category="A02_Simulation")
        self.assertEqual(hits, [])


class TestInstitutionalConnectorOffline(unittest.TestCase):
    def test_registry_layer_shape_without_network(self):
        import api_institutional as api  # noqa: E402
        items = api._registry_items("CME MDP 3.0 SBE encoding", limit=5)
        self.assertTrue(items)
        for it in items:
            self.assertEqual(it["source"], "Institutional")
            self.assertTrue(is_valid_url(it["url"]))
            self.assertIn("title", it)


if __name__ == "__main__":
    unittest.main()

"""Unit tests for blind audit sampling (no network, synthetic rows)."""
import pathlib
import random
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import rescue_audit_sample as ras  # noqa: E402


def _rows():
    rows = []
    for d, n in [("ACCEPT_RESCUED", 10), ("REJECT_FINAL", 5),
                 ("HOLD_NO_EVIDENCE", 3)]:
        for i in range(n):
            rows.append({"url": f"http://x/{d}/{i}", "disposition": d,
                         "domain": "-", "category": "-", "query": "-",
                         "witness": "-", "evidence_level": "abstract",
                         "queue": "HOLD_BORDERLINE"})
    return rows


class TestDrawSample(unittest.TestCase):
    def test_sizes_respected(self):
        picked = ras.draw_sample(
            _rows(), {"ACCEPT_RESCUED": 4, "REJECT_FINAL": 99}, seed=1)
        self.assertEqual(len(picked), 9)  # 4 + 5 (capped), HOLD_NO_EVIDENCE 0
        self.assertTrue(all(r["url"] for r in picked))

    def test_deterministic(self):
        a = ras.draw_sample(_rows(), {"ACCEPT_RESCUED": 10}, seed=42)
        b = ras.draw_sample(_rows(), {"ACCEPT_RESCUED": 10}, seed=42)
        self.assertEqual([r["url"] for r in a], [r["url"] for r in b])

    def test_seed_changes_order_or_pick(self):
        a = ras.draw_sample(_rows(), {"ACCEPT_RESCUED": 5}, seed=1)
        b = ras.draw_sample(_rows(), {"ACCEPT_RESCUED": 5}, seed=2)
        self.assertNotEqual({r["url"] for r in a}, {r["url"] for r in b})


if __name__ == "__main__":
    unittest.main()

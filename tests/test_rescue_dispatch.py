"""Unit tests for Phase-5 dispatcher planning logic (no network)."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import rescue_dispatch as rd  # noqa: E402


class TestDispatchPlan(unittest.TestCase):
    def setUp(self):
        self.queues = {
            "ACCEPT_CANDIDATE": [f"a{i}" for i in range(5)],
            "HOLD_BORDERLINE": [f"h{i}" for i in range(4500)],
            "REJECT_CANDIDATE": [f"r{i}" for i in range(10)],
        }

    def test_expected_rows_tail(self):
        self.assertEqual(rd.expected_rows(4500, 4000), 500)
        self.assertEqual(rd.expected_rows(4500, 0), 2000)
        self.assertEqual(rd.expected_rows(4500, 4500), 0)

    def test_covered_prefix(self):
        self.assertEqual(rd.covered_prefix(["a", "b", "c"], {"a", "b"}), 2)
        self.assertEqual(rd.covered_prefix(["a", "b"], {"b"}), 0)

    def test_complete_queue_skipped(self):
        urls = {"ACCEPT_CANDIDATE": set(self.queues["ACCEPT_CANDIDATE"])}
        plan = rd.plan_dispatch(self.queues, {}, urls, inflight=0)
        self.assertEqual(plan[0][0], "HOLD_BORDERLINE")

    def test_incomplete_file_first_and_inflight_skip(self):
        urls = {"HOLD_BORDERLINE": set(self.queues["HOLD_BORDERLINE"][:500])}
        files = {"HOLD_BORDERLINE": {0: 500}}
        queues = {"ACCEPT_CANDIDATE": self.queues["ACCEPT_CANDIDATE"],
                  "HOLD_BORDERLINE": self.queues["HOLD_BORDERLINE"],
                  "REJECT_CANDIDATE": []}
        urls["ACCEPT_CANDIDATE"] = set(self.queues["ACCEPT_CANDIDATE"])
        plan0 = rd.plan_dispatch(queues, files, urls, inflight=0)
        self.assertEqual(plan0[0], ("HOLD_BORDERLINE", 0, 2000))
        plan1 = rd.plan_dispatch(queues, files, urls, inflight=1)
        self.assertNotIn(("HOLD_BORDERLINE", 0, 2000), plan1)
        self.assertEqual(len(plan1), 2)

    def test_no_slots_when_saturated(self):
        plan = rd.plan_dispatch(self.queues, {}, {}, inflight=3)
        self.assertEqual(plan, [])

    def test_candidates_resume_then_continue_grid(self):
        qurls = [f"h{i}" for i in range(10000)]
        covered = set(qurls[:800])  # slice 0 partial
        prefix, cands = rd.build_candidates(
            "HOLD_BORDERLINE", qurls, {0: 800}, covered)
        self.assertEqual(prefix, 800)
        self.assertEqual(cands[0], (0, 2000))
        self.assertEqual(cands[1], (2000, 2000))
        self.assertEqual(cands[2], (4000, 2000))


if __name__ == "__main__":
    unittest.main()

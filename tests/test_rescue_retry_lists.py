"""Unit tests for retry-list chunking (no network)."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import rescue_retry_lists as rl  # noqa: E402


class TestRetryLists(unittest.TestCase):
    def test_chunked(self):
        chunks = list(rl.chunked(list(range(4500)), 2000))
        self.assertEqual([len(c) for c in chunks], [2000, 2000, 500])

    def test_chunked_empty(self):
        self.assertEqual(list(rl.chunked([], 2000)), [])


if __name__ == "__main__":
    unittest.main()

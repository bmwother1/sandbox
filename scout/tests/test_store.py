import dataclasses
import time
import unittest

from scout.market.base import Bar
from scout.sources.base import Document
from scout.store import Mention, Store

NOW = time.time()


def doc(i):
    return Document(
        id=f"d{i}", source="test", venue="wsb", author=f"u{i}", text=f"buy $GME {i}",
        created_utc=NOW - i * 60, score=i, num_comments=i,
    )


class TestStore(unittest.TestCase):
    def setUp(self):
        self.store = Store(":memory:")

    def test_document_writes_are_idempotent(self):
        """Social APIs return overlapping pages constantly; re-ingesting the
        same window must not duplicate or fail."""
        docs = [doc(i) for i in range(5)]
        self.store.upsert_documents(docs)
        self.store.upsert_documents(docs)
        self.assertEqual(self.store.stats()["documents"], 5)

    def test_document_upsert_refreshes_mutable_fields(self):
        d = doc(1)
        self.store.upsert_documents([d])
        updated = dataclasses.replace(d, score=9999)
        self.store.upsert_documents([updated])
        rows = self.store.conn.execute("SELECT score FROM documents WHERE id='d1'").fetchone()
        self.assertEqual(rows[0], 9999)

    def test_mention_roundtrip_preserves_text_and_flags(self):
        self.store.upsert_documents([doc(1)])
        m = Mention("d1", "GME", NOW, "wsb", "u1", 1.0, 1.5, 0.4, 0.6, True)
        self.store.upsert_mentions([m])
        got = self.store.mentions_since(0)
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0].symbol, "GME")
        self.assertTrue(got[0].informed)
        self.assertEqual(got[0].text, "buy $GME 1")

    def test_mentions_since_filters_by_time_and_symbol(self):
        self.store.upsert_documents([doc(1), doc(2)])
        self.store.upsert_mentions([
            Mention("d1", "GME", NOW, "wsb", "u1", 1, 1, 0, 0, True),
            Mention("d2", "AMC", NOW - 10_000, "wsb", "u2", 1, 1, 0, 0, True),
        ])
        self.assertEqual(len(self.store.mentions_since(NOW - 100)), 1)
        self.assertEqual(len(self.store.mentions_since(0, ["amc"])), 1)

    def test_bars_are_upserted_and_returned_oldest_first(self):
        self.store.upsert_bars("gme", [Bar("2026-01-02", 1, 2, 1, 1.5, 10),
                                       Bar("2026-01-03", 1, 3, 1, 2.9, 20)])
        self.store.upsert_bars("GME", [Bar("2026-01-03", 1, 3, 1, 3.5, 25)])
        got = self.store.bars_for("GME")
        self.assertEqual([b.date for b in got], ["2026-01-02", "2026-01-03"])
        self.assertEqual(got[-1].close, 3.5)

    def test_scores_are_recorded_with_rank(self):
        self.store.record_scores("run1", NOW, [("AAA", 90.0, {"z": 1}), ("BBB", 50.0, {"z": 0})])
        rows = list(self.store.all_scores())
        self.assertEqual([r["rank"] for r in rows], [1, 2])
        self.assertEqual(rows[0]["symbol"], "AAA")

    def test_prune_drops_old_rows(self):
        self.store.upsert_documents([doc(1)])
        self.store.upsert_mentions([Mention("d1", "GME", NOW - 10**7, "w", "u", 1, 1, 0, 0, True)])
        self.store.prune(NOW)
        self.assertEqual(self.store.stats()["mentions"], 0)

    def test_empty_writes_are_no_ops(self):
        self.assertEqual(self.store.upsert_documents([]), 0)
        self.assertEqual(self.store.upsert_mentions([]), 0)
        self.assertEqual(self.store.upsert_bars("X", []), 0)


if __name__ == "__main__":
    unittest.main()

"""
Sync between two copies of the app (coach/sync.py), on two databases in a temporary folder.

    python -m unittest discover tests
"""

import datetime
import itertools
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from coach import store, sync  # noqa: E402

DAY = datetime.date(2026, 12, 1)


def exchange(a, b, batch=sync.BATCH):
    """What sync_with does over HTTP, directly between two databases: b pulls from a, then pushes to a."""
    for src, dst in ((a, b), (b, a)):
        cursors = {}
        while True:
            snap, cursors, more = sync.export(src, cursors, batch=batch)
            sync.merge(dst, snap)
            if not more:
                break


def schedule(db):
    return {r["source_key"]: (r["due"], r["interval"], r["streak"], r["lapses"], r["suspended"]) for r in db.execute(
        "SELECT e.source_key, s.* FROM schedule s JOIN exercises e ON e.id = s.exercise_id")}


def reviews(db):
    return sorted((r[0], r[1], r[2]) for r in db.execute(
        "SELECT e.source_key, r.reviewed_at, r.correct FROM reviews r JOIN exercises e ON e.id = r.exercise_id"))


class Sync(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.a = store.connect(Path(self.tmp.name) / "a.db")
        self.b = store.connect(Path(self.tmp.name) / "b.db")
        for i in range(5):
            store.add_exercise(self.a, "Particules", "particle", {"sentence": f"文{i}", "answers": ["は"]}, f"k:{i}")
        clock = (f"2026-12-01T10:00:{s:02d}" for s in itertools.count())   # every answer at its own second
        self.patch = mock.patch.object(store, "now", side_effect=lambda: next(clock))
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.a.close()
        self.b.close()
        self.tmp.cleanup()

    def id_of(self, db, key):
        return db.execute("SELECT id FROM exercises WHERE source_key = ?", (key,)).fetchone()[0]

    def test_exercises_reach_the_other_copy(self):
        exchange(self.a, self.b)
        self.assertEqual(self.b.execute("SELECT COUNT(*) FROM exercises").fetchone()[0], 5)

    def test_answers_on_both_sides_give_the_same_schedule(self):
        exchange(self.a, self.b)
        store.record_answer(self.a, self.id_of(self.a, "k:0"), False, "が", DAY)
        store.record_answer(self.b, self.id_of(self.b, "k:0"), True, "は", DAY + datetime.timedelta(days=1))
        store.record_answer(self.b, self.id_of(self.b, "k:1"), True, "は", DAY)
        exchange(self.a, self.b)
        self.assertEqual(reviews(self.a), reviews(self.b))
        self.assertEqual(len(reviews(self.a)), 3)
        self.assertEqual(schedule(self.a), schedule(self.b))
        # k:0: wrong (lapse), then right → first step after a reset: 1 day after the second answer
        self.assertEqual(schedule(self.a)["k:0"][:4], ("2026-12-03", 1, 1, 1))

    def test_same_snapshot_twice_changes_nothing(self):
        store.record_answer(self.a, self.id_of(self.a, "k:2"), True, "は", DAY)
        snap, _, _ = sync.export(self.a, {})
        first = sync.merge(self.b, snap)
        second = sync.merge(self.b, snap)
        self.assertEqual((first["exercises"], first["reviews"]), (5, 1))
        self.assertEqual(sum(second.values()), 0)

    def test_undo_goes_to_the_other_copy(self):
        store.record_answer(self.a, self.id_of(self.a, "k:3"), True, "は", DAY)
        exchange(self.a, self.b)
        self.assertEqual(len(reviews(self.b)), 1)
        store.undo_answer(self.a, self.id_of(self.a, "k:3"))
        exchange(self.a, self.b)
        self.assertEqual(reviews(self.b), [])
        self.assertNotIn("k:3", schedule(self.b))

    def test_suspend_and_topic_flag(self):
        exchange(self.a, self.b)
        store.review_action(self.b, [self.id_of(self.b, "k:4")], "suspend", DAY)
        store.set_topic_known(self.a, "Particules", True)
        store.set_topic_known(self.b, "Particules", False)   # later: wins
        exchange(self.a, self.b)
        self.assertEqual(schedule(self.a)["k:4"][4], 1)
        flags = [self.a.execute("SELECT known FROM topic_flags").fetchone()[0],
                 self.b.execute("SELECT known FROM topic_flags").fetchone()[0]]
        self.assertEqual(flags, [0, 0])

    def test_rejected_exercise_leaves_both(self):
        exchange(self.a, self.b)
        store.retire(self.a, self.id_of(self.a, "k:1"), "faux")
        exchange(self.a, self.b)
        self.assertIsNone(self.b.execute("SELECT 1 FROM exercises WHERE source_key = 'k:1'").fetchone())

    def test_small_batches(self):
        for i in range(5):
            store.record_answer(self.a, self.id_of(self.a, f"k:{i}"), True, "は", DAY)
        exchange(self.a, self.b, batch=2)
        self.assertEqual(len(reviews(self.b)), 5)
        self.assertEqual(schedule(self.a), schedule(self.b))


if __name__ == "__main__":
    unittest.main()

import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from bursary_tracker.models import Bursary
from bursary_tracker.storage import StorageError, Store


def sample(bursary_id: int) -> Bursary:
    return Bursary(id=bursary_id, name=f"B{bursary_id}", provider="P", deadline=date(2027, 1, 31))


class StoreTests(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.path = Path(self._dir.name) / "nested" / "data.json"
        self.store = Store(self.path)

    def test_missing_file_means_empty_list(self):
        self.assertEqual(self.store.load(), [])

    def test_save_then_load(self):
        self.store.save([sample(1), sample(2)])
        loaded = self.store.load()
        self.assertEqual([b.id for b in loaded], [1, 2])
        self.assertEqual(loaded[0].deadline, date(2027, 1, 31))

    def test_save_creates_parent_folders_and_leaves_no_temp_file(self):
        self.store.save([sample(1)])
        self.assertTrue(self.path.exists())
        self.assertEqual([p.name for p in self.path.parent.iterdir()], ["data.json"])

    def test_corrupt_file_raises_instead_of_being_overwritten(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("{ not json", encoding="utf-8")
        with self.assertRaises(StorageError):
            self.store.load()
        self.assertEqual(self.path.read_text(encoding="utf-8"), "{ not json")

    def test_wrong_shape_raises(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps({"hello": "world"}), encoding="utf-8")
        with self.assertRaises(StorageError):
            self.store.load()

    def test_next_id(self):
        self.assertEqual(Store.next_id([]), 1)
        self.assertEqual(Store.next_id([sample(1), sample(7)]), 8)


if __name__ == "__main__":
    unittest.main()

import unittest
from datetime import date

from bursary_tracker.models import Bursary, BursaryError

TODAY = date(2026, 12, 2)


def make(**overrides) -> Bursary:
    fields = dict(id=1, name="Test Bursary", provider="Acme", deadline=date(2027, 1, 31))
    fields.update(overrides)
    return Bursary(**fields)


class BursaryTests(unittest.TestCase):
    def test_days_left_counts_whole_days(self):
        self.assertEqual(make(deadline=date(2026, 12, 12)).days_left(TODAY), 10)
        self.assertEqual(make(deadline=TODAY).days_left(TODAY), 0)
        self.assertEqual(make(deadline=date(2026, 12, 1)).days_left(TODAY), -1)

    def test_urgency_buckets(self):
        cases = {
            date(2026, 12, 1): "overdue",
            date(2026, 12, 9): "urgent",   # exactly 7 days
            date(2026, 12, 10): "soon",    # 8 days
            date(2027, 1, 1): "soon",      # exactly 30 days
            date(2027, 1, 2): "ok",        # 31 days
        }
        for deadline, expected in cases.items():
            with self.subTest(deadline=deadline):
                self.assertEqual(make(deadline=deadline).urgency(TODAY), expected)

    def test_submitted_applications_are_closed_even_if_deadline_passed(self):
        bursary = make(deadline=date(2026, 11, 1), status="submitted")
        self.assertFalse(bursary.is_active)
        self.assertEqual(bursary.urgency(TODAY), "closed")

    def test_invalid_status_is_rejected(self):
        with self.assertRaises(BursaryError):
            make(status="winning")

    def test_blank_name_is_rejected(self):
        with self.assertRaises(BursaryError):
            make(name="   ")

    def test_progress_and_checklist_items(self):
        bursary = make(checklist={"ID": False, "CV": False, "Letter": False})
        self.assertEqual(bursary.progress, (0, 3))
        self.assertEqual(bursary.set_item(2, True), "CV")
        self.assertEqual(bursary.progress, (1, 3))
        bursary.set_item(2, False)
        self.assertEqual(bursary.progress, (0, 3))

    def test_item_number_out_of_range(self):
        bursary = make(checklist={"ID": False})
        for number in (0, 2, -1):
            with self.subTest(number=number), self.assertRaises(BursaryError):
                bursary.item_name(number)

    def test_round_trip_through_dict(self):
        original = make(amount=50000, url="https://example.org", notes="ask about extras",
                        status="preparing", checklist={"ID": True, "CV": False})
        restored = Bursary.from_dict(original.to_dict())
        self.assertEqual(restored, original)
        self.assertEqual(list(restored.checklist), ["ID", "CV"])  # order preserved


if __name__ == "__main__":
    unittest.main()

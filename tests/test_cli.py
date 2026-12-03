import argparse
import csv
import io
import tempfile
import unittest
from datetime import date
from pathlib import Path

from bursary_tracker.cli import main, parse_date
from bursary_tracker.display import format_rand, render_table, Painter

TODAY = date(2026, 12, 2)


class CliTestCase(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.data_file = str(Path(self._dir.name) / "data.json")

    def run_cli(self, *args: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        code = main(["--file", self.data_file, *args], today=TODAY, stdout=out, stderr=err)
        return code, out.getvalue(), err.getvalue()

    def add(self, name="Alpha", deadline="2027-01-31", *extra) -> None:
        code, _, err = self.run_cli("add", name, "--deadline", deadline, *extra)
        self.assertEqual(code, 0, err)


class AddAndListTests(CliTestCase):
    def test_add_then_list_shows_the_bursary(self):
        self.add("Alpha", "2026-12-12", "--provider", "Acme", "--amount", "120000")
        code, out, _ = self.run_cli("list")
        self.assertEqual(code, 0)
        self.assertIn("Alpha", out)
        self.assertIn("Acme", out)
        self.assertIn("10 days", out)
        self.assertIn("R 120 000", out)
        self.assertIn("0/8", out)  # default checklist

    def test_list_sorts_by_deadline(self):
        self.add("Later", "2027-03-01")
        self.add("Sooner", "2026-12-20")
        _, out, _ = self.run_cli("list")
        self.assertLess(out.index("Sooner"), out.index("Later"))

    def test_closed_bursaries_hidden_unless_all(self):
        self.add("Open", "2027-01-31")
        self.add("Done", "2026-11-01", "--status", "submitted")
        _, out, _ = self.run_cli("list")
        self.assertIn("Open", out)
        self.assertNotIn("Done", out)
        _, out, _ = self.run_cli("list", "--all")
        self.assertIn("Done", out)

    def test_empty_list_gives_a_hint(self):
        _, out, _ = self.run_cli("list")
        self.assertIn("Nothing to show", out)

    def test_bad_date_is_rejected_by_argparse(self):
        with self.assertRaises(SystemExit) as ctx:
            self.run_cli("add", "X", "--deadline", "next friday")
        self.assertEqual(ctx.exception.code, 2)

    def test_no_checklist_flag(self):
        self.add("Bare", "2027-01-31", "--no-checklist")
        _, out, _ = self.run_cli("show", "1")
        self.assertIn("No checklist", out)


class ChecklistTests(CliTestCase):
    def test_check_and_uncheck(self):
        self.add()
        code, out, _ = self.run_cli("check", "1", "1", "3")
        self.assertEqual(code, 0)
        self.assertIn("2/8 documents ready", out)
        _, out, _ = self.run_cli("show", "1")
        self.assertIn("Documents (2/8)", out)
        self.assertIn("[x]", out)
        _, out, _ = self.run_cli("uncheck", "1", "1")
        self.assertIn("1/8 documents ready", out)

    def test_check_out_of_range_is_an_error(self):
        self.add()
        code, _, err = self.run_cli("check", "1", "99")
        self.assertEqual(code, 1)
        self.assertIn("does not exist", err)

    def test_todo_adds_item_and_rejects_duplicates(self):
        self.add("Alpha", "2027-01-31", "--no-checklist")
        code, out, _ = self.run_cli("todo", "1", "Reference letter")
        self.assertEqual(code, 0)
        self.assertIn("Added item 1", out)
        code, _, err = self.run_cli("todo", "1", "Reference letter")
        self.assertEqual(code, 1)
        self.assertIn("already on the checklist", err)


class LifecycleTests(CliTestCase):
    def test_status_change_moves_bursary_out_of_default_list(self):
        self.add()
        code, out, _ = self.run_cli("status", "1", "submitted")
        self.assertEqual(code, 0)
        self.assertIn("submitted", out)
        _, out, _ = self.run_cli("list")
        self.assertIn("Nothing to show", out)

    def test_unknown_id(self):
        code, _, err = self.run_cli("show", "42")
        self.assertEqual(code, 1)
        self.assertIn("no bursary with id 42", err)

    def test_remove_requires_confirmation(self):
        self.add()
        code, out, _ = self.run_cli("remove", "1")
        self.assertEqual(code, 1)
        self.assertIn("--yes", out)
        self.assertIn("Alpha", self.run_cli("list")[1])
        code, out, _ = self.run_cli("remove", "1", "--yes")
        self.assertEqual(code, 0)
        self.assertIn("Nothing to show", self.run_cli("list")[1])

    def test_ids_keep_increasing(self):
        self.add("A")
        self.add("B")
        self.run_cli("remove", "1", "--yes")
        self.add("C")
        _, out, _ = self.run_cli("list")
        self.assertIn("3", out.split("C")[0].splitlines()[-1])


class SummaryAndExportTests(CliTestCase):
    def test_summary(self):
        self.add("Alpha", "2026-12-05", "--amount", "100000", "--status", "preparing")
        self.add("Beta", "2027-02-01", "--amount", "50000")
        self.add("Gamma", "2026-11-01", "--status", "awarded", "--amount", "70000")
        _, out, _ = self.run_cli("summary")
        self.assertIn("Tracking 3 bursaries, 2 still open", out)
        self.assertIn("R 150 000 per year", out)  # open applications only
        self.assertIn("Awarded so far: R 70 000", out)
        self.assertLess(out.index("Alpha"), out.index("Beta"))

    def test_export_csv_round_trips_through_csv_module(self):
        self.add("Has, a comma", "2027-01-31", "--provider", 'Says "hi"')
        _, out, _ = self.run_cli("export")
        rows = list(csv.DictReader(io.StringIO(out)))
        self.assertEqual(rows[0]["name"], "Has, a comma")
        self.assertEqual(rows[0]["provider"], 'Says "hi"')
        self.assertEqual(rows[0]["docs_total"], "8")

    def test_export_markdown_escapes_pipes(self):
        self.add("A|B", "2027-01-31")
        _, out, _ = self.run_cli("export", "--format", "markdown")
        self.assertIn("A\\|B", out)

    def test_export_to_file(self):
        self.add()
        target = Path(self._dir.name) / "out.csv"
        code, out, _ = self.run_cli("export", "-o", str(target))
        self.assertEqual(code, 0)
        self.assertIn("Exported 1 bursaries", out)
        self.assertIn("Alpha", target.read_text(encoding="utf-8"))


class DemoTests(CliTestCase):
    def test_demo_fills_empty_file_relative_to_today(self):
        code, out, _ = self.run_cli("demo")
        self.assertEqual(code, 0)
        _, listing, _ = self.run_cli("list")
        self.assertIn("5 days", listing)  # first sample is due in 5 days

    def test_demo_refuses_to_touch_existing_data(self):
        self.add()
        code, _, err = self.run_cli("demo")
        self.assertEqual(code, 1)
        self.assertIn("already has bursaries", err)


class HelperTests(unittest.TestCase):
    def test_parse_date_accepts_common_formats(self):
        expected = date(2027, 1, 31)
        for text in ("2027-01-31", "2027/01/31", "31/01/2027", "31 Jan 2027", "31 January 2027"):
            with self.subTest(text=text):
                self.assertEqual(parse_date(text), expected)

    def test_parse_date_rejects_nonsense(self):
        with self.assertRaises(argparse.ArgumentTypeError):
            parse_date("soon")

    def test_format_rand(self):
        self.assertEqual(format_rand(None), "-")
        self.assertEqual(format_rand(950), "R 950")
        self.assertEqual(format_rand(1234567), "R 1 234 567")

    def test_colours_do_not_break_table_alignment(self):
        rows = [[("ab", ("red",)), "x"], ["abcd", "y"]]
        plain = render_table(["H1", "H2"], rows, Painter(False)).splitlines()
        coloured = render_table(["H1", "H2"], rows, Painter(True)).splitlines()
        strip = lambda s: s.replace("\033[31m", "").replace("\033[1m", "").replace("\033[0m", "")
        self.assertEqual([strip(line) for line in coloured], plain)


if __name__ == "__main__":
    unittest.main()

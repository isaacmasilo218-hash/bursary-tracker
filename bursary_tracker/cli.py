"""Command-line interface for Bursary Tracker."""

from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable, TextIO

from . import __version__
from .display import (
    STATUS_STYLE,
    URGENCY_STYLE,
    Painter,
    days_label,
    format_rand,
    progress_bar,
    render_table,
)
from .models import DEFAULT_CHECKLIST, STATUSES, Bursary, BursaryError
from .storage import Store, StorageError, default_path

DATE_FORMATS = ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%d %b %Y", "%d %B %Y")


def parse_date(text: str) -> date:
    """Accept the date styles people actually type: 2027-01-31, 31/01/2027, 31 Jan 2027."""
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text.strip(), fmt).date()
        except ValueError:
            continue
    raise argparse.ArgumentTypeError(
        f"could not understand date {text!r} (try 2027-01-31 or 31/01/2027)"
    )


def find(bursaries: list[Bursary], bursary_id: int) -> Bursary:
    for bursary in bursaries:
        if bursary.id == bursary_id:
            return bursary
    raise BursaryError(f"no bursary with id {bursary_id} (see: bursary-tracker list --all)")


def sort_key(bursary: Bursary) -> tuple[bool, date]:
    """Open applications first, soonest deadline first."""
    return (not bursary.is_active, bursary.deadline)


# --------------------------------------------------------------------------
# Commands. Each takes (args, store, today, out) and returns an exit code.
# --------------------------------------------------------------------------

Handler = Callable[[argparse.Namespace, Store, date, TextIO], int]


def cmd_add(args, store, today, out) -> int:
    bursaries = store.load()
    checklist = {} if args.no_checklist else {item: False for item in DEFAULT_CHECKLIST}
    bursary = Bursary(
        id=store.next_id(bursaries),
        name=args.name,
        provider=args.provider,
        deadline=args.deadline,
        status=args.status,
        amount=args.amount,
        url=args.url,
        notes=args.notes,
        checklist=checklist,
    )
    bursaries.append(bursary)
    store.save(bursaries)
    when = days_label(bursary.days_left(today))
    print(f"Added #{bursary.id}: {bursary.name} (deadline {bursary.deadline.isoformat()}, {when})", file=out)
    return 0


def cmd_list(args, store, today, out) -> int:
    paint = Painter.for_stream(out)
    bursaries = store.load()
    if args.status:
        bursaries = [b for b in bursaries if b.status == args.status]
    elif not args.all:
        bursaries = [b for b in bursaries if b.is_active]

    if not bursaries:
        print("Nothing to show. Add a bursary with: bursary-tracker add \"Name\" --deadline 2027-01-31", file=out)
        return 0

    rows = []
    for b in sorted(bursaries, key=sort_key):
        done, total = b.progress
        style = URGENCY_STYLE[b.urgency(today)]
        rows.append(
            [
                str(b.id),
                b.name,
                b.provider or "-",
                b.deadline.isoformat(),
                (days_label(b.days_left(today)), style),
                (b.status, STATUS_STYLE[b.status]),
                f"{done}/{total}" if total else "-",
                format_rand(b.amount),
            ]
        )
    headers = ["ID", "Bursary", "Provider", "Deadline", "Due", "Status", "Docs", "Per year"]
    print(render_table(headers, rows, paint), file=out)
    return 0


def cmd_show(args, store, today, out) -> int:
    paint = Painter.for_stream(out)
    b = find(store.load(), args.id)
    days = b.days_left(today)
    style = URGENCY_STYLE[b.urgency(today)]

    print(paint(f"#{b.id}  {b.name}", "bold"), file=out)
    print(f"  Provider : {b.provider or '-'}", file=out)
    print(f"  Status   : {paint(b.status, *STATUS_STYLE[b.status])}", file=out)
    print(f"  Deadline : {b.deadline.isoformat()} ({paint(days_label(days), *style)})", file=out)
    print(f"  Per year : {format_rand(b.amount)}", file=out)
    if b.url:
        print(f"  Link     : {b.url}", file=out)
    if b.notes:
        print(f"  Notes    : {b.notes}", file=out)

    done, total = b.progress
    print(file=out)
    if total:
        print(f"Documents ({done}/{total}) [{progress_bar(done, total)}]", file=out)
        for number, (item, ready) in enumerate(b.checklist.items(), start=1):
            mark = paint("[x]", "green") if ready else "[ ]"
            print(f"  {number:>2}. {mark} {item}", file=out)
    else:
        print("No checklist. Add items with: bursary-tracker todo ID \"Document name\"", file=out)
    return 0


def cmd_status(args, store, today, out) -> int:
    bursaries = store.load()
    b = find(bursaries, args.id)
    b.status = args.status
    store.save(bursaries)
    print(f"#{b.id} {b.name} is now: {b.status}", file=out)
    return 0


def _set_items(args, store, out, done: bool) -> int:
    bursaries = store.load()
    b = find(bursaries, args.id)
    for number in args.items:
        name = b.set_item(number, done)
        print(f"{'Ticked' if done else 'Unticked'}: {name}", file=out)
    store.save(bursaries)
    ready, total = b.progress
    print(f"{ready}/{total} documents ready for {b.name}", file=out)
    return 0


def cmd_check(args, store, today, out) -> int:
    return _set_items(args, store, out, True)


def cmd_uncheck(args, store, today, out) -> int:
    return _set_items(args, store, out, False)


def cmd_todo(args, store, today, out) -> int:
    bursaries = store.load()
    b = find(bursaries, args.id)
    text = args.text.strip()
    if not text:
        raise BursaryError("the checklist item cannot be empty")
    if text in b.checklist:
        raise BursaryError(f"{text!r} is already on the checklist")
    b.checklist[text] = False
    store.save(bursaries)
    print(f"Added item {len(b.checklist)} to {b.name}: {text}", file=out)
    return 0


def cmd_remove(args, store, today, out) -> int:
    bursaries = store.load()
    b = find(bursaries, args.id)
    if not args.yes:
        print(f"This would delete #{b.id} {b.name}. Run again with --yes to confirm.", file=out)
        return 1
    bursaries.remove(b)
    store.save(bursaries)
    print(f"Removed #{b.id} {b.name}", file=out)
    return 0


def cmd_summary(args, store, today, out) -> int:
    paint = Painter.for_stream(out)
    bursaries = store.load()
    if not bursaries:
        print("No bursaries tracked yet. Try: bursary-tracker demo", file=out)
        return 0

    active = [b for b in bursaries if b.is_active]
    print(paint(f"Bursary summary - {today.strftime('%a %d %b %Y')}", "bold"), file=out)
    print(f"Tracking {len(bursaries)} bursaries, {len(active)} still open.", file=out)

    counts = Counter(b.status for b in bursaries)
    print(paint("\nBy status", "bold"), file=out)
    for status in STATUSES:
        if counts[status]:
            print(f"  {paint(status.ljust(12), *STATUS_STYLE[status])} {counts[status]}", file=out)

    upcoming = sorted(active, key=lambda b: b.deadline)[:3]
    if upcoming:
        print(paint("\nNext deadlines", "bold"), file=out)
        for b in upcoming:
            label = paint(days_label(b.days_left(today)), *URGENCY_STYLE[b.urgency(today)])
            print(f"  #{b.id} {b.name} - {b.deadline.isoformat()} ({label})", file=out)

    done = sum(b.progress[0] for b in active)
    total = sum(b.progress[1] for b in active)
    if total:
        print(f"\nDocuments ready across open applications: {done}/{total} [{progress_bar(done, total)}]", file=out)

    potential = sum(b.amount or 0 for b in active)
    awarded = sum(b.amount or 0 for b in bursaries if b.status == "awarded")
    if potential:
        print(f"Value of open applications: {format_rand(potential)} per year", file=out)
    if awarded:
        print(f"Awarded so far: {format_rand(awarded)} per year", file=out)
    return 0


EXPORT_FIELDS = ("id", "name", "provider", "deadline", "status", "amount", "docs_ready", "docs_total", "url", "notes")


def _export_row(b: Bursary) -> list:
    done, total = b.progress
    return [b.id, b.name, b.provider, b.deadline.isoformat(), b.status, b.amount or "", done, total, b.url, b.notes]


def cmd_export(args, store, today, out) -> int:
    bursaries = sorted(store.load(), key=sort_key)
    target = Path(args.output).open("w", encoding="utf-8", newline="") if args.output else out
    try:
        if args.format == "csv":
            writer = csv.writer(target)
            writer.writerow(EXPORT_FIELDS)
            writer.writerows(_export_row(b) for b in bursaries)
        else:
            def cell(value) -> str:
                return str(value).replace("|", "\\|")

            print("| " + " | ".join(EXPORT_FIELDS) + " |", file=target)
            print("|" + "---|" * len(EXPORT_FIELDS), file=target)
            for b in bursaries:
                print("| " + " | ".join(cell(v) for v in _export_row(b)) + " |", file=target)
    finally:
        if args.output:
            target.close()
    if args.output:
        print(f"Exported {len(bursaries)} bursaries to {args.output}", file=out)
    return 0


def cmd_demo(args, store, today, out) -> int:
    if store.load():
        raise BursaryError(
            "your data file already has bursaries, so the demo will not touch it. "
            "Try it in a fresh file instead: bursary-tracker --file /tmp/demo.json demo"
        )
    samples = [
        ("Sample Engineering Bursary", "Example Mining Co", 5, "preparing", 120000, 5),
        ("Sample Computer Science Bursary", "Example Bank", 21, "preparing", 95000, 3),
        ("Sample Merit Award", "Example Foundation", 60, "researching", 60000, 0),
        ("Sample Industry Scholarship", "Example Telecom", 120, "researching", 150000, 0),
        ("Sample Municipal Bursary", "Example Municipality", -10, "submitted", 40000, 8),
    ]
    bursaries = []
    for index, (name, provider, offset, status, amount, ready) in enumerate(samples, start=1):
        checklist = {item: i < ready for i, item in enumerate(DEFAULT_CHECKLIST)}
        bursaries.append(
            Bursary(
                id=index,
                name=name,
                provider=provider,
                deadline=today + timedelta(days=offset),
                status=status,
                amount=amount,
                checklist=checklist,
            )
        )
    store.save(bursaries)
    print(f"Loaded {len(bursaries)} sample bursaries. Try: bursary-tracker list", file=out)
    return 0


# --------------------------------------------------------------------------
# Argument parsing
# --------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bursary-tracker",
        description="Keep track of bursary deadlines, documents and application progress.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "-f",
        "--file",
        help="data file to use (default: $BURSARY_TRACKER_FILE or ~/.bursary-tracker/bursaries.json). "
        "Must come before the command.",
    )
    sub = parser.add_subparsers(dest="command", metavar="command")

    def command(name: str, handler: Handler, help_text: str) -> argparse.ArgumentParser:
        p = sub.add_parser(name, help=help_text, description=help_text)
        p.set_defaults(func=handler)
        return p

    p = command("add", cmd_add, "add a bursary")
    p.add_argument("name")
    p.add_argument("--deadline", required=True, type=parse_date, help="e.g. 2027-01-31 or 31/01/2027")
    p.add_argument("--provider", default="")
    p.add_argument("--amount", type=int, help="value in Rand per year")
    p.add_argument("--url", default="")
    p.add_argument("--notes", default="")
    p.add_argument("--status", choices=STATUSES, default="researching")
    p.add_argument("--no-checklist", action="store_true", help="start with an empty document checklist")

    p = command("list", cmd_list, "list bursaries, soonest deadline first")
    p.add_argument("--all", action="store_true", help="include submitted, awarded and rejected")
    p.add_argument("--status", choices=STATUSES, help="only show this status")

    p = command("show", cmd_show, "show one bursary with its document checklist")
    p.add_argument("id", type=int)

    p = command("status", cmd_status, "move a bursary to a new status")
    p.add_argument("id", type=int)
    p.add_argument("status", choices=STATUSES)

    p = command("check", cmd_check, "tick off documents by number")
    p.add_argument("id", type=int)
    p.add_argument("items", type=int, nargs="+", metavar="item")

    p = command("uncheck", cmd_uncheck, "untick documents by number")
    p.add_argument("id", type=int)
    p.add_argument("items", type=int, nargs="+", metavar="item")

    p = command("todo", cmd_todo, "add a document to a bursary's checklist")
    p.add_argument("id", type=int)
    p.add_argument("text")

    p = command("remove", cmd_remove, "delete a bursary")
    p.add_argument("id", type=int)
    p.add_argument("--yes", action="store_true", help="confirm the deletion")

    command("summary", cmd_summary, "dashboard of progress and upcoming deadlines")

    p = command("export", cmd_export, "export everything as CSV or a Markdown table")
    p.add_argument("--format", choices=("csv", "markdown"), default="csv")
    p.add_argument("-o", "--output", help="write to this file instead of the screen")

    command("demo", cmd_demo, "fill an empty data file with sample bursaries")
    return parser


def main(
    argv: list[str] | None = None,
    *,
    today: date | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    """Run the CLI. ``today`` and the streams are injectable so tests are deterministic."""
    out = stdout or sys.stdout
    err = stderr or sys.stderr
    today = today or date.today()

    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help(out)
        return 0

    store = Store(Path(args.file).expanduser() if args.file else default_path())
    try:
        return args.func(args, store, today, out)
    except (BursaryError, StorageError) as exc:
        print(f"error: {exc}", file=err)
        return 1


if __name__ == "__main__":
    sys.exit(main())

"""Terminal output helpers: colours, tables and friendly labels."""

from __future__ import annotations

import os
from typing import Sequence, TextIO, Union

RESET = "\033[0m"
CODES = {
    "bold": "1",
    "dim": "2",
    "red": "31",
    "green": "32",
    "yellow": "33",
    "blue": "34",
    "magenta": "35",
    "cyan": "36",
}

#: A table cell is plain text, or (text, styles) when it should be coloured.
Cell = Union[str, tuple[str, tuple[str, ...]]]


class Painter:
    """Wraps text in ANSI colour codes, or leaves it alone when colour is off."""

    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    @classmethod
    def for_stream(cls, stream: TextIO) -> "Painter":
        """Colour only when writing to a real terminal and NO_COLOR is not set."""
        is_tty = hasattr(stream, "isatty") and stream.isatty()
        return cls(is_tty and "NO_COLOR" not in os.environ)

    def __call__(self, text: str, *styles: str) -> str:
        if not self.enabled or not styles:
            return text
        codes = ";".join(CODES[s] for s in styles)
        return f"\033[{codes}m{text}{RESET}"


URGENCY_STYLE = {
    "overdue": ("red", "bold"),
    "urgent": ("red",),
    "soon": ("yellow",),
    "ok": ("green",),
    "closed": ("dim",),
}

STATUS_STYLE = {
    "researching": ("dim",),
    "preparing": ("yellow",),
    "submitted": ("cyan",),
    "interview": ("magenta",),
    "awarded": ("green", "bold"),
    "rejected": ("red", "dim"),
}


def format_rand(amount: int | None) -> str:
    """12000 -> 'R 12 000' (South African style, space as thousands separator)."""
    if amount is None:
        return "-"
    return "R " + f"{amount:,}".replace(",", " ")


def days_label(days: int) -> str:
    if days < 0:
        return f"{-days}d overdue"
    if days == 0:
        return "today"
    if days == 1:
        return "tomorrow"
    return f"{days} days"


def progress_bar(done: int, total: int, width: int = 10) -> str:
    if total == 0:
        return "-" * width
    filled = round(width * done / total)
    return "#" * filled + "." * (width - filled)


def _split(cell: Cell) -> tuple[str, tuple[str, ...]]:
    if isinstance(cell, tuple):
        return cell
    return cell, ()


def render_table(headers: Sequence[str], rows: Sequence[Sequence[Cell]], paint: Painter) -> str:
    """Left-aligned text table. Widths come from the plain text so colours never break alignment."""
    plain = [[_split(cell)[0] for cell in row] for row in rows]
    widths = [
        max(len(headers[i]), *(len(row[i]) for row in plain)) if plain else len(headers[i])
        for i in range(len(headers))
    ]
    gap = "  "
    lines = [gap.join(paint(h.ljust(w), "bold") for h, w in zip(headers, widths))]
    lines.append(gap.join("-" * w for w in widths))
    for row in rows:
        parts = []
        for cell, width in zip(row, widths):
            text, styles = _split(cell)
            parts.append(paint(text.ljust(width), *styles))
        lines.append(gap.join(parts))
    return "\n".join(lines)

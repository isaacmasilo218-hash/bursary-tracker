"""Data model for a bursary application."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

#: Every stage an application can be in, in the order you would normally move through them.
STATUSES = ("researching", "preparing", "submitted", "interview", "awarded", "rejected")

#: Once you are in one of these stages the deadline no longer needs your attention.
CLOSED_STATUSES = ("submitted", "interview", "awarded", "rejected")

#: Documents most South African bursary providers ask for. Used as the starting checklist.
DEFAULT_CHECKLIST = (
    "Certified copy of your ID",
    "Certified copy of parent/guardian ID",
    "Latest school results or academic transcript",
    "Proof of household income",
    "Proof of residence",
    "Motivation letter",
    "CV",
    "Proof of acceptance or registration",
)

#: Deadlines this many days away (or fewer) are flagged as urgent / soon.
URGENT_DAYS = 7
SOON_DAYS = 30


class BursaryError(Exception):
    """Raised for invalid user input (bad status, unknown id, and so on)."""


@dataclass
class Bursary:
    """One bursary you are tracking.

    ``checklist`` maps a document name to whether it is ready. Python dicts keep
    insertion order, so the items stay in the order they were added and can be
    referred to by position (1, 2, 3, ...).
    """

    id: int
    name: str
    provider: str
    deadline: date
    status: str = "researching"
    amount: int | None = None  # Rand per year, if known
    url: str = ""
    notes: str = ""
    checklist: dict[str, bool] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise BursaryError("a bursary needs a name")
        if self.status not in STATUSES:
            raise BursaryError(
                f"unknown status {self.status!r} (choose from: {', '.join(STATUSES)})"
            )

    # -- deadline helpers -------------------------------------------------

    def days_left(self, today: date) -> int:
        """Whole days until the deadline. Negative means it has passed."""
        return (self.deadline - today).days

    @property
    def is_active(self) -> bool:
        """True while the application still needs work from you."""
        return self.status not in CLOSED_STATUSES

    def urgency(self, today: date) -> str:
        """Bucket the deadline as 'closed', 'overdue', 'urgent', 'soon' or 'ok'."""
        if not self.is_active:
            return "closed"
        days = self.days_left(today)
        if days < 0:
            return "overdue"
        if days <= URGENT_DAYS:
            return "urgent"
        if days <= SOON_DAYS:
            return "soon"
        return "ok"

    # -- checklist helpers ------------------------------------------------

    @property
    def progress(self) -> tuple[int, int]:
        """(documents ready, documents needed)."""
        return sum(self.checklist.values()), len(self.checklist)

    def item_name(self, number: int) -> str:
        """Look up a checklist item by its 1-based position."""
        items = list(self.checklist)
        if not 1 <= number <= len(items):
            raise BursaryError(
                f"checklist item {number} does not exist (this bursary has {len(items)})"
            )
        return items[number - 1]

    def set_item(self, number: int, done: bool) -> str:
        name = self.item_name(number)
        self.checklist[name] = done
        return name

    # -- (de)serialisation ------------------------------------------------

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "provider": self.provider,
            "deadline": self.deadline.isoformat(),
            "status": self.status,
            "amount": self.amount,
            "url": self.url,
            "notes": self.notes,
            "checklist": dict(self.checklist),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Bursary":
        return cls(
            id=int(data["id"]),
            name=data["name"],
            provider=data.get("provider", ""),
            deadline=date.fromisoformat(data["deadline"]),
            status=data.get("status", "researching"),
            amount=data.get("amount"),
            url=data.get("url", ""),
            notes=data.get("notes", ""),
            checklist={str(k): bool(v) for k, v in data.get("checklist", {}).items()},
        )

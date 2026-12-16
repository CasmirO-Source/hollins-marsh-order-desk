"""The Store interface: how the rest of the app reads and writes the Sheet.

Everything else in Order Desk talks to a `Store`, never to Excel or Google
directly. That lets the tests (and the demo) use a local workbook while the
real thing uses Google Sheets, with identical behaviour.
"""
import re
from abc import ABC, abstractmethod
from typing import Iterable

from orderdesk.schema import TABS, coerce_row


class RowNotFound(Exception):
    """No row in the tab matches the key we were asked to update."""


class StaleWrite(Exception):
    """Someone changed the row since we read it, so we refuse to overwrite it."""

    def __init__(self, field: str, expected, actual):
        self.field = field
        self.expected = expected
        self.actual = actual
        super().__init__(f"{field} changed: expected {expected!r}, found {actual!r}")


def _blank_to_none(value):
    """Treat None and "" as the same thing: an empty cell."""
    return None if value == "" else value


def check_columns(tab: str, names: Iterable[str]) -> None:
    """Raise a clear ValueError if the tab, or any column name, is not in the schema.

    Why: without this a typo like "staus" would silently be ignored (coerce_row
    drops unknown keys) or fail with an obscure error deep inside a backend.
    """
    if tab not in TABS:
        raise ValueError(f"Unknown tab '{tab}'")
    for name in names:
        if name not in TABS[tab]:
            raise ValueError(f"Unknown column '{name}' in tab '{tab}'")


def row_matches_key(tab: str, row: dict, key: dict) -> bool:
    """True if a (coerced) row matches every column of the key, after coercion."""
    wanted = coerce_row(tab, key)
    return all(row[column] == wanted[column] for column in key)


def check_expected(tab: str, row: dict, expect: dict | None) -> None:
    """Raise StaleWrite if any expected value differs from the row as stored now."""
    if not expect:
        return
    wanted = coerce_row(tab, expect)
    for field in expect:
        if _blank_to_none(wanted[field]) != _blank_to_none(row[field]):
            raise StaleWrite(field, wanted[field], row[field])


def next_id_from_values(values: list, prefix: str, width: int) -> str:
    """Highest number among values starting with `prefix`, plus one, zero-padded."""
    highest = 0
    for value in values:
        text = str(value)
        match = re.fullmatch(re.escape(prefix) + r"(\d+)", text)
        if match:
            highest = max(highest, int(match.group(1)))
    return prefix + str(highest + 1).zfill(width)


class Store(ABC):
    """What every storage backend (local workbook, Google Sheet) must do."""

    @abstractmethod
    def ensure_tabs(self) -> None:
        """Create any missing tab with its header row. Never touches existing data."""

    @abstractmethod
    def read(self, tab: str) -> list[dict]:
        """All rows of a tab, coerced to the types in the schema."""

    @abstractmethod
    def append(self, tab: str, rows: list[dict]) -> None:
        """Add rows at the bottom, columns in schema order, missing ones blank."""

    @abstractmethod
    def update(self, tab: str, key: dict, changes: dict, expect: dict | None = None) -> None:
        """Change fields of the one row matching `key`.

        Re-reads the row from storage just before writing. If any `expect`
        value no longer matches, raises StaleWrite; if no row matches, raises
        RowNotFound.
        """

    @abstractmethod
    def replace_all(self, tab: str, rows: list[dict]) -> None:
        """Wipe a tab's data rows and write these instead (seed --reset only)."""

    def refresh(self) -> None:
        """Drop any cached data so the next read is fresh. Nothing to do by default."""

    def next_id(self, tab: str, column: str, prefix: str, width: int) -> str:
        """The next free ID, e.g. HM-1042 -> HM-1043."""
        return next_id_from_values([row[column] for row in self.read(tab)], prefix, width)

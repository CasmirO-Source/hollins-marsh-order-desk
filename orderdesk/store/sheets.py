"""SheetsStore: the real Google Sheet as the database.

The team keeps editing the Sheet by hand while the app runs, so two rules
matter most here:
  * `read` may use a short 30-second cache (Google limits how often we can ask).
  * `update` NEVER uses the cache: it fetches the tab fresh, checks that the row
    still says what the person saw, and only then writes.
"""
import time

import gspread

from orderdesk.config import Settings
from orderdesk.schema import TABS, coerce_row
from orderdesk.store.base import (RowNotFound, Store, check_columns, check_expected, next_id_from_values,
                                  row_matches_key)

CACHE_SECONDS = 30
WRITE_MODE = "RAW"  # store exactly what we send: customer text starting with "=" must never become a formula


def column_letters(number: int) -> str:
    """1 -> "A", 26 -> "Z", 27 -> "AA": the column names in A1 notation."""
    letters = ""
    while number > 0:
        number, remainder = divmod(number - 1, 26)
        letters = chr(ord("A") + remainder) + letters
    return letters


def header_of(tab: str, values: list[list[str]]) -> list[str]:
    """The tab's live header row, checked to contain every schema column.

    Why: the team may reorder columns by hand, so we find columns by name, not
    by their schema position. A missing column is a clear error, not a guess.
    """
    header = [name.strip() for name in values[0]] if values else []
    for column in TABS[tab]:
        if column not in header:
            raise ValueError(
                f"Column '{column}' is missing from the header of tab '{tab}' in the Sheet: "
                "run ensure_tabs or the seed command, or put the column back"
            )
    return header


def _is_blank(cells: list) -> bool:
    return all(str(cell).strip() == "" for cell in cells)


class SheetsStore(Store):
    def __init__(self, spreadsheet):
        """`spreadsheet` is a gspread Spreadsheet (or the test fake)."""
        self.spreadsheet = spreadsheet
        self._worksheets: dict = {}  # tab name -> worksheet object
        self._cache: dict[str, tuple[float, list[list[str]]]] = {}  # tab -> (time read, values)

    @classmethod
    def connect(cls, settings: Settings) -> "SheetsStore":
        """Open the real Sheet. The only place that talks to Google to log in."""
        if not settings.sheet_id:
            raise ValueError("SHEET_ID is not set: add the Sheet's ID to .env")
        # BackOffHTTPClient waits and retries when Google says "too many requests"
        # (429) or times out (408), instead of crashing the page mid-batch.
        client = gspread.service_account(filename=settings.service_account_file,
                                         http_client=gspread.BackOffHTTPClient)
        # gspread's own errors here are blank (PermissionError) or cryptic, so say what to fix.
        how_to_fix = (f"Share the Sheet with the client_email in {settings.service_account_file} as Editor, "
                      "and check the Sheets and Drive APIs are on.")
        try:
            return cls(client.open_by_key(settings.sheet_id))
        except PermissionError as error:
            raise PermissionError(how_to_fix) from error
        except gspread.SpreadsheetNotFound as error:
            raise gspread.SpreadsheetNotFound(how_to_fix) from error

    # --- finding and reading tabs -------------------------------------------

    def _worksheet(self, tab: str):
        if tab not in self._worksheets:
            self._worksheets = {sheet.title: sheet for sheet in self.spreadsheet.worksheets()}
        if tab not in self._worksheets:
            raise ValueError(f"Tab '{tab}' is not in the Google Sheet: run ensure_tabs first")
        return self._worksheets[tab]

    def _fetch(self, tab: str) -> list[list[str]]:
        """Ask Google for the tab right now, and remember the answer."""
        values = self._worksheet(tab).get_all_values()
        self._cache[tab] = (time.monotonic(), values)
        return values

    def _cached(self, tab: str) -> list[list[str]]:
        """The tab's values, from the cache if they are under 30 seconds old."""
        if tab in self._cache:
            read_at, values = self._cache[tab]
            if time.monotonic() - read_at < CACHE_SECONDS:
                return values
        return self._fetch(tab)

    def refresh(self) -> None:
        self._cache.clear()

    @staticmethod
    def _data_rows(values: list[list[str]]) -> list[tuple[int, dict]]:
        """(sheet row number, raw row dict) for every non-blank row under the header."""
        if not values:
            return []
        header = [str(name).strip() for name in values[0]]  # " status " typed by hand is still "status"
        found = []
        for number, cells in enumerate(values[1:], start=2):  # row 1 is the header
            if not _is_blank(cells):
                found.append((number, dict(zip(header, cells))))
        return found

    def read(self, tab: str) -> list[dict]:
        check_columns(tab, [])
        return [coerce_row(tab, raw) for _, raw in self._data_rows(self._cached(tab))]

    def next_id(self, tab: str, column: str, prefix: str, width: int) -> str:
        """The next free ID, from a fresh read of the tab.

        Why not the 30-second cache: a colleague may have added a row in that
        time, and a cached read would hand out an ID that is already taken.
        """
        rows = [coerce_row(tab, raw) for _, raw in self._data_rows(self._fetch(tab))]
        return next_id_from_values([row[column] for row in rows], prefix, width)

    # --- writing -------------------------------------------------------------

    def ensure_tabs(self) -> None:
        existing = {sheet.title: sheet for sheet in self.spreadsheet.worksheets()}
        for tab, columns in TABS.items():
            sheet = existing.get(tab)
            if sheet is None:
                sheet = self.spreadsheet.add_worksheet(tab, rows=1000, cols=len(columns))
                sheet.append_rows([columns], value_input_option=WRITE_MODE)
            elif not sheet.get_all_values():
                sheet.append_rows([columns], value_input_option=WRITE_MODE)  # blank tab: add headers only
        self._worksheets = {}
        self.refresh()

    def _as_cells(self, tab: str, row: dict) -> list:
        """A row as a list in schema order (used only when we write the header ourselves)."""
        return [row.get(column) for column in TABS[tab]]

    def append(self, tab: str, rows: list[dict]) -> None:
        for row in rows:
            check_columns(tab, row)
        if not rows:
            return
        header = header_of(tab, self._fetch(tab))  # fresh header: columns may have moved
        lines = [[row.get(name) for name in header] for row in rows]  # unknown Sheet-only columns stay blank
        self._worksheet(tab).append_rows(lines, value_input_option=WRITE_MODE)
        self._cache.pop(tab, None)

    def update(self, tab: str, key: dict, changes: dict, expect: dict | None = None) -> None:
        check_columns(tab, [*key, *changes, *(expect or {})])
        values = self._fetch(tab)  # always fresh: the cache could hide a hand edit
        header = header_of(tab, values)
        for number, raw in self._data_rows(values):
            row = coerce_row(tab, raw)
            if row_matches_key(tab, row, key):
                check_expected(tab, row, expect)
                self._write_changes(tab, header, number, changes)
                return
        raise RowNotFound(f"{tab}: no row with {key}")

    def _write_changes(self, tab: str, header: list[str], number: int, changes: dict) -> None:
        """Write each changed cell with its own single-cell update.

        Why one call per cell: a range covering several columns would re-send
        the cells in between using our (possibly seconds-old) copy, turning a
        formula into plain text or overwriting a hand edit made since we read.
        """
        sheet = self._worksheet(tab)
        for field, value in changes.items():
            cell = f"{column_letters(header.index(field) + 1)}{number}"
            sheet.update(values=[[value]], range_name=cell, value_input_option=WRITE_MODE)
        self._cache.pop(tab, None)

    def replace_all(self, tab: str, rows: list[dict]) -> None:
        check_columns(tab, [])
        for row in rows:
            check_columns(tab, row)
        sheet = self._worksheet(tab)
        sheet.clear()
        sheet.append_rows([TABS[tab]] + [self._as_cells(tab, row) for row in rows], value_input_option=WRITE_MODE)
        self._cache.pop(tab, None)

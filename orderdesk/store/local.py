"""LocalStore: the Sheet as an Excel file on disk.

Used for tests, the seeded demo and working offline. The workbook is loaded
fresh for every operation, so it is always the current truth (like a Sheet
that someone else may have edited).
"""
from pathlib import Path

from openpyxl import Workbook, load_workbook

from orderdesk.schema import TABS, coerce_row
from orderdesk.store.base import RowNotFound, Store, check_columns, check_expected, row_matches_key


def _keep_as_text(cell) -> None:
    """Mark a cell holding text that starts with "=" as text.

    Why: openpyxl saves such a string as a formula, so a customer message like
    '=HYPERLINK(...)' would become a live formula in Excel. As text, it stays
    the customer's words, just as in the Google Sheet (which we write as RAW).
    """
    if isinstance(cell.value, str) and cell.value.startswith("="):
        cell.data_type = "s"


class LocalStore(Store):
    def __init__(self, path: Path):
        self.path = Path(path)

    def _load(self) -> Workbook:
        return load_workbook(self.path)

    def ensure_tabs(self) -> None:
        if self.path.exists():
            workbook = self._load()
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            workbook = Workbook()
            workbook.remove(workbook.active)  # drop the default empty "Sheet"
        for tab, columns in TABS.items():
            if tab not in workbook.sheetnames:
                workbook.create_sheet(tab).append(columns)
        workbook.save(self.path)

    def _data_rows(self, sheet) -> list[tuple[int, dict]]:
        """(sheet row number, raw row dict) for every non-empty data row."""
        header = [cell.value for cell in sheet[1]]
        found = []
        for number, values in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
            if all(value is None or str(value).strip() == "" for value in values):
                continue  # skip blank lines left by hand edits
            found.append((number, dict(zip(header, values))))
        return found

    def read(self, tab: str) -> list[dict]:
        sheet = self._load()[tab]
        return [coerce_row(tab, raw) for _, raw in self._data_rows(sheet)]

    def _write_rows(self, tab: str, rows: list[dict]) -> None:
        workbook = self._load()
        sheet = workbook[tab]
        for row in rows:
            sheet.append([row.get(column) for column in TABS[tab]])
            for cell in sheet[sheet.max_row]:  # the row just added
                _keep_as_text(cell)
        workbook.save(self.path)

    def append(self, tab: str, rows: list[dict]) -> None:
        for row in rows:
            check_columns(tab, row)
        self._write_rows(tab, rows)

    def update(self, tab: str, key: dict, changes: dict, expect: dict | None = None) -> None:
        check_columns(tab, [*key, *changes, *(expect or {})])
        workbook = self._load()  # fresh read: no cache between check and write
        sheet = workbook[tab]
        header = [cell.value for cell in sheet[1]]
        for number, raw in self._data_rows(sheet):
            row = coerce_row(tab, raw)
            if row_matches_key(tab, row, key):
                check_expected(tab, row, expect)
                for field, value in changes.items():
                    _keep_as_text(sheet.cell(row=number, column=header.index(field) + 1, value=value))
                workbook.save(self.path)
                return
        raise RowNotFound(f"{tab}: no row with {key}")

    def replace_all(self, tab: str, rows: list[dict]) -> None:
        workbook = self._load()
        sheet = workbook[tab]
        sheet.delete_rows(2, sheet.max_row)
        workbook.save(self.path)
        self._write_rows(tab, rows)

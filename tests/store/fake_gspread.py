"""A tiny in-memory stand-in for a Google Spreadsheet, for tests.

It copies only the handful of gspread calls SheetsStore uses, and stores
everything as text, because that is what Google hands back. Tests can change
`worksheet.values` directly to act like a person editing the Sheet by hand.
"""
import re


def _column_number(letters: str) -> int:
    number = 0
    for letter in letters:
        number = number * 26 + (ord(letter) - ord("A") + 1)
    return number


def _to_text(value) -> str:
    return "" if value is None else str(value)


class FakeWorksheet:
    def __init__(self, title: str):
        self.title = title
        self.values: list[list[str]] = []
        self.reads = 0  # how many times get_all_values was called
        self.update_ranges: list[str] = []  # A1 range of every update call
        self.write_modes: list[str] = []  # value_input_option of every write

    def get_all_values(self) -> list[list[str]]:
        self.reads += 1
        return [list(row) for row in self.values]

    def append_rows(self, values, value_input_option="RAW") -> None:
        self.write_modes.append(value_input_option)
        for row in values:
            self.values.append([_to_text(cell) for cell in row])

    def update(self, values, range_name, value_input_option="RAW") -> None:
        """Write a block of values at an A1 range such as "B3:D3"."""
        self.write_modes.append(value_input_option)
        self.update_ranges.append(range_name)
        match = re.fullmatch(r"([A-Z]+)(\d+)(?::[A-Z]+\d+)?", range_name)
        assert match, f"fake only understands simple ranges, got {range_name}"
        first_col, first_row = _column_number(match.group(1)), int(match.group(2))
        for row_offset, row in enumerate(values):
            index = first_row - 1 + row_offset
            while len(self.values) <= index:
                self.values.append([])
            line = self.values[index]
            for col_offset, cell in enumerate(row):
                position = first_col - 1 + col_offset
                while len(line) <= position:
                    line.append("")
                line[position] = _to_text(cell)

    def clear(self) -> None:
        self.values = []


class FakeSpreadsheet:
    def __init__(self):
        self._sheets: list[FakeWorksheet] = []

    def worksheets(self) -> list[FakeWorksheet]:
        return list(self._sheets)

    def add_worksheet(self, title: str, rows: int, cols: int) -> FakeWorksheet:
        sheet = FakeWorksheet(title)
        self._sheets.append(sheet)
        return sheet

    def sheet(self, title: str) -> FakeWorksheet:
        """Test helper: look a tab up by name."""
        return next(s for s in self._sheets if s.title == title)

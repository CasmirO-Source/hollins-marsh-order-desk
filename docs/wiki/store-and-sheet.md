# Store and Sheet

Everything reads and writes data through one `Store` interface, so the rest of the app doesn't care where the data lives.

- **Two backends.** `LocalStore` uses the Excel workbook `data/orderdesk.xlsx`; `SheetsStore` uses the real Google Sheet. Same tabs, same contract tests, so tests and the offline demo need no network.
- **Schema.** `orderdesk/schema.py` lists every tab and column and turns cell text into the right type (numbers, yes/no, phone as text).
- **Safe writes.** Each changed cell is written on its own, found by header name, as plain text, and only if it still holds the value that was read. Otherwise `StaleWrite` is raised and the person sees "changed in the Sheet". Reads are cached for 30 seconds.
- **Setup.** Google service account steps are in the README; they have not been tried against a real Sheet yet (see [open-questions.md](open-questions.md)).

Decisions: see [decisions.md](decisions.md). Journal: [10](../journal/10-task2-store-and-local-copy.md), [11](../journal/11-task3-real-google-sheet.md).

## Sources

- `orderdesk/store/base.py`, `local.py`, `sheets.py`
- `orderdesk/schema.py`, `orderdesk/config.py`
- `tests/store/`

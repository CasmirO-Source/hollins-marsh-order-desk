# 10. Task 2: how the app reads and writes data (the Store and the local Excel copy)

Date: 2026-12-16

## What happened

An implementer agent built the **Store**: one set of instructions (read a tab, add rows, change a row, get the next ID) that every part of the app uses to reach the data. It also built the first backend behind it, **LocalStore**, which keeps the same tabs in a local Excel file. Two safety checks are built in. The **stale write** check means that before changing a cell, the app re-reads the row and refuses if someone has edited it in the Sheet since the suggestion was made. **Readable IDs** mean the next ID is worked out from the highest one already there (`HM-1042` becomes `HM-1043`). The tests were written first; the whole suite had 21 tests passing. The reviewer approved it first time.

## Why

- **One Store, two backends:** the rest of the app doesn't care whether the data is in Google Sheets or a local Excel file. Tests and the demo fallback use the Excel file, so they need no internet and still work if Google setup fails.
- **Stale write check:** Sam's team will keep typing into the Sheet while the app is open. Without this check, approving an AI suggestion could silently overwrite a colleague's change. Values are tidied before comparing, so "600" typed by hand still matches 600.
- **Shared checks:** the safety checks are small plain functions, so the Google Sheets backend (Task 3) reuses them and behaves the same way.
- **Readable IDs:** staff can say "HM-1043" on the phone; a long random code would be useless to them.

## Options we didn't take, and why

- **Keeping the workbook in memory:** faster, but it could hide edits made by hand.
- **pandas:** heavier and harder to explain.
- **Ignoring a small review note:** the reviewer approved the task but spotted that one test checked for an edit without really changing the value first. The lead didn't drop it; it was added to Task 3's work so it gets fixed.

## Tools and skills used

- Claude Code
- An implementer sub-agent and a reviewer sub-agent
- superpowers:test-driven-development skill
- openpyxl (Python library for Excel files), pytest

## Files produced

- `orderdesk/store/__init__.py`, `orderdesk/store/base.py`, `orderdesk/store/local.py`
- `tests/store/contract.py`, `tests/store/test_local.py`

## Say it on camera

"The app never assumes it's the only one touching the Sheet. Before it changes anything, it re-reads that cell, and if someone in the office has edited it in the meantime, it stops and shows them, instead of overwriting their work."

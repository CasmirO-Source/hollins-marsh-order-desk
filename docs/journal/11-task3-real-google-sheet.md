# 11. Task 3: connecting to the real Google Sheet

Date: 2026-12-16 to 17 (finished just after midnight)

## What happened

An implementer agent built **SheetsStore**, the backend that reads and writes the real Google Sheet, following the same Store rules as the local Excel copy. For tests it built a **fake Google Sheet** that lives in memory, so the tests never need the internet; tests can even "edit" the fake behind the app's back, like a person typing in the Sheet. The implementer flagged two risks itself and the lead ruled on both: write values **"RAW"**, and find columns by the Sheet's **header row**. Then the reviewer caught a real bug: changing two cells in a row re-wrote every cell in between with old values. It was fixed so only the changed cells are written, with a test proving a hand edit in between survives. The weak test from Task 2 was also fixed here. Over 40 tests pass.

## Why

Sam's team is nervous about leaving the Sheet, so the app has to share it safely:

- **RAW writes:** a customer message starting with "=" could otherwise be turned into a spreadsheet formula (called formula injection). RAW stores exactly the text sent.
- **Columns by header:** the team can rearrange or add columns by hand and nothing breaks. A missing column gives a clear error naming the tab and column.
- **Only changed cells written:** rewriting the cells in between could undo a colleague's edit or flatten a formula they'd typed.
- **30-second cache, but never for changes:** Google limits how often an app can ask, so reads are briefly saved. Before any change, the app always fetches fresh, so a hand edit made seconds ago is caught.

## Options we didn't take, and why

- **Rewrite the whole row on every change:** simpler, but could overwrite someone typing in another column.
- **Columns in a fixed order:** would break the first time someone moved a column.
- **Tests against a real Google Sheet:** slow, needs internet and a login, and could fail for reasons unrelated to the code.
- **gspread's extra helper functions:** kept out so the fake stays tiny and the code is easy to explain.

## Tools and skills used

- Claude Code
- An implementer sub-agent and a reviewer sub-agent
- superpowers:test-driven-development skill
- gspread, pytest

## Files produced

- `orderdesk/store/sheets.py`
- `tests/store/fake_gspread.py`, `tests/store/test_sheets.py`
- Updates to `orderdesk/store/base.py`, `local.py`, `__init__.py`, `tests/store/contract.py`

## Say it on camera

"Your team lives in that Sheet, so the app is built to share it, not take it over. It only touches the exact cells it needs, it copes if someone moves a column, and a customer typing an equals sign can't sneak a formula in."

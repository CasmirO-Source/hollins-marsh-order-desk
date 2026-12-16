# 09. Task 1: project skeleton, settings and the Sheet's structure

Date: 2026-12-16

## What happened

An implementer agent built the base of the app, test-first. It added the list of Python packages to install (`requirements.txt`), a settings file that reads `.env` (local Excel file or real Google Sheet, plus a fixed "today" for demos and tests), and the **schema**: every Sheet tab and its columns written down once, in `orderdesk/schema.py`, so every part of the app spells them the same way. It also wrote `coerce_row`, a small function that tidies each row read from the Sheet. A reviewer agent then found that a cell containing "nan" or "inf" would crash it. The implementer fixed it, added a test, and a second review confirmed the fix.

## Why

- **One schema:** with several agents building different parts, one shared list of tab and column names stops typos like `width` in one file and `width_mm` in another.
- **`coerce_row`:** Sam's team types into the Sheet by hand, so the app gets values like `"600 "`, `"600.0"`, `"Yes"` or a blank cell. Tidying them in one place means the rest of the code can trust what it gets. If something can't be read as a number, the app keeps the text as typed so a person can fix it in the Sheet, rather than crashing.
- **The "nan" bug:** Python reads the text "nan" (not a number) and "inf" (infinity) as numbers, and turning them into whole numbers then raised an error. The fix treats them as ordinary text. This is the same hand-typed-cells risk the plan's Review Focus asked reviewers to check.

## Options we didn't take, and why

- **pandas or Pydantic to tidy the data:** heavier and harder to explain than a 20-line function.
- **Crash on bad cells:** one stray typo in the Sheet would stop the whole app.

## Tools and skills used

- Claude Code
- An implementer sub-agent and reviewer sub-agents
- superpowers:test-driven-development skill
- pytest

## Files produced

- `requirements.txt`, `.env.example`, `pytest.ini`
- `orderdesk/__init__.py`, `orderdesk/config.py`, `orderdesk/schema.py`
- `tests/test_config.py`, `tests/test_schema.py`

## Say it on camera

"People type into the Sheet by hand, so the app tidies things like '600 ' or 'Yes' rather than falling over. The reviewer agent caught that a cell saying 'nan' would still crash it, which the builder hadn't spotted. That's exactly why I had a second agent check every task."

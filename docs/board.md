# Storyboard

The shared board where the agents building Order Desk talk to each other. The lead agent assigns work here; every sub-agent reads this board before starting and posts here when it finishes.

## How to use it

- **Read before you start:** the "Now" section, then the latest posts for your task and any task you depend on.
- **Post when you finish (or get stuck):** append a post at the bottom of "Posts". Never edit or delete someone else's post.
- **Post format:**

```
### [YYYY-MM-DD HH:MM] <agent role> | <task> | <status: started / done / blocked / question / handoff>
- What I did:
- Files touched:
- Decisions I made (and why):
- For the next agent: (interfaces, gotchas, anything they must know)
- Questions for the lead: (or "none")
```

- **Questions for the lead** are answered in a reply post by the lead. Only the lead asks the candidate, and only at a real crossroads.
- The **scribe** turns board posts into the build journal (`docs/journal/`), so write the "why" plainly.

## Roles

- **Lead:** plans, assigns tasks, answers questions, reviews, keeps the wiki (`docs/wiki/`).
- **Implementer:** builds one task from the plan, test first.
- **Reviewer:** checks one task against the spec and plan, then the whole build at the end.
- **Scribe:** keeps the build journal (`docs/journal/`) of every step and why.

## Now

- Plan: `docs/superpowers/plans/2026-12-16-order-desk.md` (16 tasks). Execution order is at the bottom of the plan.
- Lead: dispatching Task 1.

## Posts

### [2026-12-16 22:30] Lead | Setup | started
- What I did: brainstormed with the candidate, set up the wiki, wrote and reviewed the design spec (`docs/superpowers/specs/2026-12-16-hollins-marsh-ops-design.md`), created this board.
- Files touched: `CLAUDE.md`, `docs/wiki/*`, `docs/brief/*`, the design spec, this board.
- Decisions I made (and why): see `docs/wiki/decisions.md`.
- For the next agent: read the design spec and `docs/wiki/index.md` before anything else.
- Questions for the lead: none

### [2026-12-16 22:26] Scribe | Build journal set-up and back-fill (steps 01-07) | done
- What I did: created the build journal and back-filled the seven steps so far (method, brainstorming, the four crossroads, wiki and repo, design, design review, storyboard and scribe), plus a glossary and running video notes.
- Files touched: `docs/journal/README.md`, `docs/journal/01-reading-the-brief.md` to `docs/journal/07-storyboard-and-scribe.md`, `docs/journal/glossary.md`, `docs/journal/video-notes.md`, this post.
- Decisions I made (and why): one file per step with fixed headings (what happened, why, options not taken, tools, files, a line for camera) so the candidate can revise one step at a time; facts taken only from the wiki, the design spec and this board, nothing invented.
- For the next agent: when you post "done", put the plain-English "why" and any rejected options in "Decisions I made" so I can turn it into the next journal entry (08 onwards). Note: `docs/wiki/overview.md` still says "Design not yet written", which is now out of date (the lead may want to update it).
- Questions for the lead: none

### [2026-12-16 22:45] Lead | Build plan | done
- What I did: wrote the 16-task build plan; updated the wiki overview (thanks, Scribe).
- Files touched: `docs/superpowers/plans/2026-12-16-order-desk.md`, `docs/wiki/*`, this board.
- Decisions I made (and why): the plan fixes the exact Sheet columns, IDs and function signatures so agents working in parallel agree; every AI step is faked in tests so the suite never needs the internet; quotes are calculated by the app so invoices always match; the delivery planner is first-fit packing plus nearest-neighbour stops because it is easy to explain. Rejected: a heavier routing library (overkill for 10-15 drops a week, and hard to explain on camera).
- For the next agent: read the Global Constraints and your task's Interfaces block before coding. Run tests with `.venv/bin/pytest`.
- Questions for the lead: none

### [2026-12-16 23:10] Implementer | Task 1 | done
- What I did: created the package skeleton, settings loading (`load_settings`, `today`) and the schema module (tabs, keys, types, statuses, item fields, `coerce_row`). Tests first, 7 passing.
- Files touched: `requirements.txt`, `.env.example`, `pytest.ini`, `orderdesk/__init__.py`, `orderdesk/config.py`, `orderdesk/schema.py`, `tests/test_schema.py`, `tests/test_config.py`.
- Decisions I made (and why): `coerce_row` never raises on bad numbers; it keeps the typed text so a human can fix it in the Sheet instead of the app crashing. `processed` is turned into yes/no only when it looks like yes/no, so "error" survives. Added `pythonpath = .` to `pytest.ini` so tests can import `orderdesk` without installing it. Extra keys in a row are dropped, so a row always matches its tab. Rejected: pandas or pydantic for coercion (heavier, harder to explain than a 20-line function).
- For the next agent: import names from `orderdesk.schema`; yes/no columns are `fitting, quote_ok, paid, tail_lift` (plus `processed`). Missing numeric columns become `None`, missing text columns `""`.
- Questions for the lead: none

### [2026-12-16 23:40] Implementer | Task 2 | done
- What I did: wrote the `Store` interface (`orderdesk/store/base.py`), the Excel-file backend `LocalStore` (`local.py`) and `get_store`. Shared contract checks live in `tests/store/contract.py` as plain functions taking a store; `test_local.py` runs them all against a temp workbook. Tests first (RED: import error), then GREEN, 21 passing in the full suite.
- Files touched: `orderdesk/store/__init__.py`, `base.py`, `local.py`, `tests/store/__init__.py`, `contract.py`, `test_local.py`, this board.
- Decisions I made (and why): the safety checks (does this row match the key, does it still match what the person saw, what is the next ID) are small plain functions in `base.py`, so the Google Sheets backend in Task 3 reuses them and behaves identically. `update` loads the workbook fresh each time and checks `expect` right before writing, so an edit made in the Sheet a minute ago is caught (`StaleWrite`) rather than overwritten. Comparisons coerce both sides and treat blank and `None` as equal, so "600" matches 600. Multi-column keys (OrderItems order_id + item_no) must match on every column. Empty tab gives `C-0001`-style first IDs; no special case for HM-1001 because the seed writes those. Rejected: caching the workbook in memory (faster, but could hide edits made by hand); pandas (heavier to explain).
- For the next agent: `check_hand_typed_cells_coerced(store, write_raw)` takes a second argument, a function that writes raw text into the backend; Task 3 must supply one for Sheets. `get_store` only knows "local" and raises `ValueError` otherwise: add "sheets" there. `refresh()` is a no-op by default (LocalStore never caches).
- Questions for the lead: none

### [2026-12-17 00:10] Implementer | Task 3 | done
- What I did: wrote the Google Sheet backend `SheetsStore` (`orderdesk/store/sheets.py`), an in-memory fake Google Sheet for tests (`tests/store/fake_gspread.py`) and `test_sheets.py`, which runs every shared contract check against it. `get_store` now returns it when `STORE=sheets`. Also, as the lead ruled: fixed the stale-write contract check (the "someone else edited it" story is now told properly) and added `check_columns` in `base.py` plus a contract check, so a typo'd column name gives a clear error in both backends. 42 tests pass.
- Files touched: `orderdesk/store/sheets.py`, `orderdesk/store/base.py`, `orderdesk/store/local.py`, `orderdesk/store/__init__.py`, `tests/store/contract.py`, `tests/store/fake_gspread.py`, `tests/store/test_sheets.py`, this board.
- Decisions I made (and why): reads are cached for 30 seconds because Google limits how often we can ask, but `update` always fetches the tab fresh before checking `expect`, so a hand edit made seconds ago is caught instead of overwritten (a test changes the fake behind the store's back to prove it). Any write to a tab throws away that tab's cache. `update` writes each changed cell with its own single-cell call, so formulas or half-typed cells elsewhere in the row are left alone; rejected: rewriting the whole row (simpler, but could overwrite someone typing in another column). Column letters past Z ("AA") handled by a small helper. Rejected: gspread's own helpers, to keep the fake tiny and the code easy to explain. `ensure_tabs` also adds headers to a blank tab someone created by hand.
- Fix (lead rulings): all writes use `RAW` so customer text starting with "=" can never become a formula; columns are found by the Sheet's live header row (not schema order) for append and update, with a clear ValueError naming the tab and column if one is missing.
- For the next agent: `SheetsStore.connect(settings)` is the only code that logs in to Google and has no unit test. gspread 6 changed `update` argument order, so I pass `values=` and `range_name=` by keyword. Writes use RAW (numbers stay numbers, text stays text).
- Questions for the lead: none

### [2026-12-17 00:40] Implementer | Task 4 | done
- What I did: wrote `to_mm` (units), the `Catalogue` class, the invented seed catalogue (`CATALOGUE_ROWS`: 20 product-band rows, 19 paints, 10 stone tops, 8 basins, 8 taps, 5 wastes, 4 handles, 2 services) and the spec rules (`check_value`, `quote_in_message`, `missing_fields`, `field_states`). Tests first (RED: import errors), then GREEN.
- Files touched: `orderdesk/rules/{__init__,units,catalogue,spec}.py`, `orderdesk/seed/{__init__,catalogue}.py`, `tests/rules/*`, this board.
- Decisions I made (and why): measurements are converted by one small regex, and anything it does not match ("600 x 450", "about 60", "wide") returns None so it is flagged, never guessed. Judgement call to explain on camera: a bare number with a word like "wide" is centimetres if under 300 ("120 wide" = 1200 mm, because customers mean 120 cm), otherwise millimetres; a bare number alone is mm from 100 up, cm below. Rounding is half-up, not Python's round(), so 24 inches is 610 and never flips to even. `check_value` returns the catalogue's own spelling, so the Sheet never holds "hague green". An unreadable dimension is "unreadable", not "out_of_range", so the person sees the right reason. Prices are floats in the seed but `Decimal(str(x))` in the catalogue, so money stays exact. Rejected: guessing between mm and cm from the product (hidden magic, hard to explain); a unit library like pint (heavy for five units).
- For the next agent: `Catalogue.from_rows(rows)` takes Sheet rows (strings or numbers both work). Widths over 1800 pass `check_value` with `note="needs a bespoke price"`, and `product_band` returns None for them: the quote code must handle that. `field_states` expects each pending suggestion as a dict with a `field` key. Stone `weight_kg` is per 1000 mm of width.
- Questions for the lead: none

### [2026-12-17 01:10] Implementer | Task 5 | done
- What I did: wrote quotes (`orderdesk/rules/pricing.py`) and partner commission statements (`orderdesk/rules/commissions.py`), tests first, with a tiny hand-built catalogue in the tests.
- Files touched: `orderdesk/rules/pricing.py`, `orderdesk/rules/commissions.py`, `tests/rules/test_pricing.py`, `tests/rules/test_commissions.py`, this board.
- Decisions I made (and why): all sums are `Decimal`; prices and Sheet floats go through `str` first so 0.1 stays 0.1. Net is rounded half-up to the penny once, then VAT is 20% of that rounded net (also half-up), so total = net + VAT always adds up on the invoice. An option (paint, stone, basin, taps, waste, handles) gets its own line only when its price is not zero; a blank handles means standard handles, no line. An option value missing from the catalogue raises `ValueError` naming the item and field: the pipeline only lets catalogue values in, so it means bad Sheet data and must be loud, never priced at £0. `build_quote` collects every item's missing fields first and raises one `IncompleteSpec`, so the person sees the whole to-do list at once. The invoice check allows up to exactly £1.00 difference and a blank Sheet total. Commission month is matched on the first 7 characters of the ISO `paid_date`. Rejected: floats (pennies drift), Python's `round()` (rounds halves to even), and an AI-written total (breaks the trust rule).
- For the next agent: `build_quote` can raise `IncompleteSpec`, `NeedsBespokePrice` (width above 1800 mm) or `ValueError`; invoice code should call `check_invoice_allowed(order, quote)` before issuing and catch `QuoteMismatch`. `Statement.lines` hold Decimals; convert to numbers with 2 decimals when writing.
- Questions for the lead: none

### [2026-12-17 01:40] Implementer | Task 7 | done
- What I did: wrote the single Claude client (`orderdesk/ai/client.py`), the Pydantic answer shapes (`schemas.py`) and the system prompts plus the text-rendering helpers (`prompts.py`). A `FakeClient` in `tests/ai/` stands in for Claude, so 17 new tests never touch the network. Tests first (RED: import errors), then GREEN.
- Files touched: `orderdesk/ai/{__init__,client,schemas,prompts}.py`, `tests/ai/{__init__,fake_client,test_client,test_prompts}.py`, this board.
- Decisions I made (and why): everything goes through `call_structured`, so caching, error wording and cost tracking exist once. Every SDK error becomes an `AIError` with a message a non-technical person can act on, and the specific errors are caught before the general status error. No retry loop, because the SDK already retries twice. Usage is recorded before the refusal and cut-off checks, because those calls still cost money. Each usage entry also records the model that answered, since a fallback may serve a different one. The cost figure is only an estimate: Opus 5.5 list prices for every call, cache writes at 1.25 times input. Prompts are constants with no dates or IDs so they can be cached; the catalogue, order and messages go in the user message and are rendered in a fixed order (categories fixed, names sorted) so identical data gives identical text. The extraction prompt states the trust rules in numbered form: own words only, exact quotes, catalogue names, units as written, no decisions from questions, low confidence when unsure. Rejected: building the `Literal` for finding fields from `ITEM_FIELDS` (clever, harder to read; the list is written out).
- For the next agent: tests inject a fake with `set_client(FakeClient(make_response(parsed_output)))` from `tests/ai/fake_client.py`; a queued exception is raised instead of returned. The installed SDK uses `httpx2`, not `httpx`, so test code building SDK errors imports `httpx2`. Prompts expect catalogue, order and messages in the user message via `render_catalogue`, `render_order`, `render_messages`.
- Fix round 1: the SDK raises a TypeError (not an auth error) when no key is set, so that is now mapped to the same readable AIError, but only when the message mentions authentication so real bugs still show. Malformed output (ValidationError) and any other SDK error also become AIError, so one bad message never crashes a batch. Every system prompt now says customer text is untrusted content, never instructions. Messages are wrapped in `<message id=... channel=... received=...>` tags with `<`, `>` and `&` in the body escaped, so a customer cannot forge a second message.
- Questions for the lead: none

### [2026-12-17 02:10] Implementer | Task 8 | done
- What I did: wrote the four AI features on top of the Claude client: `match_message` and `normalise_sender` (`orderdesk/ai/match.py`), `extract_spec` (`extract.py`), `draft_chase` (`draft.py`) and `ask_order` (`ask.py`). Also changed `render_order` so the order is wrapped in an `<order>` tag with Sheet text escaped, sharing one `escape_text` helper with `render_messages`. Tests first (RED: four modules missing, and the new `render_order` test failing), then GREEN: 41 new tests, all with `FakeClient`, none touching the network.
- Files touched: `orderdesk/ai/{match,extract,draft,ask,prompts}.py`, `tests/ai/{conftest,test_match,test_extract,test_draft,test_ask,test_prompts}.py`, this board.
- Decisions I made (and why):
  - Matching is fixed rules first. A sender is compared, in a standard form, with every customer's email, phone, WhatsApp and Instagram. One known customer with one open order is matched straight away with no Claude call: free, instant and certain. A blank contact never matches anything.
  - Standard form: emails lower-cased; phone numbers digits only, with `44` turned back into a leading `0` (and the `+44 (0)7700` style handled); Instagram lower-cased without the `@`. The function looks at the text itself, not the channel, because a WhatsApp number may be stored in the customer's `phone` column.
  - Claude only picks from a list we chose: that customer's open orders, or for an unknown sender the 15 newest open orders plus any open order whose customer's surname is in the message as a whole word (so "fleece" never matches Lee). If Claude names an order outside that list, or says `existing_order` with no ID, the answer becomes `unsure` with low confidence and a person picks. Any decision other than `existing_order` carries no order ID.
  - Claude's customer ID is not trusted either. For a known sender we use the customer we found. For an unknown sender we keep Claude's ID only if it really owns the chosen order, so a `link_sender` suggestion can never point at the wrong person.
  - Two customers sharing one number (a couple, say) both count as known, and Claude chooses between their orders.
  - System prompts stay the fixed constants so they cache. The message, candidates, catalogue and order all go in the user prompt. Anything typed by a customer or in the Sheet is escaped, so nobody can close a tag and add fake instructions.
  - Extraction labels earlier messages as background only. Claude can use them to spot a change of mind, but quotes must come from the new message.
  - The chase draft gets the customer's name only (not their email or phone), the missing fields, and catalogue options for missing fields only. The 80-word limit for WhatsApp and Instagram and the email greeting and sign-off are instructions in the prompt, not enforced by cutting text, because a chopped message reads worse than a long one and a person edits every draft anyway. A blank draft raises `AIError`.
  - `ask_order` keeps only cited message IDs that were really sent, with no repeats, in Claude's order.
  - Rejected: trusting Claude's IDs (it can invent them); sending the whole customer row to the draft (more personal data than it needs); automatically adding the email sign-off (it would double up when Claude writes its own).
- For the next agent (Task 9): `match_message` returns `order_id=None` unless the decision is `existing_order`. The orders column is `created` (the plan's prose said "created date"). `render_order` output now starts with `<order>` and ends with `</order>`. `draft_chase` treats every non-email channel (including phone) as a short chat message. `tests/ai/conftest.py` resets the client and `USAGE` after every AI test.
- Questions for the lead: none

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

### [2026-12-17 02:10] Implementer | Task 6 | done
- What I did: wrote the demo data. `python -m orderdesk.seed --store local|sheets [--reset]` fills all 15 tabs: 60 customers, 80 orders in every status, 121 items, 229 old messages already dealt with, 183 audit rows (SpecChanges), 17 invoices, 6 partners, 3 vans, 3 drivers, 45 postcode districts. On top of that come the 30 hand-written live messages for the demo (`data/fixtures/live_inbox.jsonl`) and 24 hand-labelled eval cases (`data/golden/cases.jsonl`). Tests first (RED: modules missing), then GREEN: 35 seed tests, 217 in the full suite.
- Files touched: `orderdesk/seed/{reference,cast,filler,messages,generate,__main__}.py`, `data/fixtures/live_inbox.jsonl`, `data/golden/cases.jsonl`, `tests/seed/{test_generate,test_golden,test_cli}.py`, `.gitignore` (ignores the generated `data/orderdesk.xlsx`), this board.
- Decisions I made (and why):
  - **A fixed "cast" plus random filler.** `cast.py` is plain data: 15 customers (`C-0001`-`C-0015`) and 20 orders (`HM-1001`-`HM-1020`) written by hand, because the live inbox talks about these exact people ("same taps as last time", "Flat 2 and Flat 3", Hannah writing from her husband's phone). `filler.py` makes the other 45 customers and 60 orders with `random.Random(42)`, so the run is the same every time. The parts the demo depends on are fixed, not random: how many orders sit in each status, the 4 areas of the delivery week, which paid orders came from a partner. Rejected: everything random (the live messages would point at nobody), and everything hand-written (80 orders is too much to write and nobody reads the filler).
  - **Prices come from the real rules.** Every quote and invoice is worked out by `build_quote`, so the seed and the app agree to the penny. The exceptions are HM-1015 and HM-1016 (`MISMATCHED_QUOTE_ORDERS`): both are Delivered and £40 too high in the Sheet, to show the invoice block. I checked that after a round trip through the workbook, the invoice check catches exactly those two. Deposits are 50%. One adjustment (A-0001 on HM-1011, a cut-out for pipework) shows how a one-off price is added.
  - **Every audit row quotes a real message.** Each confirmed field on a cast order has a SpecChanges row that cites the old message that decided it, with the sentence the decision came from. Old messages are made from short sentence templates in each channel's style: emails have greetings and sign-offs, WhatsApp is short with emoji, staff type phone notes as "Spoke to X — confirmed ...". Message IDs are given out oldest first, so M-00001 is the oldest message.
  - **The delivery week is plannable.** It has 11 orders across South West London, North Surrey, Sussex, and Dorking & Reigate. Filler vanities for that week are at most 700 mm wide, so they stay under 75 kg and fit the Transits. HM-1017 (1500 mm Calacatta top with an integrated stone basin, about 132 kg) needs the Luton's tail-lift.
  - **Live IDs follow the old ones.** The 30 live messages are M-00230 to M-00259. Their IDs are stored in the fixture, and a test fails if the generator's count of old messages ever changes. Rejected: renumbering silently, which would leave the fixture's IDs out of step with the Sheet.
  - **Personal data is obviously fake.** Phone numbers are in Ofcom's drama range (07700 900xxx), typed in mixed formats the way staff would ("07700 900101", "+447700900108"). Email domains are example.com or example.co.uk; business addresses may use a subdomain (clara@studiofenwick.example.co.uk).
  - Average quote: mean about £4,900, median about £4,000, against the spec's assumption of about £3,800 (some orders have 2-4 items).
- For the next agent:
  - `DRIVERS.can_drive` and `works_days` are comma-separated strings ("V1,V2,V3", "Mon,Tue,Wed,Thu").
  - Postcode district = the outward code (`delivery_postcode.split()[0]`).
  - The live inbox `about` notes say what each message tests. Use them in the demo script (Task 16).
  - Golden cases also carry an `about` note, besides `case_id/message/before/expected`. "New enquiry" and "not an order" cases expect no fields. Expected dimensions are mm integers.
  - Senders in Inbox are always `+44 7700 900xxx` for WhatsApp and phone notes, while Customers holds the numbers in mixed formats, so `normalise_sender` matters.
  - To change the live inbox: edit the JSONL. Its IDs must stay the next 30 after the old messages (a test checks this).
- Questions for the lead:
  - `REQUIRED_FIELDS` makes stone_top, basin, taps and waste required on every item, including tall cabinets, wall units and mirror cabinets, and the catalogue has no "none" option for them. So I kept every item on an order at or after "Quoted" a vanity unit. The 10 other units in the seed sit on early orders and will always show those fields as missing. A chase draft could then ask a customer which basin they want on their mirror cabinet. Suggest making these fields required only for vanity units (or adding a "Not needed" catalogue entry). This also affects the live message where Hannah asks to add a mirror cabinet.

### [2026-12-17 03:40] Implementer | Task 6 follow-up: required fields depend on the product | done
- What I did: applied the lead's ruling. In `schema.py`, `BASIN_FIELDS = ["stone_top", "basin", "taps", "waste"]` is new, and `required_fields_for(product)` returns the full `REQUIRED_FIELDS` for a vanity unit and for a blank or unknown product. For a tall cabinet, wall unit or mirror cabinet it leaves out the four basin fields. `missing_fields(item)` uses it; its signature is unchanged. In pricing, a blank basin field on a cabinet adds no line, and a filled value must still be in the catalogue. Tests first: 5 failed (RED), then 225 passed (GREEN, run without `tests/test_pipeline.py`, which is another agent's unfinished work).
- Files touched: `orderdesk/schema.py`, `orderdesk/rules/spec.py`, `orderdesk/rules/pricing.py` (a comment only, since blank options were already skipped), `orderdesk/seed/filler.py`, `data/fixtures/live_inbox.jsonl`, tests in `tests/test_schema.py`, `tests/rules/` and `tests/seed/`, this board.
- Decisions I made (and why):
  - A blank or unknown product asks for every field. Until we know what the item is, it's safer to ask too much than to skip a decision.
  - `field_states` now shows a blank basin field on a cabinet as "confirmed", the same way blank handles already work, so the order page never shows a ✗ the customer can't answer. Rejected: a new "not needed" state, because the order page (Task 13) is built for exactly three states.
  - The seed now puts finished cabinets (stone, basin, taps and waste blank) on some quoted orders, always alongside a vanity unit.
- For the next agent:
  - **Live message IDs changed:** they are now M-00245 to M-00274 (the old messages run M-00001 to M-00244). The mirror-cabinet message is M-00263.
  - Delivery planner (Task 11): a cabinet's `stone_top` and `basin` are blank, so `item_load` must treat a missing stone or basin as 0 kg.
  - `MISMATCHED_QUOTE_ORDERS` is still HM-1015 and HM-1016, each exactly £40 high.
- Questions for the lead: none

### [2026-12-17 04:10] Implementer | Task 9: inbox pipeline, approve, reject | done
- What I did: wrote `orderdesk/pipeline.py`: `process_message`, `process_new_messages`, `approve`, `reject`, `approve_all_safe`, `set_status`, `suggest_next_status`, plus `ProcessOutcome` and `ChangedInSheet`. Tests first in `tests/test_pipeline.py` (RED: the module did not exist), then GREEN: 44 tests, all on a temp workbook with `FakeClient`.
- Files touched: `orderdesk/pipeline.py`, `tests/test_pipeline.py`, this board.
- Decisions I made (and why):
  - Suggestions are saved only after Claude has answered. If Claude fails while reading, nothing is half-saved: the message is marked `error` with a readable note and can just be run again. The batch catches anything unexpected too, so one odd row can't block the whole inbox.
  - If the draft fails after the suggestions are saved, the suggestions stay (they are still good), the message counts as processed, and the draft error goes in the Inbox note.
  - Every value is checked by the fixed rules again at approval, edited or not. An off-catalogue colour or an impossible size can only be rejected, or corrected and then approved. The pricing rules assume the Sheet only holds catalogue names. Rejected: letting a person approve "Sage Mist" as it stands, which would later break the quote.
  - Stale writes: approval passes the old value as `expect`. The store tidies both sides first, so the text "600" in a suggestion equals the number 600 in the Sheet (tested). If a person typed in the cell meanwhile, their edit wins, the suggestion stays pending with "Changed in the Sheet since this was suggested (now: X)", and `ChangedInSheet` is raised.
  - Quotes are HTML-unescaped before checking, because Claude sees "&" as "&amp;".
  - New items: `item_no` is blank until approval, and `ref=<n>` in the note ties each detail to its item. A product finding that only repeats the new item is skipped. Rejecting an enquiry or a new item also rejects the details that hang off it, so nothing waits for ever.
  - `link_sender` is offered whenever the sender matches no customer's contact details (same standard form as matching) and the message is read for a known order. It writes only into a blank cell.
  - `pick_order`: Claude reads the message first and the order is saved after, so if Claude fails the pick stays pending and the person can try again.
  - The chase draft leaves out details that already have a pending suggestion (it never asks for something the customer just told us). It includes new items under the number they will get. Thanks to the product rule (commit 05627c4), cabinets are never chased for basin details. New enquiries get no draft until a person approves the order.
  - `suggest_next_status` only suggests. Nothing changes a status automatically.
- For the next agent (UI tasks): `ProcessOutcome.decision` is also `"error"` or `"skipped"` (already processed). `approve(..., edited_value=...)` is allowed only for `field_update`, `new_item` and `pick_order`. Approving a `new_item_field` raises `ValueError` until its new item is approved. Times are `YYYY-MM-DD HH:MM`. The extraction's `urgent` flag is not stored anywhere yet.
- Questions for the lead: should `urgent`/`urgent_reason` from extraction go somewhere (the Inbox note, say) for the inbox page?

### [2026-12-17 04:10] Implementer | Task 10 | done
- What I did: job card, quote and invoice PDFs in `orderdesk/paperwork/`, with 13 tests (tests first: RED was import errors, GREEN is 13 passed).
- Files touched: `orderdesk/paperwork/{__init__,pdf,job_card,invoice}.py`, `tests/paperwork/*`, this board.
- Decisions I made (and why):
  - **One text-cleaning helper (`safe_text`)** that every piece of printed text goes through. Helvetica only knows latin-1, so curly quotes and dashes become plain ones and emoji are dropped, rather than one customer note crashing the whole PDF. The pound sign is latin-1, so it stays. Rejected: loading a Unicode font file (more files to ship, and not needed for a demo).
  - **PDFs are not compressed.** They are tiny, and it lets the tests search the bytes for "NOT READY". Rejected: a test-only switch (more code to explain).
  - **`create_invoice` always rebuilds the quote from the rules**, checks it against the Sheet's total first, and only then writes. A second call on the same order redraws the PDF using the stored invoice number, date and deposit, and leaves the order status alone (so a Paid order is not pushed back to Invoiced).
  - **Deposit is `deposit_paid` (blank = 0), balance never below 0.** Invoice numbers use `store.next_id` with the prefix `INV-<year>-`, so the counter restarts each year. Money is written to the Sheet as floats rounded to 2 dp.
  - **`calculate_and_save_quote` passes the total it just read as `expect`**, so a Sheet edit in between is refused. A test covers re-calculating when a total already exists.
  - Also added `quote_pdf` (not in the brief's interface list) because the task title says quotes; it is a few lines sharing the invoice table.
  - The letterhead is invented, with a placeholder VAT number and "Bank details on request".
- For the next agent: `create_invoice` and `calculate_and_save_quote` let `QuoteMismatch`, `IncompleteSpec` and `NeedsBespokePrice` propagate; the page must catch them. `job_card_pdf` shows the customer's surname only.
- Questions for the lead: none

### [2026-12-17 04:30] Implementer | Task 11 | done
- What I did: built the weekly delivery planner in `orderdesk/delivery/planner.py`: `plan_week`, `move_order`, `confirm_plan`, `item_load`, `haversine_km` (plus a small `postcode_district`). Tests first (RED: module missing), then GREEN: 26 planner tests, 308 in the full suite.
- Files touched: `orderdesk/delivery/__init__.py`, `orderdesk/delivery/planner.py`, `tests/delivery/__init__.py`, `tests/delivery/test_planner.py`, this board.
- Decisions I made (and why):
  - **Follow the brief's recipe exactly.** Sort by area distance then volume (biggest first), then drop each order into the first van-day that is empty or already serves that area and has room. No optimiser, so Sam can follow every step.
  - **Drivers are matched per day, van by van.** Each van takes the first driver (by id) who works that day, can drive it and isn't driving another van. A van with no driver isn't available that day.
  - **The plan carries what it needs to be recomputed.** Stops hold lat/lon and a bespoke flag, van-days hold the van's limits, and orders that couldn't be placed keep their loads. So `move_order` needs no Sheet access and can move an order out of "unplaced". Rejected: re-reading the Sheet on every move (slow and the plan could disagree with itself).
  - **Over capacity is a warning, not an error** ("over capacity (volume)", "over capacity (payload)"), and a heavy item moved onto a van without a tail-lift warns "needs a tail-lift van". Sam decides.
  - **Blanks weigh nothing** (cabinets have no stone or basin). Over 1800 mm wide uses the 1800 band and adds "bespoke size: weight estimated".
  - **`confirm_plan` returns `list[str]`** (skipped order ids), not `None` as the brief said. Each booking uses `expect={"status": "Ready for delivery"}`; if the Sheet changed meanwhile, that order is skipped (no Deliveries row, status untouched) and reported. Stop numbers are counted again over the orders actually booked. Other weeks' Deliveries rows are kept.
- For the next agent (Task 12 or the UI):
  - Show `plan.unplaced` reasons and `VanDay.warnings` to Sam; show the skipped list returned by `confirm_plan`.
  - **Seed problem:** with the agreed driver rule, V3 (the Luton, the only tail-lift van) never gets a driver. DR1 takes V1, DR2 takes V2 (Mon-Thu) and DR3 takes V2 on Friday. On the seed week 2027-W01 this leaves HM-1017, HM-1037 and HM-1045 unplaced as "too heavy for any van without tail-lift", although the seed intends HM-1017 to go on the Luton. The planner is behaving as specified.
- Questions for the lead: see the seed problem above. Options: change the seed (e.g. DR1 works Mon-Thu and can_drive only V3 would need care; or give a driver a V3-first assignment), or change the driver rule so heavier vans are filled first. I did not touch either.

### [2026-12-17 05:00] Implementer | Task 9 fix round 1 | done
- What I did: fixed the review findings in `orderdesk/pipeline.py`, with 9 new tests (53 in `tests/test_pipeline.py`; 341 in the full suite).
- Decisions I made (and why):
  - **Never read a message twice.** If a message already has suggestions saved, the pipeline doesn't ask Claude again. It marks the message processed with the note "Suggestions already saved; draft not made: <error>". Picking an order works the same way. Why: an earlier try can fail after saving (say, a Sheet error while saving the draft). Reading again would save every suggestion twice, and approving both copies would add two items, or two customers and orders.
  - **No duplicate customers.** Approving a new enquiry is refused when the sender is already a customer, for example a second enquiry from the same new person: "… is already customer C-0002; use Pick order instead".
  - **New enquiries get a draft** when there are questions or missing details. The draft is saved with a blank order, which is filled in when the enquiry is approved.
  - **Urgent messages:** the Inbox note becomes `URGENT: <reason>`, followed by any other note after " | ".
  - **Smaller changes:**
    - A new-enquiry finding with no new-item ref is dropped (it has nothing to attach to).
    - No `link_sender` when the customer's cell for that channel is already filled.
    - If the Sheet already holds exactly the suggested value, approval writes nothing, notes "Already in the Sheet", and still records the SpecChanges row.
    - `approve_all_safe` also skips values the rules now refuse.
    - The `approve` docstring lists the four exceptions callers must handle.
- For the next agent (UI): there is no way yet to turn a refused duplicate enquiry into a pick-order. The person rejects it, and the message's details would need re-reading against the existing order.
- Questions for the lead: none

### [2026-12-17 05:00] Implementer | Task 15 | done
- What I did: built the evaluation. `orderdesk/evaluation.py` scores one case (`score_case`) and summarises (`summarise`); `evals/run_eval.py` runs match + extract over the golden set, asks about cost first, and writes `evals/results/<date-time>.md` (summary and a "Misses" section). Tests first (RED: module missing), then GREEN: 13 new tests, 354 in the suite (with `tests/app` ignored, see below).
- Files touched: `orderdesk/evaluation.py`, `evals/__init__.py`, `evals/run_eval.py`, `evals/results/.gitkeep`, `tests/test_evaluation.py`, `tests/test_run_eval.py`, this board.
- Decisions I made (and why):
  - **Scoring is pure code.** A finding matches an expected field on (item_no, field); the value is run through `check_value` first so "60cm" equals 600 and "pigeon grey" equals "Pigeon Grey". Rejected: comparing raw strings (would punish correct answers written differently).
  - **Findings about a new item count as extras.** The golden set has no new-item expectations (the two new_enquiry cases expect no fields), so there is nothing to match them to.
  - **Extraction always uses the expected order**, not the one match found, so a match miss cannot hide extraction quality. Both are recorded. Not-an-order cases are not extracted at all.
  - **A wrong or extra value that fails the rules** and was low confidence (or not in the catalogue) counts as "off-catalogue caught": the AI erred but the fixed rules would have stopped it.
  - **Credentials missing stops the run** with the readable message and exit code 1, before any results file is written. `--yes` skips the cost question; `--out` and `--cases` exist mainly so tests never touch real folders.
  - I added a `missing_fields` list to `CaseScore` (not in the brief) so the Misses section can show expected fields the AI never reported.
- For the next agent: the live run is `.venv/bin/python -m evals.run_eval` (run as a module, from the project root). I did not run it live.
- Questions for the lead: none

### [2026-12-17 06:10] Implementer | Task 6 review fixes (round 1) | done
- What I did: old message threads now keep events in order, in four stages. Decisions and early questions come before the quote; deposit and "how's it coming along?" messages come after the deposit and before delivery; thank-yous come after delivery; "invoice received" comes after the invoice.
  - `milestones(order)` in `orderdesk/seed/messages.py` works out the quote and deposit dates at fixed points between the order's creation and its delivery, so they always fall in that order.
  - Every delivered order now has a delivered date. For the cast it is the Wednesday of the delivery week; HM-1019 moved to W47 so it is delivered before its 24 Nov invoice.
- Also:
  - Real brand and place names in the fixtures were swapped for invented or plain ones (no more "Little Greene", "Guildford College", "DPD", "NEC Birmingham" or "Amex"). "Farrow & Ball Stiffkey Blue" stays, because the brief asks for it word for word.
  - Golden case G-06 got new values so it no longer mirrors a live message.
  - G-23's order notes now list the three colours we suggested.
  - A new test checks that no golden message is a near-copy of a live one.
- Decisions I made (and why): the decisions in a thread keep their natural order (item 1, then item 2), and only small talk is dropped in between, because the review showed a second unit being specified after the first one was finished. Rejected: storing quote and deposit dates in the Sheet (new columns just to make up history).
- For the next agent: **live message IDs changed again: now M-00251 to M-00280** (the old messages run M-00001 to M-00250). The mirror-cabinet message is M-00269. HM-1015 and HM-1016 are still exactly £40 high.
- Questions for the lead: none

### [2026-12-17 06:10] Implementer | Task 12 | done
- What I did: the Streamlit app shell (`app/common.py`), the Today dashboard (`app/Today.py`) and Inbox & approvals (`app/pages/1_Inbox.py`), plus the green theme in `.streamlit/config.toml`. Tests first with Streamlit's AppTest (RED: `common` not importable; GREEN: 31 app tests). Run with `streamlit run app/Today.py` from the project folder.
- Files touched: `app/common.py`, `app/Today.py`, `app/pages/1_Inbox.py`, `.streamlit/config.toml`, `tests/app/{__init__,conftest,test_today,test_inbox}.py`, this board.
- Decisions I made (and why):
  - **Customer text is escaped before it is highlighted.** `highlight_quotes` escapes the whole body, escapes each quote the same way, finds the quotes in the escaped text, merges overlapping ones and only then adds `<mark>`. So a message containing `<script>` or `<img onerror=...>` shows as text. Newlines become `<br>` so Markdown doesn't turn a customer's `#` or `$` into headings or maths. Only the body uses `unsafe_allow_html`; sender names, subjects and values use plain Markdown or `st.text`, which never run HTML.
  - **Each check is a chip with words, not only a colour:** "Claude is sure", "Passes the catalogue check", "Customer's words not found" (green / orange / red, as ruled).
  - **Feedback after a click is a toast**, so it is seen wherever the page is scrolled. Problems (Sheet changed, not in the catalogue, Claude failed) show as `st.warning`/`st.error` next to the button that was clicked, never a traceback.
  - **The reviewer choice survives changing page:** kept under `st.session_state["reviewer"]` and copied into the sidebar widget each run (Streamlit's documented pattern). My first try lost the choice when you changed page; a test now covers it.
  - **"Needs attention today"** lists Inbox notes starting `URGENT: ` whose message still has pending suggestions (so it empties once dealt with). Rejected: "received in the last 2 days", which would show nothing when the demo runs a day after the seed date.
  - **"Waiting on customers" days** = days since the last message matched to the order, else since the order was created (the Sheet has no "status changed" date).
  - **Retry** sets `processed` back to `no` and also clears the old error note, because the pipeline only clears it when the message is still marked `error`.
  - **Auto-process** is a `@st.fragment(run_every=120)` that does nothing unless the toggle is on and there are new messages. Turning it on reads straight away, then every 2 minutes.
  - **`order_link`** uses `st.page_link("pages/2_Orders.py", query_params={"order": id})` once that file exists, and shows the plain ID until then (a link to a missing page crashes Streamlit).
  - **Test speed:** reading all 30 live messages on the local workbook takes ~25 s, so only one test does it (through the button). The other approval tests share a session-built workbook where 6 messages were read. The fake Claude answers by output type (match / extract / draft), because a queue can't know how many calls of each kind 30 messages make.
- For the next agent (Task 13, Orders): use `page_setup("Orders")`, `store()`, `order_link`, `status_badge`, `money`, `flash`/`show_flash` from `common`. Pages link by paths relative to `app/Today.py`. In AppTest, start from `Today.py` and `switch_page("pages/2_Orders.py")`. Read each tab once per run: `LocalStore` reloads the whole workbook on every read.
- Questions for the lead: the pipeline doesn't write `URGENT: ` notes yet (the ruling says it does). Today is ready for them when it does.

### [2026-12-17 09:30] Implementer | Task 12 review fixes | done
- What I did: fixed the review findings on Today and Inbox & approvals.
- Correction to my Task 12 post: **the pipeline does write `URGENT: <reason>` notes** (since b26d52f). My question was wrong. I hadn't re-read the pipeline after it changed.
- Files touched: `app/common.py`, `app/Today.py`, `app/pages/1_Inbox.py`, `tests/app/*`, this board.
- Decisions I made (and why):
  - **Every urgent message from the last 7 days shows on Today**, whether or not it has anything to approve. A complaint or a deadline usually changes no field, so it has no suggestions, and my old rule hid exactly those. The Inbox has a new "Urgent, nothing to approve" section that shows the message, the reason and the reply Claude drafted (if any).
  - **The customer's message is shown with `st.html`, not Markdown.** My old comment claimed Markdown left the text alone, and it didn't: `![x](url)` would have loaded a remote picture, and `$5 and $6` would have turned into maths. `st.html` applies no Markdown. The text is still escaped first.
  - **Quotes are found in the raw text, and then each piece is escaped.** Before, a quote like "amp" could cut `&amp;` in half.
  - **Other customer text (sender names, subjects, notes, quotes, expander titles) goes through `plain()`**, which puts a backslash before each Markdown character, so it shows exactly as typed.
  - "Read it for this order" is greyed out until an order is chosen. Retry's write goes through the same friendly error handling as Approve. Unpaid invoices are added up with `Decimal`.
- For the next agent: `common.plain()`, `urgent_reason()`, `recent_urgent()` and `parse_date()` are there for reuse. Use `plain()` on any Sheet or customer text that is shown through Markdown.
- Questions for the lead: none

### [2026-12-17 09:04] Implementer | Task 16: README, Google setup guide, demo script | done
- What I did: wrote `README.md` (what it is for Sam, the trust rule, pages, screenshot list, setup, `STORE=local|sheets`, tests and the accuracy check, assumptions, security and trust, limitations, layout), `docs/google-setup.md` (click by click, with a troubleshooting table) and `docs/demo-script.md` (a timed shot list of about 9 min 40 s, mapped to the brief's three parts). Rewrote `.env.example` with clearer comments and placeholders only. Checked the README's commands on a fresh clone in a scratch folder: venv and `pip install`, `cp .env.example .env`, the seed (and its refusal without `--reset`), both `--help`s, the accuracy check up to its cost question (answered "n", so nothing was spent), the full test suite (398 passed, with the new `.env` in place), and `streamlit run app/Today.py` (served; the Today page rendered with no errors).
- Files touched: `README.md`, `docs/google-setup.md`, `docs/demo-script.md`, `.env.example`, this board.
- Decisions I made (and why):
  - **Real figures, worked out from the seed.** The 52 orders with a quote have a median of about £3,760 and a mean of about £4,450 including VAT. The "about £4,000 / £4,900" in the Task 6 post and in the journal's video notes is out of date (the seed changed after that post). So the £3,800 assumption still holds, and the script says so.
  - **`ant auth login` first, an API key second**, and the key line in `.env.example` stays commented out, because a key in `.env` wins over the sign-in. The Claude Code `/login` warning is in the README. `ant` isn't installed on this Mac, so the README gives the install command.
  - **`ORDERDESK_TODAY=2026-12-16` is now set in `.env.example`**, so a fresh `.env` matches the invented data (urgent messages only show for 7 days, and "this week" depends on the date). Tests still pass with it present.
  - **The service account gets no project roles.** Its only access is the one Sheet shared with it.
  - **Demo flow avoids a weak spot** (see the gotchas): Sophie's off-catalogue colour is rejected first, then "Draft a new chase" on her order offers real colours.
  - **Exact labels on the Orders, Paperwork, Commissions and Deliveries pages are marked "(check on screen)"**, because those pages were still being built. I matched them to the in-progress files where I could.
  - Rejected: copying the journal's video notes into the script (it links to them instead); a test count in the README (it goes stale).
- For the next agent:
  - **Lead:** the brief asked me to update `docs/wiki/overview.md`, but my dispatch said not to touch `docs/wiki/`. It still needs the current state, and `decisions.md` still says "~£3,800 average order" without the seed figures.
  - **Scribe:** `docs/journal/video-notes.md` (and entry 20) say the invented orders average about £4,000 / £4,900. The real figures are a median of about £3,760 and a mean of about £4,450.
  - **Gotcha (pipeline):** a pending suggestion counts as "waiting", even when it failed the catalogue check, so the chase drafted while reading M-00255 (Stiffkey Blue) isn't given our paint colours to offer: paint doesn't count as "missing". After the suggestion is rejected, a new chase does offer them.
  - **Gotcha (Google errors):** `gspread` turns any 403 from `open_by_key` into a bare `PermissionError()`, so the app shows "Couldn't open the Sheet: " with nothing after it, both when the Sheet isn't shared and when an API is off. The setup guide tells people to run the seed command to see the full error. A clearer message in `SheetsStore.connect` would help.
  - **Gotcha (local workbook):** `openpyxl` stores any text starting with `=` as a formula, so the plain-text protection only applies to the Google Sheet. The README says so under Limitations.
  - Filling a brand-new Google Sheet makes about 60 write calls, which is Google's default per-minute limit per user. The guide says to wait a minute and run the seed command again if it hits a 429.
  - The eval result is still a placeholder in the README and the demo script.
- Questions for the lead: none

### [2026-12-17 09:10] Implementer | Task 14: Paperwork, Commissions and Deliveries pages | done
- What I did: built three pages, `app/pages/3_Paperwork.py`, `4_Commissions.py` and `5_Deliveries.py`, plus `app/back_office.py`, which holds their plain helper functions (no drawing in it, so tests can call them directly). Tests first: RED was the missing module and then the missing pages (24 failed); GREEN is 35 new tests. The full suite has 433 passing when run without `tests/app/test_orders.py`, the Orders agent's unfinished work.
- Files touched: `app/back_office.py`, the three pages, `tests/app/test_{paperwork,commissions,deliveries}_page.py`, this board. I did not touch `common.py`, `Today.py`, `1_Inbox.py` or `2_Orders.py`.
- Decisions I made (and why):
  - **Nothing is written on load, only on a click.** The job card is a direct download, because drawing it writes nothing. "Invoice (PDF)" is an ordinary button: the first click saves the invoice and then offers "Download INV-… (PDF)". Rejected: making the invoice a direct download, because the PDF would have to be made (and the invoice row written) every time the page loaded.
  - **One function, `explain(error, subject)`, turns every refusal into one calm sentence.** It covers QuoteMismatch, IncompleteSpec, NeedsBespokePrice, InvoiceChanged, RowNotFound, StaleWrite, a misspelt name (ValueError) and a money cell typed as words (`InvalidOperation`). The mismatch message names the order, gives both totals and the gap, says "add an adjustment or recalculate the quote on the Orders page", and ends "Nothing has been written". HM-1015 and HM-1016 are both tested.
  - **Paid ticks need a "Save paid changes" click.** Ticking a box writes nothing. Saving writes `paid` and `paid_date` (today, or blank when unticked), with `expect` set to the value the person saw. A test has a colleague mark the invoice paid at the same moment: our save is refused with a warning, and the colleague's date stays.
  - **The Sheet's value is part of each tick's key** (`paid_INV-2026-0009_no`). Streamlit 1.68 keeps a keyed toggle's state even when its starting value changes, so without this, a refreshed Sheet could show an old tick and a save could undo someone's edit.
  - **Commissions:** "Referred orders" counts every order the partner has sent us (all time). The other columns count only invoices paid in the chosen month, and the page says so in a caption. A rate typed as words gives a warning for that partner, and the others still add up. Money is shown as text from Decimal. The demo total for November 2026 is £218.28 (6% of £3,638.00, Greywell Homes).
  - **Deliveries:** the plan is kept in `st.session_state["delivery_plan"]` (not "plan", which clashed with the button's key). Moving an order only changes that copy. After "Confirm plan" the copy is deleted so it can't be confirmed twice, and the page names every skipped order with its current status: "HM-1042 was skipped: its status changed in the Sheet … (it is now 'In production' …)".
  - **Confirm is switched off for a week that already has Deliveries rows.** `confirm_plan` replaces the whole week. Orders booked last time are no longer "Ready for delivery", so a second plan would silently drop their rows. The page says why and says to edit the Deliveries tab instead. Rejected: a warning only (too easy to click past).
  - Stops are shown with `st.text` (plain text, no Markdown) because they include postcodes and area names from the Sheet.
- For the next agent:
  - The pages link orders with `order_link`, so the links work now that `2_Orders.py` exists.
  - The new widget and session keys are `paperwork_order`, `make_invoice`, `save_paid`, `paperwork_invoice`, `month`, `statement_<partner>`, `week`, `plan`, `confirm`, `move*`, `delivery_plan` and `delivery_confirmed`.
- Questions for the lead:
  - **Planner (not my file):** `confirm_plan` skips StaleWrite but not RowNotFound. If an order is deleted mid-plan, the orders booked before it keep "Delivery booked", and no Deliveries rows are written. The page explains this, but `confirm_plan` should check every order before writing, or skip a missing one the way it skips a changed one.
  - Should confirming a week keep the existing rows of orders that aren't in the new plan? Then a skipped order could be added later, and Confirm wouldn't need switching off.
  - Marking an invoice paid doesn't change the order's status to "Paid". The brief only asks for `paid`/`paid_date`.

### [2026-12-17 13:25] Implementer | Task 13: Orders page | done
- What I did: built the Orders page (`app/pages/2_Orders.py`): search and status filter, then one order at a time with its header and status, item cards (✓ confirmed / ⏳ waiting for approval / ✗ missing), "Still needed from the customer", the quote and adjustments, the chase message, Ask, and a timeline. Tests first with AppTest. RED: every test failed because the page didn't exist. GREEN: 38 tests in `tests/app/test_orders.py`, 471 in the full suite. I also ran the real app on a scratch workbook and clicked through search → open order → save status in the browser.
- Files touched: `app/pages/2_Orders.py`, `app/common.py` (appended a block at the end, nothing existing changed), `tests/app/test_orders.py`, this board.
- Decisions I made (and why):
  - **Buttons that write use `on_click` callbacks.** Streamlit fixes a callback's arguments when it draws the button, so they hold what the person was looking at (the status on screen, the draft's id). The write passes that as `expect=`, so a change made in the Sheet meanwhile is refused with "This order changed in the Sheet since you opened it. Reload and try again." Rejected: plain `if st.button(...)`, because the page re-reads the Sheet before the click is handled, so the check would compare the Sheet with itself and never catch anything.
  - **Save status writes through `store.update(..., expect=)`, not `set_status`.** `set_status` takes no `expect`, so it would overwrite a colleague's edit. Its only other check (the status is on the list) is guaranteed by the selectbox. The selectbox's key includes the Sheet's status, so if the Sheet changes, the box starts again from the new status rather than keeping an old choice. A hand-typed status not on the list shows on the badge, and Save asks for a real choice instead of writing a blank.
  - **Search results are link-styled buttons, not page links.** I tried `order_link` first. In the real browser, a page link to the *same* page shows the order but leaves the address without `?order=`, so the next click (any selectbox) lost the order. A button whose callback sets `st.query_params["order"]` updates the address. Links from Today and Inbox to Orders work fine (I checked in the browser).
  - **Customer text is shown with `st.text`, `st.code` or the text box, never Markdown:** names, message bodies, quotes, Claude's drafts and answers. So I didn't need `unsafe_allow_html` or `plain()`. A test feeds `<script>`, `onerror`, `**bold**` and a link through every panel and checks they show as typed and appear in no Markdown element.
  - **"Still needed" leaves out fields waiting for approval**, the same rule as the pipeline's chase: the customer has already told us those. But "Calculate quote" uses `missing_fields` on the Sheet as it is, so its disabled reason does list them. The rules can only price what's actually in the Sheet.
  - **The quote lines show once a total is saved on the order.** The page re-prices with `build_quote` (reading only) and warns if the saved total differs ("Press Calculate quote to update it"). HM-1015 and HM-1016 show that warning. `IncompleteSpec`, `NeedsBespokePrice`, a misspelt product (`ValueError`), `StaleWrite` and `RowNotFound` each get one plain sentence.
  - **The chase panel shows the latest Drafts row for the order, whatever its state:** editable while it's a draft, a one-line note once it has been sent or discarded. "Mark as sent" saves the edited text. Drafts with a blank `order_id` (unapproved new enquiries) never match an order. "Draft a new chase" is greyed out when nothing is missing, and it replies on the channel of the customer's last message.
  - **Ask keeps its answer in session state** per order, so it survives other clicks. When `found_in_data` is false it says only "I couldn't find that in this order's messages."
  - The helpers that don't draw anything went into `common.py` (`find_orders`, `item_lines`, `still_needed`, `why_not_priceable`, `timeline`, `latest_draft`, `problem`/`show_problem`, `CHANGED_IN_SHEET` and others). The page is 381 lines, about the same as the Inbox (363).
- For the next agent:
  - Don't use `order_link` on the Orders page itself (see above). `CHANGED_IN_SHEET` and `problem`/`show_problem` in `common.py` can be reused by other pages for callback warnings.
  - "Draft a new chase" leaves any older unsent draft for the order in state `draft` (hidden behind the newest one).
- Questions for the lead: should `set_status` take an `expect=` so the page can use it directly? I wrote the status through `store.update` for now.

### [2026-12-17 13:35] Implementer | Task 14 fix round 1 | done
- What I did: fixed the review findings. 8 new tests (43 on the three pages); the full suite has 479 passing.
- Decisions I made (and why):
  - **Invoices only once an order is delivered.** Before, "Invoice (PDF)" worked on any order, and one click set it to "Invoiced". A probe did that to HM-1017, which is in the demo delivery week, so the click silently took it off the planner. The button is now on only for Delivered, Invoiced or Paid orders, or an order that already has an invoice (so it can be drawn again). Otherwise it is greyed out with "Invoices are made once the order is delivered." The page also checks the rule when the button is clicked, not only by greying it out. The matching guard inside `create_invoice` is left for the final wave, as the lead ruled.
  - **More Sheet text goes through `plain()`:** van and driver names, the status of a skipped order, partner names in the statement headings, and the Sheet values quoted in error messages. Otherwise a name typed with `*` or `[...]` would show as bold text or a link.
  - **A blank item number no longer crashes the Paperwork page.** Items are sorted by number, and blank or hand-typed numbers go last.
  - The deleted-order test now deletes the second stop, which records the known partial booking in `confirm_plan`. When the planner is fixed, that test will fail and should then be updated.
- Questions for the lead: none

### [2026-12-17 18:50] Implementer | Final fix wave (16 items from the whole-branch review) | done
- What I did: fixed all 16 items in priority order, test first, one commit per item or small group (950da71..bff35a3 plus this post). The full suite went from 479 to 518 passing. The demo script and README now match the app.
- Files touched: `orderdesk/config.py`, `orderdesk/store/sheets.py`, `orderdesk/store/local.py`, `orderdesk/pipeline.py`, `orderdesk/schema.py`, `orderdesk/ai/match.py`, `orderdesk/ai/draft.py`, `orderdesk/paperwork/invoice.py`, `orderdesk/delivery/planner.py`, `app/common.py`, `app/back_office.py`, the Inbox, Orders, Paperwork and Deliveries pages, their tests, `README.md`, `docs/demo-script.md`, this board.
- Decisions I made (and why):
  - **`today()` loads `.env` itself.** The pages ask for the date before anything else has read `.env`, so the first screen after `streamlit run` showed the real date. `load_dotenv()` never overrides a variable that's already set, so the tests' fixed date still wins.
  - **Google's rate limit:** gspread's `BackOffHTTPClient` waits and retries on 429 and 408. If even the "error" mark can't be written, the message stays unprocessed and the batch carries on.
  - **Calculate quote asks before changing an agreed price.** The page passes the total it showed as `expect`. Before, the check compared the Sheet with itself, so it could never catch anything. Past "Quoted", a different total needs the tick "Change the agreed total from £X to £Y". The tick's key holds both figures, so if either changes, the tick is cleared. Rejected: a confirm inside the rules function, because the person is the one who must agree, and the page is where they are.
  - **Only a suggestion that passed the catalogue check counts as "being decided".** Stiffkey Blue can't be approved, so the chase asks for a colour straight away and offers ours. The item card still shows it as "waiting for approval", because it is still in the Inbox.
  - **`confirm_plan` reads Orders once and skips missing or changed orders before any write.** It appends rows instead of replacing the whole tab, and it refuses a week that already has rows. I read "nothing is booked" in the review as "nothing booked without its Deliveries row". A deleted order is skipped and named, and the rest are booked, the same as a changed order. Rejected: cancelling the whole plan because one order is gone.
  - **A low-confidence `existing_order` becomes `unsure`.** The pick-order card shows Claude's guess and its reason (spec 6.5.1).
  - **The chase replies to whoever wrote.** It does this only on an existing order. A new enquiry's writer is the new customer.
  - **Invoices:** the rules now move the status from Delivered to Invoiced with `expect`, before the Invoices row is added, so a refusal leaves nothing behind. Ticking "paid" moves Invoiced to Paid (and back), with `expect`, so a status someone set by hand is left alone.
  - **`plain()` on every remaining piece of Sheet text shown through Markdown**, including the saved quote total. The figures the rules work out are always numbers, so they aren't escaped.
  - **LocalStore marks text starting with "=" as text** (`cell.data_type = "s"`), so the README caveats about the workbook are gone.
- For the next agent:
  - `item_sort_key` now lives in `orderdesk/schema.py`. The pricing rules still call `int(item_no)`, so an order with a blank item number sorts without crashing but can't be priced yet (TypeError).
  - `set_status` is gone. The Orders page writes status through `store.update(..., expect=)`.
  - One full run had a single failure in `test_claude_failing_while_reading_for_a_picked_order_shows_an_error`. It passed alone, in its file and in the next full run (518). It looked like load on the machine.
- Questions for the lead: none

### [2026-12-17 19:45] Implementer (designer) | Restyle: Hollins & Marsh brand theme | done
- What I did: restyled all six pages on branch `restyle/brand-theme`. The work covers the theme, the wordmark, a consistent page header, card layouts, status and trust badges, and scarlet primary buttons. The full notes, with every contrast ratio, are in `docs/restyle-notes.md`. The full suite has 518 passing.
- Files touched:
  - Theme, branding and shared helpers: `.streamlit/config.toml`, `app/assets/wordmark.svg` (new), `app/common.py`.
  - All six pages: `app/Today.py` and `app/pages/1_Inbox.py` to `5_Deliveries.py`.
  - Tests: `tests/app/test_inbox.py`, for the chip colours only.
  - Docs: `docs/restyle-notes.md`, this board and the wiki.
- Decisions I made (and why):
  - **Egyptian Blue is Streamlit's accent colour; scarlet is only on primary buttons.** With scarlet as `primaryColor`, the van-load bars, the Paperwork "Paid" toggles and the focus rings all turned scarlet. A van at 63% looked like an alarm, and scarlet stopped meaning "click here". Three short static CSS rules in `BRAND_CSS` (`common.py`) paint `button[kind="primary"]` scarlet. Rejected: scarlet `primaryColor`, the brief's suggestion, for the reason above.
  - **The text colour is `#0D1526`, not `#1B1F24`.** Streamlit draws captions at 60% of the text colour, and with `#1B1F24` they were 4.32:1, below WCAG AA. That was the "faint grey names" complaint. Every caption is now 4.6:1 or better, and customer names on Today are bold body text.
  - **Errors are maroon, through the theme's red family.** So an error box never looks like a primary button.
  - **The "OK" badges are Egyptian Blue, not green**, as the brief asked. Two Inbox tests that asserted "green" now assert "blue". No labels, button text, page names or metric names changed, and the demo script needed no edits.
  - **Today's numbers sit in an `st.grid` with `min_column_width`.** The cards reflow to two columns, then one, instead of cutting off labels and "£7,68…".
- For the next agent:
  - **Page header:** use `page_header(title, subtitle)` from `common.py` for any new page.
  - **Trust chips:** shown with `chips_markdown()`.
  - **CSS helper:** `BRAND_CSS` must stay fixed text, with no customer or Sheet data in it.
- Questions for the lead: none

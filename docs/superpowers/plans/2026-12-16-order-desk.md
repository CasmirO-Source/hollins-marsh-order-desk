# Order Desk Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Python/Streamlit app on top of Hollins & Marsh's Google Sheet that turns scattered customer messages into approved order specs, shows where every order is, and produces quotes, job cards, invoices, commissions and delivery plans, with a person approving every AI suggestion.

**Architecture:** One package `orderdesk/` holding a storage layer (Google Sheet or local Excel workbook behind one `Store` interface), plain-Python rules (spec checks, pricing, commissions, delivery packing), a small AI layer (Claude structured outputs), and a pipeline that turns inbox messages into `Suggestions` rows. Streamlit pages in `app/` sit on top. Rules never call AI; AI never writes item data directly.

**Tech Stack:** Python 3.12, `anthropic` 2.22.x, `streamlit` 1.68.x, `gspread` 6.2.x, `openpyxl`, `fpdf2` 2.9.x, `pydantic` 2, `python-dotenv`, `pytest`. Virtualenv at `.venv/` (already created, packages installed).

**Spec:** `docs/superpowers/specs/2026-12-16-hollins-marsh-ops-design.md`

## Global Constraints

- Every agent reads `CLAUDE.md`, `docs/board.md` and `docs/wiki/index.md` first, and posts to `docs/board.md` when done (format in the board).
- Run everything with `.venv/bin/python` / `.venv/bin/pytest` from the project root.
- Model: `claude-opus-5-5`, only via `orderdesk/ai/client.py`. No other module imports `anthropic`.
- Tests never touch the network: no Google, no Claude. AI is faked via `orderdesk.ai.client.set_client()`.
- Money uses `decimal.Decimal` inside rules, VAT 20%, rounded `ROUND_HALF_UP` to 0.01 once on the net total; written to the Sheet as numbers with 2 decimals.
- "Today" comes from `orderdesk.config.today()`: env `ORDERDESK_TODAY` (ISO date) if set, else `date.today()`. Seed data is anchored on 2026-12-16.
- Booleans in the Sheet are the strings `"yes"` / `"no"`; dates `YYYY-MM-DD`; date-times `YYYY-MM-DD HH:MM`.
- IDs: orders `HM-1001`…, customers `C-0001`, messages `M-00001`, suggestions `S-00001`, drafts `D-00001`, changes `SC-00001`, adjustments `A-0001`, invoices `INV-2026-0001`, partners `P-01`, vans `V1`, drivers `DR1`.
- Code is for a junior developer to explain on camera: small functions, type hints, docstrings that say why, no metaprogramming. British English in UI copy.
- Never commit `.env`, service-account JSON or anything in `credentials/`.
- Commit after each task with a message ending `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Do not push.

## Review Focus

1. **Measurements written loosely** ("60cm", "24 inches", `24"`, "1.2m", "120 wide", "600 x 450") must convert to mm or be flagged, never guessed. Tests in Task 4.
2. **Someone edits the Sheet between a suggestion and its approval**: approval must refuse, leave the item untouched, and say why. Test in Task 9.
3. **Claude fails mid-batch** (no credentials, network error, refusal, `max_tokens`): that message is marked `error` with a readable note and the rest of the batch carries on. Test in Task 9.
4. **Hand-typed Sheet cells** (`"600 "`, `"600.0"`, `"Yes"`, blank cells, numbers stored as text): reading must coerce them, not crash. Tests in Task 2.
5. **Unknown sender with no orders, or an order with no items yet**: matching returns `new_enquiry` / pages show an empty state, no crash. Tests in Tasks 8 and 12.

---

## File map

```
requirements.txt  .env.example  pytest.ini  README.md
orderdesk/__init__.py
orderdesk/config.py              settings from .env, today()
orderdesk/schema.py              tab names, columns, keys, types, statuses, item fields, coerce_row()
orderdesk/store/base.py          Store ABC, RowNotFound, StaleWrite
orderdesk/store/local.py         LocalStore (openpyxl)
orderdesk/store/sheets.py        SheetsStore (gspread)
orderdesk/store/__init__.py      get_store()
orderdesk/rules/units.py         to_mm()
orderdesk/rules/catalogue.py     Catalogue, CatalogueEntry
orderdesk/rules/spec.py          check_value(), quote_in_message(), missing_fields(), field_states()
orderdesk/rules/pricing.py       QuoteLine, Quote, width_band(), build_quote(), check_invoice_allowed()
orderdesk/rules/commissions.py   commission_statement()
orderdesk/seed/catalogue.py      CATALOGUE_ROWS
orderdesk/seed/reference.py      PARTNERS, VANS, DRIVERS, POSTCODES
orderdesk/seed/generate.py       build_seed(rng) -> dict[tab, rows]
orderdesk/seed/__main__.py       python -m orderdesk.seed --store local|sheets [--reset]
data/fixtures/live_inbox.jsonl   30 hand-written unprocessed messages
data/golden/cases.jsonl          22-25 hand-labelled eval cases
orderdesk/ai/client.py           call_structured(), set_client(), usage log
orderdesk/ai/schemas.py          Pydantic output models
orderdesk/ai/prompts.py          system prompts, render_catalogue()
orderdesk/ai/match.py  extract.py  draft.py  ask.py
orderdesk/pipeline.py            process_message(), process_new_messages(), approve(), reject(), approve_all_safe()
orderdesk/paperwork/job_card.py  invoice.py
orderdesk/delivery/planner.py
orderdesk/evaluation.py          score_case(), summarise()
evals/run_eval.py
app/Today.py  app/common.py  app/pages/1_Inbox.py  2_Orders.py  3_Paperwork.py  4_Commissions.py  5_Deliveries.py
tests/...                        mirrors the package
docs/google-setup.md  docs/demo-script.md
```

---

### Task 1: Project skeleton, config and schema

**Files:**
- Create: `requirements.txt`, `.env.example`, `pytest.ini`, `orderdesk/__init__.py`, `orderdesk/config.py`, `orderdesk/schema.py`
- Test: `tests/test_schema.py`, `tests/test_config.py`

**Interfaces:**
- Produces:
  - `orderdesk.config.Settings` (dataclass: `store: str` ("local"|"sheets"), `sheet_id: str`, `service_account_file: str`, `local_workbook: Path` default `data/orderdesk.xlsx`), `load_settings() -> Settings` (calls `load_dotenv()`), `today() -> date`.
  - `orderdesk.schema.TABS: dict[str, list[str]]`, `KEYS: dict[str, tuple[str, ...]]`, `INT_COLUMNS: set[str]`, `FLOAT_COLUMNS: set[str]`, `STATUSES: list[str]`, `CLOSED_STATUSES: set[str]`, `ITEM_FIELDS: list[str]`, `REQUIRED_FIELDS: list[str]`, `FIELD_CATEGORY: dict[str, str]`, `coerce_row(tab: str, row: dict) -> dict`.

Exact schema values (copy verbatim):

```
TABS = {
 "Orders": ["order_id","customer_id","partner_id","created","status","project_name","delivery_postcode","target_delivery_week","fitting","quote_total_inc_vat","deposit_paid","notes"],
 "OrderItems": ["order_id","item_no","product","width_mm","depth_mm","height_mm","paint_colour","stone_top","basin","taps","waste","handles","notes"],
 "SpecChanges": ["change_id","order_id","item_no","field","old_value","new_value","source_message_id","quote","approved_by","approved_at"],
 "Customers": ["customer_id","name","email","phone","instagram","whatsapp","postcode","partner_id"],
 "Inbox": ["message_id","received_at","channel","sender","sender_name","subject","body","processed","matched_order_id","note"],
 "Suggestions": ["suggestion_id","message_id","order_id","item_no","type","field","value","old_value","quote","confidence","catalogue_check","quote_ok","state","reviewed_by","reviewed_at","note"],
 "Drafts": ["draft_id","order_id","message_id","channel","body","created_at","state"],
 "Catalogue": ["category","name","code","price_ex_vat","weight_kg","width_band_max_mm","notes"],
 "OrderAdjustments": ["adjustment_id","order_id","description","amount_ex_vat","reason","added_by","added_at"],
 "Partners": ["partner_id","name","type","commission_rate","email"],
 "Invoices": ["invoice_no","order_id","issued","net","vat","total","deposit_applied","balance_due","paid","paid_date"],
 "Vans": ["van_id","name","load_volume_m3","max_payload_kg","tail_lift"],
 "Drivers": ["driver_id","name","can_drive","works_days"],
 "Deliveries": ["plan_week","day","van_id","driver_id","stop_no","order_id","postcode","est_arrival","state"],
 "Postcodes": ["district","lat","lon","area_name"],
}
KEYS = {"Orders":("order_id",), "OrderItems":("order_id","item_no"), "SpecChanges":("change_id",), "Customers":("customer_id",), "Inbox":("message_id",), "Suggestions":("suggestion_id",), "Drafts":("draft_id",), "Catalogue":("code",), "OrderAdjustments":("adjustment_id",), "Partners":("partner_id",), "Invoices":("invoice_no",), "Vans":("van_id",), "Drivers":("driver_id",), "Deliveries":("plan_week","van_id","day","stop_no"), "Postcodes":("district",)}
INT_COLUMNS = {"item_no","width_mm","depth_mm","height_mm","width_band_max_mm","stop_no"}
FLOAT_COLUMNS = {"quote_total_inc_vat","deposit_paid","price_ex_vat","weight_kg","amount_ex_vat","commission_rate","net","vat","total","deposit_applied","balance_due","load_volume_m3","max_payload_kg","lat","lon"}
STATUSES = ["Enquiry","Spec in progress","Awaiting customer","Quoted","Deposit paid","In production","Ready for delivery","Delivery booked","Delivered","Invoiced","Paid"]
CLOSED_STATUSES = {"Paid"}
ITEM_FIELDS = ["product","width_mm","depth_mm","height_mm","paint_colour","stone_top","basin","taps","waste","handles"]
REQUIRED_FIELDS = ITEM_FIELDS minus "handles"
FIELD_CATEGORY = {"product":"product","paint_colour":"paint","stone_top":"stone","basin":"basin","taps":"taps","waste":"waste","handles":"handles"}
```

`coerce_row` rules: strip strings; for INT/FLOAT columns, `""`/`None` → `None`, `"600 "`/`"600.0"`/`600.0` → `600` (int) or float; unparseable numeric text stays as the stripped string (never raises); `"Yes"/"YES"/"y"/True` → `"yes"`, `"No"/False` → `"no"` for columns `fitting, processed (only yes/no values), quote_ok, paid, tail_lift`; other columns → `str(value).strip()`, `None` → `""`. Missing columns get `""`/`None`.

- [ ] **Step 1: Write failing tests**: `test_every_key_is_a_column`, `test_required_fields_exclude_handles`, `test_coerce_numbers_from_text` (`coerce_row("OrderItems", {"width_mm": "600 "})["width_mm"] == 600`; `"600.0"` → `600`; `""` → `None`; `"abc"` → `"abc"`), `test_coerce_yes_no` (`coerce_row("Invoices", {"paid": "Yes"})["paid"] == "yes"`), `test_coerce_fills_missing_columns`, `test_today_override` (monkeypatch env `ORDERDESK_TODAY=2026-12-16` → `date(2026,12,16)`).
- [ ] **Step 2:** `.venv/bin/pytest tests/test_schema.py tests/test_config.py -v` → FAIL (import errors).
- [ ] **Step 3:** Implement. `requirements.txt` pins: `anthropic>=2.22,<3`, `streamlit>=1.68,<2`, `gspread>=6.2,<7`, `openpyxl>=3.1`, `fpdf2>=2.9,<3`, `pydantic>=2.7`, `python-dotenv>=1.0`, `pytest>=8`. `.env.example`: `STORE=local`, `SHEET_ID=`, `GOOGLE_SERVICE_ACCOUNT_FILE=credentials/service-account.json`, `LOCAL_WORKBOOK=data/orderdesk.xlsx`, `# ANTHROPIC_API_KEY=  (or run: ant auth login)`, `# ORDERDESK_TODAY=2026-12-16`. `pytest.ini`: `testpaths = tests`.
- [ ] **Step 4:** Run tests → PASS.
- [ ] **Step 5:** Commit `feat: project skeleton, config and Sheet schema`.

### Task 2: Store interface and LocalStore

**Files:**
- Create: `orderdesk/store/base.py`, `orderdesk/store/local.py`, `orderdesk/store/__init__.py`
- Test: `tests/store/contract.py` (shared tests as functions taking a store), `tests/store/test_local.py`

**Interfaces:**
- Consumes: `schema.TABS`, `KEYS`, `coerce_row`.
- Produces:
  - `class Store(ABC)`: `ensure_tabs() -> None` (create missing tabs with header row; never touches existing data); `read(tab: str) -> list[dict]` (coerced rows); `append(tab: str, rows: list[dict]) -> None` (columns in schema order, missing → blank); `update(tab: str, key: dict, changes: dict, expect: dict | None = None) -> None`; `next_id(tab: str, column: str, prefix: str, width: int) -> str`; `refresh() -> None`; `replace_all(tab: str, rows: list[dict]) -> None` (used by seed `--reset` only).
  - `class RowNotFound(Exception)`, `class StaleWrite(Exception)` with attrs `field: str, expected, actual`.
  - `LocalStore(path: Path)`.
  - `get_store(settings: Settings | None = None) -> Store`.
- `update` re-reads the row from storage (not a cache) immediately before writing, compares each `expect` field after coercion (treat `None` and `""` as equal), raises `StaleWrite` on the first mismatch, `RowNotFound` if no row matches `key`.
- `next_id`: highest numeric suffix among values starting with `prefix`, plus one, zero-padded to `width`; `next_id("Orders","order_id","HM-",4)` with max `HM-1042` → `"HM-1043"`; empty tab → `prefix + "1".zfill(width)`… except orders start at `HM-1001` (seed writes them; `next_id` just increments).

- [ ] **Step 1:** Write contract tests (each a function `check_xxx(store)`), and `test_local.py` running each against `LocalStore(tmp_path/"t.xlsx")`: `check_ensure_tabs_creates_headers`, `check_append_and_read_roundtrip` (ints come back as ints), `check_update_changes_only_target_row`, `check_update_with_matching_expect`, `check_update_stale_raises` (`StaleWrite.actual == "Hague Green"` after another write), `check_update_missing_row_raises`, `check_next_id`, `check_hand_typed_cells_coerced` (write raw `"600 "` and `"Yes"` directly with openpyxl, read back `600` and `"yes"`).
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement `LocalStore` with `openpyxl` (load workbook per operation; save after writes). One tab per sheet, row 1 is the header.
- [ ] **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit `feat: Store interface and local workbook backend`.

### Task 3: SheetsStore (Google Sheet backend)

**Files:**
- Create: `orderdesk/store/sheets.py`
- Modify: `orderdesk/store/__init__.py` (`get_store` returns `SheetsStore` when `settings.store == "sheets"`)
- Test: `tests/store/fake_gspread.py`, `tests/store/test_sheets.py`

**Interfaces:**
- Consumes: Store ABC and contract tests from Task 2.
- Produces: `SheetsStore(spreadsheet)` taking a `gspread.Spreadsheet`-like object; `SheetsStore.connect(settings) -> SheetsStore` using `gspread.service_account(filename=...)` then `open_by_key(sheet_id)`.
- Uses only these gspread calls so the fake stays small: `spreadsheet.worksheets()`, `spreadsheet.add_worksheet(title, rows, cols)`, `ws.get_all_values()`, `ws.append_rows(values, value_input_option="USER_ENTERED")`, `ws.update(range_name, values, value_input_option="USER_ENTERED")`, `ws.clear()`, `ws.title`.
- Read cache: per tab, 30 seconds (`time.monotonic()`), cleared by `refresh()` and by any write to that tab. `update` always fetches fresh values for the tab before comparing `expect`.
- Row-to-A1: compute the row number from the fresh read; columns from the schema; write a single row range.

- [ ] **Step 1:** Write `FakeSpreadsheet`/`FakeWorksheet` (in-memory lists of strings, as Google returns strings) and `test_sheets.py` running every contract check against `SheetsStore(FakeSpreadsheet())`, plus `test_cache_is_used_within_30s` and `test_update_reads_fresh_values` (mutate the fake's cells behind the store's back, then `update(..., expect=old)` raises `StaleWrite`).
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run all store tests → PASS.
- [ ] **Step 5:** Commit `feat: Google Sheet backend with stale-write protection`.

### Task 4: Units, catalogue and spec rules

**Files:**
- Create: `orderdesk/rules/__init__.py`, `orderdesk/rules/units.py`, `orderdesk/rules/catalogue.py`, `orderdesk/rules/spec.py`, `orderdesk/seed/__init__.py`, `orderdesk/seed/catalogue.py`
- Test: `tests/rules/test_units.py`, `tests/rules/test_catalogue.py`, `tests/rules/test_spec.py`

**Interfaces:**
- Produces:
  - `to_mm(value: str | int | float) -> int | None`: bare numbers ≥ 100 are mm, bare numbers < 100 are cm (customers say "60" meaning 60 cm); units `mm`, `cm`, `m`, `in`/`inch`/`inches`/`"`, `ft` handled; rounds to nearest mm; returns `None` when it can't tell (e.g. `"600 x 450"`, `"wide"`, `""`).
  - `CatalogueEntry` (dataclass: `category, name, code, price_ex_vat: Decimal, weight_kg: float, width_band_max_mm: int | None, notes`).
  - `Catalogue.from_rows(rows: list[dict]) -> Catalogue`; `.options(category: str) -> list[str]` (unique names, catalogue order); `.find(category: str, value: str) -> CatalogueEntry | None` (case-insensitive, ignores extra spaces, matches name or code; for `product`, returns the first band row); `.product_band(product: str, width_mm: int) -> CatalogueEntry | None`; `.service(name: str) -> CatalogueEntry`.
  - `CheckResult` (dataclass: `status: Literal["ok","not_in_catalogue","out_of_range","unreadable"]`, `value: str | int | None`, `note: str`).
  - `check_value(catalogue: Catalogue, field: str, raw: str) -> CheckResult`: dimension fields go through `to_mm` then ranges `width_mm` 300–2400, `depth_mm` 200–650, `height_mm` 150–2200 (outside → `out_of_range`; width > 1800 is `ok` but `note="needs a bespoke price"`); other fields must `find()` in `FIELD_CATEGORY[field]`, and `value` becomes the catalogue name.
  - `quote_in_message(quote: str, body: str) -> bool`: case-insensitive, collapses whitespace, treats curly quotes/apostrophes as straight, ignores trailing punctuation of the quote; empty quote → `False`.
  - `missing_fields(item: dict) -> list[str]`: `REQUIRED_FIELDS` whose value is blank/`None`, in that order.
  - `field_states(item: dict, pending: list[dict]) -> dict[str, str]`: for each `ITEM_FIELDS` → `"pending"` if a pending suggestion targets it, else `"confirmed"` if filled, else `"missing"` (`handles` blank → `"confirmed"` shown as "standard").
  - `orderdesk.seed.catalogue.CATALOGUE_ROWS: list[dict]` (Catalogue tab rows). Contents: products `Vanity unit`, `Tall cabinet`, `Wall unit`, `Mirror cabinet`, one row per width band 600/900/1200/1500/1800 (codes like `VU-600`), prices roughly £950–£2,600 ex VAT for vanity units and lower for others, weight_kg per band; ~20 own-brand paints (e.g. "Hague Green", "Chalk White", "Lamp Black", "Pigeon Grey", "Ochre Field" — invent the rest, price £0 for standard and £120 for "heritage" shades); ~10 stone tops (marbles, quartz, limestone; price per item, weight_kg per 1000 mm width); ~8 basins; ~8 tap sets (finishes: brushed brass, polished nickel, matt black, chrome); 5 wastes (click-clack chrome/brass/black, slotted, unslotted); handles ("standard", "knurled brass", "leather pull", "cup pull black"); services `Delivery` £95, `Fitting` £350.

- [ ] **Step 1:** Failing tests with exact values: `to_mm("60cm")==600`, `to_mm("24 inches")==610`, `to_mm('24"')==610`, `to_mm("1.2m")==1200`, `to_mm("600")==600`, `to_mm("60")==600`, `to_mm("120 wide")==1200`, `to_mm("600 x 450") is None`, `to_mm("") is None`; `find("paint","hague  green").name=="Hague Green"`; `product_band("Vanity unit", 1000).code=="VU-1200"`; `product_band("Vanity unit", 1900) is None`; `check_value(cat,"paint_colour","Farrow Blue").status=="not_in_catalogue"`; `check_value(cat,"width_mm","2m").note=="needs a bespoke price"`; `check_value(cat,"depth_mm","90cm").status=="out_of_range"`; `quote_in_message("go with the Hague Green", "Hi! Let’s go with the hague green please")` is True; `quote_in_message("brass taps", "chrome taps please")` is False; `missing_fields` and `field_states` cases.
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement. Write `CATALOGUE_ROWS`.
- [ ] **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit `feat: units, catalogue and spec rules`.

### Task 5: Pricing, quotes and commissions

**Files:**
- Create: `orderdesk/rules/pricing.py`, `orderdesk/rules/commissions.py`
- Test: `tests/rules/test_pricing.py`, `tests/rules/test_commissions.py`

**Interfaces:**
- Consumes: `Catalogue` (Task 4), `missing_fields`.
- Produces:
  - `QuoteLine(description: str, amount_ex_vat: Decimal, item_no: int | None = None)`.
  - `Quote(lines: list[QuoteLine], net: Decimal, vat: Decimal, total: Decimal)`.
  - `class IncompleteSpec(Exception)` (attr `missing: dict[int, list[str]]`), `class NeedsBespokePrice(Exception)` (attr `item_no`), `class QuoteMismatch(Exception)` (attrs `sheet_total: Decimal, calculated_total: Decimal`).
  - `width_band(width_mm: int) -> int | None` bands `[600, 900, 1200, 1500, 1800]`; `>1800 → None`.
  - `item_lines(item: dict, catalogue: Catalogue) -> list[QuoteLine]`: one line for the product band ("Vanity unit 1200 (1000 mm)"), then one line per option with a non-zero price.
  - `build_quote(order: dict, items: list[dict], adjustments: list[dict], catalogue: Catalogue) -> Quote`: raises `IncompleteSpec` listing every item's missing fields; adds `Delivery` always, `Fitting` if `order["fitting"] == "yes"`, then each adjustment line (`description` + reason in brackets).
  - `check_invoice_allowed(order: dict, quote: Quote) -> None`: raises `QuoteMismatch` when `order["quote_total_inc_vat"]` is set and differs from `quote.total` by more than `Decimal("1.00")`; blank total is allowed.
  - `Statement(partner_id: str, month: str, lines: list[dict], total: Decimal)` where each line is `{order_id, invoice_no, paid_date, net, rate, commission}`.
  - `commission_statement(partner: dict, orders: list[dict], invoices: list[dict], month: str) -> Statement`: invoices with `paid == "yes"` and `paid_date` starting with `month` whose order has this `partner_id`; `commission = (net * rate)` rounded half-up to 0.01.

- [ ] **Step 1:** Failing tests using a tiny hand-built catalogue in the test (not the seed): exact net/VAT/total for one vanity unit + options + delivery (e.g. net £1,995.00 → VAT £399.00 → total £2,394.00); adjustment of `-150.00` included; `IncompleteSpec.missing == {1: ["basin","taps"]}`; `NeedsBespokePrice` at width 1900; `QuoteMismatch` when Sheet total is £2,500.00 vs £2,394.00; no error at £2,394.80; VAT rounding case `net 0.125 → vat 0.03`; commission at 8% on £2,000.00 net paid `2026-11-14` appears in `"2026-11"` (£160.00) and not in `"2026-12"`; unpaid invoice excluded.
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit `feat: quotes, VAT and partner commissions`.

### Task 6: Seed data, live inbox and golden set

**Files:**
- Create: `orderdesk/seed/reference.py`, `orderdesk/seed/generate.py`, `orderdesk/seed/__main__.py`, `data/fixtures/live_inbox.jsonl`, `data/golden/cases.jsonl`
- Test: `tests/seed/test_generate.py`, `tests/seed/test_golden.py`

**Interfaces:**
- Consumes: schema, `CATALOGUE_ROWS`, `Catalogue`, `build_quote`, `Store`.
- Produces:
  - `reference.py`: `PARTNERS` (6 rows, rates 0.05–0.12), `VANS` (`V1` "Transit (medium)" 9.5 m³ 1,100 kg no tail-lift; `V2` same; `V3` "Luton" 19 m³ 1,000 kg tail-lift yes), `DRIVERS` (`DR1` all vans Mon–Fri; `DR2` V1,V2 Mon–Thu; `DR3` "Sam" all vans Fri only), `POSTCODES` (~40 districts across London, Surrey, Sussex, Kent, Hampshire, Berkshire, Hertfordshire with approximate centroid lat/lon and an `area_name`), `WORKSHOP = ("GU1", 51.2362, -0.5704)`.
  - `build_seed(rng: random.Random) -> dict[str, list[dict]]`: every tab in `TABS`. ~60 customers, ~80 orders across every status (most in Spec in progress / Awaiting customer / In production; 10–14 "Ready for delivery" with `target_delivery_week` `2027-W01`; 15+ Invoiced/Paid with `paid_date` spread Oct–Dec 2026, about a third referred by partners), 1–4 items each, items complete for every order at or past "Quoted" and partly blank before that, `quote_total_inc_vat` from `build_quote` for orders at or past Quoted (two orders deliberately off by £40 to demo the invoice block), deposits 50%, historic processed `Inbox` messages (~8 per order from simple templates across the four channels, `processed="yes"`), matching `SpecChanges`, plus the 30 live messages from `live_inbox.jsonl` with `processed="no"` and `received_at` on 2026-12-16 between 07:30 and 16:00. Sender formats: email addresses, `+44 7…` numbers for WhatsApp and phone notes, `@handle` for Instagram.
  - `python -m orderdesk.seed --store local|sheets [--reset]`: `ensure_tabs()`, then `replace_all` every tab when `--reset` or the Orders tab is empty; otherwise refuses with "Sheet already has data; use --reset".
  - `live_inbox.jsonl` lines: `{message_id, received_at, channel, sender, sender_name, subject, body, about}` (`about` is a note for humans/tests only, not written to the Sheet). Hand-written, messy and British, covering at least: a clear spec decision; a change of mind; measurements in cm and in inches; an off-catalogue colour ("Farrow & Ball Stiffkey Blue"); two orders in one message; an unknown WhatsApp number from an existing customer; a partner (interior designer) writing for a client; a brand-new enquiry from Instagram; a phone note typed by staff; a complaint/urgent delivery question; a supplier message (not an order); a question with no decision; a voice-note-style ramble; "same taps as last time". Each message must reference customers/orders that exist in the seed (fixed IDs: the seed must create these customers/orders deterministically, not randomly).
  - `cases.jsonl` lines: `{case_id, message: {...Inbox fields}, before: {customers: [...], orders: [...], items: [...]}, expected: {decision: "existing_order"|"new_enquiry"|"not_an_order", order_id: str|null, fields: [{item_no, field, value}]}}`. 22–25 cases, not copies of live inbox messages, every expected value valid per `check_value`.

- [ ] **Step 1:** Failing tests: seed is deterministic (`build_seed(Random(42)) == build_seed(Random(42))`); every `customer_id`/`order_id`/`partner_id` reference resolves; every item on an order at/after "Quoted" has `missing_fields == []`; every such order's `quote_total_inc_vat` equals `build_quote(...).total` except exactly two; exactly 30 Inbox rows with `processed == "no"`; every catalogue-valued item field passes `check_value`; at least one order per status; `seed --store local --reset` into `tmp_path` then `LocalStore.read("Orders")` length matches; golden file has 22–25 cases, each expected value passes `check_value`, and no golden message body equals a live inbox body.
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement and write both fixture files by hand.
- [ ] **Step 4:** Run → PASS. Also run `.venv/bin/python -m orderdesk.seed --store local --reset` and open counts per tab.
- [ ] **Step 5:** Commit `feat: realistic seed data, live inbox and golden eval set`.

### Task 7: Claude client, output schemas and prompts

**Files:**
- Create: `orderdesk/ai/__init__.py`, `orderdesk/ai/client.py`, `orderdesk/ai/schemas.py`, `orderdesk/ai/prompts.py`
- Test: `tests/ai/fake_client.py`, `tests/ai/test_client.py`, `tests/ai/test_prompts.py`

**Interfaces:**
- Produces:
  - `client.MODEL = "claude-opus-5-5"`; `class AIError(Exception)`; `class AIRefused(AIError)`; `set_client(client) -> None` (tests inject a fake; `None` resets); `call_structured(system: str, user: str, output_model: type[T], effort: Literal["low","medium","high"]) -> T`; `USAGE: list[dict]` (one dict per call: `input_tokens, output_tokens, cache_read_input_tokens, cache_creation_input_tokens, model`); `estimated_cost_gbp() -> float` (Opus 5.5: $4 / $20 per million input/output, cache reads $0.20 per million, convert at 0.79 GBP per USD, label it "estimate").
  - `call_structured` makes exactly this call (verified against the installed SDK 2.22: `client.beta.messages.parse` accepts `output_format`, `output_config`, `betas`, `fallbacks`):
    ```python
    client.beta.messages.parse(
        model=MODEL, max_tokens=16000,
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": user}],
        output_format=output_model,
        output_config={"effort": effort},
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
    )
    ```
    then: `stop_reason == "refusal"` → `AIRefused`; `stop_reason == "max_tokens"` → `AIError("reply was cut off")`; `parsed_output is None` → `AIError`; catch `anthropic.AuthenticationError` → `AIError("Claude credentials missing: run 'ant auth login' or set ANTHROPIC_API_KEY in .env")`, `anthropic.APIConnectionError` → `AIError("Can't reach Claude: check the internet connection")`, `anthropic.RateLimitError` and `anthropic.APIStatusError` → `AIError` with the status. No retry loop (the SDK retries twice).
  - `schemas.py` (Pydantic, plain types only, no numeric constraints):
    - `MatchResult(decision: Literal["existing_order","new_enquiry","not_an_order","unsure"], order_id: str | None, customer_id: str | None, confidence: Literal["high","medium","low"], reason: str)`
    - `FieldFinding(item_no: int | None, new_item_ref: int | None, field: Literal[<ITEM_FIELDS>], value: str, quote: str, confidence: Literal["high","medium","low"], change_of_mind: bool)`
    - `NewItem(ref: int, product: str, quote: str)`
    - `Contact(name: str | None, email: str | None, phone: str | None, instagram: str | None, postcode: str | None)`
    - `ExtractResult(summary: str, findings: list[FieldFinding], new_items: list[NewItem], customer_questions: list[str], urgent: bool, urgent_reason: str | None, contact: Contact | None)`
    - `DraftResult(body: str)`
    - `AskAnswer(answer: str, message_ids: list[str], found_in_data: bool)`
  - `prompts.py`: `COMPANY_VOICE`, `MATCH_SYSTEM`, `EXTRACT_SYSTEM`, `DRAFT_SYSTEM`, `ASK_SYSTEM` (constants, no dates or IDs inside, so they cache), `render_catalogue(catalogue: Catalogue) -> str` (deterministic: categories in fixed order, names sorted), `render_order(order: dict, items: list[dict]) -> str`, `render_messages(messages: list[dict]) -> str` (each prefixed with `[M-00012 | whatsapp | 2026-12-14 18:02]`). Extraction prompt rules: use only the customer's own words; quote must be copied exactly from the message; values must be catalogue names when one matches, otherwise the customer's wording; measurements as the customer wrote them (code converts units); never infer a decision from a question; mark low confidence when unsure.

- [ ] **Step 1:** `fake_client.py`: `FakeClient` whose `beta.messages.parse(**kwargs)` records kwargs and returns a queued object with `stop_reason`, `parsed_output`, `usage`. Tests: `test_call_sends_model_cache_and_effort` (asserts `model=="claude-opus-5-5"`, `system[0]["cache_control"]`, `output_config=={"effort":"low"}`, `fallbacks=="default"`), `test_refusal_raises`, `test_max_tokens_raises`, `test_usage_recorded`, `test_render_catalogue_is_deterministic` (two calls equal; sorted), `test_prompts_have_no_dates`.
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit `feat: Claude client with structured outputs, caching and safe errors`.

### Task 8: Match, extract, draft and ask

**Files:**
- Create: `orderdesk/ai/match.py`, `orderdesk/ai/extract.py`, `orderdesk/ai/draft.py`, `orderdesk/ai/ask.py`
- Test: `tests/ai/test_match.py`, `tests/ai/test_extract.py`, `tests/ai/test_draft.py`, `tests/ai/test_ask.py`

**Interfaces:**
- Consumes: `call_structured`, schemas, prompts, `Catalogue`, `CLOSED_STATUSES`.
- Produces:
  - `normalise_sender(sender: str) -> str`: emails lower-cased; phone numbers digits only with `+44`/`44` → leading `0`; Instagram lower-cased without `@`.
  - `match_message(message: dict, customers: list[dict], orders: list[dict]) -> MatchResult`: deterministic first: find customers whose `email`, `phone`, `whatsapp` or `instagram` normalises to the sender; if exactly one customer with exactly one open order (status not in `CLOSED_STATUSES`) → `MatchResult("existing_order", order_id, customer_id, "high", "Known sender with one open order")` **without calling Claude**. Known customer with several open orders, or unknown sender → Claude (`effort="low"`) with candidates: that customer's open orders, or for unknown senders the 15 most recently created open orders plus any whose customer surname appears in the message. If Claude returns an `order_id` not among candidates → downgrade to `decision="unsure"`, `confidence="low"`.
  - `extract_spec(message: dict, order: dict | None, items: list[dict], recent: list[dict], catalogue: Catalogue) -> ExtractResult` (`effort="medium"`; `order=None` for new enquiries).
  - `draft_chase(order: dict, customer: dict, items: list[dict], missing: dict[int, list[str]], questions: list[str], channel: str, recent: list[dict], catalogue: Catalogue) -> str` (`effort="low"`; email gets greeting and sign-off "Best wishes, The Hollins & Marsh team"; WhatsApp/Instagram under 80 words; lists catalogue options only for missing fields). Raises `AIError` if the body is blank.
  - `ask_order(question: str, order: dict, items: list[dict], messages: list[dict], changes: list[dict]) -> AskAnswer` (`effort="medium"`); drops any `message_ids` not in `messages`.

- [ ] **Step 1:** Failing tests with `FakeClient`: `test_known_sender_one_open_order_skips_ai` (fake records zero calls); `test_whatsapp_number_formats_match` (`+44 7700 900123` vs `07700900123`); `test_unknown_sender_asks_claude`; `test_unknown_sender_no_orders_returns_new_enquiry_from_ai`; `test_ai_order_outside_candidates_becomes_unsure`; `test_extract_passes_catalogue_and_order` (user prompt contains order id and catalogue names); `test_draft_blank_raises`; `test_ask_drops_unknown_message_ids`.
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit `feat: message matching, spec extraction, chase drafts and order Q&A`.

### Task 9: Pipeline: process inbox, approve, reject

**Files:**
- Create: `orderdesk/pipeline.py`
- Test: `tests/test_pipeline.py` (uses `LocalStore` in `tmp_path` with a small hand-built dataset and `FakeClient`)

**Interfaces:**
- Consumes: Store, rules (Task 4), match/extract/draft (Task 8), `config.today()`.
- Produces:
  - `ProcessOutcome(message_id: str, decision: str, order_id: str | None, suggestions: int, draft_id: str | None, error: str | None)`.
  - `process_message(store: Store, message_id: str) -> ProcessOutcome`:
    1. match; write `Inbox.matched_order_id`.
    2. `existing_order`: `extract_spec`; for each finding build a `Suggestions` row: `type="field_update"` (or `"new_item_field"` when it targets a `new_item_ref`), `value` = `check_value(...).value` if not `None` else raw, `old_value` = current item value (as string, `""` if blank), `catalogue_check` = `CheckResult.status` (append `note` to `note`), `quote_ok` = `"yes"/"no"` from `quote_in_message`, `state="pending"`. One `type="new_item"` row per `NewItem` (`value` = product, `item_no` = next free item number at approval time, `note` = `ref=<n>`). Findings whose value equals the current value are skipped.
    3. `new_enquiry`: one `type="new_enquiry"` row with `value` = JSON of `Contact` and sender, then field rows as for new items.
    4. Unknown sender matched to a known customer: also one `type="link_sender"` row (`value` = sender).
    5. `not_an_order`: one `type="not_an_order"` row. `unsure`: one `type="pick_order"` row (`note` = reason).
    6. If the order then has missing fields or the customer asked questions → `draft_chase` → `Drafts` row `state="draft"`.
    7. Mark `Inbox.processed="yes"`. On `AIError`: `processed="error"`, `note` = error text, no suggestions written for that message, return outcome with `error`.
  - `process_new_messages(store: Store, on_progress: Callable[[int, int, ProcessOutcome], None] | None = None) -> list[ProcessOutcome]` (all `processed == "no"`, oldest first; one failure never stops the batch).
  - `class ChangedInSheet(Exception)` (attrs `field, expected, actual`).
  - `approve(store: Store, suggestion_id: str, reviewer: str, edited_value: str | None = None) -> None`: `field_update` → `store.update("OrderItems", key, {field: value}, expect={field: old_value})` (on `StaleWrite` → write suggestion `note` "Changed in the Sheet since this was suggested (now: X)", keep `pending`, raise `ChangedInSheet`); edited values are re-checked with `check_value` and refused with `ValueError` if not `ok`; append `SpecChanges` row; suggestion `state` = `"edited"` if `edited_value` else `"approved"`, set `reviewed_by/at`. `new_item` → append `OrderItems` row (next `item_no`), then rewrite that message's pending `new_item_field` rows with the same `ref` to `field_update` on the new `item_no`. `new_enquiry` → append `Customers` (`next_id("Customers","customer_id","C-",4)`) and `Orders` (`next_id` with `HM-`, status `Enquiry`, `created` = today), set the message's `matched_order_id`, rewrite pending `new_item`/`new_item_field` rows of that message to the new order. `link_sender` → write the sender into the right contact column for its channel (`email`/`whatsapp`/`phone`/`instagram`) with `expect` of blank. `not_an_order` → state only. `pick_order` → `edited_value` is the chosen order id; set `matched_order_id`, then re-run extraction for that message (`process_message` path from step 2).
  - `reject(store: Store, suggestion_id: str, reviewer: str) -> None`.
  - `approve_all_safe(store: Store, message_id: str, reviewer: str) -> int`: approves that message's pending `field_update` rows with `confidence=="high"`, `catalogue_check=="ok"`, `quote_ok=="yes"`; returns count; skips (doesn't raise) on `ChangedInSheet`.
  - `set_status(store: Store, order_id: str, status: str) -> None` (validates against `STATUSES`) and `suggest_next_status(order: dict, items: list[dict]) -> str | None` (all required fields confirmed and status in Enquiry/Spec in progress/Awaiting customer → "Quoted" once a quote exists, else "Awaiting customer" if any missing; otherwise `None`).

- [ ] **Step 1:** Failing tests: `test_processing_creates_pending_suggestions_with_checks` (one off-catalogue colour → `catalogue_check=="not_in_catalogue"`; one fabricated quote → `quote_ok=="no"`); `test_cm_measurement_converted` (`"60cm"` → `value=="600"`); `test_approve_writes_item_and_audit`; `test_approve_refuses_when_sheet_changed` (change the item cell via `store.update` first; `ChangedInSheet` raised; item still has the hand-typed value; suggestion still `pending` with note); `test_ai_error_marks_message_and_batch_continues` (first fake call raises → message 1 `processed=="error"`, message 2 processed); `test_new_enquiry_creates_customer_and_order`; `test_new_item_then_fields`; `test_link_sender_saves_whatsapp`; `test_approve_all_safe_skips_low_confidence`; `test_draft_created_when_fields_missing`; `test_edited_value_must_pass_catalogue`.
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run → PASS, and the full suite.
- [ ] **Step 5:** Commit `feat: inbox pipeline with person-approved suggestions`.

### Task 10: Job cards, quotes and invoices (PDF)

**Files:**
- Create: `orderdesk/paperwork/__init__.py`, `orderdesk/paperwork/pdf.py` (shared header/footer helpers on `fpdf.FPDF`), `orderdesk/paperwork/job_card.py`, `orderdesk/paperwork/invoice.py`
- Test: `tests/paperwork/test_job_card.py`, `tests/paperwork/test_invoice.py`

**Interfaces:**
- Consumes: Store, `Catalogue`, `build_quote`, `check_invoice_allowed`, `missing_fields`, `config.today()`.
- Produces:
  - `job_card_pdf(order: dict, customer: dict, items: list[dict]) -> bytes`: A4; order number large; customer surname and delivery postcode/week; one block per item with product, W×D×H mm, paint, stone, basin, taps, waste, handles, notes; "NOT READY: missing …" banner if any required field is missing. No prices on job cards.
  - `calculate_and_save_quote(store: Store, order_id: str) -> Quote`: builds quote, writes `quote_total_inc_vat` (2 dp) with `expect` of the previous value.
  - `InvoiceResult(invoice_no: str, quote: Quote, deposit_applied: Decimal, balance_due: Decimal, pdf: bytes)`.
  - `create_invoice(store: Store, order_id: str) -> InvoiceResult`: `check_invoice_allowed` first (lets `QuoteMismatch` propagate); reuses an existing `Invoices` row for the order if present, else `next_id` → `INV-2026-0001` style (year from `today()`), appends row, sets order status `Invoiced`.
  - `invoice_pdf(order, customer, quote, invoice_no, issued: date, deposit: Decimal) -> bytes`: lines, net, VAT 20%, total, deposit paid, balance due, "Payment within 14 days" and placeholder bank text "Bank details on request" (no real account numbers).
  - Fonts: built-in Helvetica; replace "£" safely (fpdf2 core fonts support latin-1 "£").

- [ ] **Step 1:** Failing tests: job card bytes start `b"%PDF"`; job card for incomplete item contains "NOT READY" (generate with `compress=False`, i.e. `pdf.set_compression(False)`, so text is searchable in bytes); invoice numbering `INV-2026-0001` then `INV-2026-0002`; second `create_invoice` on the same order returns the same number; `QuoteMismatch` propagates and no `Invoices` row is written; balance = total − deposit; status becomes `Invoiced`.
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit `feat: job cards, quotes and invoices as PDFs`.

### Task 11: Delivery planner

**Files:**
- Create: `orderdesk/delivery/__init__.py`, `orderdesk/delivery/planner.py`
- Test: `tests/delivery/test_planner.py`

**Interfaces:**
- Consumes: `Catalogue`, `WORKSHOP`, schema rows for Vans/Drivers/Postcodes.
- Produces:
  - `item_load(item: dict, catalogue: Catalogue) -> tuple[float, float]`: volume m³ = W×D×H mm ÷ 1e9 × 1.3 (packaging); weight kg = product band `weight_kg` + stone `weight_kg × width_mm/1000` + basin `weight_kg`.
  - `Stop(order_id, postcode, area, eta: str, volume: float, weight: float, heaviest_item_kg: float)`.
  - `VanDay(day: str, van_id: str, driver_id: str | None, stops: list[Stop], volume_used: float, weight_used: float, warnings: list[str])`.
  - `Plan(week: str, van_days: list[VanDay], unplaced: list[tuple[str, str]])`.
  - `plan_week(week: str, orders, items, customers, vans, drivers, postcodes, catalogue) -> Plan` where `week` is ISO like `"2027-W01"`. Algorithm (keep it this simple, it must be explainable):
    1. Take orders with status "Ready for delivery" and `target_delivery_week == week`; postcode district = outward code of `delivery_postcode`; unknown district → `unplaced` with reason "postcode not in Postcodes tab".
    2. Sort by area (by distance of the area's first district from the workshop), then volume descending.
    3. Days Mon–Fri; each day's vans are those with a driver who works that day and may drive it (assign drivers greedily, each driver one van per day).
    4. For each order, first-fit into the first (day, van) that already serves that area or is empty, where volume and payload fit and, if `heaviest_item_kg > 75`, the van has a tail-lift. Otherwise `unplaced` with reason ("too heavy for any van without tail-lift", "no space left this week").
    5. Within each van-day, order stops nearest-neighbour from `WORKSHOP` using `haversine_km`; ETA from 08:00 at 45 km/h road average (straight-line × 1.3) plus 40 minutes per stop.
    6. Warnings: "two-person lift" if `heaviest_item_kg > 40`; "over 90% full" when volume or weight above 90%.
  - `move_order(plan: Plan, order_id: str, day: str, van_id: str) -> Plan`: moves it, recomputes loads, ETAs and warnings; over capacity becomes a warning, not an error (Sam decides).
  - `confirm_plan(store: Store, plan: Plan) -> None`: replaces that week's `Deliveries` rows (`state="confirmed"`) and sets each placed order's status to "Delivery booked".
  - `haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float`.

- [ ] **Step 1:** Failing tests with tiny fixtures: `item_load` exact for one item; capacity respected (third big order spills to the next day); 90 kg item only on the tail-lift van; DR2 never on Friday; unknown postcode → `unplaced` reason; stops ordered nearest-first; `move_order` over capacity adds warning; `confirm_plan` writes rows and statuses; `haversine_km` London→Guildford ≈ 43 km (±2).
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit `feat: rules-based weekly delivery planner`.

### Task 12: App shell, Today page and Inbox & approvals page

**Files:**
- Create: `app/common.py`, `app/Today.py`, `app/pages/1_Inbox.py`, `.streamlit/config.toml` (theme: base light, primaryColor `#2F4F3A` (deep green), font sans serif)
- Test: `tests/app/conftest.py`, `tests/app/test_today.py`, `tests/app/test_inbox.py`

**Interfaces:**
- Consumes: `get_store`, pipeline, rules, `USAGE`/`estimated_cost_gbp`.
- Produces (`app/common.py`):
  - `store() -> Store` (cached in `st.session_state`; tests set `st.session_state["store"]` before running).
  - `reviewer() -> str` (sidebar select of staff names from a constant list: "Sam", "Priya", "Tom", "Ellie", "Marcus"; default "Priya").
  - `refresh_button()` (sidebar; calls `store().refresh()`).
  - `catalogue() -> Catalogue`, `status_badge(status: str) -> str`, `money(x) -> str` ("£1,234.50"), `order_link(order_id)` (sets `st.query_params` / uses `st.page_link` to Orders with `order=<id>`).
- **Today:** header "Good morning, {reviewer}"; metric row: suggestions awaiting approval, orders waiting on customers (with oldest wait in days), orders ready to quote (all fields confirmed, no quote), deliveries this week, unpaid invoices total; then three short lists linking to pages. Empty states for each.
- **Inbox & approvals:** top bar: count of new messages, "Process new messages" button (runs `process_new_messages` with `st.progress` and a running log of outcomes), AI cost estimate for this session, and an "Auto-process new messages every 2 minutes" toggle (off by default) implemented with `@st.fragment(run_every=120)` that calls `process_new_messages` only while the toggle is on. Below: one expander per processed message with pending suggestions (newest first): left column the message (channel icon, sender, time, body with each suggestion's quote highlighted using `<mark>`), right column the suggestions as rows: field, old → new, confidence chip, catalogue check chip, quote check chip; buttons Approve / Edit (text input + Save) / Reject; "Approve all safe ones" button per message. Special types render as cards: new enquiry (contact details + Create button), link sender, not an order, pick order (selectbox of open orders). Errors (`processed == "error"`) listed with the note and a "Retry" button (sets `processed` back to `"no"`). `ChangedInSheet` shown as `st.warning`.

- [ ] **Step 1:** Failing tests with `streamlit.testing.v1.AppTest.from_file(...)`: seeded `LocalStore` in `tmp_path` via fixture; `FakeClient` installed; Today runs with no exception and shows the metric labels; Inbox runs, clicking "Process new messages" processes the 30 fixture messages using a fake that returns a fixed `MatchResult`/`ExtractResult` and the page then shows pending suggestions; Approve on one suggestion changes the item in the store; empty store (only headers) renders both pages without exception.
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run → PASS; start `.venv/bin/streamlit run app/Today.py --server.headless true` and confirm it serves (then stop it).
- [ ] **Step 5:** Commit `feat: Today dashboard and inbox approvals`.

### Task 13: Orders page

**Files:**
- Create: `app/pages/2_Orders.py`
- Test: `tests/app/test_orders.py`

**Interfaces:**
- Consumes: common helpers, `field_states`, `missing_fields`, `suggest_next_status`, `set_status`, `calculate_and_save_quote`, `draft_chase`, `ask_order`, Drafts/SpecChanges/Inbox rows.
- Layout: search box (matches order id, customer name, postcode, phone/email/handle, case-insensitive) and a status filter → results table → selecting an order (or `?order=HM-1042`) shows:
  - header: order id, customer, project name, status badge, partner if any, delivery week; status selectbox + Save (via `set_status`) and a hint "Suggested next: Quoted" from `suggest_next_status`.
  - items: one card per item, each field with a ✓ confirmed / ⏳ pending approval / ✗ missing marker (from `field_states`).
  - "Still needed from the customer": missing fields per item in plain words.
  - quote panel: "Calculate quote" (disabled with the reason while fields are missing; shows `IncompleteSpec`/`NeedsBespokePrice` messages), quote lines table and totals; "Add adjustment" form (description, amount, reason) appending `OrderAdjustments`.
  - chase draft panel: latest `Drafts` row for the order in an editable text area; "Draft a new chase" (calls `draft_chase`), "Copy" (shows `st.code` for easy copy), "Mark as sent" / "Discard".
  - timeline: messages and approved `SpecChanges` merged, newest first, each with time, channel/approver, and text.
  - "Ask about this order": text input → `ask_order` → answer plus the cited messages shown under it; when `found_in_data` is false show "I couldn't find that in this order's messages."
- [ ] **Step 1:** Failing AppTests: search by postcode finds the seeded order; order page renders items with ✗ for a missing field; Calculate quote disabled for an incomplete order; adjustment form appends a row; Ask shows cited message ids from the fake; order with zero items renders an empty state.
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit `feat: order page with timeline, missing decisions, quotes and Q&A`.

### Task 14: Paperwork, Commissions and Deliveries pages

**Files:**
- Create: `app/pages/3_Paperwork.py`, `app/pages/4_Commissions.py`, `app/pages/5_Deliveries.py`
- Test: `tests/app/test_paperwork_page.py`, `tests/app/test_commissions_page.py`, `tests/app/test_deliveries_page.py`

**Interfaces:**
- Consumes: `job_card_pdf`, `create_invoice`, `commission_statement`, `plan_week`, `move_order`, `confirm_plan`.
- **Paperwork:** pick an order → buttons "Job card (PDF)" and "Invoice (PDF)" with `st.download_button`; `QuoteMismatch` shown as `st.error` with both totals and the fix ("add an adjustment or recalculate the quote on the Orders page"); a table of recent invoices with paid toggle (writes `paid`/`paid_date`).
- **Commissions:** month selector (default current month from `today()`, list Oct 2026 onwards); table per partner: orders, paid invoices, net, rate, commission; per-partner expander with lines and "Download statement (CSV)".
- **Deliveries:** week selector (default `2027-W01`); "Plan this week" → shows per day a card per van: driver, load bars (volume and weight %), warnings, numbered stops with ETA, area and order link; an "Unplaced" list with reasons; "Move order" form (order, day, van) applying `move_order` to the plan kept in `st.session_state`; "Confirm plan" calls `confirm_plan`.
- [ ] **Step 1:** Failing AppTests: each page renders on the seed without exception; Paperwork shows the mismatch error for one of the two deliberately mismatched orders; Commissions for 2026-11 shows a non-zero total; Deliveries "Plan this week" renders at least one van card and Confirm writes `Deliveries` rows.
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run → PASS, full suite green.
- [ ] **Step 5:** Commit `feat: paperwork, commissions and delivery planning pages`.

### Task 15: Evaluation

**Files:**
- Create: `orderdesk/evaluation.py`, `evals/run_eval.py`, `evals/results/.gitkeep`
- Test: `tests/test_evaluation.py`

**Interfaces:**
- Consumes: golden cases, `match_message`, `extract_spec`, `check_value`, `quote_in_message`, `Catalogue`.
- Produces:
  - `CaseScore(case_id, match_correct: bool, expected_fields: int, correct_fields: int, wrong_fields: list[dict], extra_fields: list[dict], wrong_marked_low: int, off_catalogue_caught: int)`.
  - `score_case(case: dict, match: MatchResult, extract: ExtractResult | None, catalogue: Catalogue) -> CaseScore`: a finding counts as correct when `(item_no, field)` matches and the checked value (`check_value(...).value`) equals the expected value (case-insensitive for text).
  - `Report(cases: int, match_accuracy: float, field_precision: float, field_recall: float, wrong_marked_low_share: float, off_catalogue_caught: int, cost_gbp_estimate: float)`; `summarise(scores: list[CaseScore], cost_gbp: float) -> Report`.
  - `evals/run_eval.py`: loads cases, builds in-memory before-state per case (never reads the Sheet), runs match + extract live, prints a table and the report, writes `evals/results/<YYYY-MM-DD-HHMM>.md` with the summary and every miss. `--limit N` option. Prints the estimated cost before starting and asks `Continue? [y/N]`.
- [ ] **Step 1:** Failing tests of `score_case`/`summarise` with hand-built results: perfect case; one wrong field marked low; an extra field lowers precision; unit-converted value ("60cm" vs expected `600`) counts as correct.
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit `feat: evaluation against a hand-labelled golden set`.

### Task 16: Docs, setup guide and demo script

**Files:**
- Create: `README.md`, `docs/google-setup.md`, `docs/demo-script.md`
- Modify: `docs/wiki/overview.md` (current state)

**Content:**
- `README.md`: what it is (2 paragraphs for Sam), the trust rule, screenshots placeholder list, setup (venv, `ant auth login` or API key, `.env`, seed, run), how to switch `STORE=local|sheets`, running tests and the eval, business assumptions (from the spec §3), limitations, project layout.
- `docs/google-setup.md`: click-by-click: create Google Cloud project → enable Google Sheets API and Google Drive API → create service account → Keys → Add key → JSON → save as `credentials/service-account.json` → create a blank Google Sheet → Share with the service account's `client_email` as Editor → copy the ID from the URL into `SHEET_ID` → `STORE=sheets` → `python -m orderdesk.seed --store sheets --reset`. Troubleshooting: 403 (not shared), 404 (wrong ID), API not enabled.
- `docs/demo-script.md`: ≤10 minutes, timed sections mapped to the brief's three parts, what to click and what to say, the assumptions line, the eval result line (filled after the live eval), and "next week with Sam": live Gmail/WhatsApp Business/Instagram ingestion, auto-approving proven-safe field types after a trial, Xero for invoices, photos/drawings from customers, real routing API, a staff-shadowing day to watch how the Sheet is really used.
- [ ] **Step 1:** Write the three documents.
- [ ] **Step 2:** Verify every command in README runs as written on a fresh clone of the repo into `/tmp`-equivalent scratch folder (local store; skip Google and live Claude).
- [ ] **Step 3:** Commit `docs: README, Google setup guide and demo script`.

---

## Execution order and parallelism

1 → 2 → (3, 4, 7 can run in parallel: disjoint files) → 5 → (6, 8, 11 in parallel) → 9 → 10 → 12 → 13 → 14 → 15 → 16. The lead serialises any tasks that touch the same file. Final step after Task 16: whole-build review, full test run, a live smoke test with real Claude credentials on 3 inbox messages once the candidate has signed in, and the live eval.

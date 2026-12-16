# Hollins & Marsh "Order Desk": design

Date: 2026-12-16. Status: approved for planning (the candidate delegated design calls; see "Who decided what").

## 1. Intent

Sam, founder of Hollins & Marsh (UK, high-end made-to-measure bathroom furniture), cannot double the business without doubling the team, because the admin around each order scales with the order count. Customers send their decisions in scattered pieces by phone, email, Instagram and WhatsApp. Staff re-read long threads to work out what's been decided, chase what hasn't, and can't quickly say where an order is. On top of that: delivery planning by hand, hand-written job cards and invoices, and commissions done separately. Everything lives in one Google Sheet that the team trusts and is nervous about leaving.

We build **Order Desk**: a Python app that sits on top of the existing Google Sheet and takes the reading, chasing, paperwork and planning off the team, while keeping people in charge of every decision that reaches a customer, the workshop or an invoice.

This is a take-home task for a junior developer role. The deliverable is a working prototype, the code, and a ≤10-minute pre-recorded video (OBS: screen on top, face at the bottom) presented as if to Sam. Due end of Friday 18 December 2026. The candidate must be able to explain all of it on camera.

**The trust rule (the core idea of the pitch):** AI reads and drafts. Fixed rules do the maths and check the facts. A person approves before anything is written to the Sheet or sent to a customer. Every AI suggestion shows the customer's exact words it came from.

## 2. Goals, non-goals, anti-goals

**Goals**
1. **Inbox → order spec.** New messages from any channel are processed automatically: matched to the right customer and order, spec details pulled out with the exact quote behind each, checked against the product catalogue, and queued for one-click approval.
2. **Missing decisions + chase drafts.** For each order, show which spec decisions are still open, and draft a chase message in the customer's channel and the company's tone for a person to edit and send.
3. **"Where's this order?" in seconds.** One page per order: status, confirmed spec, open decisions, and a single timeline of every message and change. A plain-English "Ask about this order" box answers from that order's data, citing the messages it used.
4. **Job cards and invoices** generated as PDFs from approved Sheet data in one click.
5. **Partner commissions** calculated from the Sheet by fixed rules, with a per-partner statement.
6. **Delivery planner** that proposes, for a chosen week, which driver and van take which orders on which day, with a stop order and load check, for Sam to adjust.
7. **Proof it can be trusted:** an evaluation run over a hand-labelled set of messages that reports how often extraction is right, shown in the video.

**Non-goals (this week)**
- Live connections to Gmail, WhatsApp Business, Instagram or a phone system. Messages arrive in an `Inbox` tab of the Sheet; the video explains how real channels would feed it.
- Actually sending messages to customers. Drafts are copied and marked as sent.
- User accounts, permissions, hosting, mobile app.
- Real route optimisation with live traffic or a maps API.
- Accounting software integration (Xero/QuickBooks).

**Anti-goals (failure even if it works)**
- AI that sends anything to a customer, or writes to the Sheet, without a person approving.
- AI doing money or quantity maths (prices, VAT, commissions, van loads).
- An AI suggestion with no visible source, or one that invents a product the company doesn't make.
- Forcing the team off the Sheet, or changing the Sheet so much they don't recognise it.
- Code the candidate can't explain on camera.

## 3. Assumptions about the business (state these in the video)

The hiring team left size open on purpose. We assume:
- **12 staff:** Sam; 3 in sales/design (handle customer messages); 1 office manager (invoices, commissions); 5 in the workshop (joinery, spraying, stone fitting); 2 drivers/fitters.
- **About 20 orders a week** today (target: 40 without new office staff). Average order around £3,800 inc VAT. About 80% made to measure.
- **About 25 messages per order** across all channels before it's ready to make.
- **3 vans:** two medium panel vans and one Luton with tail-lift. 2 regular drivers plus Sam as cover.
- **6 trade partners** (interior designers, a showroom, builders) earning 5–12% commission on net invoice value of referred orders.
- **Delivery area:** London and the South East / Home Counties, workshop in Surrey.

## 4. Constraints

- **Python 3.12** (installed). Candidate chose Python because they can explain it.
- **Google Sheet is the database.** Read/write through a Google service account (candidate sets up, with a guide). Must also run fully on a **local Excel workbook** with the same tabs, so tests and development don't need Google and the demo survives if Google setup fails.
- **Claude API**, model `claude-opus-5-5`, via the official `anthropic` Python SDK (latest is 2.22.x; verify the exact method signatures against the installed SDK before writing calls). Credentials: zero-argument `anthropic.Anthropic()` picks up `ant auth login` or `ANTHROPIC_API_KEY` from `.env`. Never commit keys.
- **Cost:** keep a full demo run (processing the seeded inbox + eval) to a few pounds at most.
- **Time:** about two days of build. Scope depth must match (see §6 depth tiers).
- **No secrets, personal data or real customer data** anywhere. All data is invented.
- Code must be simple and readable: small modules, type hints, docstrings that say why, no clever metaprogramming.

## 5. Approaches considered

| Approach | What it is | Trade-offs | Verdict |
|---|---|---|---|
| **A. Python web app on top of the Sheet (Streamlit)** | Streamlit app; the Sheet stays the database via `gspread`; Claude for reading messages; rules in plain Python. | Team keeps the Sheet and gets a friendly screen on top. All Python, quick to build, easy to explain and test. Streamlit looks "internal tool" rather than bespoke, which is fine for Sam's team. | **Chosen.** |
| B. Google Apps Script add-on inside the Sheet | Sidebar and menus in the Sheet itself, JavaScript, calls Claude via UrlFetch. | Team never leaves the Sheet, but it's JavaScript (candidate chose Python), hard to test, and awkward for PDFs and route planning. | Rejected. |
| C. Move to a proper database/CRM (Postgres, Airtable) | Replace the Sheet. | Cleaner long-term, but goes against the team's stated nervousness, and a migration isn't what Sam asked for this week. | Rejected; mentioned as a "later, if ever" in the video. |

Also rejected: a fully autonomous agent that replies to customers by itself (breaks the trust rule).

## 6. What we build

### 6.1 Depth tiers

- **Tier 1 (most polish, centre of the video):** Inbox processing + approval queue, missing decisions + chase drafts, order page + timeline + Ask, the evaluation.
- **Tier 2 (working, simpler screens):** job card + invoice PDFs, commissions, delivery planner.
- **Tier 3 (video only):** "next week with Sam" ideas.

If time runs short, cut from Tier 2's polish first, never Tier 1.

### 6.2 The Sheet (data model)

One workbook. Tabs keep a familiar, flat, one-row-per-thing layout with human-readable headers. IDs are short and readable (`HM-1042`, `C-0231`).

| Tab | One row per | Key columns |
|---|---|---|
| `Orders` | order | order_id, customer_id, partner_id (blank if none), created, status, room/project name, delivery_postcode, target_delivery_week, quote_total_inc_vat, deposit_paid, notes |
| `OrderItems` | piece of furniture on an order | order_id, item_no, product (vanity unit / tall cabinet / mirror cabinet / wall unit), width_mm, depth_mm, height_mm, paint_colour, stone_top, basin, taps, waste, handles, status of each field (confirmed / proposed / missing) is derived, not stored |
| `SpecChanges` | approved change to an item field (audit log) | change_id, order_id, item_no, field, old_value, new_value, source_message_id, quote, approved_by, approved_at |
| `Customers` | customer | customer_id, name, email, phone, instagram, whatsapp, postcode, partner_id |
| `Inbox` | incoming message | message_id, received_at, channel (email / whatsapp / instagram / phone_note), sender (address/number/handle), subject, body, processed (yes/no), matched_order_id |
| `Suggestions` | AI suggestion awaiting a person | suggestion_id, message_id, order_id, item_no, field, value, quote, confidence, catalogue_check (ok / not_in_catalogue / out_of_range), state (pending / approved / rejected / edited), reviewed_by, reviewed_at |
| `Drafts` | chase/reply draft | draft_id, order_id, channel, body, created_at, state (draft / sent / discarded) |
| `Catalogue` | option | category (product / paint_colour / stone_top / basin / taps / waste / handles), name, code, price_ex_vat, weight_kg, notes, min/max size where relevant |
| `OrderAdjustments` | one-off price line on an order | order_id, description (e.g. "Fitting", "10% trade discount"), amount_ex_vat (negative for discounts), reason, added_by, added_at |
| `Partners` | trade partner | partner_id, name, type, commission_rate, email |
| `Invoices` | invoice | invoice_no, order_id, issued, net, vat, total, deposit_applied, balance_due, paid (yes/no), paid_date |
| `Vans` | van | van_id, name, load_volume_m3, max_payload_kg, tail_lift (yes/no) |
| `Drivers` | driver | driver_id, name, can_drive (van ids), works_days |
| `Deliveries` | planned stop | plan_week, day, van_id, driver_id, stop_no, order_id, postcode, est_arrival, state (proposed / confirmed) |
| `Postcodes` | postcode district used in seed data | district, lat, lon, area_name |

Required spec fields for an item to be "ready to make": product, width_mm, depth_mm, height_mm, paint_colour, stone_top, basin, taps, waste. Handles optional (default "standard").

Order statuses (in order): Enquiry → Spec in progress → Awaiting customer → Quoted → Deposit paid → In production → Ready for delivery → Delivery booked → Delivered → Invoiced → Paid. Status changes are made by people; the app suggests the next status when its conditions are met (e.g. all required fields confirmed → suggest "Quoted" once a quote is entered).

### 6.3 Storage layer

A small `Store` interface (read a tab as a list of dicts, append rows, update rows by key) with two implementations:
- `SheetsStore`: `gspread` + service-account JSON (path from `.env`), sheet ID from `.env`. Batch reads per tab with a short cache (about 30 seconds, plus a "Refresh from Sheet" button), and batch writes to stay inside Google's rate limits. **The team keeps editing the Sheet by hand while the app is open**, so every update re-reads the target row by its key just before writing and checks the current value still equals the value the suggestion was based on (`old_value`). If someone changed it in the Sheet meanwhile, the write is refused and the suggestion is shown again with the new value ("changed in the Sheet since this was suggested"). New rows are appended, never written by position. IDs are allocated by reading the current highest ID just before appending.
- `LocalStore`: an `.xlsx` workbook via `openpyxl`, same tabs. Used by tests and as the fallback.
Pick the backend with `STORE=sheets|local` in `.env`. A `seed` command writes the dummy data to either backend; a `push-to-sheets` command copies the local workbook into the Google Sheet.

### 6.4 Dummy data

Written to feel like a real small UK business, generated by a script with a fixed random seed plus hand-written message fixtures:
- ~60 customers, ~80 orders spread across all statuses, 1–4 items each, 6 partners, 3 vans, 2–3 drivers, a catalogue (own-brand paint palette of ~20 colours, ~10 stone tops, ~8 basins, ~8 tap sets in finishes, ~5 waste types, handles, product types with size limits and base prices).
- ~250 inbox messages. Realistic and messy: British phrasing, typos, emoji on WhatsApp/Instagram, transcribed phone notes written by staff, customers changing their mind ("actually go with the darker green"), vague references ("the same tap as my sister's"), one message covering two orders, messages from unknown numbers, a partner messaging on behalf of a client, measurements in cm or inches, one off-topic message (e.g. a supplier).
- ~30 messages are **unprocessed** at demo start so the video can show the inbox being worked through live.
- A **golden set** of 20–25 messages with hand-written expected results (matched order and expected field values) for the evaluation. The golden set is **separate from the seeded inbox**: each golden case carries its own "before" snapshot (customer, open orders, confirmed spec as it stood before the message), so the eval never sees the answer already approved into the Sheet.

### 6.5 AI pieces (all in one `ai/` package)

All calls: `claude-opus-5-5`, structured outputs with Pydantic models (`client.messages.parse(..., output_format=Model)` or the equivalent in the installed SDK), adaptive thinking (default), explicit `output_config.effort` (start at `low` for matching and drafting, `medium` for extraction and Ask; tune with the eval). Stable system prompt + catalogue first, with prompt caching, so repeated calls are cheap. Check `stop_reason` (handle `refusal` and `max_tokens`) before reading output. Opt into server-side refusal fallbacks if the installed SDK supports it cleanly; otherwise handle `refusal` by routing the message to a person. All prompts live in one readable `prompts.py`.

1. **Match message → customer → order.** Deterministic first: sender email/phone/handle → customer → their open orders. If exactly one open order: matched. If several, none, or unknown sender: Claude chooses from a short candidate list (or "new enquiry" / "not about an order") with a reason and confidence. Low confidence → goes to the person as "Which order is this?".
2. **Extract spec updates.** Input: the message, the order's current confirmed spec, the last few messages on the order for context, and the catalogue. Output per finding: item_no, field, value (catalogue name where applicable), the exact quote, confidence (high/medium/low), and whether it's a decision, a question, or a change of mind. Also: questions the customer asked us, and anything urgent (e.g. complaint, deadline).
3. **Check (rules, not AI).** Every value is validated against `Catalogue` and size limits; unit conversion (cm/inches → mm) is done in code. Anything not in the catalogue is flagged, never silently accepted. The quote must appear in the message text (string check), else the suggestion is flagged.
4. **Missing decisions (rules).** Required fields minus confirmed fields, per item.
5. **Draft a chase/reply.** Input: open decisions, customer's open questions, channel, last messages. Output: a short draft in the company voice (warm, British, concise; WhatsApp shorter than email), asking only for what's missing, offering the catalogue options. A person edits and marks sent.
6. **Ask about this order.** Input: that order's rows and its message timeline. Output: answer + the message IDs it relied on, shown as links. If the answer isn't in the data, it says so.

**Suggestion types** (each approved separately by a person):
- `field_update`: set or change a field on an existing item (the main case).
- `new_item`: the customer adds a piece of furniture; approval creates the `OrderItems` row (next `item_no`) and then its field suggestions apply.
- `new_enquiry`: a message from someone with no open order; approval creates a `Customers` row (if new) and an `Orders` row with status Enquiry, plus items/fields from the message.
- `link_sender`: an unknown number/handle that clearly belongs to an existing customer or partner; approval saves the contact on the customer and matches the message.
- Messages that aren't about an order (suppliers, spam) are marked "not an order" and archived after a person confirms.
- If matching is unsure, the person picks the order from a short list; nothing is created.

Processing runs as a queue: "Process new messages" handles every unprocessed `Inbox` row (one at a time, with progress), and can also run on a timer while the app is open. It never writes to `OrderItems`; it only writes `Suggestions` and `Drafts`.

### 6.6 Screens (Streamlit, multipage)

1. **Today** (home): counts and lists that answer "what needs me?": suggestions awaiting approval, orders waiting on customers (and for how long), orders ready to quote, deliveries this week, unpaid invoices. Each links to the right page.
2. **Inbox & approvals:** the processing queue; for each processed message, the message on the left and the suggested changes on the right (field, old → new, quote highlighted in the message, confidence, catalogue check). Approve / edit / reject per suggestion, or approve all high-confidence catalogue-valid ones for that message. Approval writes `OrderItems` + `SpecChanges` and marks the suggestion.
3. **Orders:** search by name, order number, postcode, phone. Order page: status (with suggested next status), items with each field marked confirmed / pending / missing, open decisions, chase draft panel, timeline (messages + approved changes, newest first), Ask box.
4. **Paperwork:** choose an order → generate job card PDF (workshop-facing: items, dimensions, finishes, stone, basin, taps, waste, notes, order and delivery week) and invoice PDF (from catalogue prices, quote total, deposit, VAT at 20%). Invoice rows written to `Invoices`.
5. **Commissions:** per partner, per month: referred orders, paid invoices, net value, rate, commission due; download a statement. Pure rules.
6. **Deliveries:** pick a week → proposed plan per day per van: driver, stops in order, load % by volume and weight, warnings (over capacity, heavy stone needs two people/tail-lift, driver not working that day). Sam can move an order between days/vans and re-check, then confirm (writes `Deliveries`).

### 6.7 Delivery planner rules

Inputs: orders "Ready for delivery" with target week, item volumes/weights (from catalogue + size), postcode coordinates from the `Postcodes` tab (seeded, no external API), vans, drivers' working days. Algorithm (explainable, not optimal): group orders by area, assign areas to days, pack each day's orders into vans by first-fit decreasing on volume while respecting payload and tail-lift needs, assign an available driver allowed to drive that van, order stops by nearest-neighbour from the workshop, estimate times with a fixed average speed plus a fixed unload time per stop. Everything a person can override.

### 6.8 Quote and paperwork rules

**The app calculates the quote; people don't type a total.** Once every required field on every item is confirmed, the order page offers "Calculate quote". The quote is a list of lines built by rules:
- each item: product base price for its width band + paint + stone top + basin + taps + waste + handles (all from `Catalogue`);
- width bands for products: up to 600 mm, 601–900, 901–1200, 1201–1500, 1501–1800 (one base price per band per product in `Catalogue`; anything over 1800 mm is flagged "needs a bespoke price");
- a delivery charge from `Catalogue` (category `service`), and fitting if the order has it;
- any `OrderAdjustments` lines (discounts, bespoke extras), each with a reason and who added it. This is how one-off prices are handled: as visible, explained lines, never by overwriting the total.

Net = sum of lines; VAT 20%, rounded to the penny once on the net total; `quote_total_inc_vat` is written to `Orders` by the app. The invoice is built from the same lines, so it matches by construction. If someone has edited `quote_total_inc_vat` by hand in the Sheet and it differs from the recalculated total by more than £1, the invoice is blocked with a message showing both figures and asking a person to add an adjustment or recalculate. The seed data is generated with the same pricing code, so seeded quotes and invoices agree. Commission = partner rate × net invoice value, counted when the invoice is paid. PDFs via `fpdf2`, branded simply (company name, a plain logo text, address placeholder).

### 6.9 Evaluation

`evals/run_eval.py` runs matching + extraction over the golden set, compares to expected results field by field, and prints and saves a small report: matching accuracy, field precision/recall, how many wrong answers were marked low confidence, and how many off-catalogue values were caught by the check. Costs pence; run on demand, not in the unit tests. The result goes in the video and the README.

### 6.10 Tests

`pytest`, no network: rules (missing decisions, unit conversion, catalogue checks, quote-in-message check, pricing/VAT, invoice blocking, commissions, van packing, driver availability), `LocalStore`, approval writes, and AI modules with the Claude client faked (recorded responses). Test-first for the rules modules.

### 6.11 Project layout (builder may adjust)

```
README.md               setup, how to run, what it does, assumptions, eval result
.env.example            STORE, SHEET_ID, GOOGLE_SERVICE_ACCOUNT_FILE, ANTHROPIC_API_KEY (optional if using ant auth login)
requirements.txt
orderdesk/              the package
  store/                base.py, local.py, sheets.py
  models.py             dataclasses/Pydantic for rows
  rules/                spec.py (required fields, units, catalogue checks), pricing.py, commissions.py
  ai/                   client.py, prompts.py, match.py, extract.py, draft.py, ask.py
  pipeline.py           process inbox → suggestions/drafts; approve suggestion
  paperwork/            job_card.py, invoice.py
  delivery/             planner.py
app/                    Streamlit: Today.py + pages/
data/                   seed generator, message fixtures, golden set
evals/                  run_eval.py, results/
tests/
docs/                   wiki, brief, specs, plans, google-setup.md, demo-script.md
```

### 6.12 Setup the candidate does (guided, ~15 minutes)

1. `python3 -m venv .venv && pip install -r requirements.txt`.
2. Claude credentials: `ant auth login` (browser sign-in to the Claude Console) or put an API key in `.env`.
3. Google: create a Cloud project, enable the Sheets and Drive APIs, create a service account and download its JSON key into the project (git-ignored), create a blank Google Sheet and share it with the service account email, put the sheet ID in `.env`. `docs/google-setup.md` walks through this click by click.
4. `python -m orderdesk.seed --store sheets` then `streamlit run app/Today.py`.

## 7. Who decided what

- **The candidate decided:** cover all of Sam's problems; build around the Google Sheet; Python; live Claude API with their own credentials; a real Google Sheet; no hosting (pre-recorded video + Google Drive folder with all code); lead agent + sub-agents with the wiki as memory; only involve them at real crossroads.
- **Lead agent's calls (correctable):** the trust rule; Streamlit; tiers; data model; business-size assumptions; local-workbook fallback; Claude model and effort levels; delivery algorithm; no live channel integrations; the evaluation; the app calculates quotes with adjustment lines for one-off prices; approvals can create items, enquiries and sender links; re-read-before-write for concurrent Sheet edits; golden set kept separate with before-snapshots.

## 8. Left to the builder

Exact column names beyond those listed, page layout details, PDF styling, prompt wording, seed data contents within §6.4, how the timer-based processing is implemented, file/module names within §6.11.

## 9. Deliverables besides code

- `README.md` (what, why, setup, run, assumptions, eval result, limitations).
- `docs/google-setup.md`.
- `docs/demo-script.md`: a ≤10-minute video outline mapped to the brief's three parts, with what to click and what to say, including the "next week with Sam" list.

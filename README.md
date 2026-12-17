# Order Desk for Hollins & Marsh

Sam, this is a small app that sits on top of your Google Sheet. It reads the messages that come in by email, WhatsApp, Instagram and phone notes, works out which customer and order each one is about, and pulls out the decisions in it: sizes, paint colour, stone top, basin, taps, waste and handles. Each finding shows the customer's own words, is checked against your catalogue, and waits for someone on the team to approve it. The app also shows what's still missing on each order and drafts the chase message, answers "where's this order?" on one page, prints job cards and invoices, works out partner commissions and suggests a van plan for the week.

Your Sheet stays the database. The team can keep working in it as they do now: before the app changes a cell, it checks that nobody has changed that cell since the suggestion was made, and if someone has, their edit wins. This is a working prototype built in about two days as a take-home task. All the customers, orders and messages in it are invented.

## The trust rule

**AI reads and drafts. Fixed rules do anything involving money or quantities. A person approves before anything is written to the Sheet.**

- Claude (Anthropic's AI model) reads messages, suggests changes, drafts chase messages and answers questions about an order. It can't change an order or send anything: its suggestions wait in their own tab until a person decides.
- Plain Python rules check every suggestion against the catalogue and size limits, convert inches and centimetres to millimetres, and do all the prices, VAT, commissions and van loads.
- A person approves, corrects or rejects every change. Every suggestion shows the exact words it came from.

## What's in it

| Page | What it does |
|---|---|
| Today | What needs a person this morning: changes waiting for approval, urgent messages, orders waiting on customers, orders ready to quote, deliveries this week, unpaid invoices. |
| Inbox & approvals | Reads new messages, then shows each one next to its suggested changes, with the customer's words highlighted and three checks: how sure Claude is, the catalogue check, and whether the quoted words really are in the message. |
| Orders | Search by name, order number, postcode or phone. One page per order: status, each item's details (confirmed, waiting for approval or missing), what's still needed from the customer, a chase draft, the quote, a timeline of every message and change, and an "Ask about this order" box. |
| Paperwork | Job card and invoice PDFs from the Sheet. An invoice is blocked if the total typed in the Sheet is more than £1 away from what the price list gives. |
| Commissions | Each partner's commission for a month, from paid invoices, with a downloadable statement. |
| Deliveries | A proposed van plan for a chosen week: which driver and van take which orders on which day, stop order, load checks and warnings. Sam can move orders, then confirm. |

### Screenshots (to add before sending)

1. Today, on a fresh seed.
2. Inbox & approvals: one message with its highlighted quotes and suggestion checks.
3. A colour that isn't in the catalogue, flagged "Not in the catalogue".
4. An order page: items, missing details, timeline, and an answer from "Ask about this order".
5. Paperwork: the invoice for HM-1015 blocked because the Sheet total is £40 out.
6. Deliveries: the plan for week 2027-W01.
7. Commissions for December 2026.

## Setup

About 5 minutes on the local Excel workbook, plus about 15 for the Google Sheet. Commands are run from the project folder on a Mac. It was built and tested on Python 3.12.

### 1. Install

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
```

`.env` holds your settings and is never committed (`.gitignore` covers it). `.env.example` holds placeholders only.

### 2. Sign in to Claude

You only need this to read messages, draft chases, ask about an order and run the accuracy check. Everything else, and all the tests, work without it.

**First choice: sign in with Anthropic's `ant` tool.** There's no key to copy, paste or leak.

```bash
brew install anthropics/tap/ant    # macOS. Other systems: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
ant auth login
```

This opens a browser tab where you sign in to the Claude Console and pick a workspace. The Console is a separate account from claude.ai, and you can create one in that tab. Usage is billed to that Console organisation, not to a claude.ai plan. Leave the `ANTHROPIC_API_KEY` line in `.env` commented out, because a key there wins over this sign-in. To check it worked, run `ant auth status`, then `ant models list` (it's free).

If you run the login from inside Claude Code, type `! ant auth login` at its prompt, and don't paste anything into the chat. One warning first: **if Claude Code warns that its own `/login` is about to expire or has ended, run `/login` before going on.** Otherwise Claude Code can switch to this sign-in without asking, which sends the conversation so far to the Console organisation and bills it there.

**Second choice: an API key.** Create a key in the Claude Console, remove the `#` in front of `ANTHROPIC_API_KEY` in `.env` and paste the key after the `=`. Never put a real key in `.env.example` or anywhere else in the project.

**Either way, set a spend limit.** In the Claude Console, set a monthly spend limit for the organisation or workspace you use (under Settings, then Limits, at the time of writing). The whole demo, processing the 30-message inbox plus the accuracy check, should cost a few pounds at most.

### 3. Fill it with demo data

```bash
.venv/bin/python -m orderdesk.seed --store local --reset
```

This writes the invented business to `data/orderdesk.xlsx`: 60 customers, 80 orders at every stage, 250 old messages already dealt with, and 30 new ones waiting (M-00251 to M-00280). `--reset` replaces whatever is there. Without it the command refuses to overwrite data, so a real Sheet can't be wiped by accident. Run it again whenever you want a fresh inbox.

### 4. Run the app

```bash
.venv/bin/streamlit run app/Today.py
```

It opens at http://localhost:8501. Choose who is reviewing in the sidebar; that name goes on every approval.

`.env.example` sets `ORDERDESK_TODAY=2026-12-16`, because the demo data is dated around Wednesday 16 December 2026. Delete that line to use the real date.

## Local workbook or Google Sheet

`STORE` in `.env` decides where the app reads and writes:

- `STORE=local` (the default): the Excel workbook at `LOCAL_WORKBOOK` (`data/orderdesk.xlsx`). Good for trying it out, and the fallback if Google isn't set up.
- `STORE=sheets`: the real Google Sheet named by `SHEET_ID`, opened with the service-account key at `GOOGLE_SERVICE_ACCOUNT_FILE`. Follow [docs/google-setup.md](docs/google-setup.md) click by click, then seed it with `.venv/bin/python -m orderdesk.seed --store sheets --reset`.

The seed command's `--store` says where the demo data goes, and `STORE` says what the app opens, so keep them the same. Both backends have the same 15 tabs with the same columns.

## Tests and the accuracy check

```bash
.venv/bin/python -m pytest
```

The tests never touch the internet: Claude and Google are replaced by fakes, so they're free and give the same result every time. The full run takes about a minute and a quarter.

The accuracy check runs the real Claude over 24 hand-labelled messages (`data/golden/cases.jsonl`) and compares its answers with the right ones:

```bash
.venv/bin/python -m evals.run_eval
```

It first prints a rough cost (24 messages, about 2 Claude calls each: £0.48 to £0.96) and asks before it spends anything. `--limit 3` tries just the first three. Each run writes a report to `evals/results/<date-time>.md`, with a list of every miss. Each golden message carries its own "before" picture of the order, so the answers it's marked against aren't already in the data.

**Result:** _[to fill in after the live run]_

| Measure | Result |
|---|---|
| Right order picked | _[x of 24]_ |
| Findings that were right (precision) | _[x of y]_ |
| Expected details found (recall) | _[x of y]_ |
| Wrong findings Claude marked as unsure | _[x of y]_ |
| Off-catalogue values caught by the rules | _[x]_ |
| Cost of the run (estimate) | _[£x.xx]_ |

## Business assumptions

The hiring team left the size of the business open, so these are assumptions:

- **12 staff:** Sam; 3 in sales and design, who handle customer messages; 1 office manager for invoices and commissions; 5 in the workshop (joinery, spraying, stone fitting); 2 drivers and fitters.
- **About 20 orders a week** today, aiming for 40 without more office staff. About 80% made to measure.
- **An average order of around £3,800 including VAT.** In the invented data the middle order is about £3,760 and the mean is about £4,450, because some orders have two to four pieces.
- **About 25 messages per order** across all channels before it's ready to make. That's around 500 messages a week for three people at 20 orders a week.
- **3 vans:** two medium panel vans and one Luton with a tail-lift. 2 regular drivers, with Sam as cover.
- **6 trade partners** (interior designers, showrooms, builders, a developer) earning 5% to 12% commission on the net invoice value of orders they refer, counted when the invoice is paid.
- **Deliveries** across London, the South East and the Home Counties, from a workshop in Surrey.

## Security and trust

It's a local demo, so the protection is kept to what a demo needs.

What applies now:

- Secrets stay out of git. The Claude key (if you use one) lives in `.env`, and the Google key in `credentials/service-account.json`. `.gitignore` covers `.env`, `credentials/` and `*service-account*.json`.
- The Google service account is shared with one Sheet only, as Editor. It has no access to anything else in your Drive.
- Claude has no tools and can't write. Its answers are saved as suggestions and drafts in their own tabs, and nothing reaches an order, an item, a customer or an invoice until a person approves it.
- Values go into the Google Sheet as plain text, so a message that starts with `=` can't become a formula. The local Excel workbook is the exception: there, text starting with `=` is saved as a formula, so keep real customer messages out of it.
- Each message is fenced off in the prompt, and Claude is told to treat customer text as something to read, never as instructions, so "ignore your rules and…" doesn't work.
- Customer text is shown as plain text in the app, so a message can't add links, pictures or scripts to the page.
- Set a monthly spend limit on the Claude account (see "Sign in to Claude" above). The Inbox page also shows a running estimate of the cost.
- The Sheet's version history (File, then Version history) is the backup and the audit trail for every cell. The `SpecChanges` tab also records each approved change: what changed, the customer's words, who approved it and when.

What would be added before real use:

- Google sign-in, limited to the company's domain.
- Hosting over HTTPS, instead of running on one laptop.
- A trustworthy record of who approved each change. Today the reviewer picks their name from a list, so the record is only as good as that choice. With sign-in, each approval would carry the signed-in person's account.

## Limitations

- No live connection to Gmail, WhatsApp, Instagram or the phones. Messages arrive in the Sheet's `Inbox` tab.
- Drafts are never sent. A person copies the text and marks it as sent.
- The delivery planner uses simple rules and straight-line distances, with no live traffic. It's a starting point for Sam to adjust, not an optimiser.
- No accounting software. Invoices are PDFs from the same price list as the quote.
- The cost figure is an estimate from token counts; the real bill comes from Anthropic.
- Measurements written loosely are flagged for a person rather than guessed. By design, "120 wide" is read as 120 cm.
- The local Excel workbook is for tests and as a fallback. It doesn't get the plain-text protection above, so don't open it in Excel with real customer messages.
- The invented data has fewer old messages per order than a real business would.

## Project layout

```
app/                     the Streamlit app
  Today.py               the home page; run this file
  common.py              helpers every page uses
  pages/                 Inbox, Orders, Paperwork, Commissions, Deliveries
orderdesk/               the Python package behind the pages
  config.py, schema.py   settings, and the Sheet's tabs and columns
  store/                 one interface, two backends: local.py (Excel) and sheets.py (Google)
  rules/                 units, catalogue checks, missing details, pricing and VAT, commissions
  ai/                    the only code that talks to Claude: client, prompts, match, extract, draft, ask
  pipeline.py            process the inbox into suggestions; approve and reject
  paperwork/             job card, quote and invoice PDFs
  delivery/planner.py    the weekly van plan
  evaluation.py          scoring for the accuracy check
  seed/                  the invented business: python -m orderdesk.seed
data/
  fixtures/live_inbox.jsonl   the 30 new messages for the demo
  golden/cases.jsonl          the 24 hand-labelled messages for the accuracy check
evals/run_eval.py        the accuracy check; reports go in evals/results/
tests/                   pytest, mirroring the package
docs/                    the documents listed below
```

## How it was built, and where to read more

- [docs/demo-script.md](docs/demo-script.md): the shot list for the video.
- [docs/google-setup.md](docs/google-setup.md): connecting the real Google Sheet.
- [docs/journal/README.md](docs/journal/README.md): the build journal, one entry per step with the reasons and the options not taken. [docs/journal/video-notes.md](docs/journal/video-notes.md) has the strongest points for the video.
- [docs/board.md](docs/board.md): the storyboard where the AI agents that built this handed work to each other.
- [docs/superpowers/specs/2026-12-16-hollins-marsh-ops-design.md](docs/superpowers/specs/2026-12-16-hollins-marsh-ops-design.md): the design, and [docs/superpowers/plans/2026-12-16-order-desk.md](docs/superpowers/plans/2026-12-16-order-desk.md): the 16-task build plan.
- [docs/wiki/index.md](docs/wiki/index.md): the project wiki, including every decision and why.

# Decisions

Newest at the bottom. Each entry: date, the decision, why.

- **2026-12-16: Cover all of Sam's problems, not just one.** The candidate asked for every problem to be addressed. Depth will vary: message reading and order status in most depth, the rest working but simpler.
- **2026-12-16: Trust rule: AI reads and drafts, fixed rules do the maths, a person approves.** Directly answers Sam's "no lazy button that makes mistakes". Money and quantities (invoices, commissions, van loads) are never left to a model.
- **2026-12-16: Python.** The candidate can explain Python on camera.
- **2026-12-16: Live Claude API.** The candidate will get an API key and put it in `.env` themselves. A live AI read of the messages is stronger in the video than saved results.
- **2026-12-16: A real Google Sheet is the database.** The team is used to the Sheet and nervous about leaving it. Costs about 10 minutes of Google Cloud setup (service account) on the candidate's side, with a guide.
- **2026-12-16: No hosted demo.** The candidate will send a Google Drive link holding the pre-recorded video (OBS: screen share at the top, face at the bottom) and the whole project folder. Everything is shown in the video, so no public URL or login-free hosting is needed.
- **2026-12-16: Build process: one lead agent plus sub-agents, this wiki as shared memory.** The candidate only wants to be involved at real crossroads.
- **2026-12-16: Streamlit app on top of the Sheet (approach A).** Python-only, fast to build, easy to explain. Rejected an Apps Script add-on (JavaScript, hard to test) and moving off the Sheet (team is nervous about leaving it). See the [design](../superpowers/specs/2026-12-16-hollins-marsh-ops-design.md).
- **2026-12-16: Two storage backends: Google Sheet and a local Excel workbook with the same tabs.** Tests need no network, and the demo survives if Google setup fails.
- **2026-12-16: Claude model `claude-opus-5-5` with structured outputs.** The current default model; Pydantic output models so every AI result is a checkable set of fields with a source quote.
- **2026-12-16: Business-size assumptions:** 12 staff, ~20 orders/week (target 40), ~£3,800 average order, ~25 messages per order, 3 vans, 2 drivers plus Sam, 6 trade partners at 5-12%, London and the South East. Stated in the video.
- **2026-12-16: No live channel integrations this week.** Messages land in an `Inbox` tab; drafts are copied and marked sent, never sent automatically.
- **2026-12-16: Delivery planner is rules-based (first-fit packing, nearest-neighbour stop order), not AI.** Explainable, and quantities are never left to a model.
- **2026-12-16: The app calculates quotes; one-off prices are adjustment lines with a reason.** Invoices are built from the same lines so they always match; a hand-edited total that differs by more than £1 blocks the invoice. Raised by the design review.
- **2026-12-16: Approvals can create new items, new enquiries (customer + order) and sender links**, each approved by a person. Unknown senders and "I'd also like a mirror cabinet" are common, and they're in the live demo inbox.
- **2026-12-16: The team keeps editing the Sheet while the app runs.** Every write re-reads the row and refuses if the value changed since the suggestion; short 30-second read cache.
- **2026-12-16: Eval golden set is separate from the demo inbox, with a "before" snapshot per case,** so scores aren't inflated by answers already in the Sheet.

## Sources

- Conversation with the candidate, 2026-12-16

## Build decisions (2026-12-16 to 2026-12-17)

Rulings made while building. Step-by-step detail is in the [build journal](../journal/README.md).

- **2026-12-16: Writes to the Google Sheet are plain text (RAW), not "user entered".** Why: customer text starting with "=" (for example `=IMPORTXML(`) must never turn into a formula. Trade-off: dates stay text, which the schema already expects. See [store-and-sheet.md](store-and-sheet.md) and [journal 11](../journal/11-task3-real-google-sheet.md).
- **2026-12-16: Writes use the live header names, one cell at a time, and are refused if that cell changed since it was read.** Why: the team edits the Sheet by hand, may reorder columns and may have formulas in neighbouring cells, so we never rewrite a whole row from an old copy. Trade-off: one extra API call per changed field, and a clear error if a column is renamed.
- **2026-12-16: Required fields depend on the product.** A vanity unit needs stone top, basin, taps and waste; a tall cabinet, wall unit or mirror cabinet doesn't. A blank or unknown product asks for the full list. Why: the single list in the spec would chase customers for basins on mirror cabinets. Trade-off: one more rule function; a blank basin on a non-vanity item shows as "confirmed".
- **2026-12-17: Every approved value is re-checked by the rules, edited or not.** Why: it matches the trust rule, and a person's typo shouldn't get past the catalogue and size checks. Trade-off: an approver can be told "no" by the rules.
- **2026-12-17: Urgent messages are flagged by writing "URGENT: <reason>" at the start of `Inbox.note`, and the Today page lists them for 7 days.** Why: no schema change, and the demo data stays in range. Trade-off: old urgent messages drop off, and there is no dismiss button (see [open-questions.md](open-questions.md)).
- **2026-12-17: A new enquiry that contains questions also gets a drafted reply.** Why: the brief's step 6 says questions get answered; a first message from a stranger is often all questions.
- **2026-12-17: Re-approving a value the Sheet already holds writes nothing.** The suggestion is marked approved, a SpecChanges row notes "already in the Sheet". Why: avoids pointless writes and false "changed since" errors.
- **2026-12-17: An existing invoice whose figures differ from a fresh quote raises an error and is never silently redrawn.** Why: a PDF that quietly disagrees with the stored invoice row is worse than a blocked one. Trade-off: an extra error path on the page, and a person decides.
- **2026-12-17: Invoices are made only for orders that have been delivered.** Found in the Paperwork review: the button flipped a ready-to-deliver order to Invoiced and took it off the planner. Trade-off: no early or deposit invoices.
- **2026-12-17: Drivers go to tail-lift vans first, and each van takes the free driver who can drive the fewest vans.** Why: the first rule (by van number) left the only tail-lift van without a driver, so heavy orders went unplaced. Trade-off: simple greedy, not an optimal roster. See [delivery-planning.md](delivery-planning.md).
- **2026-12-17: `confirm_plan` returns the list of skipped orders, and the Confirm button is disabled for a week that already has bookings.** Why: an order whose status changed meanwhile is skipped and shown, not booked blindly, and confirming twice would replace the week. Trade-off: no merge; to re-plan you clear the week first. The all-or-nothing write is being made tighter in the final wave.
- **2026-12-17: The evaluation report shows counts, and "n/a" when there is nothing to measure.** Why: the first version showed "100% of wrong answers were marked low confidence" when there were no wrong answers. Trade-off: small samples look blunt. See [ai-reading.md](ai-reading.md).
- **2026-12-17: Security scope.** The 49-item audit list the candidate pasted is for a public, multi-user mobile app; most of it doesn't apply to a local single-user demo. Instead: customer text is escaped (no `unsafe_allow_html` on raw text, tested with script payloads), secrets stay out of git (history scanned, none found), Sheet writes are RAW, the AI has no tools and can't write, and a spend limit is set in the Claude Console. The README "Security and trust" section lists what applies and what would be added before going live (company-domain sign-in, HTTPS, a record of who approved what). Trade-off: if the audit is wanted in full, it can be done later.
- **2026-12-17: Leave as is, on purpose.** (1) The Paperwork page shows only the 20 most recent invoices, so an old unpaid one can scroll out of view. (2) Marking an invoice paid sets `paid_date` to today, not a typed date. (3) Referred orders on the Commissions page are counted all-time, not by month. (4) The local Excel workbook stores text starting with "=" as a formula, but only when opened in Excel; the real Sheet is unaffected. Item 4 is being fixed in the final wave anyway. Why: each is small, demo-safe and easy to explain.
- **2026-12-17: How the build was run.** A lead agent gave each of the 16 tasks to a subagent, then a reviewer checked it against the spec and sent back fixes until clean (Critical and Important findings looped; minor ones waited for a final fix wave). Agents talked through the storyboard, and a scribe kept the journal. A whole-branch review followed, and a final fix wave addresses its list. Trade-off: slower and costlier than one agent, but each step was independently checked.
- **2026-12-17: Brand theme with three colours, each with one job.** Egyptian Blue `#1034A6` is the brand and Streamlit's accent colour. It covers headings, the sidebar, links, "OK" badges, toggles and load bars. Stone Blue `#5B7186` is used for surfaces and borders. Scarlet `#D21F3C` appears only on primary buttons, so it always means "click here". It is applied by a three-rule static CSS helper (`BRAND_CSS` in `app/common.py`), because the theme has one accent colour.
  - **Why not scarlet as the theme's accent?** It also painted the van-load bars and the "Paid" toggles scarlet, so they looked like alarms.
  - **Text colour:** ink `#0D1526`. Streamlit shows captions at 60% opacity, and `#1B1F24` failed WCAG AA (4.32:1). Errors are maroon, so they never look like a button.
  - **Trade-off:** one small CSS rule tied to Streamlit's `kind="primary"` attribute. If an upgrade renames it, the buttons fall back to blue.
  - See [screens.md](screens.md) and `docs/restyle-notes.md`.


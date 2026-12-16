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

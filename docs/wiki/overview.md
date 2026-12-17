# Overview

## What this project is

A working prototype for Hollins & Marsh that cuts the admin around made-to-measure orders: reading customer messages across channels, knowing where every order is, producing job cards, invoices and partner commissions, and planning deliveries. The company's existing Google Sheet stays the database. It is a take-home task for a junior developer role, presented in a pre-recorded video.

## How it's built

A Python/Streamlit app ("Order Desk"). Design: `docs/superpowers/specs/2026-12-16-hollins-marsh-ops-design.md`; plan: `docs/superpowers/plans/2026-12-16-order-desk.md`.

- `orderdesk/`: the logic. `store` (Sheet and local Excel, see [store-and-sheet.md](store-and-sheet.md)), `rules` (catalogue, pricing, commissions, see [rules-and-money.md](rules-and-money.md)), `ai` and `pipeline.py` (see [ai-reading.md](ai-reading.md)), `paperwork` (job cards, invoices), `delivery` (see [delivery-planning.md](delivery-planning.md)), `seed` (invented business data), `evaluation.py`.
- `app/`: Today plus pages 1 to 5 (see [screens.md](screens.md)).
- `evals/`: the accuracy run. `data/`: demo workbook, fixtures and golden cases.

Built by a lead agent handing 16 tasks to subagents with a review loop, a storyboard (`docs/board.md`) and a scribe keeping the [journal](../journal/README.md).

## Current state (2026-12-17)

**Works now:** the 5 screens; the message pipeline (match, extract, draft, approve); job cards and invoices; commissions; delivery planning; the evaluation code; the seed data (60 customers, 80 orders, 250 old and 30 new messages); 518 tests passing.

**Done 2026-12-17:** the final fix wave closed all 16 items from the final review (first-render date, Google rate-limit back-off, demo script, a confirm before changing an agreed price, catalogue-checked chases, safer `confirm_plan`, low-confidence matches go to a person, currency-formatted cells, replies to the actual sender, invoices only after delivery, Paid status follows payment).

**Restyle 2026-12-17 (branch `restyle/brand-theme`):** the screens now use the Hollins & Marsh brand theme. It has a wordmark, Egyptian Blue for the brand, Stone Blue for surfaces, and scarlet only on primary buttons. Text meets WCAG AA, and no labels changed. See [screens.md](screens.md) and `docs/restyle-notes.md`.

**Needs the candidate:** Claude sign-in, Google Sheet setup, the live accuracy run, and recording the video. See [open-questions.md](open-questions.md).

## Sources

- [brief.md](brief.md)
- [../brief/task-brief.pdf](../brief/task-brief.pdf)
- [../brief/client-answers.md](../brief/client-answers.md)

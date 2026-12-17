# Log

Append-only. Never edit or delete past entries. Newest at the bottom.
Each entry starts with `## [YYYY-MM-DD] <type> | <title>`, where type is one of: ingest, query, lint, task, decision.
To see the last five entries: `grep "^## \[" docs/wiki/log.md | tail -5`

## [2026-12-16] task | Wiki created

Seeded from the task brief PDF, the hiring team's answers, and the planning conversation with the candidate. Created index, overview, brief, decisions, open-questions and this log. Added the "Project wiki" rules to `CLAUDE.md`.

## [2026-12-16] ingest | Task brief and client answers

Summarised in [brief.md](brief.md). No conflicts with earlier notes (there were none).

## [2026-12-16] decision | Design written

Design spec written at `docs/superpowers/specs/2026-12-16-hollins-marsh-ops-design.md`. Approach A (Streamlit on top of the Sheet) chosen. Open questions on size, framework, model and message ingestion settled; see decisions.md. Sent to a reviewer agent for a builder check.

## [2026-12-16] decision | Design review answered

A reviewer agent raised four gaps: where quote totals come from, whether approvals can create records, concurrent Sheet edits, and eval data leakage. All four settled as lead-agent calls and written into the design spec; see decisions.md.

## [2026-12-16] task | Build plan, storyboard and journal

Build plan written (`docs/superpowers/plans/2026-12-16-order-desk.md`, 16 tasks, subagent-driven). The candidate asked for a scribe agent documenting every step and a storyboard for agents to communicate: added `docs/board.md` and `docs/journal/` (scribe back-filled steps 01-07). Verified anthropic SDK 2.22 `beta.messages.parse` supports `output_format`, `output_config`, `betas`, `fallbacks`.

## [2026-12-17] task | Build complete: wiki updated after tasks 1–16 and final review

Added 14 build decisions to decisions.md, rewrote overview.md (paths and current state), replaced open-questions.md, and added five system pages: store-and-sheet, ai-reading, rules-and-money, screens, delivery-planning. The final fix wave was still running when this was written.

## [2026-12-17] task | Final fix wave complete
All 16 final-review items fixed (950da71..5da5bed); 518 tests pass; scoped re-review clean. API changes: `pipeline.set_status` removed; `item_sort_key` moved to `orderdesk/schema.py`; `confirm_plan` appends rows and refuses a week that already has them; `calculate_and_save_quote` takes `expected_total`; `draft_chase` takes `reply_to`. Parked gaps listed in open-questions.md.

## [2026-12-17] task | Brand restyle

All six screens were restyled on branch `restyle/brand-theme`: a Hollins & Marsh wordmark, Source Serif 4 headings with Inter body text, and Egyptian Blue, Stone Blue and scarlet. Scarlet is for primary buttons only. Bordered cards and coloured status and trust badges were added. Today's number cards reflow and are no longer cut off. Every text colour was checked to WCAG AA, and the faint captions were fixed by deepening the text colour. No labels changed. Two Inbox tests changed from "green" to "blue" chips. 518 tests pass. The decision was added to decisions.md, screens.md was updated, and the full notes are in `docs/restyle-notes.md`.


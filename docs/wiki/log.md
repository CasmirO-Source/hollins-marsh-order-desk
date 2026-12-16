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

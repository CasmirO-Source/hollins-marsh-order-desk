# Hollins & Marsh ops tool

A take-home task for a junior developer role (Minimal Viable Launch): help Hollins & Marsh, a UK maker of made-to-measure bathroom furniture, grow without growing the team. Python app, the company's Google Sheet as the database, Claude for reading customer messages. Due end of Friday 18 December 2026.

## Working rules

- The candidate must present and explain this code on camera. Keep code simple, readable and commented where the "why" isn't obvious. No clever tricks.
- Trust rule for the product: AI reads and drafts; fixed rules do anything involving money or quantities; a person approves before anything is written to the Sheet.
- Never commit secrets. The Claude API key and Google service-account file live in `.env` / a git-ignored file that the candidate fills in.

## Storyboard and build journal

- `docs/board.md` is the storyboard: how agents talk to each other. Every agent reads it before starting a task and appends a post when it finishes, gets stuck or has a question. Never edit someone else's post.
- `docs/journal/` is the build journal, kept by the scribe agent: one entry per step saying what was done, why, what was rejected, and a line the candidate can say on camera. It is the candidate's reference for explaining the work. Other agents don't write there; they give the scribe good "why" notes on the board.

## Project wiki

`docs/wiki/` is your long-term memory for this project, following Karpathy's LLM Wiki pattern. You write and maintain it. People read it. The `llm-wiki` skill has the full workflow.

- **Start of a task:** read `docs/wiki/index.md`, then open the pages relevant to the task. Check `open-questions.md` and `decisions.md` before re-deciding anything.
- **End of a task** that changed code, structure or a decision:
  - Update the affected pages, and `overview.md` if the current state changed.
  - Add the decision to `decisions.md` with its date and reason.
  - Append one entry to `log.md`.
  - Add any new page to `index.md`.
- **Log entries** start with `## [YYYY-MM-DD] <type> | <title>`, where type is ingest, query, lint, task or decision. `log.md` is append-only.
- **Sources are read-only:** the task brief (`docs/brief/task-brief.pdf`), the hiring team's answers (`docs/brief/client-answers.md`), design specs and plans under `docs/superpowers/`, and the code. The wiki summarises and links to them, and never copies or changes them.
- **Good answers get filed:** when the human asks a question whose answer will matter later, save the answer as a wiki page.
- **Lint when asked** (or about every ten log entries):
  - Look for contradictions between pages and claims that newer sources have superseded.
  - Look for orphan pages (no links pointing to them) and missing links between pages.
  - Fix what you can, and list the rest in `open-questions.md`.
- Never put secrets, credentials or personal data in the wiki.

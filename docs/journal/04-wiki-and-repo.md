# 04. Setting up the project wiki and repo

Date: 2026-12-16

## What happened

The lead agent set up a project wiki in `docs/wiki/`, following Andrej Karpathy's "LLM Wiki" pattern, as its long-term memory. It holds an index, an overview, a summary of the brief, a list of decisions (each with a date and reason), open questions, and an append-only log. The task brief PDF and the hiring team's answers were copied into `docs/brief/` as read-only sources. A `CLAUDE.md` file was written with the project's working rules, a `.gitignore` was added so secrets (the `.env` file and the Google service-account key) can never be committed, and a git repository was created.

## Why

An AI agent forgets everything between conversations, and sub-agents start with no context at all. The wiki fixes that: any agent can read `index.md` first, then check `decisions.md` and `open-questions.md` before re-deciding something. It is also readable by people, so you can see the reasoning too. Keeping the brief as an untouched source means the wiki summarises it without ever changing the original. Git gives a history of every change. The `.gitignore` matters because you'll be sharing the whole project folder via Google Drive.

## Options we didn't take, and why

- **Rely on chat history only.** It gets lost or too long, and sub-agents can't see it.
- **One big notes file.** Hard to keep tidy; the wiki splits notes into small pages with an index.
- **Paste the brief into the wiki.** The rule is that sources stay read-only and the wiki links to them, so nothing drifts from what the hiring team actually wrote.

## Tools and skills used

- Claude Code
- llm-wiki skill
- git

## Files produced

- `CLAUDE.md`, `.gitignore`
- `docs/wiki/index.md`, `overview.md`, `brief.md`, `decisions.md`, `open-questions.md`, `log.md`
- `docs/brief/task-brief.pdf`, `docs/brief/client-answers.md`

## Say it on camera

"AI agents forget things between sessions, so I gave the lead agent a small wiki as its memory: every decision is written down with the date and the reason. That way any helper agent can catch up in a minute, and so can I."

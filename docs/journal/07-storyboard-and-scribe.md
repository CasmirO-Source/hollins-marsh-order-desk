# 07. Adding the storyboard and the scribe

Date: 2026-12-16

## What happened

You asked for two things: an agent that documents every step and why it was done, and a board the agents can use to talk to each other. The lead agent created the storyboard, `docs/board.md`, with a fixed post format (what I did, files touched, decisions and why, notes for the next agent, questions for the lead) and four roles: lead, implementer, reviewer and scribe. It added rules to `CLAUDE.md` so every agent reads the board before starting and posts when it finishes or gets stuck. The scribe (the agent writing this) was then started to create this build journal and back-fill steps 01 to 07.

## Why

- **The journal:** you have to explain the whole build on camera. A plain-English record of each step, the reasoning and the roads not taken is much easier to work from than chat logs or code. It also acts as shared context the lead can refer back to.
- **The storyboard:** sub-agents start fresh and can't see each other's conversations. A single shared page lets one agent hand over to the next ("here's the interface I built, watch out for this"), and lets them ask the lead questions without bothering you. Only the lead asks you, and only at a real crossroads.
- **Separate from the wiki:** the wiki holds settled facts and decisions; the board is the day-to-day conversation; the journal is the story for you.

## Options we didn't take, and why

- **Have every agent write its own journal notes.** Styles would clash and entries would overlap; one scribe keeps it consistent. Other agents give the scribe good "why" notes on the board instead.
- **Use the wiki log for agent chatter.** The log is for the lead's long-term memory and would get cluttered.

## Tools and skills used

- Claude Code
- A scribe sub-agent

## Files produced

- `docs/board.md`
- Updated `CLAUDE.md` ("Storyboard and build journal" section)
- `docs/journal/` (this journal, glossary and video notes)

## Say it on camera

"I set it up like a small team: a lead agent that plans, builders, a reviewer, and a scribe that writes down every step and why. They talk through a shared board, so I only got pulled in when there was a real decision to make."

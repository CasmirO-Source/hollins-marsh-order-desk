# 02. Brainstorming and the candidate's direction

Date: 2026-12-16

## What happened

The brainstorming skill started, and you set the direction. You wanted every one of Sam's problems addressed, not just one, with as much automation as possible and the time spent hunting for information cut right down (Sam said finding one order can mean reading 80 emails). You asked for the tool to be built around the Google Sheet, because the team is used to it and nervous about leaving it. You also set how the work itself should run: one lead "brain" agent that plans using an LLM wiki and hands tasks to sub-agents, with you only pulled in at real crossroads.

## Why

- **All of Sam's problems:** his email lists seven (scattered messages, no quick order status, the creaking Sheet, delivery planning, hand-written job cards and invoices, separate commissions, and trust in AI). Fixing one would leave most of his day unchanged. Depth varies: message reading and order status get the most work.
- **Built around the Sheet:** Sam's email says the team is nervous about leaving it. Forcing a new system on them would make the tool less likely to be used.
- **Lead agent plus sub-agents:** it splits a big job into small, checkable tasks, and the wiki gives every agent the same memory of what has been decided.
- **You only at crossroads:** with two and a half days, your time is best spent on the decisions that shape the video, not on every small call.

## Options we didn't take, and why

- **Pick one problem and go deep.** Simpler, but Sam asked how to double the business without doubling the team, and that needs the whole order journey covered.
- **Replace the Sheet with a new system.** Goes against what the team told Sam they want.
- **One agent doing everything.** Harder to check, and it loses track of decisions over a long build.

## Tools and skills used

- Claude Code
- superpowers:brainstorming skill

## Files produced

- None directly. The direction was later written into `docs/wiki/decisions.md` and the design spec.

## Say it on camera

"Sam listed seven problems, and I didn't want to fix one and leave him with six, so I covered all of them, going deepest on reading messages and finding orders fast. I kept the Google Sheet at the centre because his team trusts it and didn't want to leave it."

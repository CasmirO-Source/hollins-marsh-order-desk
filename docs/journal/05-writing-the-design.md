# 05. Writing the design

Date: 2026-12-16

## What happened

The lead agent wrote the design spec for **Order Desk**: a Python app that sits on top of Sam's Google Sheet. Its core idea is the **trust rule**: AI reads and drafts, fixed rules do the maths and check the facts, and a person approves before anything is written to the Sheet or sent to a customer. Every AI suggestion shows the customer's exact words it came from. The spec also sets **depth tiers** (Tier 1: inbox, approvals, chase drafts, order page, evaluation; Tier 2: paperwork, commissions, deliveries; Tier 3: video ideas only), the Sheet's tabs, and business-size assumptions. The claude-api skill was used to check the current Claude model (`claude-opus-5-5`) and SDK.

## Why

- **Trust rule:** Sam doesn't want "a lazy button that makes mistakes". Keeping money and quantities away from the AI, and showing the source quote, is what makes the team able to trust it.
- **Streamlit on the Sheet:** all Python, quick to build, easy to explain, and the team keeps its Sheet.
- **Tiers:** two and a half days isn't enough to polish everything; if time runs short, Tier 2 polish goes first, never Tier 1.
- **Assumptions** (12 staff, about 20 orders a week aiming for 40, 3 vans, 6 partners): the hiring team left size open on purpose and asked you to state them.
- **Checking the model:** model names and SDK methods change, so they were checked rather than guessed.

## Options we didn't take, and why

- **Google Apps Script add-on inside the Sheet:** JavaScript, hard to test, awkward for PDFs and route planning.
- **Move to a database or CRM:** cleaner long-term, but the team is nervous about leaving the Sheet. Mentioned as "later, if ever".
- **A fully automatic agent that replies to customers:** breaks the trust rule.
- **Live Gmail/WhatsApp/Instagram connections this week:** messages land in an `Inbox` tab instead; the video explains how real channels would feed it.

## Tools and skills used

- Claude Code
- superpowers:brainstorming skill (comparing approaches)
- claude-api skill

## Files produced

- `docs/superpowers/specs/2026-12-16-hollins-marsh-ops-design.md`
- Updates to `docs/wiki/decisions.md` and `docs/wiki/log.md`

## Say it on camera

"The one rule I built everything around is: the AI reads and drafts, fixed rules do the maths, and a person approves. So the AI never sets a price or sends a message on its own, and every suggestion shows the customer's own words it came from."

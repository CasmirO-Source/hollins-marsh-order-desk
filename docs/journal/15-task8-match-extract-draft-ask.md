# 15. Task 8: matching messages to orders, reading decisions, drafting chases, answering questions

Date: 2026-12-17

## What happened

An implementer agent built the four AI features on top of the Claude link from Task 7, test-first. There were 41 new tests, all using the fake Claude.

- **Matching** works out which order a message is about. If the sender is a known customer with one open order, plain code matches it straight away. Only unclear cases go to Claude, and Claude can only pick from a short list of orders we hand it.
- **Extraction** reads the decisions out of a message (a colour, a width, a change of mind), each with the customer's exact words.
- **Chase drafts** write a message in the company voice asking only for what's still missing, offering only real catalogue options.
- **Ask about this order** answers a staff question using only that order's data, and cites the messages it used.

## Why

- **Matching is the "80 emails to find one order" fix.** Most messages come from a known customer with one open order, so code settles them for free, instantly and with certainty. Phone numbers written differently ("+44 7700 900123" and "07700900123") are put in a standard form so they still match.
- **Claude can't invent an order.** If it names an order outside the list, or one with no ID, the answer is downgraded to "unsure" and a person picks. Claude's customer ID is checked the same way, so a new phone number can never be linked to the wrong person.
- **Drafts get only what they need:** the customer's name, the missing details and the matching catalogue options, not their email or phone. A person edits every draft before sending.
- **Ask keeps only real citations:** any message ID Claude cites that it wasn't given is dropped.
- **Earlier messages are background only:** they help spot a change of mind, but quotes must come from the new message.

## Options we didn't take, and why

- **Send every message to Claude:** slower, costs money, and less certain than a simple rule for the easy cases.
- **Trust Claude's order and customer IDs:** it can make them up.
- **Cut drafts to a word limit automatically:** a chopped message reads worse than a long one, and a person edits it anyway.

## Tools and skills used

- Claude Code
- An implementer sub-agent and a reviewer sub-agent
- superpowers:test-driven-development skill
- pytest with the fake Claude client

## Files produced

- `orderdesk/ai/match.py`, `extract.py`, `draft.py`, `ask.py` (and an update to `prompts.py`)
- `tests/ai/conftest.py`, `test_match.py`, `test_extract.py`, `test_draft.py`, `test_ask.py`

## Say it on camera

"The code does the easy 80% for free. Claude only sees the messages a rule can't settle, and even then it can only choose from orders I give it, so it can't invent one."

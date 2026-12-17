# 21. Task 12: the Today and Inbox screens

Date: 2026-12-17

## What happened

An implementer agent built the first two Streamlit screens, test-first, using Streamlit's own test tool (31 app tests).

- **Today** is the morning view: what needs attention, what's waiting for approval, which orders are waiting on customers (and for how long), and the key numbers.
- **Inbox & approvals** is where Claude's reading of each new message is approved, edited or rejected. Each suggestion shows the customer's own words, highlighted, with labelled checks: "Claude is sure", "Passes the catalogue check", "Customer's words not found". The labels are green, orange or red, but always use words, not just colour.

Nothing is written to the Sheet until someone clicks. Problems such as "changed in the Sheet" or "not in the catalogue" appear next to the button as a plain message, never as a crash.

## Why

- **The trust rule on screen:** a person can see exactly why the AI thinks the spec changed before approving it.
- **Review story 1:** an urgent complaint that changed no order details had nothing to approve, so it was invisible on both screens. Those are exactly the messages Sam most needs to see. Every urgent message from the last week now always appears, and tests check this with real pipeline output.
- **Review story 2: customer text is a security boundary.** Messages are shown exactly as written. No web code runs, and no formatting codes are applied. A message containing a script, or a hidden link that would load an image, shows up as harmless text, and tests prove it.
- **A claim that got checked:** the implementer said the pipeline never marked messages urgent. The reviewer read the code, found it did (since Task 9), and the implementer posted a correction on the board. Claims get checked against the code, not taken on trust.

## Options we didn't take, and why

- **Show only urgent messages that have suggestions:** this hid exactly the complaints that matter.
- **Show messages through Markdown formatting:** a customer's "$5 and $6" turned into maths, and an image link could load a picture from the internet.
- **"Needs attention" based on the last two days:** it would show nothing if the demo runs a day after the seed date.

## Tools and skills used

- Claude Code
- An implementer sub-agent and a reviewer sub-agent
- superpowers:test-driven-development skill
- Streamlit (and its AppTest testing tool), pytest

## Files produced

- `app/common.py`, `app/Today.py`, `app/pages/1_Inbox.py`, `.streamlit/config.toml`
- `tests/app/conftest.py`, `test_today.py`, `test_inbox.py`

## Say it on camera

"Every suggestion shows the customer's actual words next to it, so you can see exactly why the AI thinks the spec changed before you approve it."

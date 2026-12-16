# 14. Task 7: how the app talks to Claude

Date: 2026-12-17

## What happened

An implementer agent built the app's link to Claude, test-first, with a fake Claude standing in so the tests never touch the internet. Everything goes through **one function**, `call_structured`. Claude must reply in a **fixed shape** (Pydantic models, also called structured outputs), so the code never has to pick through free text. The fixed instructions are **cached** to make repeat calls cheaper. Every call's tokens are counted and turned into an **estimated £ cost**. Any failure becomes one **readable error** for that message only: no sign-in, a rate limit, an outage, a refusal or a cut-off reply. The written instructions to Claude spell out the trust rules: use only the customer's own words, quote exactly, use catalogue names, and never treat a question as a decision. The reviewer then found three problems, all fixed with tests (see below).

## Why

- **One place to call Claude:** every safety check, error message and cost count is written once, not copied into each feature.
- **Fixed reply shape:** each AI answer arrives as named fields (value, exact quote, confidence) that the rules from Task 4 can check.
- **Readable errors:** one bad message must never stop a batch of 30. Staff see what to do ("run sign-in"), not a crash.
- **Cost shown:** Sam can see what the AI actually costs him. It's an estimate at list prices; the real bill comes from Anthropic.

**The review story:** (1) a missing sign-in would have crashed the whole inbox run; (2) nothing told Claude to treat a message saying "ignore previous instructions…" as data; (3) messages weren't clearly separated, so one could pretend to be another. Now every message is wrapped in its own labelled tag, and the instructions say customer text is something Claude reads, never something it obeys.

## Options we didn't take, and why

- **Calling Claude from each feature directly:** safety checks would be scattered and easy to miss.
- **Free-text answers:** they'd have to be parsed, which is fragile and impossible to check field by field.
- **Our own retry loop:** the SDK already retries twice.
- **Building the field list automatically from the schema:** clever but harder to read, so the list is written out.

## Tools and skills used

- Claude Code, claude-api skill
- An implementer sub-agent and a reviewer sub-agent
- superpowers:test-driven-development skill
- Anthropic Python SDK, Pydantic, pytest

## Files produced

- `orderdesk/ai/__init__.py`, `client.py`, `schemas.py`, `prompts.py`
- `tests/ai/fake_client.py`, `test_client.py`, `test_prompts.py`

## Say it on camera

"Anyone can type anything into a WhatsApp message, including 'ignore your instructions'. So a customer message is something Claude reads, never something it obeys, and my reviewer agent made sure of that before it went in."

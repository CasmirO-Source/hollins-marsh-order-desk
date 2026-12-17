# 18. Task 9: the inbox pipeline, the heart of the product

Date: 2026-12-17

## What happened

An implementer agent built the pipeline that joins everything up, test-first. It now has 53 tests of its own and 341 across the whole suite. For each new message:

1. the message is **matched** to an order;
2. Claude **reads out the decisions**;
3. the rules **check** every value against the catalogue and check that the quoted words really appear in the message;
4. the results are saved as **pending suggestions**, plus a chase draft if details are still missing.

Nothing touches an order until a person clicks **Approve**. Approve checks the value again, and refuses if someone has changed that cell in the Sheet since the suggestion was made. It records who approved what, and when, in an **audit trail** (the SpecChanges tab). Other kinds of suggestion go through the same approve-first path: a new customer, a new item, "this isn't an order" and "which order is this?". **"Approve all safe ones"** approves only suggestions that are high confidence, in the catalogue and backed by a real quote. Complaints and deadlines are flagged **URGENT** for the Today page.

## Why

- **This is the trust rule in code.** AI reads and drafts, rules check, a person approves. Approve is the only code that writes AI-found data into the Sheet.
- **One failed message never stops the batch.** It's marked as an error with a readable note and can simply be run again. Nothing is half-saved.
- **Values are re-checked at approval:** an off-catalogue colour can only be rejected or corrected, because a name that isn't in the catalogue would break the quote later.
- **The draft never asks for what the customer just told us:** details already waiting for approval are left out.

**The review story:** the reviewer found two ways duplicates could happen. First, a retry after a Sheet hiccup could save the same suggestions twice. Second, two messages from the same new customer could create two customer records. Both are now blocked, with tests.

## Options we didn't take, and why

- **Write high-confidence AI findings straight to the order:** breaks the trust rule. Even "approve all safe ones" needs a person's click.
- **Let a person approve an off-catalogue value as it stands:** it would break pricing later.
- **Change order statuses automatically:** the app only suggests the next status.

## Tools and skills used

- Claude Code
- An implementer sub-agent and a reviewer sub-agent
- superpowers:test-driven-development skill
- pytest with the fake Claude and the local workbook

## Files produced

- `orderdesk/pipeline.py`
- `tests/test_pipeline.py`

## Say it on camera

"Claude never writes to the Sheet. It fills an in-tray, and a person empties it. Every approval is logged with who, what and when, so you can always see where a detail came from."

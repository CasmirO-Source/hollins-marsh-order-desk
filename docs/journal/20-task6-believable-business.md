# 20. Task 6: inventing a believable business

Date: 2026-12-17

## What happened

An implementer agent wrote the demo data, test-first. One command fills every tab of the Sheet (or the local Excel copy) with:

- 60 customers;
- 6 trade partners (designers, a showroom, builders);
- 80 orders at every stage, from enquiry to paid;
- old message histories across email, WhatsApp, Instagram and staff phone notes;
- an audit row for every confirmed detail, citing the sentence that decided it;
- invoices, vans, drivers and postcode areas.

There are two more pieces. A **live inbox** of 30 hand-written new messages is there to process on camera. A separate **24-case answer key** is for the accuracy test (entry 19). The 15 customers and 20 orders the live messages talk about are written by hand. The rest is generated from a **fixed random seed**, so every run gives the same demo.

## Why

- **The hiring team said to invent it**, and deciding what data the team needs is part of the task.
- **Safe by design:**
  - every phone number is in the range Ofcom reserves for TV and drama;
  - every email address uses a reserved "example" domain;
  - real brands were swapped for made-up ones. The exception is Farrow & Ball Stiffkey Blue, which the brief itself mentions.
- **Prices come from the real rules,** so the Sheet and the app agree to the penny. There are two deliberate traps: HM-1015 and HM-1016 are £40 above what the rules calculate, so the invoice check catches them on camera.
- **A ruling during the task:** the details an item needs depend on the product. A mirror cabinet doesn't need a basin, taps, waste or stone top, so the app never chases a customer for something that doesn't apply.

**The review story:** the reviewer read the old threads the way a customer would. One said "the fitters were brilliant" before the furniture had been delivered. Another said "deposit paid" before the design was decided. Each thread now runs in stages: design decisions, quote, deposit, making, delivery, invoice. Tests check the order, and a one-off check across 40 different random seeds found no problems.

## Options we didn't take, and why

- **Download ready-made dummy data:** generic data wouldn't know about vanity widths, stone tops or a live inbox that refers to these exact customers, and the brief makes choosing the data part of the job.
- **Everything random:** the live messages would point at nobody.
- **Everything hand-written:** 80 orders is too much to write, and nobody reads the filler.

## Tools and skills used

- Claude Code
- An implementer sub-agent and a reviewer sub-agent
- superpowers:test-driven-development skill
- pytest

## Files produced

- `orderdesk/seed/reference.py`, `cast.py`, `filler.py`, `messages.py`, `generate.py`, `__main__.py`
- `data/fixtures/live_inbox.jsonl`, `data/golden/cases.jsonl`
- `tests/seed/`

## Say it on camera

"The data is invented, but I made it behave like a real business, right down to the order a conversation happens in, because the AI is only as believable as what it reads."

## Correction (2026-12-17)

Order values: on the current seed, across the 52 orders that have a quote, the median order is about £3,760 and the mean about £4,450 (figures calculated in Task 16). That fits the design's assumption of "about £3,800 a job". An earlier note in `video-notes.md` gave £4,000 (median) and £4,900 (mean); those came from the Task 6 board post, which was based on an older seed, and have been corrected there.

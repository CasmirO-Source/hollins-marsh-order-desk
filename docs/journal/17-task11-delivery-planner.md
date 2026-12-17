# 17. Task 11: the delivery planner

Date: 2026-12-17

## What happened

An implementer agent built the weekly delivery planner, test-first (26 planner tests). It takes the orders ready for a chosen week. For each order it works out the **space** needed (width × depth × height, plus 30% for packaging) and the **weight** (the cabinet, the stone top and the basin, all from the catalogue). It then groups orders by area and fills the vans day by day:

- each van's space and payload limits are respected;
- any single item over 75 kg goes only on the tail-lift Luton;
- drivers only work their own days, in vans they're allowed to drive;
- stops are ordered nearest-first from the workshop, with estimated arrival times;
- it warns about two-person lifts and vans over 90% full.

Sam can move an order to another van. If that goes over capacity, he gets a warning, not an error, because the call is his. Confirming writes the Deliveries tab and marks the orders "Delivery booked".

## Why

Planning deliveries takes Sam hours a week. These are the rules a good office manager already uses, written down, so a plan takes seconds and Sam can follow every step. Confirming re-checks each order's status first, so an order someone changed in the Sheet meanwhile is skipped and reported, never overwritten.

**What review and testing caught:**
1. Under the first driver rule, the only tail-lift van never got a driver, so the heavy stone-top order could never be delivered. The implementer flagged it; now the tail-lift van gets a driver first.
2. An area's orders now stay together on one van.
3. A misspelt product counted as weighing nothing, so a heavy unit could have gone on a van with no lift. Now it's refused, with the reason shown.
4. Day names typed in lower case in the Sheet now work.

## Options we didn't take, and why

- **A route-optimisation library or maps service:** overkill for 10 to 15 drops a week, hard to explain, and it needs outside services.
- **Over capacity as a hard error:** Sam knows things the rules don't (a small item, a second pair of hands), so he gets the final say.
- **Re-reading the Sheet on every move:** slow, and the plan could disagree with itself.

## Tools and skills used

- Claude Code
- An implementer sub-agent and a reviewer sub-agent
- superpowers:test-driven-development skill
- pytest

## Files produced

- `orderdesk/delivery/__init__.py`, `orderdesk/delivery/planner.py`
- `tests/delivery/test_planner.py`

## Say it on camera

"This isn't clever route optimisation. It's the rules a good office manager already uses, written down, so the plan takes seconds instead of hours, and Sam still has the final say."

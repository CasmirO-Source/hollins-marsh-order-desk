# 23. Task 13: the Orders page

Date: 2026-12-17

## What happened

An implementer agent built the Orders page, test-first: 38 page tests, 471 across the whole suite. You search by name, order number, postcode or phone, then open one order and see:

- its status and items, each detail marked ✓ confirmed, ⏳ waiting for approval or ✗ missing;
- **"Still needed from the customer"**, the design decisions not yet made (a mirror cabinet isn't asked for a basin or taps);
- **the quote**, worked out by the fixed pricing rules, with a warning if the Sheet's saved total no longer matches;
- a **"Draft a new chase"** button for the missing details, replying on the channel the customer last used;
- **"Ask about this order"**, where Claude answers only from that order's messages and says so when the answer isn't there;
- a **timeline** of every message and approved change.

## Why

- **This is the "80 emails" page.** Everything about one order is on one screen, instead of spread across inboxes.
- **Every save checks the Sheet first.** The page remembers what was on screen when you clicked, and the Sheet refuses the write if a colleague changed it meanwhile: "This order changed in the Sheet since you opened it." The status save deliberately skips the shared status helper, because that helper doesn't do this check yet.
- **Customer text shown exactly as typed,** never as formatting or web code, the same rule as entry 21. A test feeds tricky text through every panel.

**A bug found by clicking through the real app:** the tests passed, but in the browser, picking a search result lost the chosen order on the very next click. Search results are now buttons that keep the order number in the address bar.

**A review judgement:** "Calculate quote" can re-save a delivered order's total. The reviewer checked the design, which names "recalculate" as one of two fixes for a mismatch. The invoice is always built from the rules anyway, so this was judged acceptable. The final pass will add a confirm step so it can't happen by accident on camera.

## Options we didn't take, and why

- **Plain buttons that check the Sheet when clicked:** the page re-reads the Sheet first, so the check would compare the Sheet with itself and never catch anything.
- **Page links for search results:** they lost the order on the next click.
- **Listing details waiting for approval as "still needed":** the customer has already told us those.

## Tools and skills used

- Claude Code
- An implementer sub-agent and a reviewer sub-agent
- superpowers:test-driven-development skill
- Streamlit and AppTest, pytest, plus a manual click-through in the browser

## Files produced

- `app/pages/2_Orders.py`, additions to `app/common.py`
- `tests/app/test_orders.py`

## Say it on camera

"Before anything is saved, the app checks the Sheet still says what you were looking at. If a colleague changed it, it stops and tells you."

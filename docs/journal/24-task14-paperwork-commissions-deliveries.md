# 24. Task 14: Paperwork, Commissions and Deliveries

Date: 2026-12-17

## What happened

An implementer agent built the three back-office pages, test-first. There are now 43 tests on these pages and 479 across the whole suite.

- **Paperwork:** job cards, quotes and invoices as PDFs, so they're no longer written by hand. The invoice check catches HM-1015 and HM-1016, which are £40 out. It explains calmly which order it is, both totals, the gap and what to do, and ends "Nothing has been written". Ticking an invoice as paid and clicking save records the payment date.
- **Commissions:** a monthly statement for each partner, worked out by the fixed rules and downloadable as a CSV file. This replaces the separate spreadsheet.
- **Deliveries:** one click plans the week across vans and drivers, grouping orders by area and putting heavy items on the van with the tail-lift. Orders can be moved by hand before confirming. Any order that can't be booked is named with the reason, never dropped silently.

## Why

- **Each page is one of Sam's named problems:** hand-written invoices and job cards, commissions done separately, and hours of delivery planning.
- **Nothing is written when a page opens,** only when someone clicks. Saving "paid" checks the Sheet still shows what the person saw, so a colleague marking the same invoice paid at the same moment isn't overwritten.
- **Confirming is switched off for a week that already has bookings.** Confirming again would replace the whole week and silently drop the earlier bookings. For now the page explains why and says to edit the Deliveries tab; it will be fixed properly later.

**The review story:** the invoice button worked on orders that hadn't been delivered. One click would have marked HM-1017 "Invoiced", which would quietly have taken it off the delivery plan. Now invoices can only be made once an order is delivered (or already has an invoice to re-print). A test proves it, and the rule is checked again when the button is clicked, not just by greying it out. The reviewer also made sure more text from the Sheet is shown plainly. A van or partner name typed with `*` or brackets now appears exactly as written, not as bold text or a link.

## Options we didn't take, and why

- **An invoice as a direct download:** the invoice would be created every time the page loaded.
- **Saving a "paid" tick straight away:** too easy to change by accident, so ticks are saved with a button.
- **Only a warning before re-confirming a week:** too easy to click past.

## Tools and skills used

- Claude Code
- An implementer sub-agent and a reviewer sub-agent
- superpowers:test-driven-development skill
- Streamlit and AppTest, pytest

## Files produced

- `app/back_office.py`
- `app/pages/3_Paperwork.py`, `4_Commissions.py`, `5_Deliveries.py`
- `tests/app/test_paperwork_page.py`, `test_commissions_page.py`, `test_deliveries_page.py`

## Say it on camera

"Delivery planning used to take hours; now it's one click, and anything it can't fit, it tells you about by name."

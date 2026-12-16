# 13. Task 5: quotes, VAT and partner commissions

Date: 2026-12-17

## What happened

An implementer agent wrote the money rules, test-first. The app now **calculates each quote itself** from the catalogue: the product's price for its width band, plus paint, stone, basin, taps, waste and handles, then delivery and fitting, then any one-off **adjustment lines** (a discount or a bespoke extra) that each carry a reason. **VAT** is 20%, rounded once on the total. If someone has hand-edited a quote total in the Sheet so it differs from the app's figure by more than £1, the **invoice is blocked**, and both figures are shown for a person to sort out. **Commissions** are the partner's rate times the net value of their invoices paid in that month. The reviewer then caught that a misspelt product ("Vanty unit") was treated as "needs a bespoke price" when it should have been flagged as bad data. That was fixed, with a test.

## Why

- **Quotes calculated, not typed:** invoices are built from the same lines, so a quote and its invoice always match. That's Sam's hand-written invoices problem solved without trusting anyone's mental arithmetic.
- **Exact decimal maths:** ordinary computer numbers can drift by a fraction of a penny. Money uses exact decimals, and rounding is half-up.
- **Blocking, not guessing:** if the Sheet and the app disagree, a person decides, by adding an adjustment line or recalculating. The app never quietly picks one figure.
- **Commissions on paid invoices:** partners are paid on money actually received.
- **Loud errors for bad data:** a missing or misspelt option stops the quote with a clear message, rather than being priced at £0. If several details are missing, they're all listed at once as a to-do list.

## Options we didn't take, and why

- **Floating-point numbers:** pennies drift.
- **Python's built-in `round()`:** it rounds halves to the nearest even number, not up.
- **An AI-written total:** breaks the trust rule.

## Tools and skills used

- Claude Code
- An implementer sub-agent and a reviewer sub-agent
- superpowers:test-driven-development skill
- pytest

## Files produced

- `orderdesk/rules/pricing.py`, `orderdesk/rules/commissions.py`
- `tests/rules/test_pricing.py`, `tests/rules/test_commissions.py`

## Say it on camera

"No AI touches the money. Quotes, VAT, invoices and partner commissions are plain rules working from your price list, so the same order always comes out the same to the penny. If the Sheet and the app ever disagree, it stops and shows you both numbers."

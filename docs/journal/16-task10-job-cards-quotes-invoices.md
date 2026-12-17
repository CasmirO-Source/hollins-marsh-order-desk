# 16. Task 10: job cards, quotes and invoices as PDFs

Date: 2026-12-17

## What happened

An implementer agent built the paperwork, test-first (13 tests). The **job card** is for the workshop. It lists every measurement and finish with no prices, and shows a loud **NOT READY** banner if any decision is still missing. **Quotes and invoices** are printed straight from the pricing rules of Task 5, so every figure is calculated, never typed. Invoice numbers run `INV-2026-0001` onwards and restart each year. The reviewer then found two problems. First, re-printing an old invoice after the order had changed would quietly show figures different from the ones recorded; now the app refuses and asks a person to decide. Second, long customer notes ran off the page; now they wrap.

## Why

- **Job cards and invoices are one of Sam's named problems:** they're written by hand and take someone days. Now each is one click from data a person has already approved.
- **No prices on the job card:** the workshop only needs the spec, and the banner stops anyone starting work on an unfinished order.
- **Invoices always rebuilt from the rules and checked first:** an invoice is a legal document. If the Sheet's total and the app's total disagree, it stops rather than guessing (the £1 check from Task 5).
- **Re-printing is safe:** a second print reuses the stored invoice number and date, and won't push a paid order back to "Invoiced".
- **Odd characters cleaned:** the built-in PDF font can't draw emoji or some pasted quotes, so text is tidied first rather than letting one customer note crash the whole PDF.

## Options we didn't take, and why

- **Loading a full Unicode font:** more files to ship, not needed for the demo.
- **Silently re-printing with new figures:** two different versions of the same invoice number would be a real accounting problem.
- **Compressed PDFs:** they're tiny anyway, and uncompressed lets tests check the text (like "NOT READY") directly.

## Tools and skills used

- Claude Code
- An implementer sub-agent and a reviewer sub-agent
- superpowers:test-driven-development skill
- fpdf2 (Python PDF library), pytest

## Files produced

- `orderdesk/paperwork/__init__.py`, `pdf.py`, `job_card.py`, `invoice.py`
- `tests/paperwork/`

## Say it on camera

"An invoice is a legal document, so the app would rather stop and ask than print the wrong number. The workshop gets a job card with every measurement and no prices, and a big 'not ready' banner if anything's still missing."

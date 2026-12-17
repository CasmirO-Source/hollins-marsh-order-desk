# Rules and money

Fixed Python rules do everything involving money, sizes and quantities. No model is involved.

- **Catalogue and checks** (`rules/catalogue.py`, `spec.py`, `units.py`): products, paint colours and price bands; inches and centimetres become millimetres; out-of-range sizes are flagged; required fields depend on the product.
- **Pricing** (`rules/pricing.py`): builds a quote from items, adjustment lines and delivery; VAT is added here. A hand-typed total more than £1 from the calculated one blocks the invoice.
- **Commissions** (`rules/commissions.py`): each trade partner's percentage on paid invoices for a month.
- **Paperwork** (`paperwork/`): job card and invoice PDFs, built from the same quote lines so they always match; invoices only for delivered orders.

Decisions: [decisions.md](decisions.md). Journal: [12](../journal/12-task4-catalogue-and-fact-checks.md), [13](../journal/13-task5-quotes-vat-commissions.md), [16](../journal/16-task10-job-cards-quotes-invoices.md).

## Sources

- `orderdesk/rules/`, `orderdesk/paperwork/`
- `tests/rules/`, `tests/paperwork/`

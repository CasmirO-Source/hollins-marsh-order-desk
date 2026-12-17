# Screens

Streamlit app, started with `streamlit run app/Today.py`. Five screens plus a shared helper module.

- **Today** (`app/Today.py`): what needs a person this morning, including urgent messages from the last 7 days.
- **1 Inbox**: each message next to its suggestions, quotes highlighted, approve, edit or reject.
- **2 Orders**: search, one page per order with missing details, chase draft, quote, timeline and "Ask about this order".
- **3 Paperwork**: job cards and invoices as PDFs; mark invoices paid.
- **4 Commissions**: monthly partner statements.
- **5 Deliveries**: propose, adjust and confirm a week's van plan.

**Look:** this is the Hollins & Marsh brand theme.
- **Shared parts:** every page has the same wordmark (`app/assets/wordmark.svg`), the same header (`page_header`) and bordered cards.
- **Colour by meaning:** status badges are blue while the order is with us, amber while we wait on the customer, and gray when it's finished. Trust checks are badges with an icon as well as a colour.
- **Buttons:** scarlet is only on primary buttons.
- **Theme and CSS:** the theme is in `.streamlit/config.toml`; the only CSS is the small `BRAND_CSS` helper.
- **Full notes:** palette, contrast ratios and per-page changes are in `docs/restyle-notes.md`.

Customer text is always escaped before display. Shared helpers are in `app/common.py` and `app/back_office.py`.

Decisions: [decisions.md](decisions.md). Journal: [21](../journal/21-task12-today-and-inbox-screens.md), [23](../journal/23-task13-orders-page.md), [24](../journal/24-task14-paperwork-commissions-deliveries.md).

## Sources

- `app/Today.py`, `app/pages/`, `app/common.py`, `app/back_office.py`
- `tests/app/`, `README.md`
- `.streamlit/config.toml`, `docs/restyle-notes.md`

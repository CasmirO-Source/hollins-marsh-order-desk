# Restyle notes: Hollins & Marsh brand theme

Branch `restyle/brand-theme`, 17 December 2026. This was a visual change only. No label, button text, page name, metric name or behaviour changed.

## The three colours and their jobs

| Colour | Hex | Job |
|---|---|---|
| Egyptian Blue | `#1034A6` | The brand. It colours the wordmark, headings, the sidebar's page names, links and order links. It is also the "OK" colour for the "Claude is sure" and "Passes the catalogue check" badges and for statuses still with us, and the accent for toggles, ticks, focus rings and van-load bars. |
| Stone Blue | `#5B7186`, tint `#EEF2F6`, border `#D5DEE7` | The quiet colour: the sidebar background, card borders, table headers and finished-order badges (Delivered, Paid). |
| Scarlet | `#D21F3C` | Only means "click here". It colours the primary buttons only: Approve, Process new messages, Calculate quote, Invoice (PDF), Plan this week, Confirm plan, and Save when you edit a suggestion. |

The neutrals:
- **Background:** warm off-white `#FAFAF7`.
- **Cards:** white.
- **Text:** a near-black ink, `#0D1526` (see below for why it isn't `#1B1F24`).

**Errors** use a deep maroon, set through the theme's red family (`#8E1B2E`, with text `#7D1728` on `#F8E7EA`). The error box at the top of the Inbox is plainly a message and not a scarlet button.

**Warnings** use amber: badge text `#8A3F0A` on `#FBEFDF`. The orange family covers "Claude is fairly sure", "Awaiting customer", "Quoted" and "Invoiced". The yellow family is `#7A4E00` on `#FBF3DC` for the "two-person lift" note. Wrong values get a red badge, such as "Not in the catalogue".

### The call on Streamlit's one accent colour

The brief suggested making scarlet the theme's `primaryColor`. I tried it, and it painted much more than the buttons. The van-load progress bars, every "Paid" toggle on Paperwork, checkboxes, focus rings and spinners all turned scarlet. A van at 63% looked like an alarm. And scarlet stopped meaning "click here".

So the theme's `primaryColor` is Egyptian Blue. Scarlet primary buttons come from three short CSS rules in `BRAND_CSS` (`app/common.py`):
- `button[kind="primary"]` gets the scarlet background.
- A hover rule uses a darker `#B0172F`.
- Disabled buttons keep Streamlit's own grey.

If a future Streamlit renames that attribute, the primary buttons simply fall back to blue. They would still be clear primary buttons, and nothing would break.

## Contrast (WCAG AA needs 4.5:1 for normal text)

Calculated with the WCAG 2.x relative-luminance formula. Semi-transparent text is blended onto its background first.

| Text | On | Ratio |
|---|---|---|
| Body ink `#0D1526` | page `#FAFAF7` / card `#FFFFFF` / tint `#EEF2F6` | 17.43 / 18.22 / 16.20 |
| Captions (Streamlit draws them at 60% of the text colour) | page / card / tint | 4.69 / 4.76 / 4.62 |
| Egyptian Blue (headings, links) | page / card / tint | 9.73 / 10.18 / 9.04 |
| Sidebar pages not selected (blue at 80%) | sidebar `#EEF2F6` | 5.61 |
| White on scarlet button / on hover `#B0172F` | | 5.25 / 6.98 |
| Stone Blue `#5B7186` | page / card | 4.84 / 5.06 |
| "ORDER DESK" in the wordmark, `#435669` | sidebar | 6.73 |
| Badge text on its own background: blue / gray / orange / yellow / red / green | | 8.52 / 6.49 / 6.62 / 6.50 / 8.70 / 7.06 |

**Why the text colour is `#0D1526`, not `#1B1F24`.** Streamlit has no setting for caption colour; it shows captions at 60% opacity of the text colour. With `#1B1F24` the captions came out at 4.32:1, below AA. That's why customer names and dates looked faint. A slightly deeper ink brings every caption above 4.6:1. Customer names on Today are no longer captions at all: they're bold body text at 17:1 or better.

Stone Blue on its own tint is 4.497:1, just under the bar. So Stone Blue is never used for text on the tint. The gray badge text and "ORDER DESK" use the darker `#435669` instead.

Disabled buttons are paler on purpose. WCAG exempts inactive controls.

## Fonts

- **Headings:** Source Serif 4, at weight 600. It is a classic, crafted serif that fits a furniture maker and reads well on screen.
- **Body:** Inter, at weights 400 to 700. Both come from Google Fonts through the theme's font settings.
- **Wordmark:** Georgia. The wordmark is an inline SVG in `app/assets/wordmark.svg`, so it uses a font every Mac and PC already has and needs no web font. "ORDER DESK" sits beneath in small letter-spaced caps.

## What changed, page by page

**Everywhere** (`.streamlit/config.toml`, `app/common.py`):
- **Theme:** the colours, fonts, heading sizes, radius, borders, a tinted sidebar with blue page names, and table header colours. `toolbarMode = "viewer"` hides Streamlit's developer "Deploy" menu.
- **Wordmark and page header:** `st.logo` shows the "Hollins & Marsh / Order Desk" wordmark above the page list. Each page has its own Material icon. `page_header()` gives every page the same title and one-line subtitle.
- **Badges:** status badges are coloured by meaning. Blue means it's with us, amber means we're waiting on the customer, gray means finished. The trust checks are badges with an icon (tick, warning or cross) as well as a colour, so their meaning never rests on colour alone.
- **CSS:** `BRAND_CSS` holds four fixed CSS rules: scarlet primary buttons and their hover, plus blue headings and order links. The theme has no setting for heading or page-link colour. No customer or Sheet text ever goes into it.
- **Buttons:** the Refresh button has an icon.

**Today:**
- **Number cards:** the five numbers sit in a bordered grid. "Suggestions awaiting approval" is a tall card with its explanation and a "Review them" link. Each other card has a short caption, such as "Oldest: 26 days" or "5 invoices". The grid drops to two columns, then one, on a narrower window. Full labels and "£7,687.80" always fit; before, they were cut to "Suggestions awaitin…" and "£7,68…".
- **The three lists:** each entry is a compact card. The card shows the order link, the status badge, the customer's name in dark bold, and "Waiting N days" or the project name. Urgent messages show the sender, the reason, a red "Urgent" badge and "Open in the inbox".

**Inbox:**
- **Toolbar:** the toolbar sits in a bordered card. The toggle label wraps instead of being cut off.
- **Message:** the message itself sits in a bordered card.
- **Suggestion cards:** each suggestion is its own card with its trust badges. Approve (scarlet), Edit and Reject sit in one row with icons. The dividers are gone.

**Orders:**
- **Header card:** the order header is a card with the order number, its status badge, customer and project, and partner and week. The status changer sits on the right.
- **Panels:** "Still needed", the chase, the quote and "Ask" each sit in a bordered panel.
- **Timeline:** the timeline scrolls inside a fixed-height card when it is long.
- **Buttons:** the buttons have icons.

**Paperwork:**
- **Job card and invoice:** the picker and the actions sit in a card.
- **Invoice table:** the recent-invoices table sits in a card, its rows are centred, and the invoice-number column is wider.

**Commissions:**
- **Header row:** the month picker and the total sit side by side. The total is a bordered metric.
- **Accessible names:** both tables have accessible names (`alt=`).

**Deliveries:**
- **Header row:** the week picker and "Plan this week" sit side by side.
- **Cards:** the van cards have a van icon, and unplaced orders sit in cards.
- **Layout:** "Move order" has an icon, and the divider is gone. The load bars are blue now, not scarlet.

## Labels and tests

- **No visible labels changed.** That covers labels, button text, page names and metric names, and the demo script needed no edits.
- **Two Inbox tests changed:** they expected the "OK" check badges to be green, and they now expect blue. The brief asked for blue "OK" badges. `test_safe_suggestion_gets_three_green_chips` is now `..._three_blue_chips`, and the amber case expects `orange, orange, blue`.
- **The trust rules are untouched.** Customer and Sheet text still goes only through `plain()`, `highlight_quotes()` and `st.text`. There is no `unsafe_allow_html`, and nothing writes on load or on rerun.

**Test result:** `.venv/bin/python -m pytest -q` gives **518 passed**.

## Worth knowing

- The theme lives in `.streamlit/config.toml`, so any copy of the app running from this folder picks it up after a restart.
- Fonts load from Google Fonts. With no internet, the app falls back to the system sans-serif and serif.

# Video notes

The strongest points so far, mapped to the brief's three parts. Video is 10 minutes or less, camera on, presented as if to Sam. Updated after each step.

## 1. The idea: where you started, why, and what you made

- Started from Sam's own words: hours re-reading messages, and 80 emails just to find one order. (entries 02, 05)
- Covered all seven of his problems, deepest on reading messages and finding an order fast. (02, 05)
- Kept his team's Google Sheet as the database, because they trust it and are nervous about leaving it. (02, 03)
- The trust rule answers "no lazy button that makes mistakes": AI reads and drafts, fixed rules do the maths, a person approves, and every suggestion shows the customer's own words. (05)
- State the assumptions: 12 staff, about 20 orders a week aiming for 40, about £3,800 average order, 3 vans, 6 trade partners, London and the South East. (05) The demo data backs this up: across the 52 orders that have a quote, the median is about £3,760 and the mean about £4,450. (20)
  - *Correction (2026-12-17):* an earlier note here said the demo orders averaged about £4,000 (median) to £4,900 (mean) and suggested changing the line. Those figures were from the Task 6 board post, worked out on an older version of the seed. Task 16 recalculated them on the current seed, using only orders that have been quoted, and "about £3,800" holds.
- The app re-reads a cell before changing it, so it never overwrites a colleague's hand edit in the Sheet. (10)
- Orders keep short, readable IDs like HM-1043 that staff can say on the phone. (10)
- Shares the Sheet safely: only touches the cells it changes, copes with moved columns, and a customer's "=" can't become a formula. (11)
- Rules check the facts: every AI suggestion is checked against the catalogue and must quote the customer's real words; measurements are converted by code, and unclear ones go to a person. (12)
- Be open about limits: "120 wide" is read as cm by design; "250 deep" in mm gets flagged for a person. Safe, not perfect. (12)
- "No AI touches the money": quotes are calculated from the price list, invoices use the same lines so they always match, and commissions come from paid invoices. A hand-edited total that's off by more than £1 blocks the invoice and shows both figures. (13)
- "A customer message is something Claude reads, never something it obeys." The app also shows what the AI costs. (14)
- The "80 emails" fix: a known sender with one open order is matched by plain code, free and instant; Claude only sees the hard cases and can only pick from orders it's given. (15)
- Chase drafts ask only for what's missing, offering real catalogue options; "Ask about this order" answers from that order only and cites the messages. (15)
- Job cards with every measurement and no prices, plus a NOT READY banner; invoices printed from the pricing rules, never typed. (16)
- The heart of it: "Claude never writes to the Sheet. It fills an in-tray; a person empties it." Every approval is logged (who, what, when), urgent messages are flagged, and one bad message never stops the batch. (18)
- Proof, not promises: measured against 24 hand-labelled messages: right order picked, precision, recall, low confidence when wrong, off-catalogue values caught. **Numbers: to be added after the live run.** (19)
- Delivery planner: a week's van plan in seconds, using an office manager's rules (space, weight, tail-lift, drivers' days, nearest stop first). Sam can move orders and gets warnings, not errors. (17)
- Invented but believable data: 60 customers, 80 orders at every stage, message histories in four channels, a 30-message live inbox for the demo. Safe phone numbers and emails, no real brands except the one the brief names. (20)
- Two planted traps: HM-1015 and HM-1016 are £40 out, so the invoice check catches them on camera. (20)
- Today screen: what needs a person this morning. Inbox screen: each suggestion with the customer's own words highlighted and plain-word checks, approved with a click. (21)
- The "80 emails" answer on screen: one page per order with what's still needed, the quote, a chase draft, "Ask about this order" and a full timeline. Every save checks a colleague hasn't changed the Sheet first. (23)
- Back office: job cards, quotes and invoices as PDFs in a click; monthly commission statements as a CSV; the week's deliveries planned in one click, with anything that can't fit named. (24)
- What I made: Order Desk (fill in once built).

## 2. How you worked: tools, steps, choices

- Picked a method before coding: brainstorm, design, plan, build test-first, review. Started Wednesday, not Friday. (01)
- A lead AI agent with a wiki as its memory, handing tasks to sub-agents; I only stepped in at four crossroads. (02, 03, 04)
- Python because I can explain it; a live Claude key and a real Sheet so it's the real thing. (03)
- Rejected an Apps Script add-on and a move to a new database, and said why. (05)
- An independent reviewer agent found four gaps before any code was written. (06)
- A storyboard for agents to hand over, and a scribe keeping this journal. (07)
- 16 small tasks, each test-first; one agent builds, a separate agent reviews, like a developer and a code reviewer. Tests fake the AI so they're fast and free. (08)
- Checked the Claude SDK supported what the plan needed before writing it; worked on a git branch so the original stayed safe. (08)
- Review in action: the reviewer agent caught that a Sheet cell saying "nan" would crash the app; fixed, tested, re-checked. (09)
- One Store, two backends: Google Sheet for real, a local Excel copy for tests and as a demo fallback, so tests need no internet. (10)
- Small review notes weren't ignored: a weak test was scheduled for fixing in the next task. (10)
- Tests use a fake Google Sheet in memory. The builder flagged two risks itself, and the reviewer caught a bug that could have undone a colleague's edit; fixed with a test that proves it. (11)
- The reviewer caught that a typo ("Vanty unit") slipped through as "bespoke price" instead of being flagged as bad data. (13)
- One door to Claude: fixed-shape answers, cached instructions, a cost estimate, and readable errors so one bad message never stops the batch. (14)
- Best review story: the reviewer found a crash on missing sign-in, no defence against "ignore previous instructions", and messages that could impersonate each other. All fixed with tests. (14)
- "The code does the easy 80% for free; Claude only sees what a rule can't settle." (15)
- The reviewer caught that re-printing an old invoice could quietly show new figures. Now it refuses and asks: "an invoice is a legal document". (16)
- The reviewer found two ways duplicates could creep in (a retry saving suggestions twice, a second customer record for the same new person). Both are now blocked, with tests. (18)
- The reviewer stopped the eval report printing a meaningless "100%" when there was nothing to measure. Honest counts ("25 of 27") instead. (19)
- The reviewer read the fake message threads like a customer and caught "the fitters were brilliant" before delivery. Threads now run in the real order, checked by tests. (20)
- The reviewer found urgent complaints with nothing to approve were invisible, and that customer text could sneak in web code or formatting. Both fixed with tests. An agent's wrong claim was checked against the code and corrected on the board. (21)
- Testing showed the only tail-lift van never got a driver, so the heavy stone-top order could never ship. The driver rule was fixed. (17)
- Tests passed, but clicking through the real app found a bug (search lost the chosen order); fixed. Automated tests plus a human-style click-through. (23)
- The reviewer caught that the invoice button worked before delivery, which would have quietly pulled an order off the delivery plan. Now invoices wait for delivery, proved by a test. (24)
- The docs were tested on a fresh copy before being called "how to". The demo script was cut from about 9½ minutes of speech to about 7, and the mirror-cabinet example was added back: "timed against the clock, not my hopes". (22)

## 3. What you'd do next with Sam, given another week

- Connect real channels (Gmail, WhatsApp Business, Instagram) to feed the Inbox tab. (05)
- Use a real routing service with live traffic for the delivery planner, if the simple rules turn out not to be enough. (17)
- Later, if ever: move off the Sheet to a proper database, only if the team wants to. (05)
- After a trial, let changes that have proved safe approve themselves, and keep a person on the rest. (22)
- Send invoices to Xero; read the photos and drawings customers send. (22)
- First of all: spend a day with the team, watching how the Sheet is really used. (22)
- Before real use: Google sign-in for the company only, secure hosting, approvals tied to the signed-in person. (22)
- (The full list, in order, is in section 6 of `docs/demo-script.md`.)

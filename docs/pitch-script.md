# Pitch script: Order Desk for Hollins & Marsh

A sales-pitch version of the demo, in three parts: **the problem**, **the fix, one part at a time**, and **the payoff in numbers**. It ends with how I built it and what comes next, which the brief asks for. Target: under 9½ minutes.

**Written to be easy to say.** The lines avoid clusters of "s" and "z" sounds and tongue-twisters (for example "the team" rather than "staff", "notes" rather than "messages" where it reads naturally). Before recording, read it aloud once and swap any word that still trips you up. The meaning matters, not the exact words.

**No live AI on camera.** Claude isn't connected for this recording, so don't click "Process new messages", "Draft a new chase" or "Ask". Explain them instead; the lines below do that.

**Before each take:** reset the demo data. Stop the app with Ctrl+C in its terminal tab, then run:
`.venv/bin/python -m orderdesk.seed --store local --reset && .venv/bin/streamlit run app/Today.py`

**The numbers in Part 3 are my estimates,** worked out from the assumptions I state on camera. Say them as estimates. They're there to show the size of the win, and Hollins & Marsh can check them against their own week.

---

## Part 1: The problem (0:00 to 1:20)

**Show:** you, on camera.

**Say:**
> Hi Sam. You want to double the number of orders without doubling the team. Right now, every new order adds more admin. Here's what I heard, point by point.
>
> **One.** Nearly every order is made to measure. So every order needs a long back-and-forth about colour, width, handle, worktop and tap.
>
> **Two.** Those decisions arrive in bits, by phone, email, Instagram and WhatsApp. Nobody can see the whole picture in one place.
>
> **Three.** To find where an order is up to, the team reads back through up to eighty emails.
>
> **Four.** Chasing a customer for the missing detail is done by hand, from memory.
>
> **Five.** Job cards and invoices are written out by hand, and a typing mistake on a price goes out to the customer.
>
> **Six.** Partner pay is worked out on the side, every month.
>
> **Seven.** Delivery planning takes hours: which van, which driver, which day, and what fits.
>
> **Eight.** It all lives in one Google Sheet, and the team doesn't want to leave it.
>
> **And nine.** You want AI, but only AI the team can trust. Not a lazy button that makes mistakes.
>
> That's the problem. Here's how I'd fix it.

## Part 2: The fix, one part at a time (1:20 to 6:30)

### The big idea (1:20 to 1:50)

**Show:** the Today page.

**Say:**
> This is Order Desk. It doesn't replace your Google Sheet. It works on top of it, and the Sheet stays the place where everything lives. So the team never has to leave the Google Sheet they know.
>
> And to give you AI the team can trust, it follows one rule. The AI only reads and drafts. Fixed rules do anything to do with money or quantity. And a real person approves before anything goes into the Sheet.

### Today: what needs me right now? (1:50 to 2:20)

**Show:** the Today page: 8 waiting on customers, the oldest at 26 days; 1 ready to quote; £7,687.80 unpaid across 5 invoices.

**Say:**
> First thing in the morning, the team opens this page. Eight customers we're waiting on, and the oldest has been quiet for twenty-six days. Here are the five who've waited longest. And one order where the customer has sent every detail, ready to price. And almost eight thousand pounds of unpaid invoices. No digging. The whole day on one page.

### Inbox: reading every customer note for you (2:20 to 3:20)

**Click:** "Inbox" in the sidebar. **Don't** click "Process new messages".

**Show:** the 30 new notes waiting.

**Say:**
> Right now, customer decisions arrive in bits, on every channel, and nobody can see the whole picture. This page fixes that. Thirty new notes have come in, from every channel. Here's what happens when the team clicks to read them.
>
> First, plain code matches each one to the right customer, by phone number or email. Only the hard ones go to the AI, and it can only pick from orders I give it.
>
> Then the AI reads what the customer decided, a new paint colour, for example, and puts it in a tray for a person to check.
>
> Each change carries three checks. Is the AI confident? Is that colour or part one we actually make? And are the customer's own words really in the note? That last check is plain code, not AI, so nothing can be made up.
>
> Then a person clicks Approve, and it goes onto the order, with their name, the time and the customer's own words on record. It costs about a penny or two per note.
>
> For this recording I haven't connected a paid AI key, so I'm walking you through it rather than running it. With your key, it runs live.

### Orders: the whole order on one page (3:20 to 4:10)

**Click:** "Orders", type "Lambert" in "Search", and open HM-1008.

**Show:** each detail marked confirmed, waiting or missing; the "Still needed from the customer" list; the timeline.

**Say:**
> Right now, finding where an order is up to means reading back through up to eighty emails, and chasing is done from memory. This page fixes both. Here's Sophie's order. Every detail is marked: confirmed, waiting for approval, or still missing. And here's the list of what we still need from her.
>
> Instead of reading back through eighty emails, the team gets the answer in one look. And the app drafts the chaser for them, asking only for what's missing. A person reads it, edits it if needed, and hits send. The app never contacts a customer by itself.

### Paperwork: job cards and invoices, with no typing mistakes (4:10 to 5:00)

**Click:** "Paperwork". Show a job card first. Then choose HM-1015 and click "Invoice (PDF)".

**Show:** the job card. Then the refused invoice with both figures: the Sheet says £6,886.00, the price list gives £6,846.00.

**Say:**
> Right now, job cards and invoices are written by hand, and one typing mistake on a price goes straight to the customer. Here's a job card for the workshop, made in one click from the order. No handwriting.
>
> Now Laura's invoice. The total typed into the Sheet is forty pounds higher than the price list. A handwritten invoice would have gone out wrong. Here, the app stops, puts both figures on the page, and a person decides. The AI never touches money. Quote and invoice both come from the price rules, every time.

**Don't** tick "Change the agreed total" on camera.

### Deliveries: a week planned in one click (5:00 to 5:45)

**Click:** "Deliveries", choose 2027-W01 in "Week", then "Plan this week".

**Show:** the 11 orders across the vans and days, each van's driver, load and stops, and HM-1017 on the Luton.

**Say:**
> Right now, planning a week of deliveries takes hours: which van, which driver, which day, and what fits. The first week of January has eleven orders ready to go. One click, and they're on the vans, day by day and area by area, within each van's weight and room, with a driver who's working that day. Charlotte's heavy stone top only goes on the Luton, the van with the tail-lift. Clear rules the team can follow, and change if they need to.

### Commissions: partner pay, done (5:45 to 6:30)

**Click:** "Commissions", then choose December 2026 in "Month".

**Show:** Studio Fenwick Interiors £187.10 on HM-1020, and The Tiled House £228.41 on HM-1023.

**Say:**
> And right now, partner pay is worked out on the side every month. Here's December, worked out from paid invoices, at each partner's own rate. No side calculation. It's ready the moment an invoice is paid.

## Part 3: The payoff, in numbers (6:30 to 7:45)

**Show:** you, on camera. Or a simple before-and-after table on screen:

| Job | Today, by hand | With Order Desk |
|---|---|---|
| Reading and logging customer notes | about 6 hours a week | about 1 hour of approving |
| Finding where an order is up to | 15 to 20 minutes each time | under a minute |
| Job cards and invoices | about 15 minutes each | a click, plus a quick check |
| Planning the week's deliveries | about 3 hours | a minute, plus 10 minutes of checking |
| Partner pay | half a day a month | ready when the invoice is paid |

**Say:**
> Here's what that could mean, on my own working, for a business of your size.
>
> Reading and logging customer notes: from about six hours a week down to roughly an hour of approving.
>
> Finding out where an order is up to: from fifteen or twenty minutes down to under a minute.
>
> Job cards and invoices: from around a quarter of an hour each to a click and a quick check.
>
> Delivery planning: from about three hours a week down to a minute, plus ten minutes to look it over.
>
> And partner pay: from half a day a month to ready the moment an invoice is paid.
>
> Put together, that's in the region of fifteen to twenty hours a week handed back to the team. At twenty orders a week, that's the room you need to reach forty without hiring. And the price check catches mistakes like Laura's forty pounds before they reach the customer.
>
> Those are my estimates. The first thing I'd do with you is time a real week and check them.

## Part 4: How I built it (7:45 to 8:30)

**Show:** `docs/board.md`, then `docs/journal/README.md`, then the last line of a test run.

**Say:**
> How I built it. I used Claude Code with a team of AI agents. One led, one built each part, and a different one checked it and sent it back if it found a problem. I made the big calls: Python, keeping the Sheet, and the trust rule. The agents left notes on this board, and one kept a journal of every choice and why.
>
> There are over five hundred automated checks, and they run in about two minutes for free.

## Part 5: My assumptions, and what's next (8:30 to 9:15)

**Say:**
> You left the size open, so I assumed twelve people on the team, about twenty orders a week aiming for forty, an average order around three thousand eight hundred pounds, three vans, two drivers plus you, and a handful of trade partners across London and the South East. All the data here is made up.
>
> Next, with another week: connect Gmail, WhatsApp Business and Instagram, so notes arrive on their own. Send invoices to Xero. And, after a trial, let the changes that prove safe approve themselves. But first, I'd spend a day with your team and watch how the Sheet is really used.

## Close (9:15 to 9:25)

**Say:**
> Order Desk keeps your Sheet, frees up your team, and keeps a person in charge. Thank you, Sam.

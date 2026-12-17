# Demo script: Order Desk for Sam

A shot list for a video of 10 minutes or less, recorded with OBS (screen at the top, your face at the bottom) and presented as if to Sam. It aims for about 9 minutes 40 seconds, which leaves a little room.

How to read it:

- **Show / click** is what's on screen. Words in "quotes" are on-screen labels.
- **Say** is a line you can read or put in your own words. Your own words will sound better.
- **(check on screen)** marks wording on the Orders, Paperwork, Commissions and Deliveries pages, which were still being built when this was written. Check those labels in a rehearsal and fix this script.
- For more lines and the stories behind each step, see [journal/video-notes.md](journal/video-notes.md) and the "Say it on camera" line at the end of each [journal](journal/README.md) entry. This script doesn't repeat them.

How it maps to the brief's three parts:

| Brief | Sections | Time |
|---|---|---|
| 1. The idea, where you started and why, and what you made | 1 to 3 | 0:00 to 6:30 |
| 2. How you worked: tools, steps, choices | 4 and 5 | 6:30 to 8:40 |
| 3. What you'd do next with Sam, given another week | 6 and the close | 8:40 to 9:40 |

## Before you record

1. **Fill in the accuracy result.** Run `.venv/bin/python -m evals.run_eval` once. It shows a rough cost and asks before spending anything. Copy the numbers from the report in `evals/results/` into section 4 below and into the README.
2. **Rehearse once, all the way through,** with a timer. Note how long "Process new messages" takes for all 30 messages, and fix every "(check on screen)" label in this script.
3. **Reset the data after the rehearsal,** so the inbox is fresh again (30 new messages, M-00251 to M-00280):
   - Google Sheet: `.venv/bin/python -m orderdesk.seed --store sheets --reset`
   - or local workbook: `.venv/bin/python -m orderdesk.seed --store local --reset`
4. **Check the settings:** `.env` has `ORDERDESK_TODAY=2026-12-16`, so the app's "today" matches the invented data. Claude is signed in: `ant models list` works.
5. **Start the app** with `.venv/bin/streamlit run app/Today.py` and leave it on the Today page. If you use the Google Sheet, keep it open in a second browser tab.
6. **Open in your editor:** `docs/board.md` and `docs/journal/README.md`, for section 4.
7. **OBS:** screen on top, camera at the bottom; check the microphone level; close notifications and other tabs; zoom the browser so the text is readable on a laptop screen.

---

## 1. The problem (0:00 to 0:40)

**Show:** your face, or the Today page in the background.

**Say:**
> Hi Sam, I'm [your name]. You said you want to double the business without doubling the team, but right now the admin grows with every order. Customers send their decisions in bits, by phone, email, Instagram and WhatsApp, and your team spends hours reading back through them and chasing what's still missing. Finding where one order is can mean reading eighty emails. Then there's delivery planning, hand-written job cards and invoices, and commissions done separately. And it all runs on one Google Sheet that everyone knows and nobody wants to leave.

## 2. The idea and the trust rule (0:40 to 1:30)

**Show:** the Today page.

**Say:**
> So I didn't try to replace the Sheet. I built Order Desk, a small app that sits on top of it. The Sheet stays the database. The app does the reading, the chasing, the paperwork and the planning, and the team keeps working in the Sheet like they do now.
>
> It's built around one rule. AI reads and drafts. Fixed rules do anything involving money or quantities. And a person approves before anything is written to the Sheet. You said you didn't want a lazy button that makes mistakes. This is my answer to that: Claude never changes the Sheet by itself, and every suggestion shows the customer's own words it came from.

## 3. Live walkthrough (1:30 to 6:30)

### Today (1:30 to 2:00)

**Show:** the Today page on a fresh seed. You should see roughly: "Suggestions awaiting approval" 0, "Waiting on customers" 9, "Ready to quote" 1, "Unpaid invoices" £7,687.80 across 5 invoices.

**Say:**
> This is the first screen in the morning. It answers one question: what needs me today? Changes waiting for approval, orders waiting on customers and for how long, orders ready to quote, this week's deliveries and unpaid invoices. It's all read straight from the Sheet.

### Reading the inbox (2:00 to 2:50)

**Click:** "Inbox & approvals" in the sidebar, then "Process new messages".

**Show:** the progress bar and the log of each message as it's read. Point at "AI cost this session" under the button.

**Say:**
> Thirty new messages have come in: emails, WhatsApps, Instagram messages and phone notes the team typed up. For each one, plain code first matches the sender to a customer. If they've only got one open order, that's the answer, free and instant, with no AI. Claude only sees the harder ones, like a message from an unknown number, and it can only pick from a short list of orders that I give it. Then it reads what the customer decided. It doesn't change anything yet: it fills an in-tray for a person to go through.

**Edit:** reading 30 messages takes a while. Cut the wait in the edit and say so: "I've cut the wait. It took about [N] minutes for thirty messages, which is a morning's reading for a person."

### Approving a change (2:50 to 4:00)

**Click:** open Eleanor Hartley-Bowes's WhatsApp (M-00260, order HM-1013). Its heading starts "Eleanor Hartley-Bowes · 2026-12-16 09:47".

**Show:** her message on the left with the words Claude used highlighted. On the right, the paint colour change "Hague Green → Bottle Green" and the three checks, such as "Claude is sure", "Passes the catalogue check" and "Customer's words found".

**Say:**
> Eleanor has changed her mind. She'd confirmed Hague Green, and now she wants Bottle Green. On the left is her message, with the words Claude used highlighted. On the right is the change, old and new, with three checks. Is Claude sure? Is Bottle Green really in our catalogue? And are those words really in her message? That last check is plain code, so Claude can't make up a quote.

**Click:** "Approve".

**Say:**
> Now it's on the order, with my name, the time and her words on the record.

**Optional, if you're on the Google Sheet:** switch to the Sheet tab and show the new value in `OrderItems` and the new row at the bottom of `SpecChanges`. "It's the same Sheet the team already uses."

**Click:** open Sophie Lambert's Instagram message (M-00255, order HM-1008).

**Show:** "Farrow & Ball Stiffkey Blue" with the red "Not in the catalogue" check.

**Say:**
> Sophie wants Farrow & Ball Stiffkey Blue. We don't make that colour, so the rules flag it, and it can't be approved as it is. A person either rejects it or corrects it to one of our colours.

**Click:** "Reject".

**Say:**
> So her paint colour is still undecided. Let's look at her order.

**Optional, if you're ahead of time:** Ben Carter's WhatsApp about taps and waste (M-00265, HM-1014). Click "Approve all safe ones": it only approves changes where Claude is sure, the value passes the catalogue check and the words were found.

### One order on one page (4:00 to 4:45)

**Click:** the HM-1008 link on Sophie's message, or "Orders", then type "Lambert" in "Search" (check on screen).

**Show:** the items with each detail marked confirmed, waiting for approval or missing (paint colour should now show as missing); the "Still needed from the customer" list; the timeline of her messages and approved changes (check on screen).

**Click:** "Draft a new chase" (check on screen).

**Say:**
> Here's Sophie's whole order on one page. Each detail is either confirmed, waiting for approval, or missing. Underneath is what we still need from her, and a chase message Claude has drafted. It only asks for what's missing, and it only offers colours we actually make, because the rules hand it our catalogue. Someone edits it, copies it into Instagram and marks it as sent. The app never sends anything itself.

(In the rehearsal, check that the draft offers our own colours. Claude writes it fresh each time, so the wording will differ.)

**Click:** under "Ask about this order", type in "Question": *Has she decided on a paint colour yet?* Then click "Ask" (check on screen).

**Say:**
> And instead of reading eighty emails, you can just ask. It answers from this order's messages only, and it shows which messages it used. If the answer isn't there, it says so.

### The invoice check (4:45 to 5:30)

**Click:** back in the Inbox, open Laura Finch's email (M-00266, order HM-1015), where she asks for her final invoice. Then go to "Paperwork", choose HM-1015 and click "Invoice (PDF)" (check on screen).

**Show:** the invoice is refused, with both figures: the Sheet says £6,886.00, the price list gives £6,846.00 (check on screen).

**Say:**
> Laura wants her invoice so she can pay before Christmas. But the total typed into the Sheet is forty pounds more than the price list gives. Instead of sending that out, the app stops, shows both figures, and a person decides: recalculate the quote, or add an adjustment line with a reason. No AI touches the money. Quotes and invoices come from the same price-list rules, so they always agree, and a hand-typed total that's more than a pound out is caught.

### Planning deliveries (5:30 to 6:05)

**Click:** "Deliveries", choose 2027-W01 in "Week", then "Plan this week" (check on screen).

**Show:** the 11 orders spread over the vans and days (on the seed data, Monday and Tuesday, each with a Transit and the Luton), each van's driver, load and stop order, and HM-1017 on the Luton (check on screen).

**Say:**
> This is the first week of January, with eleven orders ready to go. The planner groups them by area, fills the vans day by day within their space and weight limits, and gives each van a driver who works that day and can drive it. Charlotte's order has a stone top that weighs about 130 kilos, so it only goes on the Luton with the tail-lift. These are simple rules you can follow, not clever routing. You can move an order to another van, and if that overloads it you get a warning, not a block, because it's your call.

### Commissions (6:05 to 6:30)

**Click:** "Commissions", then choose December 2026 in "Month" (check on screen).

**Show:** Studio Fenwick Interiors £187.10 on HM-1020, and The Tiled House £228.41 on HM-1023 (check on screen). Hazel's email is M-00273, about HM-1016.

**Say:**
> Commissions come from paid invoices at each partner's rate, with a statement to download. Hazel, an interior designer we work with, emailed today asking if the Kumar job is on her December statement. It isn't yet: commission counts when the invoice is paid, and that order's invoice is held up by the same forty-pound check we just saw.

## 4. How I worked (6:30 to 8:15)

**Show:** `docs/board.md` in your editor, then `docs/journal/README.md`, then a test run (`.venv/bin/python -m pytest`) finishing, or its last line.

**Say:**
> How I worked. I used Claude Code with one lead AI agent and helper agents. Before any code, we brainstormed, wrote a design, and had a separate agent review it, and it found gaps before anything was built. Then we split the work into sixteen small tasks. Each task was built test-first by one agent and checked by a different reviewer agent, like a developer and a code reviewer. If the reviewer found a problem, it went back to be fixed and was checked again. I stepped in at the real crossroads, like choosing Python, keeping the Sheet, and using the real Claude and a real Google Sheet.
>
> The agents talked to each other through this storyboard. Each one posts what it did, why, and what the next one needs to know. A scribe agent turned those posts into this build journal: one entry per step, with the reasons and the options we didn't take. That's how I can explain every choice in here.
>
> Two catches I liked. The reviewer showed that a customer could write "ignore your instructions" and steer the AI, so now every message is fenced off and treated as text to read, never as orders. And it caught that re-printing an old invoice could quietly show new figures, so now it refuses, because an invoice is a legal document.
>
> The tests fake Claude and Google, so about four hundred of them run in about a minute, for free.

(Check the test count on the day: it's the number on the last line of the test run.)

**Say (fill in after the live accuracy run):**
> And I measured the AI. On twenty-four messages I labelled by hand, it picked the right order [x] times out of 24. [x] of [y] of the details it found were right, and it found [x] of the [y] it should have. When it was wrong, it marked itself unsure [x] times out of [y], and the rules caught [x] values that weren't in the catalogue. The whole run cost about [£x].

## 5. My assumptions about the business (8:15 to 8:40)

**Show:** the README's "Business assumptions" section, or stay on camera.

**Say:**
> You left the size open, so here's what I assumed. Twelve staff, three of them answering customers. About twenty orders a week, aiming for forty without more office staff. An average order of around three thousand eight hundred pounds including VAT. In my invented data, the middle order is about three thousand seven hundred and sixty pounds. About twenty-five messages per order before it's ready to make, so roughly five hundred messages a week. Three vans, two drivers with you as cover, six trade partners on five to twelve percent, and deliveries across London and the South East from a workshop in Surrey.

## 6. What I'd do next with you, given another week (8:40 to 9:30)

**Show:** stay on camera, or a short list on screen.

**Say:**
> With another week, here's what I'd do with you.
> - Connect the real channels, so Gmail, WhatsApp Business and Instagram feed the inbox automatically.
> - After a trial, let the kinds of change that have proved safe be approved automatically, say a catalogue colour Claude is sure about, and keep a person on everything else.
> - Send invoices to Xero instead of making PDFs.
> - Read the photos and drawings customers send, not just their text.
> - Use a real routing service for the vans, if the simple rules turn out not to be enough.
> - And first, spend a day with your team, watching how the Sheet is really used, before changing anything else.
>
> Before anyone used it for real, I'd also add Google sign-in for your company only, host it securely over HTTPS, and tie every approval to the person who's signed in.

## Close (9:30 to 9:40)

**Say:**
> Everything is in the shared folder: the code, the README with the setup steps, and the build journal. Thanks for watching, Sam.

---

## After recording

- Watch it back once at normal speed. Check it's under 10 minutes and that the sound is clear.
- Put the video and the project folder in the Google Drive folder, and check that both links open in a private browser window without a login.

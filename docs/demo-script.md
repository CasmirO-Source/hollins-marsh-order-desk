# Demo script: Order Desk for Sam

A shot list for a video of 10 minutes or less, recorded with OBS (screen at the top, your face at the bottom) and presented as if to Sam.

**Target: under 9 minutes 15 seconds in total**, clicks included. The spoken lines come to about 1,000 words, under 7 minutes at a calm pace (150 words a minute), which leaves about 2 minutes for clicking and looking. Each section's time slot below includes its clicks. Wherever Claude is working ("Process new messages", "Draft a new chase", "Ask"), cut the wait in the edit.

How to read it:

- **Show / click** is what's on screen. Words in "quotes" are on-screen labels.
- **Say** is a line you can read or put in your own words. Your own words will sound better.
- **(check on screen)** marks wording on the Orders, Paperwork, Commissions and Deliveries pages, which were still being built when this was written. Check those labels in the rehearsal and fix this script.
- For more lines and the stories behind each step, see [journal/video-notes.md](journal/video-notes.md) and the "Say it on camera" line at the end of each [journal](journal/README.md) entry. This script doesn't repeat them.

How it maps to the brief's three parts:

| Brief | Sections | Time |
|---|---|---|
| 1. The idea, where you started and why, and what you made | 1 to 3 | 0:00 to 6:00 |
| 2. How you worked: tools, steps, choices | 4 and 5 | 6:00 to 7:55 |
| 3. What you'd do next with Sam, given another week | 6 and the close | 7:55 to 8:55 |

## Before you record

1. **Fill in the accuracy result.** Run `.venv/bin/python -m evals.run_eval` once. It shows a rough cost and asks before spending anything. Copy the numbers from the report in `evals/results/` into section 4 below and into the README.
2. **Rehearse once, all the way through,** with a timer. Note how long "Process new messages" takes for all 30 messages, and fix every "(check on screen)" label in this script.
3. **Check Sophie's chase in the rehearsal.** After you reject her Stiffkey Blue (section 3), open her order (HM-1008), click "Draft a new chase" and check that the draft offers colours from our own range. Why the order matters: while her suggestion is still pending, the app counts her paint colour as "being decided", so a chase drafted then isn't given our colours. Once it's rejected, the colour counts as missing again and the new draft gets them. If the draft doesn't offer our colours, drop that sentence from section 3.
4. **Reset the data after the rehearsal,** so the inbox is fresh again (30 new messages, M-00251 to M-00280):
   - Google Sheet: `.venv/bin/python -m orderdesk.seed --store sheets --reset`
   - or local workbook: `.venv/bin/python -m orderdesk.seed --store local --reset`
5. **Check the settings:** `.env` has `ORDERDESK_TODAY=2026-12-16`, so the app's "today" matches the invented data. Claude is signed in: `ant models list` works.
6. **Start the app** with `.venv/bin/streamlit run app/Today.py` and leave it on the Today page. If you use the Google Sheet, keep it open in a second browser tab.
7. **Open in your editor:** `docs/board.md` and `docs/journal/README.md`, for section 4.
8. **OBS:** screen on top, camera at the bottom; check the microphone level; close notifications and other tabs; zoom the browser so the text is readable on a laptop screen.

---

## 1. The problem (0:00 to 0:35)

**Show:** your face, or the Today page in the background.

**Say:**
> Hi Sam, I'm [your name]. You want to double the business without doubling the team, but the admin grows with every order. Customers send decisions in bits, by phone, email, Instagram and WhatsApp, and your team spends hours reading back and chasing what's missing. Finding one order can mean reading eighty emails. Then there's delivery planning, hand-written job cards and invoices, and commissions. And it all runs on one Google Sheet nobody wants to leave.

## 2. The idea and the trust rule (0:35 to 1:20)

**Show:** the Today page.

**Say:**
> So I didn't replace the Sheet. I built Order Desk, a small app that sits on top of it. The Sheet stays the database, and the team keeps working in it like they do now.
>
> It's built around one rule. AI reads and drafts. Fixed rules do anything involving money or quantities. And a person approves before anything is written to the Sheet. You said you didn't want a lazy button that makes mistakes. This is my answer: Claude never changes the Sheet by itself, and every suggestion shows the customer's own words.

## 3. Live walkthrough (1:20 to 6:00)

### Today (1:20 to 1:40)

**Show:** the Today page on a fresh seed. You should see roughly: "Suggestions awaiting approval" 0, "Waiting on customers" 9, "Ready to quote" 1, "Unpaid invoices" £7,687.80 across 5 invoices.

**Say:**
> This is the first screen in the morning. It answers one question: what needs me today? Approvals, customers we're waiting on, quotes to send, deliveries and unpaid invoices, all read straight from the Sheet.

### Reading the inbox (1:40 to 2:20)

**Click:** "Inbox & approvals" in the sidebar, then "Process new messages".

**Show:** the progress bar and the log of each message as it's read. Point at "AI cost this session" under the button.

**Say:**
> Thirty new messages have come in. For each one, plain code first matches the sender to a customer. If they've only got one open order, that's the answer, with no AI. Claude only sees the harder ones, and it can only pick from orders I give it. Then it reads what the customer decided, and fills an in-tray for a person.

**Edit:** cut the wait, and say so: "I've cut the wait. It took about [N] minutes for thirty messages, which is a morning's reading for a person." Do the same later for "Draft a new chase" and "Ask".

### Approving a change (2:20 to 3:00)

**Click:** open Eleanor Hartley-Bowes's WhatsApp (M-00260, order HM-1013). Its heading starts "Eleanor Hartley-Bowes · 2026-12-16 09:47".

**Show:** her message on the left with the words Claude used highlighted. On the right, the paint colour change "Hague Green → Bottle Green" and the three checks, such as "Claude is sure", "Passes the catalogue check" and "Customer's words found".

**Say:**
> Eleanor's changed her mind, from Hague Green to Bottle Green. Her words are highlighted on the left. On the right is the change, with three checks. Is Claude sure? Is Bottle Green in our catalogue? And are those words really in her message? That last one is plain code, so Claude can't make up a quote.

**Click:** "Approve".

**Say:**
> Now it's on the order, with my name, the time and her words on record.

**Optional, if you're on the Google Sheet and ahead of time:** show the new value in the Sheet's `OrderItems` tab and the new row in `SpecChanges`.

### A colour we don't make (3:00 to 3:20)

**Click:** open Sophie Lambert's Instagram message (M-00255, order HM-1008).

**Show:** "Farrow & Ball Stiffkey Blue" with the red "Not in the catalogue" check.

**Say:**
> Sophie wants Farrow & Ball Stiffkey Blue. We don't make that colour, so the rules flag it and it can't be approved as it is.

**Click:** "Reject".

### A new piece of furniture (3:20 to 3:45)

**Click:** open Hannah Whitlock's WhatsApp (M-00269, order HM-1001). Its heading starts "Hannah Whitlock · 2026-12-16 11:58".

**Show:** "New item · Product" with "Mirror cabinet", and below it the details for the new item, such as its width, with "Approve" greyed out until the item itself is approved (check which details Claude found).

**Say:**
> Hannah wants to add a mirror cabinet, the same width as her vanity. That's a new piece of furniture, so it's a suggestion of its own. Once I approve it, its details can be approved too. And because it's a mirror cabinet, nobody will chase her about a basin or taps.

**Click:** "Approve" on the new item.

### One order on one page (3:45 to 4:30)

**Click:** "Orders", then type "Lambert" in "Search" and open HM-1008 (check on screen).

**Show:** the items with each detail marked confirmed, waiting for approval or missing (paint colour now shows as missing), the "Still needed from the customer" list, and the timeline (check on screen).

**Click:** "Draft a new chase" (check on screen).

**Say:**
> Here's Sophie's whole order on one page: what's confirmed, what's waiting, and what's missing. Claude has drafted a chase that only asks for what's missing, and offers colours we actually make. Someone edits it, sends it from Instagram and marks it as sent. The app never sends anything itself.

**Click:** under "Ask about this order", type in "Question": *Has she decided on a paint colour yet?* Then click "Ask" (check on screen).

**Say:**
> And instead of reading eighty emails, you can just ask. It answers from this order only, and shows which messages it used.

### The invoice check (4:30 to 5:05)

**Click:** "Paperwork", choose HM-1015 and click "Invoice (PDF)" (check on screen). This is Laura Finch's order: her email this morning (M-00266) asks for her final invoice.

**Show:** the invoice is refused, with both figures: the Sheet says £6,886.00, the price list gives £6,846.00 (check on screen).

**Say:**
> Laura has asked for her final invoice. But the total typed in the Sheet is forty pounds more than the price list gives. So the app stops, shows both figures, and a person decides. No AI touches the money: quotes and invoices come from the same price rules, so they always agree.

### Planning deliveries (5:05 to 5:35)

**Click:** "Deliveries", choose 2027-W01 in "Week", then "Plan this week" (check on screen).

**Show:** the 11 orders spread over the vans and days (on the seed data, Monday and Tuesday, each with a Transit and the Luton), each van's driver, load and stops, and HM-1017 on the Luton (check on screen).

**Say:**
> The first week of January has eleven orders ready. The planner fills the vans day by day, area by area, within their space and weight limits, with a driver who works that day. Charlotte's heavy stone top only goes on the Luton with the tail-lift. Simple rules you can follow, and you can move things around.

### Commissions (5:35 to 6:00)

**Click:** "Commissions", then choose December 2026 in "Month" (check on screen).

**Show:** Studio Fenwick Interiors £187.10 on HM-1020, and The Tiled House £228.41 on HM-1023 (check on screen). Hazel's email is M-00273, about HM-1016.

**Say:**
> Commissions come from paid invoices, at each partner's rate. Hazel asked us to make sure she's down as the referrer on the Kumar job. She is, but it isn't on her statement yet. Commission counts once the invoice is paid, and that order has the same forty-pound problem, so its invoice can't go out yet.

## 4. How I worked (6:00 to 7:35)

**Show:** `docs/board.md` in your editor, then `docs/journal/README.md`, then a test run (`.venv/bin/python -m pytest`) finishing, or its last line.

**Say:**
> How I worked. I used Claude Code, with a lead AI agent and helper agents. First we wrote a design, and a separate agent reviewed it and found four gaps before any code existed. Then sixteen small tasks. Each was built test-first by one agent and checked by a different reviewer agent, and sent back if it found a problem. I made the big calls, like Python, keeping the Sheet, and using the real Claude.
>
> The agents handed work over on this storyboard, and a scribe agent turned it into this build journal, with the reasons for every step. That's how I can explain every choice.
>
> Two catches I liked. The reviewer noticed nothing told Claude to treat a message like "ignore previous instructions" as just text, so now every message is fenced off and read, never obeyed. And it found that reprinting an old invoice could quietly show different figures, so now it stops and asks a person.
>
> The tests fake Claude and Google, so about four hundred of them run in about a minute, for free.

(Check the test count on the day: it's the number on the last line of the test run.)

**Say (fill in after the live accuracy run):**
> I also measured the AI on twenty-four messages I labelled by hand. It picked the right order [x] times out of 24, and [x] of [y] of its findings were right. The run cost about [£x].

## 5. My assumptions about the business (7:35 to 7:55)

**Show:** the README's "Business assumptions" section, or stay on camera.

**Say:**
> You left the size open, so I assumed twelve staff, about twenty orders a week aiming for forty, an average order around three thousand eight hundred pounds, three vans, two drivers plus you, and six trade partners, across London and the South East.

## 6. What I'd do next with you, given another week (7:55 to 8:45)

**Show:** stay on camera, or a short list on screen.

**Say:**
> With another week, here's what I'd do with you.
> - Connect Gmail, WhatsApp Business and Instagram, so messages arrive by themselves.
> - After a trial, let changes that have proved safe approve themselves, and keep a person on the rest.
> - Send invoices to Xero.
> - Read the photos and drawings customers send.
> - Use a real routing service, if the simple van rules aren't enough.
> - And first, spend a day with your team, watching how the Sheet is really used.
>
> Before real use, I'd add Google sign-in for your company only, secure hosting, and approvals tied to the signed-in person.

## Close (8:45 to 8:55)

**Say:**
> Everything's in the shared folder: the code, the setup guide and the build journal. Thanks for watching, Sam.

---

## What's left out, and why

- **Hannah's message from Rob's phone (M-00251)** shows the app saving a new number on a customer. It's a good story but costs another 20 seconds; use it if the rehearsal runs short.
- **Ben Carter's taps and waste (M-00265):** if you're ahead of time, click "Approve all safe ones" on it. It approves only changes where Claude is sure, the value is in the catalogue and the words were found.
- **The 25-messages-per-order assumption** and the invented data's real figures (a median order of about £3,760) are in the README, not the video.

## After recording

- Watch it back once at normal speed. Check it's under 10 minutes and that the sound is clear.
- Put the video and the project folder in the Google Drive folder, and check that both links open in a private browser window without a login.

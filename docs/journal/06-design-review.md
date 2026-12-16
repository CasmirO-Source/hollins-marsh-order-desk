# 06. Independent design review

Date: 2026-12-16

## What happened

A fresh reviewer sub-agent, with no memory of the earlier conversation, read the design as if it had to build it, and raised four gaps. The lead agent settled each one and wrote the answer into the design spec and the wiki:

1. **Where do quote totals come from?** The app now calculates the quote from catalogue prices. One-off prices go in as visible "adjustment" lines with a reason. Invoices are built from the same lines, and if someone hand-edits the total in the Sheet so it differs by more than £1, the invoice is blocked until a person sorts it out.
2. **Can approvals create new records?** Yes: a new item, a new enquiry (customer plus order), or linking an unknown phone number or handle to an existing customer, each approved by a person.
3. **People editing the Sheet while the app runs.** Before every write, the app re-reads the row and refuses if the value has changed since the suggestion was made. Reads are cached for only about 30 seconds.
4. **Evaluation data leaking answers.** The test set of hand-labelled messages (the "golden set") is kept separate from the demo inbox, with a "before" snapshot for each case, so scores aren't inflated by answers already in the Sheet.

## Why

A reviewer that didn't write the design spots what the author takes for granted. Each gap links back to Sam: invoices must match quotes, customers do add a mirror cabinet halfway through or message from a new number, the team will keep editing the Sheet by hand, and an honest accuracy score backs up "you can trust it".

## Options we didn't take, and why

- **Skip the review and start the plan.** Faster, but these gaps would have turned up mid-build, when they're more expensive to fix.
- **Lock the Sheet while the app is open.** Would stop the team working the way they're used to.
- **Let people type the quote total.** Totals and invoices could drift apart with no explanation.

## Tools and skills used

- Claude Code
- A reviewer sub-agent

## Files produced

- Updated `docs/superpowers/specs/2026-12-16-hollins-marsh-ops-design.md`
- New entries in `docs/wiki/decisions.md` and `docs/wiki/log.md`

## Say it on camera

"Before building, I had a separate AI agent review the design as if it had to build it. It found four gaps, like what happens if someone edits the Sheet while the app is open, and I fixed them on paper before writing any code."

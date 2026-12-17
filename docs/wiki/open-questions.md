# Open questions

Remove an item when it's settled, and record the answer in [decisions.md](decisions.md).

- **Live accuracy numbers are not in.** The evaluation has only run in tests. The candidate must do the live run and fill the placeholders in the README and demo script.
- **Google Sheet setup is untested against a real Sheet.** `SheetsStore` passes the shared contract tests only against fakes; the first real connection may show surprises (a 403 now needs a clearer message).
- **No dismiss button for urgent messages.** They fall off Today after 7 days.
- **Final fix wave is running.** It covers the final review's 16-item list; its result is not yet recorded here.
- **"(check on screen)" labels in the demo script** need checking against the finished pages in a rehearsal, as does the mirror cabinet step (M-00269).
- **Known small gaps** deferred from reviews: phone numbers that lost a leading zero in the Sheet won't match a customer (fails safe to Claude); a refused duplicate new enquiry can only be rejected; Today and Inbox order IDs aren't yet links.

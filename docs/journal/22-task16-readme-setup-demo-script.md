# 22. Task 16: the README, setup guide and demo script

Date: 2026-12-17

## What happened

An implementer agent wrote the three documents that go in the shared folder:

- **README:** what the app is, how to install and run it, the business assumptions, the limits, and a "Security and trust" section. That section covers what protects the demo now, and what would be added before real use (Google sign-in, secure hosting, approvals tied to a signed-in person).
- **Google setup guide:** the setup steps, click by click, with a troubleshooting table. The service account is shared with **one Sheet only**, never the whole Drive, and gets no other permissions.
- **Demo script:** a timed shot list for the video, mapped to the brief's three parts, saying what to click and what to say.

The docs were **tested before being written down as "how to"**. The implementer followed the README on a fresh copy of the project: installed everything, filled the demo data, ran the full test suite (398 passed) and started the app. It also ran the accuracy check up to its cost question and answered "no", so nothing was spent.

## Why

- **Instructions that haven't been tried usually have a missing step.** Testing them on a fresh copy is the only way to know a stranger can follow them.
- **One Sheet only:** the robot account should reach only what it needs, so a leaked key can't open anything else in Sam's Drive.
- **Honest limits:** the README says plainly what isn't done yet (no live Gmail or WhatsApp, drafts aren't sent automatically, the local Excel copy lacks the formula protection).
- **The size check:** across the quoted orders, the median is about £3,760 and the mean about £4,450, so the "about £3,800 a job" assumption holds.

**The review story:** the first script ran to about 9½ minutes of speech alone, before any clicking, in a video capped at 10 minutes. It also skipped the one live message that shows a new piece of furniture being added: Hannah's mirror cabinet. The cut version is about 7 minutes of speech, its sections end at 8:55, and the mirror-cabinet step is in.

## Options we didn't take, and why

- **Copying the journal's video notes into the script:** it links to them instead, so there's one place to update.
- **A test count in the README:** it goes out of date with every change.
- **Giving the service account project-wide roles:** more access than it needs.

## Tools and skills used

- Claude Code
- An implementer sub-agent and a reviewer sub-agent
- superpowers:verification-before-completion skill (checking the steps really work)

## Files produced

- `README.md`, `docs/google-setup.md`, `docs/demo-script.md`, `.env.example`

## Say it on camera

"I timed the script against the clock, not my hopes: about seven minutes of talking, leaving room to click."

**Still to add:** the accuracy-test numbers (README and demo script) after the live run.

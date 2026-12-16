# 03. The four crossroads

Date: 2026-12-16

## What happened

The lead agent asked you four questions it couldn't sensibly answer on your behalf, and you chose the recommended option each time:

1. **Language: Python.** You can explain Python on camera.
2. **AI: a live Claude API key.** You'll get a key and put it in `.env` yourself.
3. **Database: a real Google Sheet.** Read and written by the app through a Google service account.
4. **Delivery: no hosting.** You'll record the video in OBS (screen share at the top, your face at the bottom) and send a Google Drive link holding the video and the whole project folder.

## Why

- **Python:** the working rules say you must present and explain all the code. A language you know beats a "better" one you can't talk through.
- **Live API:** a real AI read of messy customer messages, live in the video, is far more convincing than saved results.
- **Real Google Sheet:** it shows Sam his own tool, the Sheet his team already knows, being used by the app. It costs about 10 minutes of Google Cloud setup on your side, with a guide.
- **No hosting:** the brief says links must open without a login. A Drive link to a pre-recorded video does that, and it removes the risk of a live demo breaking or a hosted app needing sign-in.

## Options we didn't take, and why

- **JavaScript (for example a Google Apps Script add-on):** you chose Python, and Apps Script is harder to test.
- **Saved (pre-recorded) AI answers instead of a live key:** cheaper and safer, but less convincing.
- **A local spreadsheet file only:** easier, but doesn't show the team's real Sheet. (A local Excel copy is still kept as a backup; see entry 05.)
- **A hosted public demo:** extra work and a login risk, with no gain, since everything is shown in the video.

## Tools and skills used

- Claude Code
- superpowers:brainstorming skill (asking one question at a time, with a recommended answer)

## Files produced

- The four answers are recorded in `docs/wiki/decisions.md`.

## Say it on camera

"I chose Python because I can explain every line of it, and I used a real Claude key and a real Google Sheet so you're seeing the actual tool working, not a mock-up. Everything's pre-recorded, and the code is all in the Drive folder."

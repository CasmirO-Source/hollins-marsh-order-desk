# 19. Task 15: measuring the AI against an answer key

Date: 2026-12-17

## What happened

An implementer agent built the evaluation, test-first (13 new tests). It is built around a **golden set** of 24 hand-labelled test messages, each with the right answer written down in advance. They use made-up customers kept separate from the demo data, and each carries its own "before" snapshot of the order. A script runs Claude's matching and reading over every case and scores the results:

- how often the **right order** is picked;
- **precision:** of the decisions the AI reported, how many were right;
- **recall:** of the real decisions, how many it found;
- when it was wrong, whether it at least marked itself **low confidence**;
- how many **off-catalogue values** the rules caught.

It writes a results file with a summary and a "Misses" section listing what went wrong.

**Numbers: to be added after the live run** (once the candidate has signed in to Claude).

## Why

- **It's how you answer Sam's "lazy button that makes mistakes".** Instead of asking him to trust the AI, you show how often it's right, and what happens when it isn't.
- **A separate golden set:** if the test messages were the demo messages, the answers would already be in the Sheet, and the score would be flattering and meaningless.
- **Scoring is plain code with its own tests.** "60cm" counts as equal to 600 mm, and "pigeon grey" as equal to "Pigeon Grey", so correct answers written differently aren't marked wrong.
- **Matching and reading are scored separately:** a matching miss can't hide how well the reading went.
- **The live run costs money,** so it shows a rough cost and asks before spending anything.

**The review story:** the first report would have printed "100%" for "wrong answers marked low confidence" even when there were no wrong answers. That sounds like a boast, and it isn't true. It now prints counts, like "25 of 27 (93%)", or "n/a".

## Options we didn't take, and why

- **Comparing raw text:** it would punish right answers written differently.
- **Running the evaluation inside the normal tests:** it would cost money and need the internet on every run.
- **A single headline percentage:** it hides where the AI goes wrong; the Misses section shows exactly that.

## Tools and skills used

- Claude Code
- An implementer sub-agent and a reviewer sub-agent
- superpowers:test-driven-development skill
- pytest

## Files produced

- `orderdesk/evaluation.py`, `evals/__init__.py`, `evals/run_eval.py`, `evals/results/`
- `tests/test_evaluation.py`, `tests/test_run_eval.py`

## Say it on camera

"I don't ask you to trust the AI. Here's how often it's right, measured against answers I wrote down in advance, and here's what happens when it isn't."

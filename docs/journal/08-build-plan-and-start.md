# 08. Writing the build plan and starting the build

Date: 2026-12-16

## What happened

The lead agent turned the design into a 16-task build plan. The tasks go from the project skeleton, storage, rules and pricing, through seed data, the AI pieces and the pipeline, to paperwork, deliveries, the Streamlit screens, the evaluation and the docs. The plan fixes the exact Sheet columns, ID formats (like `HM-1001`) and function names. It also lists five risky cases reviewers must check, such as loosely written measurements ("24 inches") and someone editing the Sheet before an approval. Before writing it, the lead checked that the installed Claude Python SDK (version 2.22) really supports the methods the plan relies on. Work then moved to a git branch, `build/order-desk`, and the build started.

## Why

- **Fixed names and signatures:** several agents build different parts separately, often in parallel. If the plan says exactly what each part is called and returns, their pieces fit together.
- **Test-first, no internet:** every task starts with a failing test. Tests never call Google or Claude; the AI is faked with ready-made answers. That makes tests fast, free and repeatable.
- **Checking the SDK first:** a plan built on a method that doesn't exist would fail halfway through.
- **A branch:** the original version stays untouched if something goes wrong.
- **Subagent-driven development:** for each task a fresh implementer agent builds it, then a fresh reviewer checks it against the spec and for code quality, and it goes back for fixes if needed. The lead keeps a progress ledger, so if its memory runs out nothing is redone.
- **Right model for the job:** cheaper models do mechanical tasks; stronger ones do judgement-heavy work (seed data, AI modules, pipeline, screens) and the final review.

## Options we didn't take, and why

- **One agent building everything in one go:** slower to check and harder to recover if it goes wrong.
- **Tests that call the real Claude API:** slow, costs money, and answers vary. The real AI is tested separately by the evaluation and a live smoke test at the end.
- **A heavier route-planning library:** overkill for 10 to 15 drops a week, and hard to explain on camera.

## Tools and skills used

- Claude Code
- superpowers:writing-plans skill
- claude-api skill (SDK check)
- superpowers:subagent-driven-development skill, with implementer and reviewer sub-agents
- superpowers:test-driven-development skill
- git (branch `build/order-desk`)

## Files produced

- `docs/superpowers/plans/2026-12-16-order-desk.md`
- Updates to `docs/wiki/overview.md` and `docs/wiki/log.md`

## Say it on camera

"I broke the build into 16 small tasks, each written test-first. For every task one AI agent built it and a separate one reviewed it, a bit like a developer and a code reviewer, so nothing went in unchecked."

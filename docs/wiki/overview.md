# Overview

## What this project is

A working prototype for Hollins & Marsh that cuts the admin around made-to-measure orders: reading customer messages across channels, knowing where every order is, producing job cards, invoices and partner commissions, and planning deliveries. The company's existing Google Sheet stays the database. It is a take-home task for a junior developer role, presented in a pre-recorded video.

## How it's built

Planned, not yet built: a Python/Streamlit app ("Order Desk") that reads and writes the Google Sheet (or a local Excel copy), uses Claude to turn customer messages into suggestions a person approves, and uses plain rules for quotes, invoices, commissions and delivery planning. Design: `docs/superpowers/specs/2026-12-16-hollins-marsh-ops-design.md`. Build plan (16 tasks): `docs/superpowers/plans/2026-12-16-order-desk.md`. A lead agent hands tasks to sub-agents, who talk via the storyboard `docs/board.md`; a scribe keeps the build journal in `docs/journal/`; this wiki is the lead's memory.

## Current state (2026-12-16)

Design written and reviewed; build plan written; storyboard and build journal running. Python virtualenv `.venv/` created with dependencies. No product code yet.

## Sources

- [brief.md](brief.md)
- [../brief/task-brief.pdf](../brief/task-brief.pdf)
- [../brief/client-answers.md](../brief/client-answers.md)

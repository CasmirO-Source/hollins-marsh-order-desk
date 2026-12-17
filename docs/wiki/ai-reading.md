# AI reading

Claude reads and drafts; it never writes to the Sheet or does maths.

- **Client.** `orderdesk/ai/client.py` makes one structured call (Pydantic output models) and turns every failure into a single `AIError`. Messages are escaped and delimited, and the prompt says to ignore instructions inside a customer message.
- **Steps.** `match.py` finds the customer and order, `extract.py` pulls out spec decisions with the exact quote, `draft.py` writes chase replies, `ask.py` answers questions about one order.
- **Checks on every suggestion.** Claude's confidence, a catalogue check by rules, and whether the quoted words are really in the message.
- **Pipeline.** `orderdesk/pipeline.py` runs a message through those steps, stores suggestions for approval, flags urgent ones, and applies approved changes (re-checked by rules).
- **Evaluation.** `orderdesk/evaluation.py` and `evals/run_eval.py` score the AI against the golden cases in `data/golden`. The live run has not been done yet.

Decisions: [decisions.md](decisions.md). Journal: [14](../journal/14-task7-talking-to-claude.md), [15](../journal/15-task8-match-extract-draft-ask.md), [18](../journal/18-task9-inbox-pipeline.md), [19](../journal/19-task15-measuring-the-ai.md).

## Sources

- `orderdesk/ai/`, `orderdesk/pipeline.py`, `orderdesk/evaluation.py`
- `evals/run_eval.py`, `data/golden/`
- `tests/ai/`, `tests/test_pipeline.py`, `tests/test_evaluation.py`

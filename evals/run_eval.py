"""Run the AI against the hand-labelled golden set and write a results file.

    .venv/bin/python -m evals.run_eval [--limit N] [--yes] [--out DIR] [--cases FILE]

This calls Claude, which costs money, so it prints a rough estimate and asks
first (`--yes` skips the question). It never reads the Google Sheet: each
case carries its own "before" snapshot.
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from orderdesk.ai import client
from orderdesk.ai.client import AIError
from orderdesk.ai.extract import extract_spec
from orderdesk.ai.match import match_message
from orderdesk.evaluation import CaseScore, Report, score_case, summarise
from orderdesk.rules.catalogue import Catalogue
from orderdesk.seed.catalogue import CATALOGUE_ROWS

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CASES = ROOT / "data" / "golden" / "cases.jsonl"
DEFAULT_OUT = ROOT / "evals" / "results"
CALLS_PER_CASE = 2  # one to match, one to extract (matching is sometimes free)
GBP_PER_CALL = (0.01, 0.02)  # rough guess, only used for the question before the run


def load_cases(path: Path, limit: int | None) -> list[dict]:
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    cases = [json.loads(line) for line in lines]
    return cases[:limit] if limit else cases


def run_case(case: dict, catalogue: Catalogue) -> tuple[CaseScore, dict]:
    """Run match, then extract, for one case. Returns the score and a record for the results file.

    Extraction uses the EXPECTED order for an existing_order case (not the one
    match found), so a match mistake does not hide how well extraction works.
    """
    before = case["before"]
    expected = case["expected"]
    match = match_message(case["message"], before["customers"], before["orders"])

    extract = None
    if expected["decision"] == "existing_order":
        order = next(o for o in before["orders"] if o["order_id"] == expected["order_id"])
        items = [i for i in before["items"] if i["order_id"] == order["order_id"]]
        extract = extract_spec(case["message"], order, items, before.get("recent", []), catalogue)
    elif expected["decision"] == "new_enquiry":
        extract = extract_spec(case["message"], None, [], before.get("recent", []), catalogue)
    # A "not_an_order" message is never extracted, so there is nothing to score there.

    score = score_case(case, match, extract, catalogue)
    record = {"case_id": case["case_id"], "match": match.model_dump(),
              "extract": extract.model_dump() if extract else None}
    return score, record


def format_report(report: Report) -> str:
    rows = [
        ("Cases", str(report.cases)),
        ("Match accuracy", f"{report.match_accuracy:.0%}"),
        ("Field precision", f"{report.field_precision:.0%}"),
        ("Field recall", f"{report.field_recall:.0%}"),
        ("Wrong answers the AI marked low confidence", f"{report.wrong_marked_low_share:.0%}"),
        ("Off-catalogue values caught by the rules", str(report.off_catalogue_caught)),
        ("Estimated cost", f"£{report.cost_gbp_estimate:.2f}"),
    ]
    return "| Measure | Result |\n|---|---|\n" + "\n".join(f"| {name} | {value} |" for name, value in rows)


def format_misses(cases: list[dict], scores: list[CaseScore], records: list[dict]) -> str:
    """Every case that was not perfect: what was expected, what came back, and the AI's quote."""
    lines: list[str] = []
    for case, score, record in zip(cases, scores, records):
        problems: list[str] = []
        if not score.match_correct:
            got = record["match"]
            problems.append(f"- Match: expected {case['expected']['decision']} / {case['expected']['order_id'] or 'no order'}; "
                            f"got {got['decision']} / {got['order_id'] or 'no order'} ({got['reason']})")
        for f in score.wrong_fields:
            problems.append(f"- Wrong: item {f['item_no']} {f['field']}: expected {f['expected']!r}; "
                            f"got {f['value']!r} ({f['check_status']}). Quote: \"{f['quote']}\"")
        for f in score.extra_fields:
            where = f"item {f['item_no']}" if f["item_no"] is not None else f"new item {f['new_item_ref']}"
            problems.append(f"- Extra: {where} {f['field']}: got {f['value']!r} ({f['check_status']}, "
                            f"{f['confidence']} confidence). Quote: \"{f['quote']}\"")
        for f in score.missing_fields:
            problems.append(f"- Missing: item {f['item_no']} {f['field']}: expected {f['value']!r}; nothing reported")
        if problems:
            lines.append(f"### {score.case_id}: {case['about']}\n" + "\n".join(problems))
    return "\n\n".join(lines) if lines else "None: every case was perfect."


def write_results(out_dir: Path, stamp: str, report: Report, cases: list[dict],
                  scores: list[CaseScore], records: list[dict]) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{stamp}.md"
    path.write_text(f"# Evaluation {stamp}\n\n## Summary\n\n{format_report(report)}\n\n"
                    f"## Misses\n\n{format_misses(cases, scores, records)}\n", encoding="utf-8")
    # The full AI answers, for digging into later. Git ignores these .raw.json files.
    (out_dir / f"{stamp}.raw.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate the AI against the golden set.")
    parser.add_argument("--limit", type=int, help="only run the first N cases")
    parser.add_argument("--yes", action="store_true", help="skip the cost question")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="folder for the results file")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES, help="golden cases file")
    args = parser.parse_args(argv)

    cases = load_cases(args.cases, args.limit)
    low, high = (len(cases) * CALLS_PER_CASE * cost for cost in GBP_PER_CALL)
    print(f"{len(cases)} cases, about {CALLS_PER_CASE} Claude calls each: rough cost £{low:.2f} to £{high:.2f}")
    if not args.yes and input("Continue? [y/N] ").strip().lower() != "y":
        print("Cancelled.")
        return 0

    catalogue = Catalogue.from_rows(CATALOGUE_ROWS)
    scores: list[CaseScore] = []
    records: list[dict] = []
    try:
        for case in cases:
            score, record = run_case(case, catalogue)
            scores.append(score)
            records.append(record)
            print(f"{case['case_id']}: match {'ok' if score.match_correct else 'MISS'}, "
                  f"fields {score.correct_fields}/{score.expected_fields}")
    except AIError as error:
        print(f"Stopped: {error}")
        return 1

    report = summarise(scores, client.estimated_cost_gbp())
    print("\n" + format_report(report))
    path = write_results(args.out, datetime.now().strftime("%Y-%m-%d-%H%M"), report, cases, scores, records)
    print(f"\nResults written to {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

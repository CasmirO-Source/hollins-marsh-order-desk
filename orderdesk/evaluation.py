"""Scoring for the evaluation: how well did the AI do against the golden set?

Everything here is plain code with no network calls, so the scoring itself is
unit-tested. `evals/run_eval.py` does the live run and feeds results in.
"""

from dataclasses import dataclass, field

from orderdesk.ai.schemas import ExtractResult, FieldFinding, MatchResult
from orderdesk.rules.catalogue import Catalogue
from orderdesk.rules.spec import CheckResult, check_value

DIMENSIONS = ("width_mm", "depth_mm", "height_mm")


@dataclass
class CaseScore:
    case_id: str
    match_correct: bool
    expected_fields: int
    correct_fields: int
    wrong_fields: list[dict]  # right (item, field), wrong value
    extra_fields: list[dict]  # findings nobody expected
    wrong_marked_low: int  # wrong + extra findings the AI itself marked low confidence
    off_catalogue_caught: int
    missing_fields: list[dict] = field(default_factory=list)  # expected, but the AI did not report them
    note: str = ""  # why the case could not be run properly, if it could not


@dataclass
class Report:
    cases: int
    match_accuracy: float
    field_precision: float
    field_recall: float
    wrong_marked_low_share: float | None  # None when there were no wrong or extra findings
    off_catalogue_caught: int
    cost_gbp_estimate: float
    # The raw counts behind the percentages, so the numbers can be shown honestly.
    correct: int = 0
    expected: int = 0
    wrong: int = 0
    extra: int = 0
    low_marked: int = 0
    matched: int = 0


def _ratio(top: int, bottom: int) -> float:
    """top / bottom, or 1.0 when there is nothing to measure (no division by zero)."""
    return top / bottom if bottom else 1.0


def _blank(order_id: str | None) -> bool:
    return not (order_id or "").strip()


def match_is_correct(expected: dict, match: MatchResult) -> bool:
    """Decision must agree, and so must the order id (None and blank count as the same)."""
    if match.decision != expected["decision"]:
        return False
    if _blank(expected.get("order_id")) or _blank(match.order_id):
        return _blank(expected.get("order_id")) and _blank(match.order_id)
    return match.order_id == expected["order_id"]


def _same_value(field_name: str, expected: object, checked: "str | int | None") -> bool:
    """Dimensions compare as whole numbers; text ignores case and surrounding spaces."""
    if checked is None:
        return False
    if field_name in DIMENSIONS:
        return int(expected) == int(checked)
    return str(expected).strip().lower() == str(checked).strip().lower()


def score_case(case: dict, match: MatchResult, extract: ExtractResult | None, catalogue: Catalogue) -> CaseScore:
    """Compare one case's results with its hand-labelled answer.

    A finding matches an expected field on (item_no, field). It is:
    - correct: the key matches and the value, after `check_value`, equals the expected one;
    - wrong: the key matches but the value differs (or fails the rules check);
    - extra: nobody expected it. This includes findings about a NEW item
      (item_no None, new_item_ref set): the golden set has no new-item
      expectations, so those can never be right.
    A second finding for a key already answered also counts as extra.

    off_catalogue_caught: a wrong or extra finding whose value fails `check_value`
    and which was low confidence or flagged not_in_catalogue. The AI was wrong,
    but the fixed rules would have stopped it reaching the Sheet.
    wrong_marked_low: wrong or extra findings the AI marked low confidence,
    meaning the AI knew it was unsure and a person would look closely.
    """
    expected = {(f["item_no"], f["field"]): f["value"] for f in case["expected"]["fields"]}
    answered: set[tuple] = set()
    correct = 0
    wrong: list[dict] = []
    extra: list[dict] = []
    low = 0
    caught = 0

    for finding in (extract.findings if extract else []):
        key = (finding.item_no, finding.field)
        try:
            checked = check_value(catalogue, finding.field, finding.value)
        except ValueError:  # a field the rules do not know: cannot be right
            checked = CheckResult("unreadable", None, "unknown field")
        record = {"item_no": finding.item_no, "new_item_ref": finding.new_item_ref, "field": finding.field,
                  "value": finding.value, "checked": checked.value, "check_status": checked.status,
                  "confidence": finding.confidence, "quote": finding.quote}
        if key in expected and key not in answered:
            answered.add(key)
            if checked.status == "ok" and _same_value(finding.field, expected[key], checked.value):
                correct += 1
                continue
            record["expected"] = expected[key]
            wrong.append(record)
        else:
            extra.append(record)
        if finding.confidence == "low":
            low += 1
        if _caught_by_rules(finding, checked.status):
            caught += 1

    missing = [f for f in case["expected"]["fields"] if (f["item_no"], f["field"]) not in answered]
    return CaseScore(case_id=case["case_id"], match_correct=match_is_correct(case["expected"], match),
                     expected_fields=len(expected), correct_fields=correct, wrong_fields=wrong,
                     extra_fields=extra, wrong_marked_low=low, off_catalogue_caught=caught,
                     missing_fields=missing)


def _caught_by_rules(finding: FieldFinding, status: str) -> bool:
    return status != "ok" and (finding.confidence == "low" or status == "not_in_catalogue")


def summarise(scores: list[CaseScore], cost_gbp: float) -> Report:
    """Turn per-case scores into the headline numbers."""
    correct = sum(s.correct_fields for s in scores)
    wrong = sum(len(s.wrong_fields) for s in scores)
    extra = sum(len(s.extra_fields) for s in scores)
    expected = sum(s.expected_fields for s in scores)
    low = sum(s.wrong_marked_low for s in scores)
    matched = sum(s.match_correct for s in scores)
    return Report(
        cases=len(scores),
        match_accuracy=_ratio(sum(s.match_correct for s in scores), len(scores)),
        field_precision=_ratio(correct, correct + wrong + extra),
        field_recall=_ratio(correct, expected),
        # Nothing wrong means nothing to flag: say "no data" rather than a flattering 100%.
        wrong_marked_low_share=low / (wrong + extra) if wrong + extra else None,
        off_catalogue_caught=sum(s.off_catalogue_caught for s in scores),
        cost_gbp_estimate=cost_gbp,
        correct=correct, expected=expected, wrong=wrong, extra=extra, low_marked=low, matched=matched,
    )

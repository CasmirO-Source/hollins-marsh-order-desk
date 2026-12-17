"""Scoring is plain code, so these tests use hand-built results and never call Claude."""

from orderdesk.ai.schemas import ExtractResult, FieldFinding, MatchResult
from orderdesk.evaluation import score_case, summarise
from orderdesk.rules.catalogue import Catalogue
from orderdesk.seed.catalogue import CATALOGUE_ROWS

CATALOGUE = Catalogue.from_rows(CATALOGUE_ROWS)


def case(fields, decision="existing_order", order_id="HM-1"):
    return {"case_id": "T-1", "expected": {"decision": decision, "order_id": order_id, "fields": fields}}


def match(decision="existing_order", order_id="HM-1"):
    return MatchResult(decision=decision, order_id=order_id, customer_id=None, confidence="high", reason="")


def finding(field, value, item_no=1, confidence="high", new_item_ref=None):
    return FieldFinding(item_no=item_no, new_item_ref=new_item_ref, field=field, value=value,
                        quote="q", confidence=confidence, change_of_mind=False)


def extract(*findings):
    return ExtractResult(summary="", findings=list(findings), new_items=[], customer_questions=[],
                         urgent=False, urgent_reason=None, contact=None)


def test_perfect_case():
    fields = [{"item_no": 1, "field": "paint_colour", "value": "Pigeon Grey"},
              {"item_no": 1, "field": "handles", "value": "Knurled brass"}]
    score = score_case(case(fields), match(), extract(finding("paint_colour", "pigeon grey"),
                                                      finding("handles", "Knurled brass")), CATALOGUE)
    assert score.match_correct
    assert (score.expected_fields, score.correct_fields) == (2, 2)
    assert score.wrong_fields == [] and score.extra_fields == []


def test_wrong_field_marked_low_is_counted():
    fields = [{"item_no": 1, "field": "paint_colour", "value": "Pigeon Grey"}]
    score = score_case(case(fields), match(), extract(finding("paint_colour", "Lamp Black", confidence="low")), CATALOGUE)
    assert score.correct_fields == 0
    assert len(score.wrong_fields) == 1
    assert score.wrong_marked_low == 1


def test_extra_field_lowers_precision():
    fields = [{"item_no": 1, "field": "paint_colour", "value": "Pigeon Grey"}]
    score = score_case(case(fields), match(),
                       extract(finding("paint_colour", "Pigeon Grey"), finding("handles", "Knurled brass")), CATALOGUE)
    assert len(score.extra_fields) == 1
    report = summarise([score], cost_gbp=0.0)
    assert report.field_precision == 0.5
    assert report.field_recall == 1.0


def test_unit_converted_value_is_correct():
    fields = [{"item_no": 1, "field": "width_mm", "value": 600}]
    score = score_case(case(fields), match(), extract(finding("width_mm", "60cm")), CATALOGUE)
    assert score.correct_fields == 1


def test_new_item_finding_is_an_extra():
    score = score_case(case([]), match(), extract(finding("paint_colour", "Pigeon Grey", item_no=None, new_item_ref=1)), CATALOGUE)
    assert len(score.extra_fields) == 1


def test_off_catalogue_value_caught_by_rules():
    score = score_case(case([]), match(), extract(finding("paint_colour", "Sunset Orange", confidence="low")), CATALOGUE)
    assert score.off_catalogue_caught == 1
    assert score.wrong_marked_low == 1


def test_match_wrong_order_or_decision():
    wrong_order = score_case(case([]), match(order_id="HM-2"), None, CATALOGUE)
    wrong_decision = score_case(case([]), match(decision="unsure", order_id=None), None, CATALOGUE)
    assert not wrong_order.match_correct and not wrong_decision.match_correct


def test_blank_order_id_matches_none_for_non_orders():
    expected = case([], decision="not_an_order", order_id="")
    assert score_case(expected, match(decision="not_an_order", order_id=None), None, CATALOGUE).match_correct


def test_missing_expected_fields_are_listed():
    fields = [{"item_no": 1, "field": "paint_colour", "value": "Pigeon Grey"}]
    score = score_case(case(fields), match(), extract(), CATALOGUE)
    assert score.missing_fields == fields


def test_summarise_empty_has_no_flattering_numbers():
    report = summarise([], cost_gbp=0.5)
    assert report.wrong_marked_low_share is None
    assert (report.field_precision, report.field_recall) == (1.0, 1.0)
    assert report.cost_gbp_estimate == 0.5

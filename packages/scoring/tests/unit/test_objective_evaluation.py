"""Rehearsal objective evaluation (SPEC §9.7 / issue #62). No live LLM."""

import pytest

from scoring.objectives import (
    evaluate_objectives,
    fuzzy_outline_alignment,
    prep_objectives,
    text_match,
)


def _segments():
    return [
        {"id": 0, "start": 0.0, "end": 20.0, "text": "Good morning everyone, thanks for joining."},
        {
            "id": 1,
            "start": 20.0,
            "end": 60.0,
            "text": "Removing friction creates value for every customer.",
        },
        {
            "id": 2,
            "start": 60.0,
            "end": 120.0,
            "text": "First, the Acme outage story: Sarah spent hours on manual exports.",
        },
        {
            "id": 3,
            "start": 120.0,
            "end": 200.0,
            "text": "Then we automated the exports and cut the time to minutes.",
        },
        {
            "id": 4,
            "start": 200.0,
            "end": 260.0,
            "text": "To close: removing friction creates value, book a pilot workshop by Friday.",
        },
    ]


def _plan_outputs():
    plan = {"title": "Pilot", "must_include": "Acme outage", "goal": "book a pilot workshop"}
    outputs = {
        "core_message": {
            "candidates": [{"text": "Removing friction creates value"}],
            "cta": {"text": "book a pilot workshop by Friday"},
        },
        "outline": [
            {"section": "Opening", "minutes": 1.0},
            {"section": "Acme outage story", "minutes": 1.5},
            {"section": "Automation", "minutes": 1.0},
            {"section": "Close", "minutes": 1.0},
        ],
        "time_budget": {"available_speaking_min": 18.0},
    }
    outputs["objectives"] = prep_objectives(plan, outputs)["objectives"]
    return plan, outputs


def _content():
    return {
        "outline": {
            "sections": [
                {"title": "Opening", "start_seg": "S0001", "end_seg": "S0002"},
                {"title": "Acme outage", "start_seg": "S0003", "end_seg": "S0003"},
                {"title": "Automation", "start_seg": "S0004", "end_seg": "S0004"},
                {"title": "Close", "start_seg": "S0005", "end_seg": "S0005"},
            ],
            "insufficient_evidence": False,
        },
        "story_impact": {
            "stories": [{"start_seg": "S0003", "point": "Acme outage"}],
            "insufficient_evidence": False,
        },
    }


def _by_id(body):
    return {row["objective_id"]: row for row in body["results"]}


def test_prep_objectives_v1_covers_spec_table_with_targets():
    plan, outputs = _plan_outputs()
    ids = [row["id"] for row in outputs["objectives"]]
    assert ids == [
        "core_message_open",
        "core_message_close",
        "key_story",
        "outline_order",
        "slot_finish",
        "section_timing",
        "fillers",
        "cta",
        "slides_reading",
        "qa_answer_first",
    ]
    rows = {row["id"]: row for row in outputs["objectives"]}
    assert rows["core_message_open"]["target_text"] == "Removing friction creates value"
    assert rows["key_story"]["target_text"] == "Acme outage"
    assert rows["cta"]["target_text"] == "book a pilot workshop by Friday"


def test_text_match_is_accent_and_plural_tolerant():
    assert text_match(
        "Removing friction creates value", "remove the frictions, create value"
    ) == pytest.approx(1.0)
    assert text_match("automação dos relatórios", "a automacao de relatorio") == pytest.approx(1.0)
    assert text_match("", "anything") == 0.0


def test_fuzzy_alignment_matches_similar_labels_in_order():
    same = fuzzy_outline_alignment(
        ["Opening", "Acme outage story", "Close"], ["Opening", "Acme outage", "Close"]
    )
    assert same.status == "met"
    swapped = fuzzy_outline_alignment(
        ["Opening", "Problem", "Solution", "Close"], ["Close", "Solution", "Problem", "Opening"]
    )
    assert swapped.status in {"partial", "not_met"}
    assert fuzzy_outline_alignment([], ["Opening"]).status == "na"


def test_full_rehearsal_scores_each_check_type_with_evidence():
    plan, outputs = _plan_outputs()
    body = evaluate_objectives(
        plan_outputs=outputs,
        plan=plan,
        report={
            "metrics": [
                {"id": "tm_pct_of_slot", "raw_value": 0.90},
                {"id": "fl_filler_sounds_per_min", "raw_value": 5.0},
                {"id": "qa_answer_first_ratio", "raw_value": None},
            ]
        },
        transcript={"duration": 260.0, "segments": _segments()},
        content=_content(),
        slides_tab={
            "slides": [
                {"index": 1, "reading_overlap": 0.1},
                {"index": 2, "reading_overlap": 0.9},
            ]
        },
    )
    rows = _by_id(body)
    assert rows["core_message_open"]["status"] == "met"
    assert any(item.startswith("▶ 0:20") for item in rows["core_message_open"]["evidence"])
    assert rows["core_message_close"]["status"] == "met"
    assert rows["key_story"]["status"] == "met"
    assert rows["outline_order"]["status"] == "met"
    assert rows["slot_finish"]["status"] == "met"
    assert rows["section_timing"]["status"] in {"met", "partial", "not_met"}
    assert rows["fillers"]["status"] == "partial"  # 5.0 is within 2/min of the < 4 target
    assert rows["cta"]["status"] == "met"
    assert rows["slides_reading"]["status"] == "partial"
    assert [s["status"] for s in rows["slides_reading"]["slides"]] == ["met", "not_met"]
    assert rows["qa_answer_first"]["status"] == "na"
    assert all(row["evidence"] for row in body["results"])
    usable = [row for row in body["results"] if row["status"] != "na"]
    expected = sum(
        1.0 if r["status"] == "met" else 0.5 if r["status"] == "partial" else 0.0 for r in usable
    )
    assert body["objectives_score"] == pytest.approx(expected / len(usable))


def test_core_message_only_after_90s_is_not_met_in_the_opening():
    plan, outputs = _plan_outputs()
    segments = [
        {"id": 0, "start": 0.0, "end": 95.0, "text": "Hello and welcome, let me set the scene."},
        {"id": 1, "start": 100.0, "end": 140.0, "text": "Removing friction creates value."},
    ]
    body = evaluate_objectives(
        plan_outputs=outputs,
        plan=plan,
        transcript={"duration": 140.0, "segments": segments},
        content=_content(),
    )
    assert _by_id(body)["core_message_open"]["status"] == "not_met"


def test_missing_inputs_are_na_not_failures():
    plan, outputs = _plan_outputs()
    body = evaluate_objectives(plan_outputs=outputs, plan=plan)
    rows = _by_id(body)
    assert rows["outline_order"]["status"] == "na"
    assert rows["slides_reading"]["status"] == "na"
    assert rows["fillers"]["status"] == "na"
    assert body["objectives_score"] is None


def test_legacy_plan_objectives_are_scored_and_extended():
    outputs = {
        "core_message": {"candidates": [{"text": "Removing friction creates value"}]},
        "outline": [{"section": "Opening", "minutes": 1.0}, {"section": "Close", "minutes": 1.0}],
        "objectives": [
            {
                "id": "core_message",
                "text": "Removing friction creates value",
                "check_type": "llm_presence",
            },
            {"id": "cta", "text": None, "check_type": "llm_presence"},
            {
                "id": "time_90",
                "text": "Speaking time stays within 90% of the slot",
                "check_type": "metric_threshold",
            },
        ],
    }
    body = evaluate_objectives(
        plan_outputs=outputs,
        plan={"goal": "book a pilot workshop"},
        report={"metrics": [{"id": "tm_pct_of_slot", "raw_value": 0.97}]},
        transcript={"duration": 260.0, "segments": _segments()},
        content=_content(),
    )
    rows = _by_id(body)
    assert rows["core_message"]["status"] == "met"
    assert rows["time_90"]["status"] == "met"
    assert {"outline_order", "section_timing", "fillers"} <= set(rows)
    assert rows["cta"]["status"] == "met"


def test_slide_range_in_objective_text_limits_checked_slides():
    outputs = {
        "objectives": [
            {
                "id": "slides_reading",
                "check_type": "metric_threshold_per_slide",
                "text": "Don't read slides 2-3",
                "comparator": "<=",
                "target": 0.5,
            }
        ]
    }
    body = evaluate_objectives(
        plan_outputs=outputs,
        slides_tab={
            "slides": [
                {"index": 1, "reading_overlap": 0.9},
                {"index": 2, "reading_overlap": 0.1},
                {"index": 3, "reading_overlap": 0.2},
            ]
        },
    )
    row = body["results"][0]
    assert [s["slide"] for s in row["slides"]] == ["2", "3"]
    assert row["status"] == "met"

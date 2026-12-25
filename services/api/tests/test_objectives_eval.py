"""Linked-rehearsal objective evaluation from artifacts (issue #62)."""

import json
import os

os.environ.setdefault("DATABASE_URL", "postgresql://stagecoach@127.0.0.1/stagecoach_test")

from app.objectives_eval import evaluate_from_artifacts, read_artifact  # noqa: E402


def _write(directory, name, payload):
    path = directory / name
    path.write_text(json.dumps(payload), encoding="utf-8")
    return str(path)


def _plan_outputs():
    return {
        "core_message": {
            "candidates": [{"text": "Removing friction creates value"}],
            "cta": {"text": "book a pilot workshop by Friday"},
        },
        "outline": [{"section": "Opening", "minutes": 1.0}, {"section": "Close", "minutes": 1.0}],
        "objectives": [
            {
                "id": "core_message_open",
                "check_type": "llm_semantic_match",
                "text": "State the core message within the first 90 s",
                "timing": "t<=90",
            },
            {
                "id": "slot_finish",
                "check_type": "metric_threshold",
                "metric": "tm_pct_of_slot",
                "comparator": "<=",
                "target": 0.92,
            },
        ],
    }


def test_evaluates_finished_job_artifacts(tmp_path):
    report = _write(tmp_path, "report.json", {"metrics": [{"id": "tm_pct_of_slot", "raw_value": 0.9}]})
    _write(
        tmp_path,
        "transcript.json",
        {
            "duration": 120.0,
            "segments": [
                {"id": 0, "start": 5.0, "end": 30.0, "text": "Removing friction creates value."}
            ],
        },
    )
    body = evaluate_from_artifacts(
        plan_outputs=_plan_outputs(),
        plan={"title": "Pilot"},
        outputs={"report": report},
        media_root=tmp_path,
    )
    assert body is not None
    rows = {row["objective_id"]: row for row in body["results"]}
    assert rows["core_message_open"]["status"] == "met"
    assert rows["slot_finish"]["status"] == "met"
    assert body["objectives_score"] == 1.0


def test_no_report_means_not_evaluated(tmp_path):
    assert (
        evaluate_from_artifacts(
            plan_outputs=_plan_outputs(), plan={}, outputs={}, media_root=tmp_path
        )
        is None
    )


def test_artifacts_outside_media_root_are_ignored(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    root = tmp_path / "media"
    root.mkdir()
    path = _write(outside, "report.json", {"metrics": []})
    assert read_artifact({"report": path}, "report", "report.json", root) is None

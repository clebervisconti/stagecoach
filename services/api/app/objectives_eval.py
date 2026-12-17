"""Score a linked rehearsal against its talk plan's objectives (SPEC §9.7 / issue #62).

The arithmetic lives in ``scoring.objectives``. This module only finds the
analysis artifacts, calls the engine, and stores the result rows.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Optional

FINISHED_JOB_STATUSES = ("succeeded", "partial")


def _scoring_path() -> None:
    here = Path(__file__).resolve()
    for parent in [here, *here.parents]:
        candidate = parent / "packages" / "scoring"
        if candidate.exists() and str(candidate) not in sys.path:
            sys.path.insert(0, str(candidate))
            return
    mounted = Path("/packages/scoring")
    if mounted.exists() and str(mounted) not in sys.path:
        sys.path.insert(0, str(mounted))


def read_artifact(
    outputs: dict, key: str, filename: str, media_root: Path
) -> Optional[dict[str, Any]]:
    """Read a JSON artifact if it exists inside the media root. Never raises."""
    candidates: list[Path] = []
    raw = outputs.get(key)
    if isinstance(raw, str) and raw:
        candidates.append(Path(raw))
    for anchor in ("report", "analysis_result", "transcript"):
        base = outputs.get(anchor)
        if isinstance(base, str) and base:
            candidates.append(Path(base).parent / filename)
    root = media_root.resolve()
    for candidate in candidates:
        try:
            resolved = candidate.resolve()
            if not resolved.is_relative_to(root) or not resolved.is_file():
                continue
            data = json.loads(resolved.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            return data
    return None


def evaluate_from_artifacts(
    *,
    plan_outputs: dict[str, Any],
    plan: dict[str, Any],
    outputs: dict,
    media_root: Path,
) -> Optional[dict[str, Any]]:
    """Evaluate objectives for one finished job. None when there is no report yet."""
    report = read_artifact(outputs, "report", "report.json", media_root) or read_artifact(
        outputs, "analysis_result", "analysis_result.json", media_root
    )
    if report is None:
        return None
    transcript = read_artifact(outputs, "transcript", "transcript.json", media_root)
    content = read_artifact(outputs, "content", "content.json", media_root)
    slides_tab = read_artifact(outputs, "slides_tab", "slides_tab.json", media_root)
    _scoring_path()
    from scoring.objectives import evaluate_objectives

    return evaluate_objectives(
        plan_outputs=plan_outputs,
        plan=plan,
        report=report,
        transcript=transcript,
        content=content,
        slides_tab=slides_tab,
    )


def store_results(db: Any, *, job_id: Any, plan_id: Any, results: list[dict[str, Any]]) -> None:
    """Replace this job's objective_scores rows for the plan (idempotent)."""
    from app.models.talk_plan import ObjectiveScore

    db.query(ObjectiveScore).filter(
        ObjectiveScore.job_id == job_id, ObjectiveScore.talk_plan_id == plan_id
    ).delete(synchronize_session=False)
    for row in results:
        db.add(
            ObjectiveScore(
                job_id=job_id,
                talk_plan_id=plan_id,
                objective_id=str(row["objective_id"])[:80],
                status=row["status"],
                score=row.get("score"),
                evidence_ids=list(row.get("evidence") or []),
            )
        )

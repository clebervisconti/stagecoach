"""POST/GET /goals (issue #65)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.goals_service import (
    apply_progress,
    goal_met,
    progress_label,
    progress_trail,
    validate_goal,
)
from app.models.analysis_job import AnalysisJob
from app.models.category_score import CategoryScore
from app.models.metric_value import MetricValue
from app.models.session import Session as SessionModel
from app.models.talk_plan import Goal
from app.models.user import User

router = APIRouter(prefix="/goals", tags=["goals"])


class GoalCreate(BaseModel):
    metric_id: Optional[str] = Field(None, max_length=80)
    category_id: Optional[str] = Field(None, max_length=80)
    comparator: str = Field(..., max_length=16)
    target: float


FINISHED_JOB_STATUSES = ("succeeded", "partial")


def _latest_job(db: Session, user_id: Any) -> AnalysisJob | None:
    # Newest finished analysis, so a new upload or a running/failed job does not blank progress.
    return (
        db.query(AnalysisJob)
        .join(SessionModel, AnalysisJob.session_id == SessionModel.id)
        .filter(
            SessionModel.user_id == user_id,
            AnalysisJob.status.in_(FINISHED_JOB_STATUSES),
        )
        .order_by(AnalysisJob.created_at.desc())
        .first()
    )


def _finished_jobs(db: Session, user_id: Any) -> list[AnalysisJob]:
    """Finished analyses across the user's sessions, oldest first.

    One job per session: the newest finished one, so a re-analysis does not
    count the same rehearsal twice.
    """
    rows = (
        db.query(AnalysisJob)
        .join(SessionModel, AnalysisJob.session_id == SessionModel.id)
        .filter(
            SessionModel.user_id == user_id,
            AnalysisJob.status.in_(FINISHED_JOB_STATUSES),
        )
        .order_by(AnalysisJob.created_at.asc())
        .all()
    )
    newest_per_session: dict[Any, AnalysisJob] = {}
    for row in rows:
        newest_per_session[row.session_id] = row
    return sorted(newest_per_session.values(), key=lambda row: row.created_at)


def _job_value(db: Session, job: AnalysisJob, goal: Goal) -> float | None:
    if goal.metric_id:
        row = (
            db.query(MetricValue)
            .filter(MetricValue.job_id == job.id, MetricValue.metric_id == goal.metric_id)
            .first()
        )
        return None if row is None else row.raw_value
    row = (
        db.query(CategoryScore)
        .filter(CategoryScore.job_id == job.id, CategoryScore.category_id == goal.category_id)
        .first()
    )
    return None if row is None or row.score is None else float(row.score)


def _history(db: Session, jobs: list[AnalysisJob], goal: Goal) -> list[dict[str, Any]]:
    """Goal value per finished rehearsal, oldest first. Sessions without the value are skipped."""
    points: list[dict[str, Any]] = []
    for job in jobs:
        value = _job_value(db, job, goal)
        if value is None:
            continue
        points.append(
            {
                "session_id": str(job.session_id),
                "job_id": str(job.id),
                "created_at": job.created_at.isoformat() if job.created_at else None,
                "value": float(value),
                "met": goal_met(float(value), goal.comparator, float(goal.target)),
            }
        )
    return points


def _serialize(
    goal: Goal, latest: float | None, history: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    payload = apply_progress(
        {
            "id": str(goal.id),
            "metric_id": goal.metric_id,
            "category_id": goal.category_id,
            "comparator": goal.comparator,
            "target": goal.target,
            "created_at": goal.created_at.isoformat() if goal.created_at else None,
            "achieved_at": goal.achieved_at.isoformat() if goal.achieved_at else None,
        },
        latest,
    )
    payload["label"] = progress_label(payload)
    payload["history"] = list(history or [])
    payload["trail"] = progress_trail(payload, payload["history"])
    return payload


@router.post("", status_code=201)
def create_goal(
    body: GoalCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    validate_goal(body.metric_id, body.category_id, body.comparator)
    goal = Goal(
        user_id=current_user.id,
        metric_id=body.metric_id,
        category_id=body.category_id,
        comparator=body.comparator,
        target=body.target,
    )
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return _serialize(goal, None)


@router.get("")
def list_goals(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    jobs = _finished_jobs(db, current_user.id)
    rows = (
        db.query(Goal)
        .filter(Goal.user_id == current_user.id)
        .order_by(Goal.created_at.desc())
        .all()
    )
    goals = []
    for row in rows:
        history = _history(db, jobs, row)
        # Latest value stays the newest finished analysis that measured this goal.
        latest = history[-1]["value"] if history else None
        payload = _serialize(row, latest, history)
        if payload.get("achieved_at") and row.achieved_at is None:
            raw = payload["achieved_at"]
            parsed = datetime.fromisoformat(raw) if isinstance(raw, str) else raw
            if getattr(parsed, "tzinfo", None):
                parsed = parsed.replace(tzinfo=None)
            row.achieved_at = parsed
        goals.append(payload)
    if any(row.achieved_at is not None for row in rows):
        db.commit()
    return {"goals": goals}

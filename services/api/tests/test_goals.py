"""Goals create/progress (issue #65). No live database."""

import os

os.environ.setdefault("DATABASE_URL", "postgresql://stagecoach@127.0.0.1/stagecoach_test")

import pytest
from fastapi import HTTPException

from app.goals_service import apply_progress, goal_met, progress_label, validate_goal


def test_validate_requires_one_target_and_known_comparator():
    validate_goal("fl_filler_sounds_per_min", None, "<")
    with pytest.raises(HTTPException) as both:
        validate_goal("fl_filler_sounds_per_min", "fluency", "<")
    assert both.value.status_code == 422
    with pytest.raises(HTTPException) as bad:
        validate_goal("fl_filler_sounds_per_min", None, "≈")
    assert bad.value.status_code == 422


def test_progress_sets_achieved_at_once():
    assert goal_met(2.8, "<", 3.0) is True
    assert goal_met(3.6, "<", 3.0) is False
    first = apply_progress(
        {"metric_id": "fl_filler_sounds_per_min", "comparator": "<", "target": 3.0},
        2.8,
    )
    assert first["achieved_at"]
    assert "✓" in progress_label(first)
    locked = apply_progress({**first, "achieved_at": "2026-01-01T00:00:00+00:00"}, 4.0)
    assert locked["achieved_at"] == "2026-01-01T00:00:00+00:00"


class _CapturingDb:
    """Builds real SQLAlchemy queries and records the statement instead of executing it."""

    def __init__(self):
        from sqlalchemy.orm import Session

        self._session = Session()
        self.statements = []

    def query(self, *entities):
        db = self
        query = self._session.query(*entities)

        class _Query(type(query)):
            def first(self):
                db.statements.append(self.statement)
                return None

        query.__class__ = _Query
        return query


def test_latest_job_uses_newest_finished_job_across_sessions():
    """A newer created session or a running/failed job must not blank goal progress."""
    from sqlalchemy.dialects import postgresql

    from app.routers.goals import _latest_job

    db = _CapturingDb()
    assert _latest_job(db, "user-1") is None
    assert len(db.statements) == 1
    compiled = db.statements[0].compile(dialect=postgresql.dialect())
    sql = str(compiled).lower()
    assert "from analysis_jobs join sessions" in sql
    assert "sessions.user_id =" in sql
    assert "analysis_jobs.status in" in sql
    assert "order by analysis_jobs.created_at desc" in sql
    statuses = next(v for v in compiled.params.values() if isinstance(v, (list, tuple)))
    assert set(statuses) == {"succeeded", "partial"}


def test_progress_trail_lists_recent_values_and_marks_achieved():
    from app.goals_service import progress_trail

    goal = {
        "metric_id": "fl_filler_sounds_per_min",
        "comparator": "<",
        "target": 3.0,
        "achieved_at": "2026-12-01T00:00:00",
    }
    history = [{"value": 4.1}, {"value": 3.6}, {"value": 2.8}]
    assert progress_trail(goal, history) == "fl_filler_sounds_per_min < 3: 4.1 → 3.6 → 2.8 ✓"
    assert progress_trail({**goal, "achieved_at": None}, []) == "fl_filler_sounds_per_min < 3: —"
    long_history = [{"value": float(n)} for n in range(1, 9)]
    assert progress_trail({**goal, "achieved_at": None}, long_history).endswith("3 → 4 → 5 → 6 → 7 → 8")


def test_finished_jobs_keep_newest_finished_job_per_session_oldest_first():
    from datetime import datetime
    from types import SimpleNamespace

    from app.routers import goals as goals_router

    jobs = [
        SimpleNamespace(id="j1", session_id="s1", created_at=datetime(2026, 12, 1)),
        SimpleNamespace(id="j2", session_id="s2", created_at=datetime(2026, 12, 2)),
        SimpleNamespace(id="j3", session_id="s1", created_at=datetime(2026, 12, 3)),
    ]

    class _Query:
        def join(self, *args):
            return self

        def filter(self, *args):
            return self

        def order_by(self, *args):
            return self

        def all(self):
            return jobs

    db = SimpleNamespace(query=lambda *args: _Query())
    kept = goals_router._finished_jobs(db, "user-1")
    assert [job.id for job in kept] == ["j2", "j3"]


def test_history_skips_sessions_without_the_value_and_flags_met():
    from datetime import datetime
    from types import SimpleNamespace

    from app.routers import goals as goals_router

    values = {"j1": 4.1, "j2": None, "j3": 2.8}
    jobs = [
        SimpleNamespace(id=job_id, session_id=f"s-{job_id}", created_at=datetime(2026, 12, day))
        for day, job_id in ((1, "j1"), (2, "j2"), (3, "j3"))
    ]
    goal = SimpleNamespace(metric_id="fl_filler_sounds_per_min", category_id=None, comparator="<", target=3.0)
    original = goals_router._job_value
    goals_router._job_value = lambda db, job, goal: values[job.id]
    try:
        history = goals_router._history(None, jobs, goal)
    finally:
        goals_router._job_value = original
    assert [(point["value"], point["met"]) for point in history] == [(4.1, False), (2.8, True)]

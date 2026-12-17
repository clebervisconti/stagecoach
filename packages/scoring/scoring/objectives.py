"""Objective check engine (SPEC §9.7 / issue #62).

Alignment and thresholds are code. LLM check types accept a provided match
score so tests never call a paid model.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

Status = Literal["met", "partial", "not_met", "na"]


@dataclass(frozen=True)
class AlignmentResult:
    score: float
    planned: list[str]
    actual: list[str]
    status: Status


@dataclass(frozen=True)
class ObjectiveResult:
    objective_id: str
    check_type: str
    status: Status
    score: float | None
    evidence: list[str]


def outline_alignment(planned: Sequence[str], actual: Sequence[str]) -> AlignmentResult:
    """outline_alignment check type: Needleman–Wunsch on section labels."""
    return needleman_wunsch(list(planned), list(actual))


def needleman_wunsch(
    planned: list[str],
    actual: list[str],
    *,
    match: int = 2,
    mismatch: int = -1,
    gap: int = -1,
) -> AlignmentResult:
    """Global alignment of planned vs detected section labels."""
    if not planned and not actual:
        return AlignmentResult(score=1.0, planned=[], actual=[], status="na")
    n = len(planned)
    m = len(actual)
    grid = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        grid[i][0] = i * gap
    for j in range(1, m + 1):
        grid[0][j] = j * gap
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            diag = grid[i - 1][j - 1] + (match if planned[i - 1] == actual[j - 1] else mismatch)
            grid[i][j] = max(diag, grid[i - 1][j] + gap, grid[i][j - 1] + gap)
    raw = grid[n][m]
    perfect = match * max(n, m, 1)
    worst = gap * (n + m) if (n + m) else 0
    span = perfect - worst
    norm = 1.0 if span == 0 else (raw - worst) / span
    norm = max(0.0, min(1.0, norm))
    return AlignmentResult(score=norm, planned=planned, actual=actual, status=_band(norm))


def _band(value: float) -> Status:
    if value >= 0.8:
        return "met"
    if value >= 0.5:
        return "partial"
    return "not_met"


def metric_threshold(
    value: float | None,
    *,
    comparator: str,
    target: float,
    window: float | None = None,
) -> ObjectiveResult:
    if value is None:
        return ObjectiveResult("metric", "metric_threshold", "na", None, ["value missing"])
    ok = _compare(value, comparator, target)
    if ok:
        status: Status = "met"
        score = 1.0
    else:
        if window is not None:
            relaxed = target + window if comparator.startswith("<") else target - window
            near = _compare(value, comparator, relaxed)
        else:
            near = False
        if near:
            status = "partial"
            score = 0.5
        else:
            status = "not_met"
            score = 0.0
    return ObjectiveResult(
        "metric",
        "metric_threshold",
        status,
        score,
        [f"{value} {comparator} {target}"],
    )


def _compare(value: float, comparator: str, target: float) -> bool:
    if comparator in {"<=", "le"}:
        return value <= target
    if comparator in {">=", "ge"}:
        return value >= target
    if comparator in {"<", "lt"}:
        return value < target
    if comparator in {">", "gt"}:
        return value > target
    return value == target


def llm_check(
    objective_id: str,
    check_type: str,
    match: float | None,
    *,
    timing_ok: bool | None = None,
) -> ObjectiveResult:
    """llm_semantic_match / llm_presence using a provided match in [0, 1]."""
    if match is None:
        return ObjectiveResult(objective_id, check_type, "na", None, ["no match available"])
    status = _band(match)
    if timing_ok is False:
        status = "partial" if match >= 0.5 else "not_met"
    score = {"met": 1.0, "partial": 0.5, "not_met": 0.0, "na": None}[status]
    evidence = [f"match={match}"]
    if timing_ok is not None:
        evidence.append(f"timing_ok={timing_ok}")
    return ObjectiveResult(objective_id, check_type, status, score, evidence)


def objectives_score(results: list[ObjectiveResult]) -> float | None:
    """Share met; partial counts as 0.5. N/A ignored."""
    usable = [row for row in results if row.status != "na"]
    if not usable:
        return None
    total = 0.0
    for row in usable:
        if row.status == "met":
            total += 1.0
        elif row.status == "partial":
            total += 0.5
    return total / len(usable)


def per_slide_threshold(
    slide_values: Mapping[str, float | None],
    *,
    comparator: str,
    target: float,
    window: float | None = None,
) -> list[ObjectiveResult]:
    """metric_threshold per slide (e.g. va_reading_ratio on slides 5–9)."""
    results: list[ObjectiveResult] = []
    for slide_id, value in slide_values.items():
        row = metric_threshold(value, comparator=comparator, target=target, window=window)
        results.append(
            ObjectiveResult(
                f"slide:{slide_id}",
                "metric_threshold",
                row.status,
                row.score,
                [*row.evidence, f"slide={slide_id}"],
            )
        )
    return results


def evaluate_check(
    *,
    objective_id: str,
    check_type: str,
    planned: Sequence[str] | None = None,
    actual: Sequence[str] | None = None,
    value: float | None = None,
    comparator: str = "<=",
    target: float = 0.0,
    window: float | None = None,
    match: float | None = None,
    timing_ok: bool | None = None,
) -> ObjectiveResult:
    if check_type == "outline_alignment":
        result = outline_alignment(list(planned or []), list(actual or []))
        return ObjectiveResult(
            objective_id,
            check_type,
            result.status,
            result.score,
            ["needleman_wunsch"],
        )
    if check_type in {"llm_semantic_match", "llm_presence"}:
        return llm_check(objective_id, check_type, match, timing_ok=timing_ok)
    if check_type in {"metric_threshold", "metric_threshold_per_slide"}:
        row = metric_threshold(value, comparator=comparator, target=target, window=window)
        return ObjectiveResult(objective_id, check_type, row.status, row.score, row.evidence)
    raise ValueError(f"unknown check_type: {check_type}")


def prep_objectives(
    plan: Mapping[str, Any], outputs: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    """prep_objectives_v1: measurable checks from a finalized plan (SPEC §9.7).

    Deterministic. ``outputs`` is the plan's prep output (core message, CTA); when
    it is missing the plan fields are used. Each objective carries the target text
    or metric the rehearsal check compares against.
    """
    outputs = outputs or {}
    title = str(plan.get("title") or "this talk")
    story = str(plan.get("must_include") or "").strip()
    core = _core_message_text(outputs)
    cta = _cta_text(outputs) or str(plan.get("goal") or "").strip()
    sections = [row["name"] for row in _planned_sections(outputs)]
    story_objective: dict[str, Any] = {
        "id": "key_story",
        "check_type": "llm_presence",
        "text": f"Include the “{story}” story"
        if story
        else "Include a story that supports the core message",
    }
    if story:
        story_objective["target_text"] = story
    outline_text = (
        "Cover sections " + ", ".join(sections) + " in order"
        if sections
        else f"Cover planned sections for {title} in order"
    )
    cta_objective: dict[str, Any] = {
        "id": "cta",
        "check_type": "llm_semantic_match",
        "text": f"Deliver the CTA: {cta}" if cta else "Deliver a specific call to action",
    }
    if cta:
        cta_objective["target_text"] = cta
    core_fields = {"target_text": core} if core else {}
    return {
        "prompt_id": "prep_objectives_v1",
        "objectives": [
            {
                "id": "core_message_open",
                "check_type": "llm_semantic_match",
                "text": "State the core message within the first 90 s",
                "timing": "t<=90",
                **core_fields,
            },
            {
                "id": "core_message_close",
                "check_type": "llm_semantic_match",
                "text": "Repeat the core message in the close",
                "window": "last_90s",
                **core_fields,
            },
            story_objective,
            {"id": "outline_order", "check_type": "outline_alignment", "text": outline_text},
            {
                "id": "slot_finish",
                "check_type": "metric_threshold",
                "text": "Finish at ≤ 92% of the slot",
                "metric": "tm_pct_of_slot",
                "comparator": "<=",
                "target": 0.92,
            },
            {
                "id": "section_timing",
                "check_type": "metric_threshold",
                "text": "Section timing within ±15% of the plan",
                "metric": "tm_section_variance",
                "comparator": "<=",
                "target": 0.15,
            },
            {
                "id": "fillers",
                "check_type": "metric_threshold",
                "text": "Filler sounds < 4/min",
                "metric": "fl_filler_sounds_per_min",
                "comparator": "<",
                "target": 4.0,
            },
            cta_objective,
            {
                "id": "slides_reading",
                "check_type": "metric_threshold_per_slide",
                "text": "Don't read the slides aloud",
                "metric": "va_reading_ratio",
                "comparator": "<=",
                "target": 0.5,
            },
            {
                "id": "qa_answer_first",
                "check_type": "metric_threshold",
                "text": "Answer-first in Q&A",
                "metric": "qa_answer_first_ratio",
                "comparator": ">=",
                "target": 0.7,
            },
        ],
    }


# ---------------------------------------------------------------------------
# Rehearsal evaluation (issue #62): turn a plan's objectives into statuses with
# evidence for one analysed rehearsal. Pure functions; no model calls.
# ---------------------------------------------------------------------------


_STOPWORDS = frozenset(
    """
    a an the and or but if of to in on at for with by from as is are was were be been being
    it its this that these those we you they our your their i me my us he she his her them
    will would can could should shall may might must do does did done have has had not no
    so than then there here what which who whom whose when where why how all any some each
    about into over under after before again more most other such only own same too very
    just also up out off down please let lets go going get got make
    o a os as um uma uns umas de do da dos das em no na nos nas por para com sem e ou mas
    que se ao aos à às é são foi ser estar está isso isto esse essa este esta nós vocês
    ele ela eles elas seu sua seus suas meu minha nosso nossa mais menos muito já não sim
    como quando onde qual quais pelo pela pelos pelas também
    """.split()
)

_SUFFIXES = ("ções", "ção", "mente", "ing", "ies", "es", "s")


def _stem(token: str) -> str:
    for suffix in _SUFFIXES:
        if token.endswith(suffix) and len(token) - len(suffix) >= 4:
            base = token[: -len(suffix)]
            token = base + "y" if suffix == "ies" else base
            break
    # "removing" -> "remov" and "remove" -> "remov" compare equal.
    if len(token) > 4 and token.endswith("e"):
        token = token[:-1]
    return token


def content_tokens(text: Any) -> set[str]:
    """Lower-cased, accent-folded content words (stopwords removed, lightly stemmed)."""
    folded = unicodedata.normalize("NFKD", str(text or ""))
    folded = "".join(ch for ch in folded if not unicodedata.combining(ch)).lower()
    words = re.findall(r"[a-z0-9]+", folded)
    return {_stem(w) for w in words if w not in _STOPWORDS and len(w) > 1}


def text_match(target: Any, candidate: Any) -> float:
    """Share of the target's content words that appear in the candidate, in [0, 1]."""
    wanted = content_tokens(target)
    if not wanted:
        return 0.0
    found = content_tokens(candidate)
    return len(wanted & found) / len(wanted)


def best_window_match(
    target: Any,
    segments: Sequence[Mapping[str, Any]],
    *,
    span: int = 3,
) -> tuple[float, Mapping[str, Any] | None]:
    """Best match of target against any run of up to `span` consecutive segments."""
    best = 0.0
    best_segment: Mapping[str, Any] | None = None
    rows = list(segments)
    for i in range(len(rows)):
        for width in range(1, span + 1):
            if i + width > len(rows):
                break
            window = rows[i : i + width]
            joined = " ".join(str(seg.get("text") or "") for seg in window)
            score = text_match(target, joined)
            if score > best + 1e-9:
                best = score
                # Cite the segment inside the window that carries most of the match.
                best_segment = max(window, key=lambda seg: text_match(target, seg.get("text")))
    return best, best_segment


def _seg_index(seg_id: Any) -> int | None:
    """'S0007' -> 7. Transcript ids are 0-based, content ids are 1-based."""
    if seg_id is None:
        return None
    match = re.search(r"(\d+)", str(seg_id))
    return int(match.group(1)) if match else None


def _segment_start_for_content_id(
    seg_id: Any, segments: Sequence[Mapping[str, Any]]
) -> float | None:
    index = _seg_index(seg_id)
    if index is None:
        return None
    pos = index - 1
    if 0 <= pos < len(segments):
        start = segments[pos].get("start")
        return float(start) if isinstance(start, (int, float)) else None
    return None


def _segment_end_for_content_id(seg_id: Any, segments: Sequence[Mapping[str, Any]]) -> float | None:
    index = _seg_index(seg_id)
    if index is None:
        return None
    pos = index - 1
    if 0 <= pos < len(segments):
        end = segments[pos].get("end")
        return float(end) if isinstance(end, (int, float)) else None
    return None


def _clock(seconds: float | None) -> str:
    if seconds is None:
        return "?:??"
    total = max(0, int(round(seconds)))
    return f"{total // 60}:{total % 60:02d}"


def _as_text(value: Any) -> str:
    if isinstance(value, Mapping):
        for key in ("text", "title", "name", "description"):
            if value.get(key):
                return str(value[key])
        return ""
    return "" if value is None else str(value)


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _label_similarity(planned: str, actual: str) -> float:
    left, right = content_tokens(planned), content_tokens(actual)
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def fuzzy_outline_alignment(
    planned: Sequence[str],
    actual: Sequence[str],
    *,
    match_at: float = 0.34,
) -> AlignmentResult:
    """Needleman–Wunsch where two section labels match when they share content words."""
    if not planned or not actual:
        return AlignmentResult(score=0.0, planned=list(planned), actual=list(actual), status="na")
    n, m = len(planned), len(actual)
    gap, mismatch, match = -1, -1, 2
    grid = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        grid[i][0] = i * gap
    for j in range(1, m + 1):
        grid[0][j] = j * gap
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            same = _label_similarity(planned[i - 1], actual[j - 1]) >= match_at
            diag = grid[i - 1][j - 1] + (match if same else mismatch)
            grid[i][j] = max(diag, grid[i - 1][j] + gap, grid[i][j - 1] + gap)
    raw = grid[n][m]
    perfect = match * max(n, m)
    worst = gap * (n + m)
    norm = max(0.0, min(1.0, (raw - worst) / (perfect - worst)))
    return AlignmentResult(
        score=norm, planned=list(planned), actual=list(actual), status=_band(norm)
    )


def _result(
    objective_id: str,
    check_type: str,
    status: Status,
    score: float | None,
    evidence: list[str],
    *,
    t_start: float | None = None,
    slides: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    row: dict[str, Any] = {
        "objective_id": objective_id,
        "check_type": check_type,
        "status": status,
        "score": score,
        "evidence": evidence,
        "t_start": t_start,
    }
    if slides is not None:
        row["slides"] = slides
    return row


def _na(objective_id: str, check_type: str, reason: str) -> dict[str, Any]:
    return _result(objective_id, check_type, "na", None, [reason])


def _kind(objective: Mapping[str, Any]) -> str:
    """Classify an objective into one evaluation rule."""
    oid = str(objective.get("id") or "")
    check = str(objective.get("check_type") or "")
    text = str(objective.get("text") or "").lower()
    metric = str(objective.get("metric") or "")
    if oid == "core_message_open" or objective.get("timing"):
        return "core_open"
    if oid == "core_message_close" or objective.get("window"):
        return "core_close"
    if oid == "core_message":
        return "core_any"
    if oid == "key_story":
        return "story"
    if check == "outline_alignment" or oid == "outline_order":
        return "outline"
    if oid == "cta" or "call to action" in text or text.startswith("deliver the cta"):
        return "cta"
    if check.startswith("metric_threshold"):
        if oid == "time_90":
            return "slot"
        if check == "metric_threshold_per_slide" or oid == "slides_reading":
            return "slides"
        if metric:
            return f"metric:{metric}"
        if "slot" in text or "90%" in text:
            return "slot"
        if "section timing" in text or "section" in text:
            return "metric:tm_section_variance"
        if "filler" in text:
            return "metric:fl_filler_sounds_per_min"
        if "slide" in text or "read" in text:
            return "slides"
        if "q&a" in text or "answer-first" in text or "answer first" in text:
            return "metric:qa_answer_first_ratio"
        return "metric:unknown"
    if check in {"llm_presence", "llm_semantic_match"}:
        return "presence"
    return "unknown"


def _legacy_defaults(objectives: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Plans written before prep_objectives_v1 carry three generic objectives.

    Add the measurable §9.7 checks they lack so those rehearsals are scored too.
    """
    rows = [dict(o) for o in objectives if isinstance(o, Mapping)]
    kinds = {_kind(o) for o in rows}
    legacy = bool(kinds & {"core_any"}) or any(o.get("id") == "time_90" for o in rows)
    if not legacy:
        return rows
    for extra in (
        {
            "id": "outline_order",
            "check_type": "outline_alignment",
            "text": "Cover the planned sections in order",
        },
        {
            "id": "section_timing",
            "check_type": "metric_threshold",
            "text": "Section timing within ±15% of the plan",
            "metric": "tm_section_variance",
            "comparator": "<=",
            "target": 0.15,
        },
        {
            "id": "fillers",
            "check_type": "metric_threshold",
            "text": "Filler sounds < 4/min",
            "metric": "fl_filler_sounds_per_min",
            "comparator": "<",
            "target": 4.0,
        },
    ):
        if _kind(extra) not in kinds:
            rows.append(extra)
            kinds.add(_kind(extra))
    return rows


def _planned_sections(plan_outputs: Mapping[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for item in plan_outputs.get("outline") or []:
        if isinstance(item, Mapping):
            name = str(item.get("section") or item.get("name") or item.get("title") or "")
            if name:
                rows.append({"name": name, "minutes": _number(item.get("minutes"))})
    return rows


def _actual_sections(
    content: Mapping[str, Any] | None,
    segments: Sequence[Mapping[str, Any]],
    duration: float | None,
) -> list[dict[str, Any]]:
    outline = (content or {}).get("outline") or {}
    if not isinstance(outline, Mapping) or outline.get("insufficient_evidence"):
        return []
    sections = [s for s in (outline.get("sections") or []) if isinstance(s, Mapping)]
    rows: list[dict[str, Any]] = []
    for section in sections:
        start = _segment_start_for_content_id(section.get("start_seg"), segments)
        end = _segment_end_for_content_id(section.get("end_seg"), segments)
        rows.append({"name": str(section.get("title") or ""), "start": start, "end": end})
    for i, row in enumerate(rows):
        nxt = rows[i + 1]["start"] if i + 1 < len(rows) else duration
        stop = nxt if nxt is not None else row["end"]
        if row["start"] is not None and stop is not None and stop >= row["start"]:
            row["minutes"] = (stop - row["start"]) / 60.0
        else:
            row["minutes"] = None
    return rows


def _core_message_text(plan_outputs: Mapping[str, Any]) -> str:
    core = plan_outputs.get("core_message")
    if isinstance(core, Mapping):
        candidates = core.get("candidates") or []
        if candidates:
            return _as_text(candidates[0])
        return _as_text(core)
    return _as_text(core)


def _cta_text(plan_outputs: Mapping[str, Any]) -> str:
    core = plan_outputs.get("core_message")
    if isinstance(core, Mapping):
        return _as_text(core.get("cta"))
    return ""


def _duration(
    transcript: Mapping[str, Any] | None, segments: Sequence[Mapping[str, Any]]
) -> float | None:
    value = _number((transcript or {}).get("duration"))
    if value:
        return value
    ends = [e for e in (_number(s.get("end")) for s in segments) if e is not None]
    return max(ends) if ends else None


def _semantic(
    objective_id: str,
    check_type: str,
    target: str,
    pool: Sequence[Mapping[str, Any]],
    *,
    timing_ok: bool | None = None,
    timing_note: str | None = None,
    empty_reason: str = "no transcript in this window",
) -> dict[str, Any]:
    if not target.strip():
        return _na(objective_id, check_type, "the plan has no target text for this objective")
    if not pool:
        return _na(objective_id, check_type, empty_reason)
    match, seg = best_window_match(target, pool)
    checked = llm_check(objective_id, check_type, match, timing_ok=timing_ok)
    evidence = [f"lexical match {match:.2f} with the plan text"]
    start = _number(seg.get("start")) if seg else None
    if seg is not None and match > 0:
        quote = str(seg.get("text") or "").strip()
        evidence.append(f'▶ {_clock(start)} "{quote[:160]}"')
    if timing_note:
        evidence.append(timing_note)
    evidence.append("Deterministic word-overlap check; no language model was called.")
    return _result(
        objective_id,
        check_type,
        checked.status,
        checked.score,
        evidence,
        t_start=start if match > 0 else None,
    )


def evaluate_objectives(
    *,
    plan_outputs: Mapping[str, Any],
    plan: Mapping[str, Any] | None = None,
    report: Mapping[str, Any] | None = None,
    transcript: Mapping[str, Any] | None = None,
    content: Mapping[str, Any] | None = None,
    slides_tab: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Score a plan's objectives against one analysed rehearsal (SPEC §9.7).

    Returns {"objectives": [...], "results": [...], "objectives_score": float | None}.
    Each result has status met/partial/not_met/na, a score, and evidence strings.
    """
    plan = plan or {}
    segments = [s for s in ((transcript or {}).get("segments") or []) if isinstance(s, Mapping)]
    duration = _duration(transcript, segments)
    metrics: dict[str, float | None] = {}
    for metric in (report or {}).get("metrics") or []:
        if isinstance(metric, Mapping) and metric.get("id"):
            metrics[str(metric["id"])] = _number(metric.get("raw_value"))

    objectives = _legacy_defaults(plan_outputs.get("objectives") or [])
    core_text = _core_message_text(plan_outputs)
    cta_text = _cta_text(plan_outputs)
    planned = _planned_sections(plan_outputs)
    actual = _actual_sections(content, segments, duration)
    results: list[dict[str, Any]] = []

    for objective in objectives:
        oid = str(objective.get("id") or objective.get("text") or "objective")
        check = str(objective.get("check_type") or "")
        kind = _kind(objective)

        if kind in {"core_open", "core_close", "core_any"}:
            target = str(objective.get("target_text") or core_text or "")
            if kind == "core_open":
                pool = [s for s in segments if (_number(s.get("start")) or 0.0) <= 90.0]
                results.append(
                    _semantic(
                        oid,
                        check or "llm_semantic_match",
                        target,
                        pool,
                        empty_reason="no speech in the first 90 s",
                    )
                )
            elif kind == "core_close":
                if duration is None:
                    results.append(_na(oid, check or "llm_semantic_match", "talk duration unknown"))
                    continue
                pool = [s for s in segments if (_number(s.get("end")) or 0.0) >= duration - 90.0]
                results.append(
                    _semantic(
                        oid,
                        check or "llm_semantic_match",
                        target,
                        pool,
                        empty_reason="no speech in the last 90 s",
                    )
                )
            else:
                results.append(
                    _semantic(
                        oid, check or "llm_presence", target, segments, empty_reason="no transcript"
                    )
                )
            continue

        if kind == "cta":
            target = str(objective.get("target_text") or cta_text or plan.get("goal") or "")
            results.append(
                _semantic(
                    oid,
                    check or "llm_semantic_match",
                    target,
                    segments,
                    empty_reason="no transcript",
                )
            )
            continue

        if kind == "story":
            target = str(objective.get("target_text") or plan.get("must_include") or "")
            stories = ((content or {}).get("story_impact") or {}).get("stories") or []
            story_pool: list[Mapping[str, Any]] = list(segments)
            for story in stories:
                if isinstance(story, Mapping):
                    start = _segment_start_for_content_id(story.get("start_seg"), segments)
                    text = " ".join(
                        _as_text(story.get(k))
                        for k in ("character", "conflict", "resolution", "point")
                    )
                    story_pool.append({"start": start, "text": text})
            if not target.strip():
                # No planned story: fall back to whether any story was told.
                if not content or (
                    (content.get("story_impact") or {}).get("insufficient_evidence")
                ):
                    results.append(
                        _na(oid, check or "llm_presence", "content analysis has no story data")
                    )
                elif stories:
                    results.append(
                        _result(
                            oid,
                            check or "llm_presence",
                            "met",
                            1.0,
                            [f"{len(stories)} story unit(s) detected"],
                        )
                    )
                else:
                    results.append(
                        _result(
                            oid, check or "llm_presence", "not_met", 0.0, ["no story unit detected"]
                        )
                    )
                continue
            results.append(
                _semantic(
                    oid, check or "llm_presence", target, story_pool, empty_reason="no transcript"
                )
            )
            continue

        if kind == "presence":
            target = str(objective.get("target_text") or objective.get("text") or "")
            results.append(_semantic(oid, check, target, segments, empty_reason="no transcript"))
            continue

        if kind == "outline":
            if not planned:
                results.append(_na(oid, "outline_alignment", "the plan has no outline"))
                continue
            if not actual:
                results.append(
                    _na(oid, "outline_alignment", "no detected outline for this rehearsal")
                )
                continue
            aligned = fuzzy_outline_alignment(
                [p["name"] for p in planned], [a["name"] for a in actual]
            )
            evidence = [
                "planned: " + " → ".join(p["name"] for p in planned),
                "detected: " + " → ".join(a["name"] for a in actual),
                f"Needleman–Wunsch alignment {aligned.score:.2f}",
            ]
            results.append(
                _result(oid, "outline_alignment", aligned.status, aligned.score, evidence)
            )
            continue

        if kind == "slot":
            value = metrics.get("tm_pct_of_slot")
            if value is None:
                speaking = metrics.get("tm_speaking_min")
                budget = (
                    (plan_outputs.get("time_budget") or {})
                    if isinstance(plan_outputs.get("time_budget"), Mapping)
                    else {}
                )
                available = _number(budget.get("available_speaking_min")) or _number(
                    objective.get("target_min")
                )
                if speaking is not None and available:
                    value = speaking / available
            comparator = str(objective.get("comparator") or "<=")
            slot_target = _number(objective.get("target"))
            if slot_target is None:
                # The legacy "time_90" objective means speaking time within the 90% budget,
                # i.e. tm_pct_of_slot <= 1.0 of that budget. prep_objectives_v1 uses <= 0.92.
                slot_target = 1.0 if objective.get("id") == "time_90" else 0.92
            row = metric_threshold(value, comparator=comparator, target=slot_target, window=0.1)
            evidence = row.evidence if value is not None else ["tm_pct_of_slot not measured"]
            results.append(_result(oid, "metric_threshold", row.status, row.score, list(evidence)))
            continue

        if kind == "slides":
            slides = [s for s in ((slides_tab or {}).get("slides") or []) if isinstance(s, Mapping)]
            if not slides:
                results.append(_na(oid, "metric_threshold", "no slide data for this rehearsal"))
                continue
            wanted = objective.get("slides")
            if isinstance(wanted, Sequence) and not isinstance(wanted, str) and wanted:
                chosen = [s for s in slides if s.get("index") in set(wanted)]
            else:
                chosen = _slides_named_in(str(objective.get("text") or ""), slides)
            if not chosen:
                results.append(
                    _na(oid, "metric_threshold", "none of the named slides were matched")
                )
                continue
            comparator = str(objective.get("comparator") or "<=")
            slide_target = _number(objective.get("target"))
            slide_target = 0.5 if slide_target is None else slide_target
            values = {str(s.get("index")): _number(s.get("reading_overlap")) for s in chosen}
            rows = per_slide_threshold(
                values, comparator=comparator, target=slide_target, window=0.2
            )
            scored = objectives_score(rows)
            statuses = [r.status for r in rows]
            if scored is None:
                status: Status = "na"
            elif all(s == "met" for s in statuses if s != "na"):
                status = "met"
            elif all(s == "not_met" for s in statuses if s != "na"):
                status = "not_met"
            else:
                status = "partial"
            per_slide = [
                {
                    "slide": r.objective_id.split(":", 1)[-1],
                    "status": r.status,
                    "evidence": r.evidence[0],
                }
                for r in rows
            ]
            results.append(
                _result(
                    oid,
                    "metric_threshold",
                    status,
                    scored,
                    [
                        f"{sum(1 for s in statuses if s == 'met')}/{len(rows)} slides"
                        f" within {comparator} {slide_target}"
                    ],
                    slides=per_slide,
                )
            )
            continue

        if kind.startswith("metric:"):
            metric_id = kind.split(":", 1)[1]
            value = metrics.get(metric_id)
            if metric_id == "tm_section_variance" and value is None:
                value = _section_variance(planned, actual)
            comparator = str(
                objective.get("comparator")
                or (">" + "=" if metric_id == "qa_answer_first_ratio" else "<=")
            )
            metric_target = _number(objective.get("target"))
            if metric_target is None:
                metric_target = {
                    "tm_section_variance": 0.15,
                    "fl_filler_sounds_per_min": 4.0,
                    "qa_answer_first_ratio": 0.7,
                }.get(metric_id, 0.0)
            window = _number(objective.get("window"))
            if window is None:
                window = {
                    "tm_section_variance": 0.10,
                    "fl_filler_sounds_per_min": 2.0,
                    "qa_answer_first_ratio": 0.2,
                }.get(metric_id)
            row = metric_threshold(
                value, comparator=comparator, target=metric_target, window=window
            )
            evidence = (
                [f"{metric_id}: {row.evidence[0]}"]
                if value is not None
                else [f"{metric_id} not measured"]
            )
            results.append(_result(oid, "metric_threshold", row.status, row.score, evidence))
            continue

        results.append(_na(oid, check or "unknown", "unsupported check type"))

    scored_rows = [
        ObjectiveResult(r["objective_id"], r["check_type"], r["status"], r["score"], r["evidence"])
        for r in results
    ]
    return {
        "objectives": objectives,
        "results": results,
        "objectives_score": objectives_score(scored_rows),
    }


def _slides_named_in(text: str, slides: list[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """Slides named in an objective such as "Don't read slides 5–9".

    All slides when the text names none.
    """
    span = re.search(r"slides?\s+(\d+)\s*(?:–|-|to)\s*(\d+)", text, flags=re.IGNORECASE)
    if span:
        lo, hi = sorted((int(span.group(1)), int(span.group(2))))
        return [
            s for s in slides if isinstance(s.get("index"), int) and lo <= int(s["index"]) <= hi
        ]
    listed = re.search(r"slides?\s+(\d+(?:\s*(?:,|and)\s*\d+)*)", text, flags=re.IGNORECASE)
    if listed:
        wanted = {int(n) for n in re.findall(r"\d+", listed.group(1))}
        return [s for s in slides if s.get("index") in wanted]
    return slides


def _section_variance(
    planned: Sequence[Mapping[str, Any]], actual: Sequence[Mapping[str, Any]]
) -> float | None:
    """Mean absolute % deviation of actual vs planned section minutes, aligned by label."""
    deviations: list[float] = []
    used: set[int] = set()
    for p in planned:
        minutes = _number(p.get("minutes"))
        if not minutes or minutes <= 0:
            continue
        best_i, best_sim = None, 0.0
        for i, a in enumerate(actual):
            if i in used:
                continue
            sim = _label_similarity(str(p.get("name")), str(a.get("name")))
            if sim > best_sim:
                best_i, best_sim = i, sim
        if best_i is None or best_sim < 0.34:
            continue
        actual_min = _number(actual[best_i].get("minutes"))
        if actual_min is None:
            continue
        used.add(best_i)
        deviations.append(abs(actual_min - minutes) / minutes)
    if not deviations:
        return None
    return sum(deviations) / len(deviations)

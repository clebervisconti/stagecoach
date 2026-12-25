# ADR-095: Score linked rehearsals against plan objectives

**Date:** 2026-12-17
**Status:** Accepted
**Phase:** 3
**Issue:** #62

## Context

ADR-050 added the objective check engine and a `prep_objectives` stand-in, and left
persistence for later. On `main` nothing called the engine: the prep job wrote three
generic objectives, `objective_scores` stayed empty, and the report Objectives tab
listed objectives without a status, evidence, or an objectives score.

## Decision

- `prep_objectives_v1` now emits the full SPEC §9.7 set (core message in the first
  90 s and in the close, key story, outline order, slot, section timing, fillers,
  CTA, per-slide reading, answer-first Q&A), each with its target text or metric.
  The prep job writes these objectives.
- `scoring.objectives.evaluate_objectives` scores one rehearsal from its stored
  artifacts: report metrics, transcript segments, `content.json` outline and
  stories, and `slides_tab.json` per-slide reading overlap.
- Semantic and presence checks use a deterministic word-overlap match (accent- and
  plural-tolerant) as the provided match score. No language model is called, so
  scoring works on CPU-only workers and costs nothing. Outline order uses
  Needleman–Wunsch with label similarity instead of exact label equality.
- Plans written before this change keep their three objectives; the evaluator adds
  the outline, section-timing, and filler checks they lack.
- `GET /sessions/{id}/coaching` evaluates the current rehearsal and the other
  rehearsals linked to the same plan, replaces that job's `objective_scores` rows,
  and returns `objective_results` (status, score, evidence, `t_start`) and
  `objectives_score` (partial = 0.5, N/A ignored). An evaluation error is logged
  and the coaching response still loads.
- The Objectives tab shows a status chip, a ▶ evidence disclosure, and the
  objectives score, kept separate from the rubric score. en and pt-BR.

## Consequences

- Reading the coaching document writes `objective_scores`. The write is
  idempotent (delete then insert per job and plan).
- Word overlap is a proxy for semantic match. A later change can swap in the
  local model's match score without changing the stored shape.
- ADR numbers: 094 stays free for renumbering the duplicate ADR-092 (browser RUM).

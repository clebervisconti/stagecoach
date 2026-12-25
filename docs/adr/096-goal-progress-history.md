# ADR-096: Goal progress history on Trends

**Date:** 2026-12-17
**Status:** Accepted
**Phase:** 3
**Issue:** #65

## Context

#65 (POST/GET /goals, progress, `achieved_at`, dashed radar polygon) landed in
PR #144. Since then the CYBERSPHERE v3 restyle (PR #186) replaced the report radar
with category bars, and category goals now show as a goal mark on those bars.
`GET /goals` returned only the latest value, while SPEC §8.8 describes goal
progress on Trends as a trail, for example "filler sounds < 3/min: 4.1 → 3.6 → 2.8 ✓".

## Decision

- `GET /goals` adds `history`: the goal's value for each finished analysis
  (`succeeded` or `partial`), oldest first, one per session (the newest finished
  job of that session). Sessions where the metric or category was not measured are
  skipped. Each point has `session_id`, `job_id`, `created_at`, `value`, `met`.
- `GET /goals` adds `trail`, the §8.8 text built from the last six points, with ✓
  when `achieved_at` is set.
- `latest_value` is now the newest finished analysis that measured the goal, so a
  finished session that lacks that metric no longer blanks progress.
- The Trends goals panel shows the trail and, when there are at least two points,
  a small sparkline with a dashed line at the target.
- The radar is not restored. Goal display on the report stays the v3 category-bar
  goal mark unless Cleber asks for the radar back.

## Consequences

- Existing fields are unchanged, so older clients keep working.
- `achieved_at` is still stamped once, from the latest value.

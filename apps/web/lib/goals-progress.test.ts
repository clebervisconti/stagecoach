import assert from "node:assert/strict";
import { test } from "node:test";
import { goalSparkline, goalTargetY } from "./goals-progress.ts";

test("goal sparkline spans the chart and shares a scale with the target line", () => {
  const path = goalSparkline([4.1, 3.6, 2.8], 3);
  assert.match(path, /^M0\.0,/);
  assert.equal(path.split(" L").length, 3);
  assert.match(path, /L120\.0,/);
  const y = Number(goalTargetY([4.1, 3.6, 2.8], 3));
  assert.ok(y >= 2 && y <= 22);
});

test("goal sparkline handles one value and an empty history", () => {
  assert.equal(goalSparkline([]), "");
  assert.match(goalSparkline([3], 3), /^M0\.0,/);
});

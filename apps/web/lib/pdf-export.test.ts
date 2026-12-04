import assert from "node:assert/strict";
import { test } from "node:test";
import { exportFileUrl, exportStatusUrl, exportUrl, PDF_SECTIONS, pollPdfExport, printPath } from "./pdf-export.ts";

function fakeClock() {
  let t = 0;
  const sleeps: number[] = [];
  return {
    now: () => t,
    sleep: async (ms: number) => {
      sleeps.push(ms);
      t += ms;
    },
    sleeps,
  };
}

test("PDF polling waits past 8 s while the export is queued", async () => {
  const clock = fakeClock();
  const outcome = await pollPdfExport({
    fetchStatus: async () => ({ status: clock.now() < 30_000 ? "queued" : "ready" }),
    now: clock.now,
    sleep: clock.sleep,
  });
  assert.equal(outcome, "ready");
  assert.ok(clock.now() >= 30_000);
});

test("PDF polling backs off and caps the delay", async () => {
  const clock = fakeClock();
  await pollPdfExport({
    fetchStatus: async () => ({ status: clock.now() < 20_000 ? "running" : "ready" }),
    now: clock.now,
    sleep: clock.sleep,
  });
  assert.deepEqual(clock.sleeps.slice(0, 6), [500, 1000, 2000, 4000, 5000, 5000]);
});

test("PDF polling reports failed only when the worker says so", async () => {
  const clock = fakeClock();
  const outcome = await pollPdfExport({
    fetchStatus: async () => ({ status: clock.now() < 3_000 ? "queued" : "failed" }),
    now: clock.now,
    sleep: clock.sleep,
  });
  assert.equal(outcome, "failed");
});

test("PDF polling times out after about 2 minutes instead of failing", async () => {
  const clock = fakeClock();
  let calls = 0;
  const outcome = await pollPdfExport({
    fetchStatus: async () => {
      calls += 1;
      return { status: "queued" };
    },
    now: clock.now,
    sleep: clock.sleep,
  });
  assert.equal(outcome, "timeout");
  assert.equal(clock.now(), 120_000);
  assert.ok(calls < 40);
});

test("PDF sections follow SPEC §8.9", () => {
  assert.deepEqual(PDF_SECTIONS, [
    "cover",
    "opportunities",
    "strengths",
    "categories",
    "time",
    "metrics",
    "drills",
    "methodology",
  ]);
});

test("export URLs stay on the BFF", () => {
  assert.equal(exportUrl("abc"), "/api/stagecoach/sessions/abc/export/pdf");
  assert.equal(exportStatusUrl("e1"), "/api/stagecoach/exports/e1");
  assert.equal(exportFileUrl("e1"), "/api/stagecoach/exports/e1/file");
  assert.equal(printPath("abc", false), "/sessions/abc/print");
  assert.equal(printPath("abc", true), "/sessions/abc/print?includeTranscript=1");
});

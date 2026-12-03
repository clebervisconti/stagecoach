import assert from "node:assert/strict";
import test from "node:test";
import { readJsonResponse, sparklinePath, trendsQuery } from "./trends.ts";

test("readJsonResponse returns the body on success", async () => {
  const response = new Response(JSON.stringify({ goals: [1] }), { status: 200 });
  assert.deepEqual(await readJsonResponse(response, "fallback"), { goals: [1] });
});

test("readJsonResponse falls back on an HTML error page", async () => {
  const response = new Response("<html>Bad Gateway</html>", { status: 502 });
  await assert.rejects(readJsonResponse(response, "Não foi possível carregar."), {
    message: "Não foi possível carregar.",
  });
});

test("readJsonResponse uses a string detail from a JSON error", async () => {
  const response = new Response(JSON.stringify({ detail: "quota" }), { status: 400 });
  await assert.rejects(readJsonResponse(response, "fallback"), { message: "quota" });
  const noDetail = new Response(JSON.stringify({ detail: [{ msg: "x" }] }), { status: 422 });
  await assert.rejects(readJsonResponse(noDetail, "fallback"), { message: "fallback" });
});

test("readJsonResponse falls back when a 200 body is not JSON", async () => {
  const response = new Response("<html></html>", { status: 200 });
  await assert.rejects(readJsonResponse(response, "fallback"), { message: "fallback" });
});

test("trends query includes filters", () => {
  assert.equal(
    trendsQuery({ metric: "pp_wpm", context: "exec_briefing", language: "en" }),
    "/api/stagecoach/trends?metric=pp_wpm&context=exec_briefing&language=en",
  );
  assert.equal(trendsQuery({}), "/api/stagecoach/trends");
});

test("sparkline path has one point per value", () => {
  const path = sparklinePath([1, 2, 3]);
  assert.match(path, /^M/);
  assert.equal(path.split("L").length, 3);
});

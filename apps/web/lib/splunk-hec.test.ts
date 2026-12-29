import assert from "node:assert/strict";
import { test } from "node:test";
import {
  buildEvent,
  hecConfigured,
  hecEventUrl,
  redactText,
} from "./splunk-hec.ts";

test("HEC stays off unless URL and token are both set", () => {
  assert.equal(hecConfigured({}), false);
  assert.equal(hecConfigured({ SPLUNK_HEC_URL: "https://splunk.example.test:8088" }), false);
  assert.equal(
    hecConfigured({
      SPLUNK_HEC_URL: "https://splunk.example.test:8088",
      SPLUNK_HEC_TOKEN: "ci-hec-token",
    }),
    true,
  );
});

test("HEC URL rejects credentials and fills the event path", () => {
  assert.equal(
    hecEventUrl("https://splunk.example.test:8088"),
    "https://splunk.example.test:8088/services/collector/event",
  );
  assert.equal(hecEventUrl("https://user:REDACTED@splunk.example.test:8088"), null);
});

test("structured events redact email and tokens", () => {
  const payload = buildEvent("INFO", "user owner@example.invalid token=leaked", {
    OTEL_SERVICE_NAME: "stagecoach",
  });
  assert.equal(payload.event.service, "stagecoach");
  assert.equal(payload.event.component, "web");
  assert.equal(payload.sourcetype, "_json");
  assert.equal(payload.event.message.includes("owner@example.invalid"), false);
  assert.equal(payload.event.message.includes("leaked"), false);
  assert.match(redactText("Bearer abc.def"), /redacted/);
});

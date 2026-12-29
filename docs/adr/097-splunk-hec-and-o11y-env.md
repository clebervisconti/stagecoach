# ADR-097: Splunk Observability Cloud export and Enterprise HEC logs

**Date:** 2026-12-29
**Status:** Accepted
**Phase:** production instrumentation

## Context

Stagecoach already exports traces, metrics, and OTLP logs to the LION host collector with `service.name=stagecoach`. Browser RUM stays off until a build-time token is injected (ADR-092). Splunk Enterprise needs structured application logs. Observability Cloud ingest tokens and HEC tokens must not be committed.

## Decision

- Keep the existing Splunk OpenTelemetry distro and the LION collector default `http://host.docker.internal:4318`.
- Also start that distro when `SPLUNK_ACCESS_TOKEN` and `SPLUNK_REALM` are set, so a deploy can export traces and metrics directly to Splunk Observability Cloud.
- Pass `OTEL_EXPORTER_OTLP_HEADERS` through the production and LION compose files for collector-less OTLP.
- Ship structured JSON logs to Splunk Enterprise HEC from the API, worker, and web process when both `SPLUNK_HEC_URL` and `SPLUNK_HEC_TOKEN` are set. Optional metadata: `SPLUNK_HEC_INDEX`, `SPLUNK_HEC_SOURCE`, `SPLUNK_HEC_SOURCETYPE`, `SPLUNK_HEC_HOST`.
- Redact emails, bearer tokens, assigned secrets, and URL passwords before a HEC event is sent.
- Missing endpoints or tokens leave the new export paths off. Local compose and CI stay unchanged.

## Consequences

- A LION deploy that already runs the host collector keeps working with no new secrets.
- Enterprise log search needs the HEC URL and token on the host. Observability Cloud direct ingest needs the access token and realm, unless the collector already forwards OTLP.
- This change does not deploy and does not put token values in the repository.

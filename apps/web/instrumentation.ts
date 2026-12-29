// Sends traces, metrics, and logs to the host OTel collector, or directly to
// Splunk Observability Cloud when SPLUNK_ACCESS_TOKEN and SPLUNK_REALM are set.
// Structured application logs also ship to Splunk Enterprise HEC when
// SPLUNK_HEC_URL and SPLUNK_HEC_TOKEN are set. Tokens stay in the environment.
export async function register() {
  if (process.env.NEXT_RUNTIME !== "nodejs") return;
  if (process.env.NEXT_PHASE === "phase-production-build") return;

  const { initSplunkLogs } = await import("./lib/splunk-hec");
  initSplunkLogs();

  if (process.env.OTEL_ENABLED === "false") return;

  const endpoint = process.env.OTEL_EXPORTER_OTLP_ENDPOINT?.trim();
  const accessToken = process.env.SPLUNK_ACCESS_TOKEN?.trim();
  const realm = process.env.SPLUNK_REALM?.trim();
  if (!endpoint && !(accessToken && realm)) return;

  try {
    const { start } = await import("@splunk/otel");
    start({
      serviceName: process.env.OTEL_SERVICE_NAME || "stagecoach",
      ...(endpoint ? { endpoint } : {}),
      ...(accessToken ? { accessToken } : {}),
      ...(realm ? { realm } : {}),
      tracing: true,
      metrics: true,
      logging: true,
      profiling: false,
    });
  } catch (error) {
    console.error("OpenTelemetry failed to start", error);
  }
}

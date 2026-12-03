/** PDF export helpers (SPEC §8.9, issue #49). */

export const PDF_SECTIONS = [
  "cover",
  "opportunities",
  "strengths",
  "categories",
  "time",
  "metrics",
  "drills",
  "methodology",
] as const;

export type PdfExportStatus = {
  id: string;
  status: "queued" | "running" | "ready" | "failed" | string;
  include_transcript?: boolean;
  download?: string | null;
  error?: string | null;
};

export function exportUrl(sessionId: string): string {
  return `/api/stagecoach/sessions/${sessionId}/export/pdf`;
}

export function exportStatusUrl(exportId: string): string {
  return `/api/stagecoach/exports/${exportId}`;
}

export function exportFileUrl(exportId: string): string {
  return `/api/stagecoach/exports/${exportId}/file`;
}

export type PdfPollOutcome = "ready" | "failed" | "timeout";

export type PdfPollOptions = {
  fetchStatus: () => Promise<{ status: string }>;
  sleep?: (ms: number) => Promise<void>;
  now?: () => number;
  /** Total time to wait. The export shares the `cpu` queue with analysis, so it can wait a while. */
  timeoutMs?: number;
  initialDelayMs?: number;
  maxDelayMs?: number;
};

/**
 * Polls an export with backoff until it is ready or failed. It returns
 * "timeout" when the deadline passes and the export is still queued or running.
 * A slow export is not a failed export.
 */
export async function pollPdfExport({
  fetchStatus,
  sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms)),
  now = () => Date.now(),
  timeoutMs = 120_000,
  initialDelayMs = 500,
  maxDelayMs = 5_000,
}: PdfPollOptions): Promise<PdfPollOutcome> {
  const deadline = now() + timeoutMs;
  let delay = initialDelayMs;
  for (;;) {
    const { status } = await fetchStatus();
    if (status === "ready") return "ready";
    if (status === "failed") return "failed";
    const remaining = deadline - now();
    if (remaining <= 0) return "timeout";
    await sleep(Math.min(delay, remaining));
    delay = Math.min(delay * 2, maxDelayMs);
  }
}

export function printPath(sessionId: string, includeTranscript: boolean): string {
  const q = includeTranscript ? "?includeTranscript=1" : "";
  return `/sessions/${sessionId}/print${q}`;
}

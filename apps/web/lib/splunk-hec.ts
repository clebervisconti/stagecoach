/**
 * Structured Splunk Enterprise logs over HEC.
 * Shipping stays off unless SPLUNK_HEC_URL and SPLUNK_HEC_TOKEN are both set.
 * Tokens, emails, and URL credentials are redacted before export.
 */

const EMAIL = /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g;
const BEARER = /\b(bearer|splunk)\s+[A-Za-z0-9._\-+/=]+/gi;
const ASSIGNED_SECRET =
  /\b(password|passwd|secret|token|authorization|api[_-]?key)\b\s*[:=]\s*\S+/gi;
const USERINFO = /\b([a-z][a-z0-9+.-]*:\/\/)([^/\s:@]+):([^/\s@]+)@/gi;

const MAX_QUEUE = 1000;
const BATCH = 20;
const FLUSH_MS = 1000;
const TIMEOUT_MS = 2000;

type HecPayload = {
  time: number;
  host: string;
  source: string;
  sourcetype: string;
  index?: string;
  event: {
    timestamp: string;
    level: string;
    logger: string;
    message: string;
    service: string;
    component: string;
  };
};

let queue: HecPayload[] = [];
let timer: ReturnType<typeof setInterval> | null = null;
let started = false;
let consoleWrapped = false;
let inflight: Promise<void> = Promise.resolve();

export function redactText(value: string): string {
  return value
    .replace(USERINFO, "$1$2:redacted@")
    .replace(EMAIL, "redacted")
    .replace(BEARER, "$1 redacted")
    .replace(ASSIGNED_SECRET, (_match, key: string) => `${key}=redacted`);
}

export function hecEventUrl(raw: string): string | null {
  let parsed: URL;
  try {
    parsed = new URL(raw.trim());
  } catch {
    return null;
  }
  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") return null;
  if (parsed.username || parsed.password || parsed.search || parsed.hash) return null;
  const path = parsed.pathname.replace(/\/+$/, "");
  let eventPath: string;
  if (path.endsWith("/services/collector/event")) {
    eventPath = path;
  } else if (path.endsWith("/services/collector")) {
    eventPath = `${path}/event`;
  } else if (path === "" || path === "/") {
    eventPath = "/services/collector/event";
  } else {
    eventPath = `${path}/services/collector/event`;
  }
  return `${parsed.origin}${eventPath}`;
}

export function hecConfigured(
  env: NodeJS.ProcessEnv = process.env,
): boolean {
  return Boolean(env.SPLUNK_HEC_URL?.trim() && env.SPLUNK_HEC_TOKEN?.trim());
}

export function buildEvent(
  level: string,
  message: string,
  env: NodeJS.ProcessEnv = process.env,
): HecPayload {
  const payload: HecPayload = {
    time: Date.now() / 1000,
    host: env.SPLUNK_HEC_HOST?.trim() || env.HOSTNAME || "stagecoach-web",
    source: env.SPLUNK_HEC_SOURCE?.trim() || "stagecoach",
    sourcetype: env.SPLUNK_HEC_SOURCETYPE?.trim() || "_json",
    event: {
      timestamp: new Date().toISOString(),
      level,
      logger: "web",
      message: redactText(message),
      service: env.OTEL_SERVICE_NAME?.trim() || "stagecoach",
      component: "web",
    },
  };
  const index = env.SPLUNK_HEC_INDEX?.trim();
  if (index) payload.index = index;
  return payload;
}

function enqueue(level: string, args: unknown[]): void {
  if (queue.length >= MAX_QUEUE) return;
  const message = args
    .map((item) => (typeof item === "string" ? item : safeJson(item)))
    .join(" ");
  queue.push(buildEvent(level, message));
  if (queue.length >= BATCH) {
    void flush();
  }
}

function safeJson(value: unknown): string {
  try {
    return JSON.stringify(value);
  } catch {
    return String(value);
  }
}

async function post(batch: HecPayload[]): Promise<void> {
  const url = hecEventUrl(process.env.SPLUNK_HEC_URL || "");
  const token = process.env.SPLUNK_HEC_TOKEN?.trim();
  if (!url || !token || batch.length === 0) return;
  const body = batch.map((item) => JSON.stringify(item)).join("\n");
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), TIMEOUT_MS);
  try {
    await fetch(url, {
      method: "POST",
      headers: {
        Authorization: `Splunk ${token}`,
        "Content-Type": "application/json",
      },
      body,
      signal: controller.signal,
    });
  } catch {
    // A down collector must not break the web process.
  } finally {
    clearTimeout(timeout);
  }
}

export async function flush(): Promise<void> {
  if (queue.length === 0) return inflight;
  const batch = queue;
  queue = [];
  inflight = inflight.then(() => post(batch));
  await inflight;
}

function wrapConsole(): void {
  if (consoleWrapped) return;
  consoleWrapped = true;
  const levels: Array<["log" | "info" | "warn" | "error", string]> = [
    ["log", "INFO"],
    ["info", "INFO"],
    ["warn", "WARN"],
    ["error", "ERROR"],
  ];
  for (const [method, level] of levels) {
    const original = console[method].bind(console);
    console[method] = (...args: unknown[]) => {
      original(...args);
      enqueue(level, args);
    };
  }
}

export function initSplunkLogs(): boolean {
  if (started) return hecConfigured();
  if (!hecConfigured()) return false;
  if (!hecEventUrl(process.env.SPLUNK_HEC_URL || "")) {
    console.error("SPLUNK_HEC_URL is set but is not a usable HEC URL; log shipping stays off");
    return false;
  }
  started = true;
  wrapConsole();
  timer = setInterval(() => {
    void flush();
  }, FLUSH_MS);
  timer.unref?.();
  return true;
}

export function resetSplunkLogsForTests(): void {
  started = false;
  queue = [];
  if (timer) {
    clearInterval(timer);
    timer = null;
  }
}

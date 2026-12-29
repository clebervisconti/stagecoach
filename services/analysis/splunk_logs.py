"""Structured Splunk Enterprise logs over HEC.

Shipping stays off unless both SPLUNK_HEC_URL and SPLUNK_HEC_TOKEN are set.
Stdout logging is unchanged. Tokens, emails, and URL credentials are redacted
before an event leaves the process. This module uses only the standard library.
"""

from __future__ import annotations

import atexit
import json
import logging
import os
import queue
import re
import socket
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse, urlunparse

logger = logging.getLogger(__name__)

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_BEARER = re.compile(r"(?i)\b(bearer|splunk)\s+[A-Za-z0-9._\-+/=]+")
_ASSIGNED_SECRET = re.compile(
    r"(?i)\b(password|passwd|secret|token|authorization|api[_-]?key)\b\s*[:=]\s*\S+"
)
_USERINFO = re.compile(r"(?i)\b([a-z][a-z0-9+.-]*://)([^/\s:@]+):([^/\s@]+)@")

_MAX_QUEUE = 1000
_BATCH = 20
_FLUSH_S = 1.0
_TIMEOUT_S = 2.0

_handler: "SplunkHecHandler | None" = None
_atexit_registered = False


def redact_text(value: str) -> str:
    text = _USERINFO.sub(r"\1\2:redacted@", value)
    text = _EMAIL.sub("redacted", text)
    text = _BEARER.sub(r"\1 redacted", text)
    text = _ASSIGNED_SECRET.sub(lambda match: f"{match.group(1)}=redacted", text)
    return text


def hec_event_url(raw: str) -> str | None:
    """Return the HEC event URL, or None when the value is unusable."""
    parsed = urlparse(raw.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        return None
    path = parsed.path.rstrip("/")
    if path.endswith("/services/collector/event"):
        event_path = path
    elif path.endswith("/services/collector"):
        event_path = path + "/event"
    elif path in {"", "/"}:
        event_path = "/services/collector/event"
    else:
        event_path = path + "/services/collector/event"
    return urlunparse((parsed.scheme, parsed.netloc, event_path, "", "", ""))


def hec_configured() -> bool:
    return bool(os.getenv("SPLUNK_HEC_URL", "").strip() and os.getenv("SPLUNK_HEC_TOKEN", "").strip())


def build_event(record: logging.LogRecord, *, component: str) -> dict[str, Any]:
    message = redact_text(record.getMessage())
    event: dict[str, Any] = {
        "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
        "level": record.levelname,
        "logger": record.name,
        "message": message,
        "service": os.getenv("OTEL_SERVICE_NAME", "stagecoach") or "stagecoach",
        "component": component,
    }
    if record.exc_info and record.exc_info[0] is not None:
        event["exception"] = redact_text(logging.Formatter().formatException(record.exc_info))
    payload: dict[str, Any] = {
        "time": record.created,
        "host": os.getenv("SPLUNK_HEC_HOST", "").strip() or socket.gethostname(),
        "source": os.getenv("SPLUNK_HEC_SOURCE", "").strip() or "stagecoach",
        "sourcetype": os.getenv("SPLUNK_HEC_SOURCETYPE", "").strip() or "_json",
        "event": event,
    }
    index = os.getenv("SPLUNK_HEC_INDEX", "").strip()
    if index:
        payload["index"] = index
    return payload


class SplunkHecHandler(logging.Handler):
    """Queue log records and POST them to Splunk HEC as JSON events."""

    def __init__(self, url: str, token: str, *, component: str):
        super().__init__()
        self.url = url
        self.token = token
        self.component = component
        self._queue: queue.Queue[dict[str, Any] | None] = queue.Queue(maxsize=_MAX_QUEUE)
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="splunk-hec", daemon=True)
        self._thread.start()

    def emit(self, record: logging.LogRecord) -> None:
        if record.name == logger.name or record.name.startswith("urllib"):
            return
        try:
            self._queue.put_nowait(build_event(record, component=self.component))
        except queue.Full:
            return
        except Exception:
            self.handleError(record)

    def close(self) -> None:
        self._stop.set()
        try:
            self._queue.put_nowait(None)
        except queue.Full:
            pass
        self._thread.join(timeout=2.0)
        super().close()

    def _run(self) -> None:
        batch: list[dict[str, Any]] = []
        last_flush = time.monotonic()
        while not self._stop.is_set() or not self._queue.empty() or batch:
            timeout = max(0.05, _FLUSH_S - (time.monotonic() - last_flush))
            try:
                item = self._queue.get(timeout=timeout)
            except queue.Empty:
                item = None
                if not batch and self._stop.is_set():
                    break
            if item is None:
                if batch:
                    self._post(batch)
                    batch = []
                    last_flush = time.monotonic()
                if self._stop.is_set() and self._queue.empty():
                    break
                continue
            batch.append(item)
            if len(batch) >= _BATCH or (time.monotonic() - last_flush) >= _FLUSH_S:
                self._post(batch)
                batch = []
                last_flush = time.monotonic()
        if batch:
            self._post(batch)

    def _post(self, batch: list[dict[str, Any]]) -> None:
        body = "\n".join(json.dumps(item, separators=(",", ":"), ensure_ascii=True) for item in batch)
        request = urllib.request.Request(
            self.url,
            data=body.encode("utf-8"),
            method="POST",
            headers={
                "Authorization": f"Splunk {self.token}",
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=_TIMEOUT_S) as response:
                response.read()
        except (urllib.error.URLError, TimeoutError, OSError):
            logger.debug("Splunk HEC export failed", exc_info=False)


def init_splunk_logs(*, component: str) -> bool:
    """Attach the HEC handler when URL and token are both set. Safe to call twice."""
    global _handler, _atexit_registered
    if _handler is not None:
        return True
    raw_url = os.getenv("SPLUNK_HEC_URL", "").strip()
    token = os.getenv("SPLUNK_HEC_TOKEN", "").strip()
    if not raw_url or not token:
        return False
    url = hec_event_url(raw_url)
    if url is None:
        logger.warning("SPLUNK_HEC_URL is set but is not a usable HEC URL; log shipping stays off")
        return False
    handler = SplunkHecHandler(url, token, component=component)
    handler.setLevel(logging.INFO)
    logging.getLogger().addHandler(handler)
    _handler = handler
    if not _atexit_registered:
        atexit.register(shutdown_splunk_logs)
        _atexit_registered = True
    return True


def shutdown_splunk_logs() -> None:
    global _handler
    handler = _handler
    _handler = None
    if handler is None:
        return
    logging.getLogger().removeHandler(handler)
    handler.close()


def reset_splunk_logs_for_tests() -> None:
    shutdown_splunk_logs()

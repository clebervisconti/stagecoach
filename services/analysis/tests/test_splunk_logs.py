"""Worker Splunk HEC shipping stays off without env vars."""

from __future__ import annotations

import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from splunk_logs import (
    hec_event_url,
    init_splunk_logs,
    redact_text,
    reset_splunk_logs_for_tests,
)
from worker import init_telemetry, otel_export_configured


@pytest.fixture(autouse=True)
def _reset_hec():
    reset_splunk_logs_for_tests()
    yield
    reset_splunk_logs_for_tests()


def test_redact_and_url_helpers():
    assert "secret" not in redact_text("password=secret")
    assert hec_event_url("http://127.0.0.1:8088/services/collector/event").endswith(
        "/services/collector/event"
    )


def test_init_skips_without_hec_env(monkeypatch):
    monkeypatch.delenv("SPLUNK_HEC_URL", raising=False)
    monkeypatch.delenv("SPLUNK_HEC_TOKEN", raising=False)
    assert init_splunk_logs(component="worker") is False


def test_worker_otel_accepts_direct_splunk_ingest(monkeypatch):
    monkeypatch.delenv("OTEL_EXPORTER_OTLP_ENDPOINT", raising=False)
    monkeypatch.setenv("SPLUNK_ACCESS_TOKEN", "ci-o11y-token")
    monkeypatch.setenv("SPLUNK_REALM", "us1")
    assert otel_export_configured() is True


def test_child_still_skips_otel_without_endpoint_or_token(monkeypatch):
    monkeypatch.delenv("OTEL_EXPORTER_OTLP_ENDPOINT", raising=False)
    monkeypatch.delenv("SPLUNK_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("SPLUNK_REALM", raising=False)
    init_telemetry()
    assert otel_export_configured() is False


def test_worker_hec_posts_structured_event(monkeypatch):
    received: list[bytes] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            received.append(self.rfile.read(length))
            self.send_response(200)
            self.end_headers()

        def log_message(self, format, *args):
            return

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = server.server_address
        monkeypatch.setenv("SPLUNK_HEC_URL", f"http://{host}:{port}/services/collector")
        monkeypatch.setenv("SPLUNK_HEC_TOKEN", "ci-hec-token")
        assert init_splunk_logs(component="worker") is True
        log = logging.getLogger("stagecoach.worker.test")
        log.setLevel(logging.WARNING)
        log.warning("stage failed")
        reset_splunk_logs_for_tests()
    finally:
        server.shutdown()
        server.server_close()

    assert received
    event = json.loads(received[0].decode().splitlines()[0])
    assert event["event"]["component"] == "worker"
    assert event["event"]["level"] == "WARNING"
    assert event["event"]["message"] == "stage failed"

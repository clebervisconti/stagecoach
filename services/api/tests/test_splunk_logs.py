"""Splunk HEC log shipping stays off without env vars and redacts secrets."""

from __future__ import annotations

import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app.observability import init_api_otel, otel_export_configured
from app.splunk_logs import (
    build_event,
    hec_event_url,
    init_splunk_logs,
    redact_text,
    reset_splunk_logs_for_tests,
)


@pytest.fixture(autouse=True)
def _reset_hec():
    reset_splunk_logs_for_tests()
    yield
    reset_splunk_logs_for_tests()


def test_redact_text_strips_email_token_and_url_password():
    raw = "user@example.invalid Bearer abc.def token=supersecret https://user:REDACTED@hec.test/x"
    cleaned = redact_text(raw)
    assert "user@example.invalid" not in cleaned
    assert "abc.def" not in cleaned
    assert "supersecret" not in cleaned
    assert "user:REDACTED@" not in cleaned
    assert "redacted" in cleaned


def test_hec_event_url_normalizes_and_rejects_credentials():
    assert hec_event_url("https://splunk.example.test:8088") == (
        "https://splunk.example.test:8088/services/collector/event"
    )
    assert hec_event_url("https://splunk.example.test:8088/services/collector") == (
        "https://splunk.example.test:8088/services/collector/event"
    )
    assert hec_event_url("https://user:REDACTED@splunk.example.test:8088") is None
    assert hec_event_url("https://splunk.example.test:8088?token=abc") is None


def test_init_skips_without_url_and_token(monkeypatch):
    monkeypatch.delenv("SPLUNK_HEC_URL", raising=False)
    monkeypatch.delenv("SPLUNK_HEC_TOKEN", raising=False)
    assert init_splunk_logs(component="api") is False


def test_otel_starts_with_realm_and_token_without_collector(monkeypatch):
    monkeypatch.delenv("OTEL_EXPORTER_OTLP_ENDPOINT", raising=False)
    monkeypatch.setenv("SPLUNK_ACCESS_TOKEN", "ci-o11y-token")
    monkeypatch.setenv("SPLUNK_REALM", "us1")
    assert otel_export_configured() is True
    monkeypatch.delenv("SPLUNK_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("SPLUNK_REALM", raising=False)
    assert otel_export_configured() is False
    assert init_api_otel() is False


def test_hec_posts_structured_redacted_event(monkeypatch):
    received: list[tuple[str, bytes]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            received.append((self.headers.get("Authorization", ""), self.rfile.read(length)))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"text":"Success","code":0}')

        def log_message(self, format, *args):
            return

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = server.server_address
        monkeypatch.setenv("SPLUNK_HEC_URL", f"http://{host}:{port}")
        monkeypatch.setenv("SPLUNK_HEC_TOKEN", "ci-hec-token")
        monkeypatch.setenv("OTEL_SERVICE_NAME", "stagecoach")
        assert init_splunk_logs(component="api") is True
        log = logging.getLogger("stagecoach.test")
        log.setLevel(logging.INFO)
        logging.getLogger().setLevel(logging.INFO)
        log.info("login for owner@example.invalid token=leaked")
        reset_splunk_logs_for_tests()
    finally:
        server.shutdown()
        server.server_close()

    assert received, "HEC received no events"
    auth, body = received[0]
    assert auth == "Splunk ci-hec-token"
    event = json.loads(body.decode().splitlines()[0])
    assert event["sourcetype"] == "_json"
    assert event["event"]["service"] == "stagecoach"
    assert event["event"]["component"] == "api"
    assert "owner@example.invalid" not in event["event"]["message"]
    assert "leaked" not in event["event"]["message"]
    blob = json.dumps(event)
    assert "ci-hec-token" not in blob


def test_build_event_is_json_serializable():
    record = logging.LogRecord(
        name="stagecoach.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="hello",
        args=(),
        exc_info=None,
    )
    payload = build_event(record, component="api")
    json.dumps(payload)
    assert payload["event"]["message"] == "hello"

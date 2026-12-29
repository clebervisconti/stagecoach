"""Worker OTel start: each prefork child must load instrumentors, not only exporters."""

from __future__ import annotations

import sys
import types

import pytest

pytest.importorskip("celery")

import worker  # noqa: E402


def _stub_otel(monkeypatch) -> list[str]:
    calls: list[str] = []
    # Parent packages must resolve too; CI installs requirements.txt without OTel.
    for parent in ("opentelemetry", "opentelemetry.instrumentation"):
        if parent not in sys.modules:
            package = types.ModuleType(parent)
            package.__path__ = []
            monkeypatch.setitem(sys.modules, parent, package)
    auto = types.ModuleType("opentelemetry.instrumentation.auto_instrumentation")
    auto.initialize = lambda: calls.append("initialize")
    splunk = types.ModuleType("splunk_otel")
    splunk.init_splunk_otel = lambda: calls.append("init_splunk_otel")
    monkeypatch.setitem(sys.modules, "opentelemetry.instrumentation.auto_instrumentation", auto)
    monkeypatch.setitem(sys.modules, "splunk_otel", splunk)
    return calls


def test_child_runs_auto_instrumentation_when_endpoint_set(monkeypatch):
    calls = _stub_otel(monkeypatch)
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://collector.test:4318")
    worker.init_telemetry()
    assert calls == ["initialize"]


def test_child_skips_otel_without_endpoint(monkeypatch):
    calls = _stub_otel(monkeypatch)
    monkeypatch.delenv("OTEL_EXPORTER_OTLP_ENDPOINT", raising=False)
    monkeypatch.delenv("SPLUNK_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("SPLUNK_REALM", raising=False)
    worker.init_telemetry()
    assert calls == []


def test_child_runs_auto_instrumentation_with_direct_splunk_ingest(monkeypatch):
    calls = _stub_otel(monkeypatch)
    monkeypatch.delenv("OTEL_EXPORTER_OTLP_ENDPOINT", raising=False)
    monkeypatch.setenv("SPLUNK_ACCESS_TOKEN", "ci-o11y-token")
    monkeypatch.setenv("SPLUNK_REALM", "us1")
    worker.init_telemetry()
    assert calls == ["initialize"]

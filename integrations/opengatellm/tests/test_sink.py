from __future__ import annotations

from dataclasses import dataclass

from opengatellm_neomundi.sink import MeasurementSink


@dataclass
class _FakeGovernResult:
    request_id: str


class _FakeClient:
    """Records every govern() call; never touches a network."""

    def __init__(self):
        self.calls: list[dict] = []

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def govern(self, **kwargs):
        self.calls.append(kwargs)
        return _FakeGovernResult(request_id="req-fake-1")


def _sink_with_fake_client():
    fake = _FakeClient()
    sink = MeasurementSink(
        base_url="https://fake.invalid",
        api_key="ct_test_fake",
        client_factory=lambda: fake,
    )
    return sink, fake


def test_refuses_row_without_token_usage_and_never_calls_client(row_factory):
    sink, fake = _sink_with_fake_client()
    row = row_factory(total_tokens=None)

    result = sink.submit(row)

    assert result.submitted is False
    assert result.reason == "no_token_usage_reported_by_provider"
    assert fake.calls == []  # no socket, no call -- nothing invented


def test_submits_row_with_token_usage(row_factory):
    sink, fake = _sink_with_fake_client()
    row = row_factory(total_tokens=128, latency=0.5, cost=0.002, provider_model_name="albert-large")

    result = sink.submit(row)

    assert result.submitted is True
    assert result.request_id == "req-fake-1"
    assert result.reason is None
    assert len(fake.calls) == 1


def test_never_sends_llm_prompt_or_response(row_factory):
    # OpenGateLLM never makes content available to this connector
    # (LIMITATIONS.md #1) -- a regression here would silently claim a
    # semantic measurement this connector cannot actually back.
    sink, fake = _sink_with_fake_client()
    row = row_factory(total_tokens=128)

    sink.submit(row)

    call_kwargs = fake.calls[0]
    assert "llm_prompt" not in call_kwargs
    assert "llm_response" not in call_kwargs


def test_latency_passes_through_unmodified_already_milliseconds(row_factory):
    # Confirmed against a real self-hosted instance 2026-12-24: usage.latency
    # is already milliseconds -- see docs/ARCHITECTURE_DECISION.md #2.
    sink, fake = _sink_with_fake_client()
    row = row_factory(total_tokens=128, latency=842.0)

    sink.submit(row)

    assert fake.calls[0]["latency_ms"] == 842.0


def test_token_count_and_cost_pass_through_unmodified(row_factory):
    sink, fake = _sink_with_fake_client()
    row = row_factory(total_tokens=256, cost=0.0077)

    sink.submit(row)

    assert fake.calls[0]["token_count"] == 256
    assert fake.calls[0]["cost"] == 0.0077

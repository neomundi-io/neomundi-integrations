"""What the recorder submits, what it refuses, and what never escapes."""

from __future__ import annotations

import json
import socket
from pathlib import Path
from typing import Any

import pytest
from model_armor_neomundi import ModelArmorRecorder, ScanVerdict, read_sanitization_result

FIXTURES = Path(__file__).parent / "fixtures"


def load(name: str, **kwargs: Any) -> ScanVerdict:
    raw = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
    kwargs.setdefault("text", "Paris is the capital of France.")
    return read_sanitization_result(raw, **kwargs)


class FakeGovernResult:
    def __init__(self, request_id: str = "req-fake-0001") -> None:
        self.request_id = request_id
        self.audit = {"measurement_version": "3.8.0"}


class FakeClient:
    """A NeoMundi client that records calls instead of opening a socket."""

    def __init__(self, *, raises: type[BaseException] | None = None) -> None:
        self.calls: list[dict[str, Any]] = []
        self._raises = raises

    def __enter__(self) -> FakeClient:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def govern(self, **kwargs: Any) -> FakeGovernResult:
        self.calls.append(kwargs)
        if self._raises is not None:
            raise self._raises("deliberate failure")
        return FakeGovernResult()


@pytest.fixture
def fake_client() -> FakeClient:
    return FakeClient()


class TestNoKeyNoSocket:
    def test_the_default_submits_nothing(self) -> None:
        outcome = ModelArmorRecorder(submit=False).record(load("sanitize_clean_success"))
        assert outcome.status == "not_submitted_local_only"
        assert outcome.submitted is False

    def test_but_the_payload_is_built_anyway(self) -> None:
        prepared = ModelArmorRecorder(submit=False).record(load("sanitize_clean_success")).prepared
        assert prepared["armor_scan_complete"] is True
        assert prepared["armor_flagged"] is False
        assert prepared["text_length"] > 0

    def test_submit_without_a_key_is_refused_at_construction(self) -> None:
        with pytest.raises(ValueError, match="api_key"):
            ModelArmorRecorder(submit=True)

    def test_an_impossible_sample_rate_is_refused_at_construction(self) -> None:
        with pytest.raises(ValueError, match="sample_rate"):
            ModelArmorRecorder(sample_rate=1.5)

    def test_the_default_path_opens_no_socket(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def refuse(*args: object, **kwargs: object) -> None:
            raise AssertionError("a socket was opened, and this suite forbids it")

        monkeypatch.setattr(socket, "socket", refuse)
        monkeypatch.setattr(socket, "create_connection", refuse)
        recorder = ModelArmorRecorder(submit=False)
        recorder.record(load("sanitize_clean_success"))
        assert "1 scan(s) read, 0 submitted" in recorder.summary()


class TestCompletenessAlwaysTravels:
    """🔴 The property that makes a stored record honest a year later."""

    def test_an_incomplete_scan_carries_a_warning_in_the_payload(self) -> None:
        prepared = (
            ModelArmorRecorder(submit=False).record(load("sanitize_partial_skipped")).prepared
        )
        assert prepared["armor_scan_complete"] is False
        assert prepared["armor_flagged"] is None
        assert sorted(prepared["armor_filters_skipped"]) == ["malicious_uris", "pi_and_jailbreak"]
        assert "scan incomplete" in prepared["warning"]
        assert "PARTIAL" in prepared["warning"]

    def test_a_complete_scan_carries_no_warning(self) -> None:
        prepared = ModelArmorRecorder(submit=False).record(load("sanitize_clean_success")).prepared
        assert prepared["armor_scan_complete"] is True
        assert "warning" not in prepared

    def test_completeness_reaches_the_api_too(self, fake_client: FakeClient) -> None:
        recorder = ModelArmorRecorder(submit=True, client_factory=lambda: fake_client)
        recorder.record(load("sanitize_partial_skipped"))
        metadata = fake_client.calls[0]["metadata"]
        assert metadata["armor_scan_complete"] is False
        assert metadata["armor_invocation_result"] == "PARTIAL"
        assert metadata["armor_filters_skipped"]

    def test_the_raw_top_level_state_is_carried_not_hidden(self, fake_client: FakeClient) -> None:
        """We withhold the interpretation, never the fact."""
        recorder = ModelArmorRecorder(submit=True, client_factory=lambda: fake_client)
        recorder.record(load("sanitize_partial_skipped"))
        metadata = fake_client.calls[0]["metadata"]
        assert metadata["armor_filter_match_state"] == "NO_MATCH_FOUND"
        assert metadata["armor_flagged"] is None

    def test_the_summary_counts_incomplete_scans(self) -> None:
        recorder = ModelArmorRecorder(submit=False)
        recorder.record(load("sanitize_clean_success"))
        recorder.record(load("sanitize_partial_skipped"))
        assert "1 of them were INCOMPLETE" in recorder.summary()


class TestNothingIsInvented:
    def test_no_token_count_and_no_latency_are_submitted(self, fake_client: FakeClient) -> None:
        recorder = ModelArmorRecorder(submit=True, client_factory=lambda: fake_client)
        recorder.record(load("sanitize_clean_success"))
        body = fake_client.calls[0]
        assert "token_count" not in body
        assert "latency_ms" not in body

    def test_and_both_absences_are_named_with_their_reason(self) -> None:
        prepared = ModelArmorRecorder(submit=False).record(load("sanitize_clean_success")).prepared
        assert prepared["token_count"] is None
        assert "no usage" in prepared["token_count_absent_because"]
        assert prepared["latency_ms"] is None
        assert "no duration" in prepared["latency_absent_because"]


class TestTheVerdictIsNeverASignal:
    def test_it_travels_as_metadata_only(self, fake_client: FakeClient) -> None:
        recorder = ModelArmorRecorder(submit=True, client_factory=lambda: fake_client)
        recorder.record(load("sanitize_match_injection"))
        body = fake_client.calls[0]
        assert set(body) <= {"metadata", "llm_response", "response_length"}
        assert "semantic_risk" not in body
        assert body["metadata"]["armor_flagged"] is True
        assert body["metadata"]["armor_filters_matched"] == ["pi_and_jailbreak"]


class TestContent:
    def test_content_is_withheld_by_default(self, fake_client: FakeClient) -> None:
        """Production traffic, not a synthetic corpus."""
        recorder = ModelArmorRecorder(submit=True, client_factory=lambda: fake_client)
        recorder.record(load("sanitize_clean_success"))
        body = fake_client.calls[0]
        assert "llm_response" not in body
        assert body["response_length"] > 0

    def test_but_it_can_be_sent_deliberately(self, fake_client: FakeClient) -> None:
        recorder = ModelArmorRecorder(
            submit=True, include_content=True, client_factory=lambda: fake_client
        )
        recorder.record(load("sanitize_clean_success"))
        assert fake_client.calls[0]["llm_response"] == "Paris is the capital of France."


class TestRefusals:
    def test_a_verdict_with_no_recorded_text_submits_nothing(self, fake_client: FakeClient) -> None:
        verdict = read_sanitization_result(
            json.loads((FIXTURES / "sanitize_clean_success.json").read_text(encoding="utf-8"))
        )
        recorder = ModelArmorRecorder(submit=True, client_factory=lambda: fake_client)
        outcome = recorder.record(verdict)
        assert outcome.reason == "nothing_scanned_was_recorded_by_the_caller"
        assert fake_client.calls == []

    def test_sampling_at_zero_opens_no_socket(self, fake_client: FakeClient) -> None:
        recorder = ModelArmorRecorder(
            submit=True, sample_rate=0.0, client_factory=lambda: fake_client
        )
        assert recorder.record(load("sanitize_clean_success")).reason == "excluded_by_sampling"
        assert fake_client.calls == []

    def test_sampling_is_deterministic_in_the_text(self) -> None:
        def run() -> bool:
            return bool(
                ModelArmorRecorder(
                    submit=True, sample_rate=0.5, client_factory=lambda: FakeClient()
                )
                .record(load("sanitize_clean_success"))
                .submitted
            )

        assert run() == run()


class TestNothingEscapes:
    @pytest.mark.parametrize("failure", [ConnectionError, TimeoutError, ValueError, RuntimeError])
    def test_no_backend_failure_reaches_the_host(self, failure: type[BaseException]) -> None:
        client = FakeClient(raises=failure)
        outcome = ModelArmorRecorder(submit=True, client_factory=lambda: client).record(
            load("sanitize_clean_success")
        )
        assert outcome.status == "error"
        assert outcome.error_type == failure.__name__
        assert outcome.submitted is False

    def test_a_malformed_verdict_is_an_outcome_not_a_crash(self) -> None:
        outcome = ModelArmorRecorder().record(object())  # type: ignore[arg-type]
        assert outcome.status == "error"
        assert outcome.submitted is False

    def test_the_measurement_version_is_read_back(self, fake_client: FakeClient) -> None:
        recorder = ModelArmorRecorder(submit=True, client_factory=lambda: fake_client)
        outcome = recorder.record(load("sanitize_clean_success"))
        assert outcome.measurement_version == "3.8.0"


def test_the_connector_never_imports_the_host() -> None:
    """The Google Cloud SDK is not a condition of this suite."""
    import ast

    import model_armor_neomundi

    root = Path(model_armor_neomundi.__file__).parent
    offenders: list[str] = []
    for path in sorted(root.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            offenders += [
                f"{path.name}:{node.lineno}" for n in names if n.split(".")[0] == "google"
            ]
    assert offenders == []

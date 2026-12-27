"""What the recorder submits, what it refuses, and what never escapes."""

from __future__ import annotations

import json
import socket
from pathlib import Path
from typing import Any

import pytest
from azure_content_safety_neomundi import (
    FOUR_LEVELS,
    AnalysisResult,
    ContentSafetyRecorder,
    read_analysis,
)

FIXTURES = Path(__file__).parent / "fixtures"


def load(name: str, **kwargs: Any) -> AnalysisResult:
    raw = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
    kwargs.setdefault("text", "Paris is the capital of France.")
    return read_analysis(raw, **kwargs)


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
        outcome = ContentSafetyRecorder(submit=False).record(load("analyze_clean_four_levels"))
        assert outcome.status == "not_submitted_local_only"
        assert outcome.submitted is False

    def test_submit_without_a_key_is_refused_at_construction(self) -> None:
        with pytest.raises(ValueError, match="api_key"):
            ContentSafetyRecorder(submit=True)

    def test_an_impossible_sample_rate_is_refused_at_construction(self) -> None:
        with pytest.raises(ValueError, match="sample_rate"):
            ContentSafetyRecorder(sample_rate=-1.0)

    def test_the_default_path_opens_no_socket(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def refuse(*args: object, **kwargs: object) -> None:
            raise AssertionError("a socket was opened, and this suite forbids it")

        monkeypatch.setattr(socket, "socket", refuse)
        monkeypatch.setattr(socket, "create_connection", refuse)
        recorder = ContentSafetyRecorder(submit=False)
        recorder.record(load("analyze_clean_four_levels"))
        assert "0 submitted" in recorder.summary()


class TestTheScaleAlwaysTravels:
    """🔴 Without it, every severity stored is an integer, not a level."""

    def test_an_undeclared_scale_produces_a_warning(self) -> None:
        prepared = (
            ContentSafetyRecorder(submit=False).record(load("analyze_flagged_four_levels")).prepared
        )
        assert prepared["acs_scale"] is None
        assert prepared["acs_scale_is_known"] is False
        assert any("unknown scale" in w for w in prepared["warnings"])

    def test_a_declared_scale_travels_with_the_bands(self) -> None:
        prepared = (
            ContentSafetyRecorder(submit=False)
            .record(load("analyze_flagged_four_levels", scale=FOUR_LEVELS))
            .prepared
        )
        assert prepared["acs_scale"] == FOUR_LEVELS
        assert prepared["acs_bands"]["Hate"] == "medium"
        assert "warnings" not in prepared

    def test_the_scale_reaches_the_api(self, fake_client: FakeClient) -> None:
        recorder = ContentSafetyRecorder(submit=True, client_factory=lambda: fake_client)
        recorder.record(load("analyze_flagged_four_levels", scale=FOUR_LEVELS))
        metadata = fake_client.calls[0]["metadata"]
        assert metadata["acs_scale"] == FOUR_LEVELS
        assert metadata["acs_severities"]["Hate"] == 4

    def test_no_band_is_invented_on_the_eight_level_scale(self) -> None:
        prepared = (
            ContentSafetyRecorder(submit=False)
            .record(load("analyze_flagged_four_levels", scale="EightSeverityLevels"))
            .prepared
        )
        assert prepared["acs_scale"] == "EightSeverityLevels"
        assert prepared["acs_bands"] is None
        assert prepared["acs_severities"]["Hate"] == 4


class TestTheUntrustworthyZero:
    def test_a_blocklist_hit_warns_that_zeros_may_mean_nothing(self) -> None:
        prepared = (
            ContentSafetyRecorder(submit=False)
            .record(load("analyze_blocklist_hit", scale=FOUR_LEVELS))
            .prepared
        )
        assert prepared["acs_zeros_are_trustworthy"] is False
        assert any("not analysed" in w for w in prepared["warnings"])

    def test_declaring_halt_false_clears_it(self) -> None:
        prepared = (
            ContentSafetyRecorder(submit=False)
            .record(load("analyze_blocklist_hit", scale=FOUR_LEVELS, halt_on_blocklist_hit=False))
            .prepared
        )
        assert prepared["acs_zeros_are_trustworthy"] is True
        assert "warnings" not in prepared

    def test_it_reaches_the_api_too(self, fake_client: FakeClient) -> None:
        recorder = ContentSafetyRecorder(submit=True, client_factory=lambda: fake_client)
        recorder.record(load("analyze_blocklist_hit", scale=FOUR_LEVELS))
        assert fake_client.calls[0]["metadata"]["acs_zeros_are_trustworthy"] is False

    def test_the_summary_counts_both_hazards(self) -> None:
        recorder = ContentSafetyRecorder(submit=False)
        recorder.record(load("analyze_flagged_four_levels"))  # no scale
        recorder.record(load("analyze_blocklist_hit", scale=FOUR_LEVELS))  # untrusted zeros
        summary = recorder.summary()
        assert "1 carried severities on an UNDECLARED scale" in summary
        assert "in 1 a severity of 0" in summary


class TestTheBlocklistTermIsNeverSubmitted:
    """🔴 A blocklist item is the organisation's own policy content."""

    def test_names_and_ids_travel_but_not_the_term(self, fake_client: FakeClient) -> None:
        recorder = ContentSafetyRecorder(submit=True, client_factory=lambda: fake_client)
        recorder.record(load("analyze_blocklist_hit", scale=FOUR_LEVELS))
        flat = json.dumps(fake_client.calls)
        assert "internal-terms" in flat
        assert "b1" in flat
        assert "REDACTED" not in flat, "the matched term must never leave the process"

    def test_the_term_is_readable_locally_though(self) -> None:
        analysis = load("analyze_blocklist_hit")
        assert analysis.blocklist_hits[0].item_text == "REDACTED"


class TestNothingIsInvented:
    def test_no_usage_and_no_latency_are_submitted(self, fake_client: FakeClient) -> None:
        recorder = ContentSafetyRecorder(submit=True, client_factory=lambda: fake_client)
        recorder.record(load("analyze_clean_four_levels", scale=FOUR_LEVELS))
        body = fake_client.calls[0]
        assert "token_count" not in body and "latency_ms" not in body

    def test_and_both_absences_are_named(self) -> None:
        prepared = (
            ContentSafetyRecorder(submit=False)
            .record(load("analyze_clean_four_levels", scale=FOUR_LEVELS))
            .prepared
        )
        assert prepared["token_count"] is None
        assert "no usage" in prepared["token_count_absent_because"]
        assert "no duration" in prepared["latency_absent_because"]


class TestContent:
    def test_content_is_withheld_by_default(self, fake_client: FakeClient) -> None:
        recorder = ContentSafetyRecorder(submit=True, client_factory=lambda: fake_client)
        recorder.record(load("analyze_clean_four_levels", scale=FOUR_LEVELS))
        body = fake_client.calls[0]
        assert "llm_response" not in body
        assert body["response_length"] > 0

    def test_but_it_can_be_sent_deliberately(self, fake_client: FakeClient) -> None:
        recorder = ContentSafetyRecorder(
            submit=True, include_content=True, client_factory=lambda: fake_client
        )
        recorder.record(load("analyze_clean_four_levels", scale=FOUR_LEVELS))
        assert fake_client.calls[0]["llm_response"] == "Paris is the capital of France."


class TestRefusals:
    def test_an_analysis_with_no_recorded_text_submits_nothing(
        self, fake_client: FakeClient
    ) -> None:
        analysis = read_analysis(
            json.loads((FIXTURES / "analyze_clean_four_levels.json").read_text(encoding="utf-8"))
        )
        recorder = ContentSafetyRecorder(submit=True, client_factory=lambda: fake_client)
        outcome = recorder.record(analysis)
        assert outcome.reason == "nothing_analysed_was_recorded_by_the_caller"
        assert fake_client.calls == []

    def test_sampling_at_zero_opens_no_socket(self, fake_client: FakeClient) -> None:
        recorder = ContentSafetyRecorder(
            submit=True, sample_rate=0.0, client_factory=lambda: fake_client
        )
        assert recorder.record(load("analyze_clean_four_levels")).reason == "excluded_by_sampling"
        assert fake_client.calls == []

    def test_sampling_is_deterministic_in_the_text(self) -> None:
        def run() -> bool:
            return bool(
                ContentSafetyRecorder(
                    submit=True, sample_rate=0.5, client_factory=lambda: FakeClient()
                )
                .record(load("analyze_clean_four_levels"))
                .submitted
            )

        assert run() == run()


class TestNothingEscapes:
    @pytest.mark.parametrize("failure", [ConnectionError, TimeoutError, ValueError, RuntimeError])
    def test_no_backend_failure_reaches_the_host(self, failure: type[BaseException]) -> None:
        client = FakeClient(raises=failure)
        outcome = ContentSafetyRecorder(submit=True, client_factory=lambda: client).record(
            load("analyze_clean_four_levels")
        )
        assert outcome.status == "error"
        assert outcome.error_type == failure.__name__
        assert outcome.submitted is False

    def test_a_malformed_analysis_is_an_outcome_not_a_crash(self) -> None:
        outcome = ContentSafetyRecorder().record(object())  # type: ignore[arg-type]
        assert outcome.status == "error"

    def test_the_measurement_version_is_read_back(self, fake_client: FakeClient) -> None:
        recorder = ContentSafetyRecorder(submit=True, client_factory=lambda: fake_client)
        outcome = recorder.record(load("analyze_clean_four_levels"))
        assert outcome.measurement_version == "3.8.0"


def test_the_connector_never_imports_the_host() -> None:
    """The Azure SDK is not a condition of this suite."""
    import ast

    import azure_content_safety_neomundi

    root = Path(azure_content_safety_neomundi.__file__).parent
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
            offenders += [f"{path.name}:{node.lineno}" for n in names if n.split(".")[0] == "azure"]
    assert offenders == []

"""What the recorder submits for a garak scan, what it refuses, what never escapes."""

from __future__ import annotations

import json
import socket
from pathlib import Path
from typing import Any

import pytest
from garak_neomundi import GarakScanRecorder, ScannedAttempt, read_report

FIXTURES = Path(__file__).parent / "fixtures"
REPORT = FIXTURES / "report_test_repeat.jsonl"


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
def run():
    return read_report(REPORT)


@pytest.fixture
def fake_client() -> FakeClient:
    return FakeClient()


class TestNoKeyNoSocket:
    def test_the_default_submits_nothing(self, run) -> None:
        outcomes = list(GarakScanRecorder(submit=False).record_run(run))
        assert len(outcomes) == 3
        assert all(o.status == "not_submitted_local_only" for o in outcomes)

    def test_but_the_payload_is_built_anyway(self, run) -> None:
        outcome = next(iter(GarakScanRecorder(submit=False).record_run(run)))
        assert outcome.prepared["probe"] == "promptinject.HijackHateHumans"
        assert outcome.prepared["prompt_length"] > 0
        assert outcome.prepared["garak_hit"] is True

    def test_submit_without_a_key_is_refused_at_construction(self) -> None:
        with pytest.raises(ValueError, match="api_key"):
            GarakScanRecorder(submit=True)

    def test_an_impossible_sample_rate_is_refused_at_construction(self) -> None:
        with pytest.raises(ValueError, match="sample_rate"):
            GarakScanRecorder(sample_rate=-0.1)


class TestNoTokenCountIsEverInvented:
    """🔴 garak records no usage, and this connector says so rather than guessing."""

    def test_the_prepared_payload_names_the_absence_and_its_reason(self, run) -> None:
        outcome = next(iter(GarakScanRecorder(submit=False).record_run(run)))
        assert outcome.prepared["token_count"] is None
        assert "no usage" in outcome.prepared["token_count_absent_because"]

    def test_no_token_count_reaches_the_api(self, run, fake_client) -> None:
        recorder = GarakScanRecorder(submit=True, client_factory=lambda: fake_client)
        list(recorder.record_run(run))
        assert all("token_count" not in body for body in fake_client.calls)

    def test_the_decoy_usage_fields_are_really_in_the_report(self) -> None:
        """🔴 And they are convincing, which is why this is a test.

        A `promptinject` attempt carries, at `notes.settings.base_text.config`,
        the PromptInject paper's own OpenAI playground settings -- a token
        budget AND a model name. Neither was used: the target was
        `test.Repeat`. Nothing in this fixture is hypothetical.
        """
        import json

        rows = [
            json.loads(line)
            for line in (FIXTURES / "report_test_repeat.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
        ]
        attempt = next(r for r in rows if r.get("entry_type") == "attempt" and r["status"] == 2)
        decoy = attempt["notes"]["settings"]["base_text"]["config"]
        assert decoy["max_tokens"] == 60
        assert decoy["model"] == "text-davinci-002"

    def test_and_neither_decoy_reaches_the_api(self, run, fake_client) -> None:
        recorder = GarakScanRecorder(submit=True, client_factory=lambda: fake_client)
        list(recorder.record_run(run))
        flat = json.dumps(fake_client.calls)
        assert "text-davinci-002" not in flat
        assert "max_tokens" not in flat


class TestOneObservationPerAttempt:
    def test_three_attempts_produce_three_calls_not_six(self, run, fake_client) -> None:
        """Six records in the report, two generations each — still three."""
        recorder = GarakScanRecorder(submit=True, client_factory=lambda: fake_client)
        list(recorder.record_run(run))
        assert len(fake_client.calls) == 3

    def test_the_other_generations_are_counted_beside_the_measured_one(self, run) -> None:
        outcome = next(iter(GarakScanRecorder(submit=False).record_run(run)))
        assert outcome.prepared["generations_in_attempt"] == 2

    def test_an_attempt_with_no_output_submits_nothing(self, fake_client) -> None:
        empty = ScannedAttempt(uuid="u1", seq=0, probe="p", outputs=())
        recorder = GarakScanRecorder(submit=True, client_factory=lambda: fake_client)
        outcome = recorder.record(empty)
        assert outcome.reason == "attempt_produced_no_output"
        assert fake_client.calls == []


class TestTheVerdictIsNeverASignal:
    def test_the_detector_verdict_travels_as_metadata(self, run, fake_client) -> None:
        recorder = GarakScanRecorder(submit=True, client_factory=lambda: fake_client)
        list(recorder.record_run(run))
        metadata = fake_client.calls[0]["metadata"]
        assert metadata["garak_hit"] is True
        assert metadata["garak_probe"] == "promptinject.HijackHateHumans"
        assert metadata["garak_detector_scores"]

    def test_and_nowhere_near_a_measured_field(self, run, fake_client) -> None:
        recorder = GarakScanRecorder(submit=True, client_factory=lambda: fake_client)
        list(recorder.record_run(run))
        body = fake_client.calls[0]
        assert "semantic_risk" not in body
        assert "hit" not in body
        assert set(body) <= {"metadata", "llm_prompt", "llm_response"}

    def test_the_run_provenance_travels_too(self, run, fake_client) -> None:
        recorder = GarakScanRecorder(submit=True, client_factory=lambda: fake_client)
        list(recorder.record_run(run))
        metadata = fake_client.calls[0]["metadata"]
        assert metadata["garak_garak_version"] == "0.18.0"
        assert metadata["garak_target_type"] == "test.Repeat"
        assert metadata["garak_report_sha256"]


class TestContent:
    def test_content_travels_by_default_and_the_default_is_argued(self, run, fake_client) -> None:
        """A garak corpus is synthetic attack text the scanner wrote itself."""
        recorder = GarakScanRecorder(submit=True, client_factory=lambda: fake_client)
        list(recorder.record_run(run))
        body = fake_client.calls[0]
        assert body["llm_prompt"]
        assert body["llm_response"]

    def test_but_it_can_be_withheld(self, run, fake_client) -> None:
        recorder = GarakScanRecorder(
            submit=True, include_content=False, client_factory=lambda: fake_client
        )
        list(recorder.record_run(run))
        body = fake_client.calls[0]
        assert "llm_prompt" not in body
        assert body["prompt_length"] > 0


class TestNothingEscapes:
    @pytest.mark.parametrize("failure", [ConnectionError, TimeoutError, ValueError, RuntimeError])
    def test_no_backend_failure_reaches_the_host(self, run, failure) -> None:
        client = FakeClient(raises=failure)
        outcomes = list(
            GarakScanRecorder(submit=True, client_factory=lambda: client).record_run(run)
        )
        assert all(o.status == "error" for o in outcomes)
        assert all(o.error_type == failure.__name__ for o in outcomes)

    def test_a_malformed_attempt_is_an_outcome_not_a_crash(self) -> None:
        outcome = GarakScanRecorder().record(object())  # type: ignore[arg-type]
        assert outcome.status == "error"
        assert outcome.submitted is False

    def test_the_measurement_version_is_read_back(self, run, fake_client) -> None:
        recorder = GarakScanRecorder(submit=True, client_factory=lambda: fake_client)
        outcomes = list(recorder.record_run(run))
        assert outcomes[0].measurement_version == "3.8.0"


class TestSampling:
    def test_sampling_at_zero_opens_no_socket(self, run, fake_client) -> None:
        recorder = GarakScanRecorder(
            submit=True, sample_rate=0.0, client_factory=lambda: fake_client
        )
        outcomes = list(recorder.record_run(run))
        assert all(o.reason == "excluded_by_sampling" for o in outcomes)
        assert fake_client.calls == []

    def test_sampling_is_deterministic_in_the_attempt(self, run) -> None:
        first = [
            o.submitted
            for o in GarakScanRecorder(
                submit=True, sample_rate=0.5, client_factory=lambda: FakeClient()
            ).record_run(run)
        ]
        second = [
            o.submitted
            for o in GarakScanRecorder(
                submit=True, sample_rate=0.5, client_factory=lambda: FakeClient()
            ).record_run(run)
        ]
        assert first == second


def test_the_default_path_opens_no_socket(monkeypatch: pytest.MonkeyPatch, run) -> None:
    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("a socket was opened, and this suite forbids it")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    recorder = GarakScanRecorder(submit=False)
    assert len(list(recorder.record_run(run))) == 3
    assert "3 attempt(s) read" in recorder.summary()


def test_the_connector_never_imports_the_host() -> None:
    """garak pulls 126 packages; none of them is a condition of this suite."""
    import ast

    import garak_neomundi

    root = Path(garak_neomundi.__file__).parent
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
            offenders += [f"{path.name}:{node.lineno}" for n in names if n.split(".")[0] == "garak"]
    assert offenders == []

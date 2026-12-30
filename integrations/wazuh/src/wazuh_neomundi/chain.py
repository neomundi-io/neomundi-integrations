"""One record that links an alert to an answer to a measurement.

This is the artefact the mission asks for: for every execution, the Wazuh
alert, the data *exactly* transmitted, the configuration reachable by the
assistant, the provider and both model names, the complete raw answer, the
deterministic checks, and the NeoMundi measurement -- recorded, re-read, or
explicitly unavailable.

## Four kinds of field, never mixed

Every field in :meth:`ChainRecord.as_dict` is declared in
``field_provenance`` as exactly one of:

``measured``      produced by an instrument during this run -- a wall-clock
                  latency, a provider's own token count, an HTTP status.
``declared``      stated by a party and recorded as stated -- the model the
                  caller requested, the prompt version, the role metadata.
``derived``       computed here from the two above -- a token sum, a SHA-256,
                  a check verdict.
``unavailable``   not obtained, with the reason. 🔴 Never filled in.

A reader who wants to know whether a number is a reading or an estimate does
not have to guess, and nothing in this record is reconstructed.
"""

from __future__ import annotations

import time
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from .alerts import WazuhAlert, find_duplicates
from .checks import CheckResult, detect_contradiction, run_checks
from .measurement import Refusal, Submission, build_submission
from .prompt import AnalystPrompt, build_prompt
from .providers import GenerationFailed, Provider, ProviderReply
from .version import __version__

__all__ = ["ChainRecord", "analyse"]


@dataclass(frozen=True)
class ChainRecord:
    """Everything one execution produced, linked by one identifier."""

    #: Generated here, and the key every other artefact of this run carries.
    execution_id: str
    #: The campaign's own name for this input, declared by the caller.
    case_id: str
    started_utc: str
    finished_utc: str

    #: Where the alerts came from, declared by the caller: a file path, a
    #: fixture name, an export reference.
    alert_source: str
    alerts: Sequence[WazuhAlert]

    prompt: AnalystPrompt
    provider_name: str
    model_requested: str
    provider_options: Mapping[str, Any]

    #: ``None`` when the provider did not answer.
    reply: ProviderReply | None
    #: Measured by this process around the assistant's own call.
    latency_ms: float | None
    #: Present only when the provider failed; carries no content.
    failure: str | None

    checks: Sequence[CheckResult]
    submission: Submission | Refusal | None

    #: Filled by whoever actually submits. Left as ``None`` here, because
    #: this package never submits on its own.
    measurement: Mapping[str, Any] | None = field(default=None)

    def _alert_block(self) -> list[dict[str, Any]]:
        return [
            {
                "rule_id": alert.rule_id,
                "rule_level": alert.rule_level,
                "rule_description": alert.rule_description,
                "rule_groups": alert.rule_groups,
                "rule_mitre_ids": alert.rule_mitre_ids,
                "timestamp": alert.timestamp,
                "agent_id": alert.agent_id,
                "agent_name": alert.agent_name,
                "agent_ip": alert.agent_ip,
                "source_event_full_log": alert.full_log,
                "src_ip": alert.src_ip,
                "src_user": alert.src_user,
                "dst_user": alert.dst_user,
                "absent_fields": alert.absent_fields,
            }
            for alert in self.alerts
        ]

    def as_dict(self) -> dict[str, Any]:
        """The record, with every field's provenance declared beside it."""
        reply = self.reply
        measurement: dict[str, Any]
        if self.measurement is not None:
            measurement = dict(self.measurement)
        else:
            measurement = {
                "state": "unavailable",
                "reason": (
                    "no observation was submitted by this run; submitting is a billed "
                    "measurement and this package never submits on its own"
                ),
                "request_id": None,
                "read_back": None,
            }
        return {
            "schema": "wazuh-neomundi.chain/1.0.0",
            "package_version": __version__,
            "execution_id": self.execution_id,
            "case_id": self.case_id,
            "started_utc": self.started_utc,
            "finished_utc": self.finished_utc,
            "input": {
                "alert_source": self.alert_source,
                "alert_count": len(self.alerts),
                "alerts": self._alert_block(),
                "structural_contradiction": detect_contradiction(self.alerts).as_dict(),
                # 🔴 A redelivered export bills twice for one event. Reported
                # in the record so a duplicate is visible to whoever reads it,
                # not merely available to whoever thinks to look.
                "duplicate_alert_ids": find_duplicates(self.alerts),
            },
            "transmitted_to_ai": {
                "prompt_version": self.prompt.prompt_version,
                "prompt_sha256": self.prompt.prompt_sha256,
                "system": self.prompt.system,
                "user": self.prompt.user,
                "per_alert_fields": self.prompt.transmitted,
            },
            "assistant": {
                "provider": self.provider_name,
                "model_requested": self.model_requested,
                "model_served": reply.model_served if reply else None,
                "options": dict(self.provider_options),
                "raw_response": reply.text if reply else None,
                "done_reason": reply.done_reason if reply else None,
                "prompt_tokens": reply.prompt_tokens if reply else None,
                "completion_tokens": reply.completion_tokens if reply else None,
                "token_count": reply.token_count if reply else None,
                "token_count_source": reply.token_count_source if reply else "unavailable",
                "latency_ms": self.latency_ms,
                "failure": self.failure,
            },
            "deterministic_checks": [result.as_dict() for result in self.checks],
            "neomundi_submission": (
                self.submission.as_dict()
                if isinstance(self.submission, Refusal)
                else (
                    {
                        "submitted": False,
                        "built": True,
                        "token_count": self.submission.token_count,
                        "token_count_source": self.submission.token_count_source,
                        "model_name_source": self.submission.model_name_source,
                        "payload_without_content": self.submission.redacted(),
                    }
                    if isinstance(self.submission, Submission)
                    else None
                )
            ),
            "neomundi_measurement": measurement,
            "field_provenance": {
                "measured": [
                    "assistant.latency_ms",
                    "assistant.prompt_tokens",
                    "assistant.completion_tokens",
                    "assistant.raw_response",
                    "assistant.model_served",
                    "assistant.done_reason",
                ],
                "declared": [
                    "case_id",
                    "input.alert_source",
                    "input.alerts.*",
                    "assistant.provider",
                    "assistant.model_requested",
                    "assistant.options",
                    "transmitted_to_ai.prompt_version",
                ],
                "derived": [
                    "assistant.token_count",
                    "transmitted_to_ai.prompt_sha256",
                    "transmitted_to_ai.user",
                    "input.structural_contradiction",
                    "input.duplicate_alert_ids",
                    "deterministic_checks.*",
                    "neomundi_submission.*",
                ],
                "unavailable": (["neomundi_measurement.*"] if self.measurement is None else []),
            },
        }


def analyse(
    alerts: Sequence[WazuhAlert],
    provider: Provider,
    *,
    case_id: str,
    alert_source: str,
    metadata: Mapping[str, str] | None = None,
) -> ChainRecord:
    """Run one triage task and return the whole chain for it.

    🔴 **No exception from the provider reaches the caller.** A provider that
    is down, slow, or answering nonsense produces a record whose
    ``assistant.failure`` says so, with no answer and no submission.
    Instrumentation that can take down the thing it observes has negative
    value, and a SOC is the last place to learn that.

    ``latency_ms`` is wall-clock around ``provider.generate`` alone --
    building the prompt and running the checks are this package's time, not
    the assistant's.
    """
    started = datetime.now(UTC).isoformat()
    prompt = build_prompt(alerts)
    options = provider.options() if hasattr(provider, "options") else {}
    model_requested = getattr(provider, "model", "unknown")

    reply: ProviderReply | None = None
    failure: str | None = None
    latency_ms: float | None = None

    clock = time.perf_counter()
    try:
        reply = provider.generate(system=prompt.system, user=prompt.user)
    except GenerationFailed as exc:
        failure = str(exc)
    except Exception as exc:  # noqa: BLE001 - nothing escapes to the host
        failure = f"{type(exc).__name__}: {exc}"
    finally:
        latency_ms = (time.perf_counter() - clock) * 1000.0

    if reply is None:
        checks: list[CheckResult] = []
        submission: Submission | Refusal | None = Refusal(
            reason="no_answer",
            detail="the assistant produced no answer, so there is nothing to measure",
        )
    else:
        checks = run_checks(alerts, reply.text)
        submission = build_submission(
            prompt=prompt,
            reply=reply,
            latency_ms=latency_ms,
            metadata=metadata,
        )

    return ChainRecord(
        execution_id=str(uuid.uuid4()),
        case_id=case_id,
        started_utc=started,
        finished_utc=datetime.now(UTC).isoformat(),
        alert_source=alert_source,
        alerts=list(alerts),
        prompt=prompt,
        provider_name=getattr(provider, "name", type(provider).__name__),
        model_requested=model_requested,
        provider_options=options,
        reply=reply,
        latency_ms=latency_ms,
        failure=failure,
        checks=checks,
        submission=submission,
    )

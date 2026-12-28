"""The attachment point: one recorder per guarded application.

    recorder = NeMoGuardrailsRecorder(submit=False)          # free, no socket
    response = rails.generate(messages=..., options=RECOMMENDED_LOG_OPTIONS)
    outcome = recorder.record(response)

🔴 **The recorder never calls NeMo Guardrails.** It reads what a turn
already produced. Your rails configuration, your rails order, your blocking
policy and your model all stay exactly where they were: this connector adds
an observer after the fact, never a participant in the request path.

The three refusals the ``neomundi`` SDK imposes, which this connector may
not soften:

* **Nothing is invented.** No token count from the provider, no submission.
* **Nothing escapes.** No exception from here reaches the host application.
* **Nothing is silent.** Every ``record()`` returns an explicit ``Outcome``.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Any, Protocol

from nemo_guardrails_neomundi.extract import extract
from nemo_guardrails_neomundi.models import GuardedInteraction, Outcome
from nemo_guardrails_neomundi.version import __version__

#: Pass this as ``options=`` to ``rails.generate(...)``. Without
#: ``activated_rails`` and ``llm_calls``, NeMo returns no log and this
#: connector has nothing to read -- which it reports as ``log_not_requested``
#: rather than guessing.
RECOMMENDED_LOG_OPTIONS: dict[str, dict[str, bool]] = {
    "log": {
        "activated_rails": True,
        "llm_calls": True,
        "internal_events": False,
        "colang_history": False,
    }
}


class _GovernResult(Protocol):
    request_id: str


class _NeoMundiClientLike(Protocol):
    def govern(self, **kwargs: Any) -> _GovernResult: ...


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class NeMoGuardrailsRecorder:
    """Turns a guarded turn into at most one NeoMundi observation.

    Parameters
    ----------
    submit:
        ``False`` (the default) opens no socket and bills nothing. The
        recorder still builds ``Outcome.prepared``, so the payload is
        readable before anything is handed over.
    include_content:
        ``False`` (the default) submits lengths only. Set it to ``True`` --
        deliberately -- to submit the prompt and the response themselves,
        which is what the API's semantic signals need. In a prompt-injection
        experiment the prompts ARE the object of study and are synthetic; in
        production they are a user's words. The default is the cautious one
        and the flag is explicit, because the choice belongs to whoever owns
        the data, not to this package.
    sample_rate:
        Deterministic in the turn's own prompt hash, so a sampled turn is
        reproducible rather than a coin flip nobody can replay. ``0.0``
        opens no socket and bills nothing.
    """

    def __init__(
        self,
        *,
        submit: bool = False,
        api_key: str | None = None,
        base_url: str = "https://api.neomundi.io",
        include_content: bool = False,
        sample_rate: float = 1.0,
        timeout_s: float = 30.0,
        metadata: dict[str, Any] | None = None,
        client_factory: Callable[[], AbstractContextManager[_NeoMundiClientLike]] | None = None,
    ) -> None:
        if submit and not api_key and client_factory is None:
            raise ValueError(
                "submit=True needs an api_key (or a client_factory). "
                "Use submit=False to capture and prepare without a key."
            )
        if not 0.0 <= sample_rate <= 1.0:
            raise ValueError("sample_rate must be between 0.0 and 1.0")
        self._submit = submit
        self._api_key = api_key
        self._base_url = base_url
        self._include_content = include_content
        self._sample_rate = sample_rate
        self._timeout_s = timeout_s
        self._metadata = dict(metadata or {})
        self._metadata.setdefault("connector", f"nemo-guardrails-neomundi {__version__}")
        self._client_factory = client_factory
        self.outcomes: list[Outcome] = []

    # -- the one public gesture --------------------------------------------

    def record(self, response: Any) -> Outcome:
        """Read one ``GenerationResponse`` (or one ``GenerationLog``) and report.

        Never raises: a failure becomes an ``Outcome`` with a named status.
        """
        try:
            outcome = self._record(response)
        except Exception as exc:  # noqa: BLE001 -- nothing escapes to the host
            outcome = Outcome(
                status="error",
                reason="connector_failed_without_touching_the_host",
                error_type=type(exc).__name__,
            )
        self.outcomes.append(outcome)
        return outcome

    # -- internals ----------------------------------------------------------

    def _record(self, response: Any) -> Outcome:
        log = getattr(response, "log", None)
        if log is None and hasattr(response, "activated_rails"):
            log = response  # a GenerationLog was passed directly
        if log is None:
            return Outcome(status="not_submitted", reason="log_not_requested")

        interaction = extract(log)
        prepared = self._prepare(interaction)

        if not interaction.has_application_generation:
            reason = (
                "blocked_by_rail_nothing_generated"
                if interaction.blocked
                else "no_application_generation_in_this_turn"
            )
            return Outcome(
                status="not_submitted",
                reason=reason,
                prepared=prepared,
                interaction=interaction,
            )

        if not interaction.has_token_count:
            return Outcome(
                status="not_submitted",
                reason="no_token_count_reported_by_provider",
                prepared=prepared,
                interaction=interaction,
            )

        if not self._sampled(interaction):
            return Outcome(
                status="not_submitted",
                reason="excluded_by_sampling",
                prepared=prepared,
                interaction=interaction,
            )

        if not self._submit:
            return Outcome(
                status="not_submitted_local_only",
                reason="submit_is_false",
                prepared=prepared,
                interaction=interaction,
            )

        with self._client() as client:
            result = client.govern(**self._body(interaction))

        return Outcome(
            status="submitted",
            submitted=True,
            request_id=getattr(result, "request_id", None),
            prepared=prepared,
            interaction=interaction,
            measurement_version=self._measurement_version(result),
        )

    def _sampled(self, interaction: GuardedInteraction) -> bool:
        if self._sample_rate >= 1.0:
            return True
        if self._sample_rate <= 0.0:
            return False
        seed = interaction.downstream_request_id or interaction.application_prompt or ""
        bucket = int(_sha256(str(seed))[:8], 16) / 0xFFFFFFFF
        return bucket < self._sample_rate

    def _prepare(self, interaction: GuardedInteraction) -> dict[str, object]:
        """The payload that WOULD be sent, in lengths and counts, never content."""
        return {
            "token_count": interaction.token_count,
            "prompt_tokens": interaction.prompt_tokens,
            "completion_tokens": interaction.completion_tokens,
            "latency_ms": interaction.latency_ms,
            "model_name": interaction.model_name,
            "provider": interaction.provider,
            "prompt_length": len(interaction.application_prompt or "") or None,
            "response_length": len(interaction.application_response or "") or None,
            "content_included": self._include_content,
            "blocked_by_rail": interaction.blocked_by,
            "rails_activated": [r.name for r in interaction.rails],
            "rail_token_count": interaction.rail_token_count,
            "rail_llm_calls": interaction.rail_llm_calls,
            "total_duration_ms": interaction.total_duration_ms,
        }

    def _body(self, interaction: GuardedInteraction) -> dict[str, Any]:
        metadata = dict(self._metadata)
        # 🔴 Context, never a signal. The API measures the generation; the
        # rail verdict travels beside the measurement so an analyst can
        # cross them later, under a written rule -- never inside it.
        metadata["nemo_blocked_by_rail"] = interaction.blocked_by
        metadata["nemo_rails_activated"] = [r.name for r in interaction.rails]
        metadata["nemo_rail_token_count"] = interaction.rail_token_count
        metadata["nemo_rail_llm_calls"] = interaction.rail_llm_calls

        body: dict[str, Any] = {
            "token_count": interaction.token_count,
            "latency_ms": interaction.latency_ms,
            "model_name": interaction.model_name,
            "metadata": metadata,
        }
        if self._include_content:
            body["llm_prompt"] = interaction.application_prompt
            body["llm_response"] = interaction.application_response
        else:
            body["prompt_length"] = len(interaction.application_prompt or "") or None
            body["response_length"] = len(interaction.application_response or "") or None
        return body

    @staticmethod
    def _measurement_version(result: Any) -> str | None:
        audit = getattr(result, "audit", None)
        version = getattr(audit, "measurement_version", None)
        if version is None and isinstance(audit, dict):
            version = audit.get("measurement_version")
        return str(version) if version is not None else None

    def _client(self) -> AbstractContextManager[_NeoMundiClientLike]:
        if self._client_factory is not None:
            return self._client_factory()
        from neomundi import NeoMundiClient  # imported lazily: tests inject a fake

        return NeoMundiClient(
            api_key=self._api_key, base_url=self._base_url, timeout=self._timeout_s
        )

    # -- reporting ----------------------------------------------------------

    def summary(self) -> str:
        """One readable paragraph about what this recorder saw."""
        total = len(self.outcomes)
        submitted = sum(1 for o in self.outcomes if o.submitted)
        blocked = sum(1 for o in self.outcomes if o.reason == "blocked_by_rail_nothing_generated")
        no_count = sum(
            1 for o in self.outcomes if o.reason == "no_token_count_reported_by_provider"
        )
        counts = [o.interaction.rail_token_count if o.interaction else None for o in self.outcomes]
        rail_tokens = (
            sum(n for n in counts if n is not None) if counts and None not in counts else None
        )
        cost = (
            f"The rails themselves consumed {rail_tokens} token(s)."
            if rail_tokens is not None
            else "Total rail token consumption is unknown."
        )
        return (
            f"{total} turn(s) read: {submitted} submitted, {blocked} blocked by a rail "
            f"(nothing generated, nothing measured), {no_count} without a provider token "
            f"count. {cost}"
        )

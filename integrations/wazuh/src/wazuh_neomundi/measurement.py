"""Turn one assistant answer into a NeoMundi submission -- or refuse to.

The submission is built in **post-hoc mode**: the prompt and the answer are
both already in hand, so ``source_type`` is ``llm_response`` and no provider
is called by the measurement itself. The assistant generated once; the
measurement reads what it generated.

🔴 **Submitting is billed.** There is no trace-only route on the NeoMundi
API, so :func:`build_submission` only *builds* -- it never sends. The caller
decides, and the default path of this package's examples sends nothing.

## The refusals, stated before the install line

A submission is refused, and nothing is estimated in its place, when:

* the provider reported no usable token count -- the SDK requires a real
  one, and a length-derived figure would be a fabricated measurement
  attributed to someone's application;
* the answer is empty or whitespace -- there is no interaction to measure;
* the prompt is empty -- same reason, on the other side.

Each refusal carries its reason. ⚠ A reason never carries the prompt, the
answer or any credential: an outcome object is the thing most likely to be
logged by the host, and this library does not put content there.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from .prompt import AnalystPrompt
from .providers import ProviderReply

__all__ = [
    "MEASUREMENT_ROLE",
    "Refusal",
    "Submission",
    "build_submission",
    "technical_metadata",
]

#: Marks every record this package produces as technical, so it is excluded
#: from any analysis. The library's convention, not an invention here.
MEASUREMENT_ROLE = "devrel-wazuh-demo"


def technical_metadata(**extra: str) -> dict[str, str]:
    """The metadata block every submission from this package carries."""
    base = {
        "role": MEASUREMENT_ROLE,
        "excluded_from": "Study2_Stage1_Stage2_Stage3",
        "integration": "wazuh-neomundi",
    }
    base.update(extra)
    return base


@dataclass(frozen=True)
class Refusal:
    """No submission was built, and why. Carries no content, ever."""

    reason: str
    detail: str

    submitted: bool = field(default=False, init=False)

    def as_dict(self) -> dict[str, object]:
        return {"submitted": False, "reason": self.reason, "detail": self.detail}


@dataclass(frozen=True)
class Submission:
    """The exact keyword arguments for ``NeoMundiClient.govern``.

    Nothing here has been sent. :attr:`kwargs` is what *would* be sent, so a
    caller can inspect it, a test can assert on it, and an evidence file can
    record it without a key or a socket being involved.
    """

    kwargs: Mapping[str, Any]
    #: Where ``token_count`` came from, in the provider's own words.
    token_count_source: str
    #: ``served`` or ``requested`` -- which name went into ``model_name``.
    model_name_source: str

    submitted: bool = field(default=False, init=False)

    @property
    def token_count(self) -> int:
        return int(self.kwargs["token_count"])

    def redacted(self) -> dict[str, Any]:
        """The submission with the two content fields replaced by lengths.

        For a log line or an error path. The campaign publishes the content
        itself from the chain record, which is an evidence file, not a log.
        """
        safe = dict(self.kwargs)
        for name in ("llm_prompt", "llm_response"):
            value = safe.pop(name, None)
            safe[f"{name}_chars"] = len(value) if isinstance(value, str) else None
        return safe


def build_submission(
    *,
    prompt: AnalystPrompt,
    reply: ProviderReply,
    latency_ms: float,
    metadata: Mapping[str, str] | None = None,
) -> Submission | Refusal:
    """Build the post-hoc submission for one answer, or refuse it.

    ``latency_ms`` must be the **assistant's own call**, measured by the
    caller around its provider request -- not the time this function takes,
    and not the measurement API's round trip. A connector that reports its
    own latency as the application's has mismeasured the application.
    """
    if not prompt.user.strip() or not prompt.system.strip():
        return Refusal(
            reason="empty_prompt",
            detail="the prompt carries no text, so there is no interaction to measure",
        )
    if not reply.text.strip():
        return Refusal(
            reason="empty_response",
            detail="the provider returned no text, so there is no interaction to measure",
        )
    token_count = reply.token_count
    if token_count is None:
        return Refusal(
            reason="no_token_count",
            detail=(
                "the provider reported no prompt_eval_count/eval_count pair; "
                "nothing is estimated in its place"
            ),
        )

    model_name = reply.model_served or reply.model_requested
    kwargs: dict[str, Any] = {
        "source_type": "llm_response",
        "llm_prompt": prompt.combined,
        "llm_response": reply.text,
        "token_count": token_count,
        "latency_ms": float(latency_ms),
        "model_name": model_name,
        "prompt_length": len(prompt.combined),
        "response_length": len(reply.text),
        "metadata": technical_metadata(**(dict(metadata) if metadata else {})),
    }
    return Submission(
        kwargs=kwargs,
        token_count_source=reply.token_count_source,
        model_name_source="served" if reply.model_served else "requested",
    )

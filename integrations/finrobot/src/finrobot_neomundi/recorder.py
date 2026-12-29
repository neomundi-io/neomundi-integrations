"""Measure every model request a FinRobot V2 workflow makes.

The seam is PydanticAI's ``Model``. Every FinRobot V2 workflow --
``engine/analysis/qa.py`` and the pipelines under ``engine/pipelines/`` --
builds its agent as ``Agent(settings.create_model(), ...)`` and returns
``run_result.output``, a ``str``. The provider's ``usage`` exists for
exactly the span of that call and is dropped one line later, so the host
application can never declare it. Wrapping the ``Model`` is the only
place a measurement can read it without patching FinRobot.

Three refusals, inherited from the ``neomundi`` SDK and not softened here:

1. **Nothing is invented.** A token count is submitted only when the
   provider published both halves of it. No tokenizer runs in this
   package, and a missing count is a refusal, never a zero.
2. **Nothing escapes.** No exception from this package, the SDK or the
   network reaches FinRobot. An exception raised by FinRobot's *own*
   model call is re-raised unchanged -- it is the application's, not
   ours.
3. **Nothing is silent.** Every request yields one :class:`Outcome` with
   an explicit status.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

from neomundi import NeoMundiClient

from .outcomes import Outcome

if TYPE_CHECKING:  # pragma: no cover - typing only
    from pydantic_ai.models import Model

__all__ = ["FinRobotRecorder", "DEFAULT_BASE_URL", "LOCAL_MODEL_CLASSES"]

DEFAULT_BASE_URL = "https://api.neomundi.io"

#: PydanticAI models that fabricate their own replies in-process. Their
#: ``usage`` is computed locally, so it is never a provider count. Matched
#: on the class name of the wrapped model, so a subclass of either is
#: caught too.
LOCAL_MODEL_CLASSES = frozenset({"TestModel", "FunctionModel"})


def _text_of(parts: Sequence[Any]) -> str:
    """Concatenate the text a sequence of message parts carries.

    Only ``str`` payloads are read. A part whose content is a list of
    multi-modal items contributes nothing rather than a repr -- a repr is
    not what the model received.
    """
    chunks: list[str] = []
    for part in parts:
        content = getattr(part, "content", None)
        if isinstance(content, str):
            chunks.append(content)
    return "\n".join(chunks)


def prompt_text(messages: Sequence[Any]) -> str:
    """The text PydanticAI is about to send, as FinRobot composed it.

    Everything in the message list that is not a model reply: the
    instructions, the user prompt, and tool results fed back on a later
    turn. Model replies already in the history are excluded -- they were
    measured when they were produced.

    🔴 ``ModelRequest.instructions`` is a **field of its own**, not a
    part. FinRobot builds every workflow as ``Agent(model,
    instructions=_QA_SYSTEM_PROMPT)``, so a reader that walked only
    ``parts`` would measure the user question and silently drop the
    system prompt that shapes the answer -- a prompt the provider did
    receive. Measured on pydantic-ai 2.85.0.
    """
    chunks: list[str] = []
    for message in messages:
        if getattr(message, "kind", None) == "response":
            continue
        instructions = getattr(message, "instructions", None)
        if isinstance(instructions, str) and instructions:
            chunks.append(instructions)
        chunks.append(_text_of(getattr(message, "parts", ()) or ()))
    return "\n".join(c for c in chunks if c)


class FinRobotRecorder:
    """Owns the NeoMundi client, the sampling rule and the outcome log.

    Parameters
    ----------
    api_key:
        A NeoMundi API key. Ignored when ``client`` is given, and not
        required when ``submit`` is ``False`` -- the local mode opens no
        socket and needs no key.
    base_url:
        The measurement API. Defaults to production.
    client:
        An existing :class:`neomundi.NeoMundiClient`, when the
        application already has one.
    submit:
        ``False`` captures everything locally and sends nothing. This is
        the free mode: no key, no socket, no bill.
    sample_rate:
        Fraction of requests measured, in ``[0.0, 1.0]``. The decision is
        **deterministic** in ``(run_id, sequence)``, so a sampled run
        replays identically instead of being a coin flip. ``0.0`` opens no
        socket at all.
    run_id:
        Your identifier for this FinRobot run. It is the first half of the
        correlation key you keep on your side.
    send_text:
        Whether the prompt and the reply are sent to the measurement API.
        ``True`` by default, because the behavioural signals are computed
        from the text: with ``False`` the submission still happens and is
        still billed, but it carries lengths only.
    metadata:
        Sent with every observation. The API does not persist it; it is
        used for routing and exclusion flags.
    """

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str = DEFAULT_BASE_URL,
        client: NeoMundiClient | None = None,
        submit: bool = True,
        sample_rate: float = 1.0,
        run_id: str | None = None,
        send_text: bool = True,
        metadata: dict[str, Any] | None = None,
        source_type: str = "llm",
        mode: str = "OBS",
    ) -> None:
        if not 0.0 <= sample_rate <= 1.0:
            raise ValueError("sample_rate must be between 0.0 and 1.0")
        self._submit = bool(submit)
        self._sample_rate = float(sample_rate)
        self._run_id = run_id
        self._send_text = bool(send_text)
        self._metadata = dict(metadata or {})
        self._source_type = source_type
        self._mode = mode
        self._outcomes: list[Outcome] = []
        self._sequence = 0
        self._steps: list[str] = []
        self._owns_client = False
        self._client: NeoMundiClient | None = None
        if self._submit:
            if client is not None:
                self._client = client
            else:
                if not api_key:
                    raise ValueError(
                        "submit=True needs an api_key or a client. "
                        "Use submit=False to capture locally without a key."
                    )
                self._client = NeoMundiClient(api_key=api_key, base_url=base_url)
                self._owns_client = True

    # -- public surface ---------------------------------------------------

    @property
    def outcomes(self) -> list[Outcome]:
        """Every request so far, in order. One entry per model request."""
        return list(self._outcomes)

    @property
    def last_outcome(self) -> Outcome | None:
        return self._outcomes[-1] if self._outcomes else None

    @property
    def run_id(self) -> str | None:
        return self._run_id

    @property
    def submitting(self) -> bool:
        return self._submit

    @property
    def current_step(self) -> str | None:
        """The innermost step open right now, or ``None``."""
        return self._steps[-1] if self._steps else None

    @contextmanager
    def step(self, name: str) -> Iterator[None]:
        """Name the workflow step the next model requests belong to.

        FinRobot does not announce its steps, so this is the application's
        declaration, not an observation of FinRobot. Nested steps keep the
        innermost name.
        """
        self._steps.append(name)
        try:
            yield
        finally:
            self._steps.pop()

    def measure(self, model: Model) -> Model:
        """Wrap a PydanticAI ``Model`` so its requests are measured."""
        from .model import MeasuredModel

        return MeasuredModel(model, self)

    def close(self) -> None:
        """Close the client, if this recorder opened one."""
        if self._owns_client and self._client is not None:
            self._client.close()
            self._client = None

    def __enter__(self) -> FinRobotRecorder:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # -- internals, called by MeasuredModel -------------------------------

    def _next_sequence(self) -> int:
        self._sequence += 1
        return self._sequence

    def _record(self, outcome: Outcome) -> Outcome:
        self._outcomes.append(outcome)
        return outcome

    def _sampled(self, sequence: int) -> bool:
        """Deterministic in ``(run_id, sequence)``. Never a coin flip."""
        if self._sample_rate >= 1.0:
            return True
        if self._sample_rate <= 0.0:
            return False
        key = f"{self._run_id or ''}:{sequence}".encode()
        digest = hashlib.sha256(key).digest()
        # The first eight bytes as a fraction of their range.
        position = int.from_bytes(digest[:8], "big") / float(1 << 64)
        return position < self._sample_rate

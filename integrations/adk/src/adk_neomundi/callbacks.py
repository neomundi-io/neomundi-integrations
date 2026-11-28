"""The thin Google ADK layer: two callbacks, and nothing that already exists.

🔴 **What this module deliberately does NOT contain.** No span processor, no
``Outcome``, no parentage, no refusal, no token reading, no deferred close, no
correlation. All of that lives in ``otel-neomundi`` and is **imported**, because
none of it knows anything about Google.

| what this layer does | where the rest lives |
|---|---|
| open an interaction in ``before_model_callback`` | ``otel_neomundi.NeoMundiSpanProcessor`` |
| declare the count from the **provider's** response | ``Interaction.declare`` |
| hand the interaction over and exit without deciding | ``close_on_model_span=True``, 0.2.0 |
| join the model call to the tool result | ``otel_neomundi.join`` |

**Why a layer is needed at all.** Google ADK ends its model span **after** the
after-model callback has run, so a caller-side ``with`` block closes too early.
``otel-neomundi`` 0.2.0 solves that generically; what remains host-specific is
only **where** ADK lets an application hook in, and **how** the interaction
survives between its two callbacks.

🔴 **The mailbox holds one slot, and it refuses rather than overwrites.** Two
concurrent model calls sharing one mailbox would close the wrong interaction,
and a **wrong** measurement is worse than a missing one. ⚠ This is the one piece
``otel-neomundi`` cannot own: it depends on the shape of the host's callbacks.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any

__all__ = ["Mailbox", "callbacks"]


@dataclass
class Mailbox:
    """Holds the open interaction between ADK's two callbacks. One slot.

    ``refused`` counts the handovers the mailbox turned away. 🔴 **Read it**:
    a non-zero value means model calls ran **unmeasured**, which is a fact about
    your deployment, not an error to swallow.
    """

    _interaction: Any = None
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    refused: int = 0

    def put(self, interaction: Any) -> bool:
        """Hand an open interaction over. ``False`` if one is already pending."""
        with self._lock:
            if self._interaction is not None:
                self.refused += 1
                return False
            self._interaction = interaction
            return True

    def take(self) -> Any:
        with self._lock:
            interaction, self._interaction = self._interaction, None
            return interaction

    @property
    def pending(self) -> bool:
        with self._lock:
            return self._interaction is not None


def _require_deferred_close(processor: Any) -> None:
    """🔴 Refuse early, and say exactly what is missing.

    ``otel-neomundi`` **0.2.0** introduced ``close_on_model_span``. Without it,
    ADK closes the interaction before its model span ends and **every** turn
    returns ``not_submitted_no_genai_span`` -- a silent-looking uniform refusal
    that costs an afternoon to diagnose.

    ⚠ **A capability check, not a version string**: it stays correct if the
    capability arrives by another route. And it runs at **wiring** time, not
    during a model call -- the callbacks themselves still never raise.
    """
    import inspect

    try:
        parameters = inspect.signature(processor.interaction).parameters
    except (TypeError, ValueError, AttributeError) as erreur:  # pragma: no cover
        raise RuntimeError(
            f"processor does not look like an otel_neomundi.NeoMundiSpanProcessor: {erreur}"
        ) from erreur
    # ⚠ Un `**kwargs` ne dit rien : on ne peut pas savoir, donc on accepte
    # plutot que de refuser un processeur peut-etre valide. Dit, pas cache.
    if any(p.kind is inspect.Parameter.VAR_KEYWORD for p in parameters.values()):
        return
    if "close_on_model_span" not in parameters:
        raise RuntimeError(
            "this processor's interaction() does not accept "
            "`close_on_model_span`, which otel-neomundi 0.2.0 introduced. "
            "Google ADK ends its model span AFTER the after-model callback, so "
            "without it every turn would be refused with "
            "`not_submitted_no_genai_span`. Install otel-neomundi>=0.2.0."
        )


def callbacks(processor: Any, mailbox: Mailbox | None = None) -> tuple[Any, Any, Mailbox]:
    """Return ``(before_model_callback, after_model_callback, mailbox)``.

    ``processor`` is an ``otel_neomundi.NeoMundiSpanProcessor`` already added to
    the application's tracer provider::

        processor = NeoMundiSpanProcessor(submit=False, tracer_provider=provider)
        provider.add_span_processor(processor)
        before, after, mailbox = callbacks(processor)
        agent = LlmAgent(..., before_model_callback=before,
                         after_model_callback=after)

    🔴 **Both callbacks return ``None``**, which is how ADK is told to carry on
    unchanged. Neither reads, rewrites or blocks the model call.

    ⚠ **The two callbacks never raise**: a failure to measure must never become
    a failure to answer. 🔴 **This function, however, DOES raise** -- if the
    processor cannot defer its close, every turn would be refused and the
    honest moment to say so is now, at wiring time, not silently at run time.
    """
    _require_deferred_close(processor)
    box = mailbox if mailbox is not None else Mailbox()

    def before_model(callback_context: Any, llm_request: Any) -> None:
        try:
            interaction = processor.interaction(close_on_model_span=True)
            interaction.__enter__()
            if not box.put(interaction):
                # 🔴 Refused: a previous interaction is still pending. Close
                # this one at once rather than leave it open forever -- its own
                # evidence decides its status, and nothing is invented.
                interaction.__exit__(None, None, None)
        except Exception:  # noqa: BLE001 - measuring must not break answering
            pass

    def after_model(callback_context: Any, llm_response: Any) -> None:
        try:
            interaction = box.take()
            if interaction is None:
                return
            # 🔴 The count comes from the PROVIDER'S RESPONSE, never from a span.
            usage = getattr(llm_response, "usage_metadata", None)
            interaction.declare(
                token_count=getattr(usage, "total_token_count", None) if usage else None
            )
            # 🟢 Exit WITHOUT deciding: otel-neomundi 0.2.0 waits for the end of
            # ADK's model span, which happens after this callback returns.
            interaction.__exit__(None, None, None)
        except Exception:  # noqa: BLE001 - see above
            pass

    return before_model, after_model, box

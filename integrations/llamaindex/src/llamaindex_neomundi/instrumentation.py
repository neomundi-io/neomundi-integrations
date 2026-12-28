"""Measure the LLM calls of a LlamaIndex application with NeoMundi.

LlamaIndex publishes every LLM call on its instrumentation dispatcher
(`llama_index.core.instrumentation`): an `LLMChatStartEvent` or
`LLMCompletionStartEvent` when the call starts, the matching end event when it
returns -- after the last chunk, for a stream. This module listens there, the
way LlamaIndex documents for third-party observability
(`get_dispatcher().add_event_handler(...)`), and drives `neomundi`'s
`client.trace()` around each call. Nothing of the SDK is reimplemented.

Three rules, inherited from the `neomundi` SDK and not negotiable here:

1. **Nothing is invented.** If the response reports no token count, nothing
   is submitted. An estimate would be a fabricated measurement.
2. **Nothing escapes.** No exception from this module, the SDK or the network
   reaches the host application. (The LlamaIndex dispatcher also swallows
   handler exceptions; this module does not rely on it, so that every failure
   becomes a reported outcome rather than a silent one.)
3. **Nothing is silent.** Every LLM call seen yields one `Outcome`.

Three behaviours were measured on `llama-index-core` 0.14 before being coded:

* A `CustomLLM`'s `chat()` calls its own `complete()`: one interaction, two
  start events, nested spans. Measuring both would bill twice. The call
  **closest to the provider** -- the innermost span -- is measured, and the
  outer one is superseded without an outcome of its own.
* A non-streamed call that raises emits **no end event**: only the span is
  dropped. A span handler is therefore attached next to the event handler,
  and it is also what gives the span tree used for the two points around it.
* In a query engine, the retriever and the LLM live in sibling spans under
  one root; retrieved nodes are attached to the LLM call through that root.
"""

from __future__ import annotations

import hashlib
import threading
from collections import OrderedDict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from llama_index.core.instrumentation import get_dispatcher
from llama_index.core.instrumentation.event_handlers import BaseEventHandler
from llama_index.core.instrumentation.events.exception import ExceptionEvent
from llama_index.core.instrumentation.events.llm import (
    LLMChatEndEvent,
    LLMChatStartEvent,
    LLMCompletionEndEvent,
    LLMCompletionStartEvent,
)
from llama_index.core.instrumentation.events.retrieval import RetrievalEndEvent
from llama_index.core.instrumentation.span_handlers import BaseSpanHandler
from neomundi import NeoMundiClient
from pydantic import PrivateAttr

from .local import LocalTrace

__all__ = [
    "NeoMundiInstrumentation",
    "Outcome",
    "OUTCOMES",
    "SUBMISSION_UNKNOWN",
    "SUBMITTED",
    "SKIPPED_SAMPLING",
    "NOT_SUBMITTED_NO_TOKEN_COUNT",
    "NOT_SUBMITTED_APPLICATION_ERROR",
    "NOT_SUBMITTED_LOCAL_ONLY",
    "NOT_SUBMITTED_TRANSPORT_ERROR",
    "NOT_SUBMITTED_INTERNAL_ERROR",
]

#: The call was measured and the API acknowledged an observation.
SUBMITTED = "submitted"
#: `sample_rate` excluded this run. No socket opened, nothing billed.
SKIPPED_SAMPLING = "skipped_sampling"
#: The response reported no token count. Refused rather than estimated.
NOT_SUBMITTED_NO_TOKEN_COUNT = "not_submitted_no_token_count"
#: The application's own LLM call failed: there is no complete interaction.
NOT_SUBMITTED_APPLICATION_ERROR = "not_submitted_application_error"
#: No client, or `submit=False`: captured and prepared locally, nothing sent.
NOT_SUBMITTED_LOCAL_ONLY = "not_submitted_local_only"
SUBMISSION_UNKNOWN = "submission_unknown"
#: The measurement API could not be reached, or refused the submission.
NOT_SUBMITTED_TRANSPORT_ERROR = "not_submitted_transport_error"
#: A defect in this package. Reported, never raised into the host.
NOT_SUBMITTED_INTERNAL_ERROR = "not_submitted_internal_error"

OUTCOMES = (
    SUBMITTED,
    SKIPPED_SAMPLING,
    NOT_SUBMITTED_NO_TOKEN_COUNT,
    NOT_SUBMITTED_APPLICATION_ERROR,
    NOT_SUBMITTED_LOCAL_ONLY,
    SUBMISSION_UNKNOWN,
    NOT_SUBMITTED_TRANSPORT_ERROR,
    NOT_SUBMITTED_INTERNAL_ERROR,
)

#: LlamaIndex's own placeholder when an LLM declares no model name
#: (`LLMMetadata.model_name` defaults to it). It names nothing, so it is
#: treated as absent rather than reported as a model.
_UNKNOWN_MODEL = "unknown"
_ANCESTOR_WALK_LIMIT = 64
_INPUT_KEYS = ("prompt_tokens", "input_tokens", "prompt_token_count")
_OUTPUT_KEYS = ("completion_tokens", "output_tokens", "candidates_token_count")


@dataclass(frozen=True)
class Outcome:
    """What the instrumentation did about one LLM call, and why.

    `request_id` is set only when `status == "submitted"`; it is the only
    reliable correlation key against the API. `span_id` is LlamaIndex's, and
    the server never sees it as an identity.
    """

    span_id: str
    status: str
    submitted: bool | None = False
    request_id: str | None = None
    latency_ms: float | None = None
    token_count: int | None = None
    model_name: str | None = None
    #: `"served"` when the provider's raw response named the model,
    #: `"asked"` when only the LLM's configuration did, `None` otherwise.
    model_source: str | None = None
    measurement_version: str | None = None
    #: Present on every status but `submitted`.
    reason: str | None = None
    #: Exception class name when one was caught -- never its message, which
    #: could carry a prompt or a key fragment.
    error_type: str | None = None
    #: On the local path only: what WOULD be submitted, in lengths.
    prepared: Mapping[str, Any] | None = None

    def __bool__(self) -> bool:  # pragma: no cover - convenience only
        return self.submitted


@dataclass
class _Pending:
    trace: Any
    prompt: str | None
    model_name: str | None


# --------------------------------------------------------------- extraction


def _as_mapping(value: Any) -> Mapping[str, Any] | None:
    if value is None:
        return None
    if isinstance(value, Mapping):
        return value
    dump = getattr(value, "model_dump", None)
    if callable(dump):
        try:
            dumped = dump()
        except Exception:  # noqa: BLE001 - a host object we do not control
            return None
        return dumped if isinstance(dumped, Mapping) else None
    return None


def _field(container: Any, key: str) -> Any:
    if isinstance(container, Mapping):
        return container.get(key)
    return getattr(container, key, None)


def _int(value: Any) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    return None


def _token_count(response: Any) -> int | None:
    """The provider's own token count, or `None`.

    Read where LlamaIndex's own `TokenCountingHandler` reads it
    (`llama_index.core.callbacks.token_counting.get_tokens_from_response`):
    `raw["usage"]` or `raw["usage_metadata"]`, else the response's
    `additional_kwargs`, under the same key names. One difference, on
    purpose: that helper answers `(0, 0)` when nothing is found, and a
    tokenizer estimate takes over. Here, nothing found stays `None`.
    """
    if response is None:
        return None
    raw = getattr(response, "raw", None)
    usage = None
    if raw is not None:
        usage = _field(raw, "usage")
        if usage is None:
            usage = _field(raw, "usage_metadata")
    usage = _as_mapping(usage)
    if not usage:
        usage = _as_mapping(getattr(response, "additional_kwargs", None))
    if not usage:
        return None

    total = _int(usage.get("total_tokens"))
    if total is None:
        total = _int(usage.get("total_token_count"))
    if total is not None:
        return total
    prompt = next((_int(usage[k]) for k in _INPUT_KEYS if k in usage), None)
    completion = next((_int(usage[k]) for k in _OUTPUT_KEYS if k in usage), None)
    if prompt is None or completion is None:
        return None
    return prompt + completion


def _served_model(response: Any) -> str | None:
    raw = getattr(response, "raw", None) if response is not None else None
    if raw is None:
        return None
    value = _field(raw, "model")
    return value if isinstance(value, str) and value else None


def _asked_model(model_dict: Any) -> str | None:
    if not isinstance(model_dict, Mapping):
        return None
    for key in ("model", "model_name", "model_id", "deployment_name"):
        value = model_dict.get(key)
        if isinstance(value, str) and value and value != _UNKNOWN_MODEL:
            return value
    return None


def _message_text(message: Any) -> str | None:
    try:
        content = getattr(message, "content", None)
    except Exception:  # noqa: BLE001 - a malformed block must not escape
        return None
    return content if isinstance(content, str) and content else None


def _chat_prompt(messages: Sequence[Any] | None) -> str | None:
    parts = [text for text in (_message_text(m) for m in messages or ()) if text]
    return "\n\n".join(parts) if parts else None


def _response_text(response: Any) -> str | None:
    if response is None:
        return None
    text = getattr(response, "text", None)
    if isinstance(text, str) and text:
        return text
    return _message_text(getattr(response, "message", None))


def _node_texts(nodes: Sequence[Any] | None) -> list[str]:
    texts: list[str] = []
    for item in nodes or ():
        node = getattr(item, "node", item)
        get_content = getattr(node, "get_content", None)
        if callable(get_content):
            try:
                content = get_content()
            except Exception:  # noqa: BLE001
                continue
            if isinstance(content, str) and content:
                texts.append(content)
    return texts


# ------------------------------------------------------ LlamaIndex adapters


class _EventHandler(BaseEventHandler):
    """Hands every dispatcher event to its owner. Holds no state itself."""

    _owner: Any = PrivateAttr(default=None)

    @classmethod
    def class_name(cls) -> str:
        return "NeoMundiEventHandler"

    def handle(self, event: Any, **kwargs: Any) -> None:
        owner = self._owner
        if owner is not None:
            owner._on_event(event)


class _SpanHandler(BaseSpanHandler):  # type: ignore[type-arg]
    """Records the span tree, and the spans that end in an exception.

    It keeps no span objects: `new_span` returns `None`, as LlamaIndex's own
    `NullSpanHandler` does, so nothing accumulates in `open_spans`.
    """

    _owner: Any = PrivateAttr(default=None)

    @classmethod
    def class_name(cls) -> str:
        return "NeoMundiSpanHandler"

    def span_enter(
        self,
        id_: str,
        bound_args: Any,
        instance: Any = None,
        parent_id: str | None = None,
        tags: Any = None,
        **kwargs: Any,
    ) -> None:
        owner = self._owner
        if owner is not None:
            owner._on_span_enter(id_, parent_id)

    def span_exit(
        self, id_: str, bound_args: Any, instance: Any = None, result: Any = None, **kwargs: Any
    ) -> None:
        return None

    def span_drop(
        self,
        id_: str,
        bound_args: Any,
        instance: Any = None,
        err: BaseException | None = None,
        **kwargs: Any,
    ) -> None:
        owner = self._owner
        if owner is not None:
            owner._on_failure(id_, err)

    def new_span(self, *args: Any, **kwargs: Any) -> None:
        return None

    def prepare_to_exit_span(self, *args: Any, **kwargs: Any) -> None:
        return None

    def prepare_to_drop_span(self, *args: Any, **kwargs: Any) -> None:
        return None


# --------------------------------------------------------- instrumentation


class NeoMundiInstrumentation:
    """Measure every LLM call a LlamaIndex application makes.

    .. warning::
       **Every submitted observation is a billed measurement.** There is no
       trace-only route on the NeoMundi API. With the default
       `sample_rate=1.0` every LLM call is metered. Lower it, or build the
       instrumentation without a client, before pointing it at a busy
       application.

    Parameters
    ----------
    client:
        An existing `neomundi.NeoMundiClient`. When omitted and `api_key` and
        `base_url` are given, one is built from them. When all three are
        omitted, nothing can be sent: calls are captured and prepared locally.
    sample_rate:
        Fraction of runs to submit, between 0.0 and 1.0. Deterministic in the
        **root span** of the call, so every LLM call of one query decides the
        same way, and a replay decides as the original did.
    submit:
        `False` keeps everything local even with a client: no socket opens.
    on_outcome:
        Called with each `Outcome`. Its exceptions are caught.
    """

    def __init__(
        self,
        client: NeoMundiClient | None = None,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        sample_rate: float = 1.0,
        submit: bool = True,
        mode: str = "OBS",
        source_type: str = "llm",
        metadata: Mapping[str, Any] | None = None,
        capture_prompt: bool = True,
        capture_response: bool = True,
        on_outcome: Callable[[Outcome], None] | None = None,
        max_outcomes: int = 256,
        max_tracked_spans: int = 4096,
    ) -> None:
        if not isinstance(sample_rate, (int, float)) or isinstance(sample_rate, bool):
            raise TypeError("sample_rate must be a number between 0.0 and 1.0")
        if not 0.0 <= float(sample_rate) <= 1.0:
            raise ValueError("sample_rate must be between 0.0 and 1.0")
        if client is not None and (api_key or base_url):
            raise ValueError("Pass either a client or api_key/base_url, not both.")
        if client is None and (api_key or base_url):
            if not api_key or not base_url:
                raise ValueError("Pass both api_key and base_url. The SDK never assumes a host.")
            client = NeoMundiClient(api_key=api_key, base_url=base_url)

        self._client = client
        self._sample_rate = float(sample_rate)
        self._submit = bool(submit) and client is not None
        self._mode = mode
        self._source_type = source_type
        self._metadata = dict(metadata or {})
        self._capture_prompt = bool(capture_prompt)
        self._capture_response = bool(capture_response)
        self._on_outcome = on_outcome
        self._max_outcomes = max(1, int(max_outcomes))
        self._max_tracked = max(1, int(max_tracked_spans))

        self._lock = threading.RLock()
        self._parents: OrderedDict[str, str | None] = OrderedDict()
        self._pending: OrderedDict[str, _Pending] = OrderedDict()
        self._quiet: OrderedDict[str, None] = OrderedDict()
        self._documents: OrderedDict[str, list[str]] = OrderedDict()
        self._outcomes: list[Outcome] = []

        self._event_handler = _EventHandler()
        self._event_handler._owner = self
        self._span_handler = _SpanHandler()
        self._span_handler._owner = self
        self._dispatcher: Any = None

    # ------------------------------------------------------------- wiring

    def instrument(self, dispatcher: Any = None) -> NeoMundiInstrumentation:
        """Attach to LlamaIndex's root dispatcher (or the one given).

        Idempotent: a second call does not attach twice.
        """
        target = dispatcher if dispatcher is not None else get_dispatcher()
        if self._dispatcher is target:
            return self
        if self._dispatcher is not None:
            self.uninstrument()
        target.add_event_handler(self._event_handler)
        target.add_span_handler(self._span_handler)
        self._dispatcher = target
        return self

    def uninstrument(self) -> None:
        """Detach. Calls made afterwards are not seen."""
        target = self._dispatcher
        if target is None:
            return
        target.event_handlers = [h for h in target.event_handlers if h is not self._event_handler]
        target.span_handlers = [h for h in target.span_handlers if h is not self._span_handler]
        self._dispatcher = None

    def __enter__(self) -> NeoMundiInstrumentation:
        return self.instrument()

    def __exit__(self, *exc: Any) -> None:
        self.uninstrument()

    # --------------------------------------------------------------- state

    @property
    def outcomes(self) -> list[Outcome]:
        """The recorded outcomes, oldest first, capped at `max_outcomes`."""
        with self._lock:
            return list(self._outcomes)

    @property
    def last_outcome(self) -> Outcome | None:
        with self._lock:
            return self._outcomes[-1] if self._outcomes else None

    @property
    def submitted_count(self) -> int:
        """How many observations were actually billed."""
        with self._lock:
            return sum(1 for o in self._outcomes if o.submitted)

    def reset(self) -> None:
        with self._lock:
            self._parents.clear()
            self._pending.clear()
            self._quiet.clear()
            self._documents.clear()
            self._outcomes.clear()

    def summary(self) -> str:
        """What the calls produced, in a few lines a newcomer can read.

        A local record is called *ready to measure*, never *measured*: the
        measurement is what the NeoMundi API produces, and none happened.
        """
        outcomes = self.outcomes
        if not outcomes:
            return "NeoMundi: no LLM call seen yet. Instrument, call an LLM, then print this again."
        submitted = [o for o in outcomes if o.submitted]
        lines = [
            f"NeoMundi: {len(outcomes)} LLM call(s) seen, {len(submitted)} measured."
            if submitted or any(o.submitted is None for o in outcomes)
            else f"NeoMundi: {len(outcomes)} LLM call(s) seen. Local only -- nothing left this process."
        ]
        for o in outcomes:
            model = o.model_name or "model unknown"
            if o.submitted:
                lines.append(f"  measured            {model}, request_id {o.request_id}")
            elif o.status == NOT_SUBMITTED_LOCAL_ONLY:
                latency = f"{o.latency_ms:.0f} ms" if o.latency_ms is not None else "no latency"
                lines.append(f"  ready to measure    {model}, {o.token_count} tokens, {latency}")
            elif o.status == NOT_SUBMITTED_NO_TOKEN_COUNT:
                lines.append(
                    "  cannot be measured  no token count was reported, and none is invented"
                )
            else:
                lines.append(f"  {o.status}")
        return "\n".join(lines)

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(sample_rate={self._sample_rate}, submit={self._submit}, "
            f"submitted_count={self.submitted_count})"
        )

    # ----------------------------------------------------------- internals

    @staticmethod
    def _bounded_put(store: OrderedDict, key: str, value: Any, limit: int) -> None:
        store[key] = value
        store.move_to_end(key)
        while len(store) > limit:
            store.popitem(last=False)

    def _lineage(self, span_id: str) -> list[str]:
        """`[span, parent, ..., root]`. Bounded and cycle-safe; lock held."""
        lineage = [span_id]
        cursor = self._parents.get(span_id)
        for _ in range(_ANCESTOR_WALK_LIMIT):
            if cursor is None or cursor in lineage:
                break
            lineage.append(cursor)
            cursor = self._parents.get(cursor)
        return lineage

    def _should_sample(self, key: str) -> bool:
        if self._sample_rate >= 1.0:
            return True
        if self._sample_rate <= 0.0:
            return False
        digest = hashlib.sha256(key.encode("utf-8")).digest()[:8]
        return int.from_bytes(digest, "big") / float(1 << 64) < self._sample_rate

    def _record(self, outcome: Outcome) -> None:
        with self._lock:
            self._outcomes.append(outcome)
            if len(self._outcomes) > self._max_outcomes:
                del self._outcomes[: len(self._outcomes) - self._max_outcomes]
        if self._on_outcome is not None:
            try:
                self._on_outcome(outcome)
            except Exception:  # noqa: BLE001 - rule 2 applies to callers too
                pass

    def _internal_error(self, span_id: Any, what: str, error: BaseException) -> None:
        self._record(
            Outcome(
                span_id=str(span_id),
                status=NOT_SUBMITTED_INTERNAL_ERROR,
                reason=f"{what}; the host application was not affected",
                error_type=type(error).__name__,
            )
        )

    # ------------------------------------------------------------ dispatch

    def _on_span_enter(self, span_id: str, parent_id: str | None) -> None:
        try:
            with self._lock:
                self._bounded_put(
                    self._parents, str(span_id), parent_id and str(parent_id), self._max_tracked
                )
        except Exception:  # noqa: BLE001
            pass

    def _on_event(self, event: Any) -> None:
        span_id = str(getattr(event, "span_id", None))
        try:
            if isinstance(event, LLMChatStartEvent):
                self._open(span_id, _chat_prompt(event.messages), _asked_model(event.model_dict))
            elif isinstance(event, LLMCompletionStartEvent):
                self._open(span_id, event.prompt or None, _asked_model(event.model_dict))
            elif isinstance(event, (LLMChatEndEvent, LLMCompletionEndEvent)):
                self._close(span_id, event.response)
            elif isinstance(event, ExceptionEvent):
                self._on_failure(span_id, event.exception)
            elif isinstance(event, RetrievalEndEvent):
                self._on_retrieval(span_id, event.nodes)
        except Exception as exc:  # noqa: BLE001 - rule 2
            self._internal_error(span_id, f"failed to handle {type(event).__name__}", exc)

    def _on_retrieval(self, span_id: str, nodes: Sequence[Any]) -> None:
        texts = _node_texts(nodes)
        if not texts:
            return
        with self._lock:
            lineage = self._lineage(span_id)
            for key in {lineage[0], lineage[-1], *lineage[1:2]}:
                self._bounded_put(self._documents, key, texts, self._max_tracked)

    def _open(self, span_id: str, prompt: str | None, model_name: str | None) -> None:
        with self._lock:
            lineage = self._lineage(span_id)
            ancestors = lineage[1:]
            # An enclosing call that is excluded or already superseded: this
            # call belongs to the same interaction and stays quiet with it.
            if any(a in self._quiet for a in ancestors):
                self._bounded_put(self._quiet, span_id, None, self._max_tracked)
                return
            # An enclosing call still open: this one is closer to the
            # provider, so it is the one measured. The outer trace was never
            # closed, so it sends nothing.
            for ancestor in ancestors:
                if self._pending.pop(ancestor, None) is not None:
                    self._bounded_put(self._quiet, ancestor, None, self._max_tracked)
            root = lineage[-1]
            sampled = self._should_sample(root)
            if not sampled:
                self._bounded_put(self._quiet, span_id, None, self._max_tracked)
            context = None
            if sampled:
                for key in lineage:
                    if key in self._documents:
                        context = list(self._documents[key])
                        break
        if not sampled:
            self._record(
                Outcome(
                    span_id=span_id,
                    status=SKIPPED_SAMPLING,
                    reason=f"excluded by sample_rate={self._sample_rate}; no socket opened",
                )
            )
            return

        if self._client is None or not self._submit:
            trace: Any = LocalTrace(
                client_trace_id=span_id,
                model_name=model_name,
                mode=self._mode,
                source_type=self._source_type,
                rag_context=context,
                metadata=self._metadata or None,
            )
        else:
            trace = self._client.trace(
                client_trace_id=span_id,
                model_name=model_name,
                mode=self._mode,
                source_type=self._source_type,
                rag_context=context,
                metadata=self._metadata or None,
            )
        trace.__enter__()
        with self._lock:
            self._bounded_put(
                self._pending,
                span_id,
                _Pending(
                    trace=trace,
                    prompt=prompt if self._capture_prompt else None,
                    model_name=model_name,
                ),
                self._max_tracked,
            )

    def _take(self, span_id: str) -> _Pending | None:
        with self._lock:
            if span_id in self._quiet:
                del self._quiet[span_id]
                return None
            return self._pending.pop(span_id, None)

    def _on_failure(self, span_id: str, error: BaseException | None) -> None:
        try:
            pending = self._take(str(span_id))
            if pending is None:
                return  # not an LLM call we opened, or a quiet one
            latency = None
            try:
                pending.trace.__exit__(type(error) if error else RuntimeError, error, None)
                latency = pending.trace.latency_ms
            except Exception:  # noqa: BLE001
                pass
            self._record(
                Outcome(
                    span_id=str(span_id),
                    status=NOT_SUBMITTED_APPLICATION_ERROR,
                    latency_ms=latency,
                    model_name=pending.model_name,
                    model_source="asked" if pending.model_name else None,
                    reason="the application's LLM call failed; a partial measurement "
                    "would be a fabricated observation",
                    error_type=type(error).__name__ if error is not None else None,
                )
            )
        except Exception as exc:  # noqa: BLE001
            self._internal_error(span_id, "failed to record an application error", exc)

    def _close(self, span_id: str, response: Any) -> None:
        pending = self._take(span_id)
        if pending is None:
            return

        token_count = _token_count(response)
        text = _response_text(response) if self._capture_response else None
        served = _served_model(response)
        if served is not None:
            model_name, model_source = served, "served"
        elif pending.model_name is not None:
            model_name, model_source = pending.model_name, "asked"
        else:
            model_name, model_source = None, None

        if token_count is None:
            # Rule 1. The SDK would raise on close; refusing first makes the
            # refusal a reported outcome rather than an exception. The trace
            # is never closed, so nothing is sent.
            latency = None
            try:
                pending.trace.record(prompt=pending.prompt, response=text)
                latency = pending.trace.latency_ms
            except Exception:  # noqa: BLE001
                pass
            self._record(
                Outcome(
                    span_id=span_id,
                    status=NOT_SUBMITTED_NO_TOKEN_COUNT,
                    latency_ms=latency,
                    model_name=model_name,
                    model_source=model_source,
                    reason="the response reported no token count; the API counts nothing "
                    "on this route and an estimate would be a fabricated measurement",
                )
            )
            return

        try:
            pending.trace.record(
                prompt=pending.prompt, response=text, token_count=token_count, model_name=served
            )
            record = pending.trace.close()
        except Exception as exc:  # noqa: BLE001 - rule 2
            self._record(
                Outcome(
                    span_id=span_id,
                    status=NOT_SUBMITTED_TRANSPORT_ERROR,
                    token_count=token_count,
                    model_name=model_name,
                    model_source=model_source,
                    reason="the measurement API could not be reached or refused the "
                    "submission; the host application was not affected",
                    error_type=type(exc).__name__,
                )
            )
            return

        submitted = getattr(record, "submitted", None)
        if not isinstance(submitted, bool):
            self._record(
                Outcome(
                    span_id=span_id,
                    status=SUBMISSION_UNKNOWN,
                    submitted=None,
                    reason="The SDK returned no boolean submission status.",
                    request_id=getattr(record, "request_id", None),
                )
            )
            return
        audit = getattr(getattr(record, "result", None), "audit", None)
        self._record(
            Outcome(
                span_id=span_id,
                status=SUBMITTED if submitted else NOT_SUBMITTED_LOCAL_ONLY,
                submitted=submitted,
                request_id=getattr(record, "request_id", None),
                latency_ms=getattr(record, "latency_ms", None),
                token_count=getattr(record, "token_count", None),
                model_name=getattr(record, "model_name", None) or model_name,
                model_source=model_source,
                measurement_version=getattr(audit, "measurement_version", None),
                prepared=None if submitted else getattr(record, "prepared", None),
                reason=None
                if submitted
                else "captured and prepared locally, nothing left the process; "
                "read `prepared` for the payload, `summary()` for a sentence",
            )
        )

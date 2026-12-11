"""The key-free path: capture and prepare, locally, and transmit nothing.

`LocalTrace` mirrors the part of `neomundi.Trace` the instrumentation uses --
`__enter__`, `record()`, `latency_ms`, `close()` -- so the instrumentation has
one code path, whether or not a client exists.

🔴 **It captures and prepares. It does not measure.** A local record carries
`submitted=False`, `request_id=None` and `result=None`: no server issued an
identifier, and no measurement exists. There is no score, no threshold and no
verdict in this module, and there must never be one.

⚠ **Lengths, never text.** The prepared payload reports the length of the
prompt and of the response, and the metadata by key only. A developer prints
it to see what he would hand over; it must not be a place a prompt leaks from.
That is the SDK's own rule for `TraceRecord`, applied here for the same reason.
"""

from __future__ import annotations

import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any

__all__ = ["LocalRecord", "LocalTrace", "prepared_payload"]


def prepared_payload(
    *,
    token_count: int | None,
    latency_ms: float | None,
    model_name: str | None,
    prompt: str | None,
    response: str | None,
    mode: str | None,
    source_type: str | None,
    rag_context: Sequence[str] | None,
    metadata: Mapping[str, Any] | None,
) -> Mapping[str, Any]:
    """What **would** be submitted, as a read-only mapping. Lengths, never text."""
    return MappingProxyType(
        {
            "token_count": token_count,
            "latency_ms": latency_ms,
            "model_name": model_name,
            "prompt_length": len(prompt) if prompt is not None else None,
            "response_length": len(response) if response is not None else None,
            "mode": mode,
            "source_type": source_type,
            "rag_context_count": len(rag_context) if rag_context is not None else None,
            "metadata_keys": tuple(sorted(metadata or {})),
        }
    )


@dataclass(frozen=True)
class LocalRecord:
    """The shape of a `neomundi.TraceRecord`, with nothing a server produced."""

    latency_ms: float | None
    token_count: int | None
    model_name: str | None
    prepared: Mapping[str, Any]
    submitted: bool = False
    request_id: None = None
    result: None = None


@dataclass
class LocalTrace:
    """A `neomundi.Trace` that never opens a socket.

    The clock is `time.perf_counter`: `time.monotonic` has a 15.625 ms
    resolution on Windows, which makes a short call read as zero.
    """

    model_name: str | None = None
    mode: str | None = None
    source_type: str | None = None
    rag_context: Sequence[str] | None = None
    metadata: Mapping[str, Any] | None = None
    client_trace_id: str | None = None

    _debut: float | None = field(default=None, init=False, repr=False)
    _fin: float | None = field(default=None, init=False, repr=False)
    _token_count: int | None = field(default=None, init=False, repr=False)
    _prompt: str | None = field(default=None, init=False, repr=False)
    _response: str | None = field(default=None, init=False, repr=False)

    def __enter__(self) -> LocalTrace:
        self._debut = time.perf_counter()
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        if self._fin is None:
            self._fin = time.perf_counter()
        return False  # never swallow the host's exception

    @property
    def latency_ms(self) -> float | None:
        if self._debut is None:
            return None
        fin = self._fin if self._fin is not None else time.perf_counter()
        return (fin - self._debut) * 1000.0

    def record(
        self,
        *,
        prompt: str | None = None,
        response: str | None = None,
        token_count: int | None = None,
        model_name: str | None = None,
    ) -> LocalTrace:
        """Keep what the caller declares. Nothing is derived or invented."""
        if prompt is not None:
            self._prompt = prompt
        if response is not None:
            self._response = response
        if token_count is not None:
            self._token_count = token_count
        if model_name is not None:
            self.model_name = model_name
        return self

    def close(self) -> LocalRecord:
        if self._fin is None:
            self._fin = time.perf_counter()
        return LocalRecord(
            latency_ms=self.latency_ms,
            token_count=self._token_count,
            model_name=self.model_name,
            prepared=prepared_payload(
                token_count=self._token_count,
                latency_ms=self.latency_ms,
                model_name=self.model_name,
                prompt=self._prompt,
                response=self._response,
                mode=self.mode,
                source_type=self.source_type,
                rag_context=self.rag_context,
                metadata=self.metadata,
            ),
        )

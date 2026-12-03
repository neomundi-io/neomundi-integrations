"""The key-free path: capture and prepare, locally, and transmit nothing.

🔴 **Why this module exists.** Until it did, `NeoMundiCallbackHandler` refused
to be built without credentials -- `submit=False` included:

```
NeoMundiCallbackHandler(submit=False)
ValueError: Pass either an existing client, or both api_key and base_url.
```

⚠ And the published README said the opposite: *"Wire it up for free first.
`submit=False` measures latency locally and opens no socket"*, with a
`client_or_credentials` placeholder that hid the requirement. 🔴 **We promised
free and required a key** -- measured on `langchain-neomundi` 0.2.1 from PyPI,
in a clean environment, on 2026-12-03. Five sibling connectors
(`litellm`, `mlflow`, `otel`, `openai-agents`, `agent-framework`) already
accepted `submit=False` with no key at all, and their error message even
taught the way out. This one did not.

## 🔴 What this is NOT, and the line is the whole point

`LocalTrace` **captures and prepares**. It does **not** measure.

| | |
|---|---|
| 🟢 what it gives you | the fields your call produced, and the payload that **would** be submitted |
| 🔴 what it never gives you | a NeoMundi measurement, a score, a signal, a verdict |
| 🔴 what it never computes | anything resembling a score. There is no threshold, no judgement, no local engine here, and there must never be |

⚠ **A locally captured record is not a NeoMundi measurement.** `submitted` is
`False`, `request_id` is `None` because no server issued one, and
`measurement_version` is `None` because nothing was measured. Reading those
three fields is how a caller tells the two apart, and they are deliberately
impossible to confuse.

🟢 **And the API is not a transport.** What activation adds is the measurement
itself -- the signals, their signed audit, and the `request_id` that makes a
result re-readable. This module exists so a developer can see *what he is
about to hand over* before he hands it over, not so he can do without.

## The surface it mirrors

`neomundi.Trace`, and only what the handler actually uses: `record()`,
`latency_ms`, `close()`, plus the context-manager pair. 🟢 **Mirroring rather
than inventing** keeps one code path in the handler: it does not learn a second
way of working.
"""

from __future__ import annotations

import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any

__all__ = ["LocalTrace", "LocalRecord", "prepared_payload"]


def prepared_payload(
    *,
    token_count: int | None,
    latency_ms: float | None,
    model_name: str | None,
    prompt: str | None,
    response: str | None,
    mode: str | None,
    source_type: str | None,
    rag_context: Any,
    metadata: Mapping[str, Any] | None,
) -> Mapping[str, Any]:
    """What **would** be submitted, as a read-only mapping.

    🔴 **Lengths, never text.** The SDK's own rule, applied here for the same
    reason: a prepared payload a developer prints must not be a place a prompt
    leaks from. ⚠ Metadata is reported by **key**, never by value.
    """
    contexte = rag_context if isinstance(rag_context, (list, tuple)) else None
    paye = {
        "token_count": token_count,
        "latency_ms": latency_ms,
        "model_name": model_name,
        "prompt_length": len(prompt) if prompt is not None else None,
        "response_length": len(response) if response is not None else None,
        "mode": mode,
        "source_type": source_type,
        "rag_context_count": len(contexte) if contexte is not None else None,
        "metadata_keys": tuple(sorted(metadata or {})),
    }
    return MappingProxyType(paye)


@dataclass(frozen=True)
class LocalRecord:
    """What `LocalTrace.close()` hands back. The shape of a `TraceRecord`.

    🔴 `submitted` is always `False`, `request_id` always `None`. Nothing was
    sent, so there is nothing to correlate and no measurement to version.
    """

    latency_ms: float | None
    token_count: int | None
    model_name: str | None
    prepared: Mapping[str, Any]
    submitted: bool = False
    request_id: None = None
    #: 🔴 Always `None`: a measurement is what the API produces, and none was
    #: produced. The field exists so the handler reads one shape, not two.
    result: None = None


@dataclass
class LocalTrace:
    """A `neomundi.Trace` that never opens a socket.

    ⚠ The clock is `time.perf_counter`, the same family the integration's own
    latency test bounds itself with -- `time.monotonic` has a 15.625 ms
    resolution on Windows and made a correct result fail once.
    """

    model_name: str | None = None
    mode: str | None = None
    source_type: str | None = None
    rag_context: Any = None
    metadata: Mapping[str, Any] | None = None
    client_trace_id: str | None = None

    _debut: float | None = field(default=None, init=False, repr=False)
    _fin: float | None = field(default=None, init=False, repr=False)
    _token_count: int | None = field(default=None, init=False, repr=False)
    _prompt: str | None = field(default=None, init=False, repr=False)
    _response: str | None = field(default=None, init=False, repr=False)

    # ------------------------------------------------------ context manager

    def __enter__(self) -> LocalTrace:
        self._debut = time.perf_counter()
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        if self._fin is None:
            self._fin = time.perf_counter()
        return False  # 🔴 never swallow the host's exception

    # ------------------------------------------------------------- surface

    @property
    def latency_ms(self) -> float | None:
        """Observed, or `None`. 🔴 Never assumed, never clamped."""
        if self._debut is None:
            return None
        fin = self._fin if self._fin is not None else time.perf_counter()
        valeur = (fin - self._debut) * 1000.0
        return valeur if valeur >= 0 else None

    def record(
        self,
        *,
        prompt: str | None = None,
        response: str | None = None,
        token_count: int | None = None,
        model_name: str | None = None,
    ) -> None:
        """Keep what the caller declares. 🔴 Nothing is derived or invented."""
        if token_count is not None:
            self._token_count = token_count
        if prompt is not None:
            self._prompt = prompt
        if response is not None:
            self._response = response
        if model_name is not None:
            self.model_name = model_name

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

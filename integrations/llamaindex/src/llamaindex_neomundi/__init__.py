"""NeoMundi integration for LlamaIndex.

Measure the LLM calls of a LlamaIndex application with the NeoMundi
measurement API, by attaching one instrumentation to LlamaIndex's dispatcher:

    from llamaindex_neomundi import NeoMundiInstrumentation

    neomundi = NeoMundiInstrumentation(api_key="ct_...", base_url="https://api.neomundi.io")
    neomundi.instrument()
    answer = index.as_query_engine().query("...")
    print(neomundi.last_outcome.request_id)

Built with no client at all, it captures and prepares locally, needs no key
and opens no socket.

This package **transports** measurements. It does not interpret them: no
threshold, no verdict, no "safe" label. Read `LIMITATIONS.md` before drawing
a conclusion from any score.
"""

from __future__ import annotations

__version__ = "0.1.1"

#: What this package was built and verified against. `measurement_version`
#: is not restated: the SDK owns it (`neomundi.API_CONTRACT`).
INTEGRATION_CONTRACT = {
    "neomundi_min": "2.2.0",
    "llama_index_core_min": "0.12.0",
    "verified_against": {
        "neomundi": "2.2.0",
        "llama_index_core": "0.14.26",
        "python": ("3.11", "3.12", "3.13"),
    },
    "route": "POST /v1/govern",
    "billed": True,
}

from .instrumentation import (  # noqa: E402 - contract first, by design
    NOT_SUBMITTED_APPLICATION_ERROR,
    NOT_SUBMITTED_INTERNAL_ERROR,
    NOT_SUBMITTED_LOCAL_ONLY,
    NOT_SUBMITTED_NO_TOKEN_COUNT,
    NOT_SUBMITTED_TRANSPORT_ERROR,
    OUTCOMES,
    SKIPPED_SAMPLING,
    SUBMISSION_UNKNOWN,
    SUBMITTED,
    NeoMundiInstrumentation,
    Outcome,
)

__all__ = [
    "__version__",
    "INTEGRATION_CONTRACT",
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

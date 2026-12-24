"""Data shapes read from OpenGateLLM's own `usage` table.

Column names and types were first mirrored from
api/infrastructure/postgres/models.py in etalab-ia/OpenGateLLM (read
2026-12-24), then CORRECTED against the real `\\d usage` output of a
running instance the same day (see docs/ARCHITECTURE_DECISION.md §2,
"corrected against the live schema"): `id` is a plain auto-increment
`integer` (not a string/UUID -- only `request_id` is), as are
`user_id`/`key_id`/`router_id`/`provider_id`; `completion_tokens` is
`double precision` while `prompt_tokens`/`total_tokens` stay `integer`
(an inconsistency in OpenGateLLM's own schema, not a choice made here);
`latency`/`ttft` are both `integer` milliseconds. This module declares no
behaviour of its own -- re-trusting any of this without re-running `\\d
usage` against the version actually deployed is exactly the kind of
silent drift this connector exists to avoid.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class UsageRow:
    """One row of OpenGateLLM's `usage` table -- one completed request.

    `prompt_tokens`/`completion_tokens`/`total_tokens` are None, not zero,
    when the upstream provider reported no usage: this connector must
    never turn that absence into an estimate (see refusals in
    INTEGRATION.yaml).
    """

    id: int
    created: datetime
    user_id: int | None
    key_id: int | None
    router_id: int | None
    provider_id: int | None
    router_name: str
    provider_model_name: str
    request_id: str
    endpoint: str
    latency: int
    ttft: int | None
    status: int
    prompt_tokens: int | None
    completion_tokens: float | None
    total_tokens: int | None
    cost: float | None
    kwh: float | None
    kgco2eq: float | None

    @property
    def has_token_usage(self) -> bool:
        """True only if the provider actually reported a token count."""
        return self.total_tokens is not None

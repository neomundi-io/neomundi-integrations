from __future__ import annotations

from datetime import datetime

import pytest

from opengatellm_neomundi.models import UsageRow


def make_row(**overrides) -> UsageRow:
    defaults = dict(
        id=1,
        created=datetime(2026, 12, 24, 10, 0, 0),
        user_id=1,
        key_id=1,
        router_id=1,
        provider_id=1,
        router_name="my-router",
        provider_model_name="albert-large",
        request_id="req-1",
        endpoint="/v1/chat/completions",
        latency=842,  # milliseconds -- confirmed unit, see docs/ARCHITECTURE_DECISION.md #2
        ttft=120,
        status=200,
        prompt_tokens=100,
        completion_tokens=28,
        total_tokens=128,
        cost=0.0031,
        kwh=0.0001,
        kgco2eq=0.00004,
    )
    defaults.update(overrides)
    return UsageRow(**defaults)


@pytest.fixture
def row_factory():
    return make_row

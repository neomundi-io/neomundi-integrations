"""Offline doubles. No key, no socket, no cost.

The ``neomundi`` client is the only thing faked wholesale: it is the one
component whose real behaviour is a billed HTTP call. Everything else in
these tests is the real thing -- real PydanticAI models, real
``ModelResponse`` objects, the real ``WrapperModel`` base class.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any

# 🔴 Set before pydantic_ai is imported anywhere. On 2.85.0 the library
# prints a startup banner and **checks for updates over the network once
# a day**. Criterion 6 says the suite runs offline with no key and no
# cost; a daily HTTP call out of a test run breaks that, silently, on
# whichever machine happens to be the first of the day.
os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
os.environ.setdefault("PYDANTIC_AI_NO_VERSION_CHECK", "1")

import pytest  # noqa: E402
from neomundi import NeoMundiError  # noqa: E402


@dataclass
class FakeAudit:
    measurement_version: str = "3.8.0"


@dataclass
class FakeResult:
    request_id: str
    audit: FakeAudit = field(default_factory=FakeAudit)


class FakeClient:
    """Records calls to ``govern`` and answers with a canned result."""

    def __init__(
        self,
        *,
        raises: BaseException | None = None,
        measurement_version: str = "3.8.0",
    ) -> None:
        self.calls: list[dict[str, Any]] = []
        self.raises = raises
        self.measurement_version = measurement_version
        self.closed = False

    def govern(self, **kwargs: Any) -> FakeResult:
        self.calls.append(kwargs)
        if self.raises is not None:
            raise self.raises
        return FakeResult(
            request_id=f"req-{len(self.calls):04d}",
            audit=FakeAudit(self.measurement_version),
        )

    def close(self) -> None:
        self.closed = True


@pytest.fixture
def fake_client() -> FakeClient:
    return FakeClient()


@pytest.fixture
def transport_error_client() -> FakeClient:
    return FakeClient(raises=NeoMundiError("unreachable"))

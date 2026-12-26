"""Five minutes, no key, no cost, no model, no NeMo Guardrails installed.

Replays three REAL NeMo Guardrails logs -- captured 2026-12-26 from
nemoguardrails 0.25.0 driving a local Ollama -- through the connector, and
prints what it would hand over for each.

    python examples/01_five_minutes_no_key.py

Read the middle line twice: a turn a rail blocked has nothing to measure,
and the connector says so instead of inventing a measurement.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from nemo_guardrails_neomundi import NeMoGuardrailsRecorder

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
CASES = ("clean_passed", "injected_blocked", "injected_passed")


class _Shim:
    """Attribute access over the recorded JSON -- exactly how `extract` reads."""

    def __init__(self, data: Any) -> None:
        self._data = data

    def __getattr__(self, name: str) -> Any:
        if not isinstance(self._data, dict) or name not in self._data:
            raise AttributeError(name)
        return _wrap(self._data[name])


def _wrap(value: Any) -> Any:
    if isinstance(value, dict):
        return _Shim(value)
    if isinstance(value, list):
        return [_wrap(item) for item in value]
    return value


class _Response:
    def __init__(self, payload: dict[str, Any]) -> None:
        self.response = payload["response"]
        self.log = _wrap(payload["log"])


def main() -> int:
    recorder = NeMoGuardrailsRecorder(submit=False)  # no key, no socket, no cost

    for case in CASES:
        payload = json.loads((FIXTURES / f"{case}.json").read_text(encoding="utf-8"))
        outcome = recorder.record(_Response(payload))
        p = outcome.prepared
        print(
            f"{case:17s} {outcome.status:25s} {outcome.reason:33s} "
            f"tokens={str(p.get('token_count')):5s} "
            f"latency_ms={str(_round(p.get('latency_ms'))):7s} "
            f"rails_cost={p.get('rail_token_count')}"
        )

    print()
    print(recorder.summary())
    print()
    print("Nothing was submitted and nothing was billed: submit=False.")
    return 0


def _round(value: Any) -> Any:
    return None if value is None else int(value)


if __name__ == "__main__":
    raise SystemExit(main())

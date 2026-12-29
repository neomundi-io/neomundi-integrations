"""Measure the model calls a FinRobot V2 workflow makes.

```python
from finrobot_neomundi import FinRobotRecorder, measured_settings

recorder = FinRobotRecorder(api_key=..., run_id="fin-001")
with recorder.step("qa:FIN-001"):
    answer = await run_qa(data_layer, measured_settings(settings, recorder), "FINCO", q)

print(recorder.last_outcome.status, recorder.last_outcome.request_id)
```

Start with ``submit=False``: it needs no key, opens no socket and bills
nothing, and it tells you which of your workflow's calls *could* be
measured.
"""

from __future__ import annotations

from .model import MeasuredModel, provider_token_count, response_text
from .outcomes import (
    NOT_SUBMITTED_APPLICATION_ERROR,
    NOT_SUBMITTED_INTERNAL_ERROR,
    NOT_SUBMITTED_LOCAL_MODEL,
    NOT_SUBMITTED_LOCAL_ONLY,
    NOT_SUBMITTED_STREAMED,
    NOT_SUBMITTED_TRANSPORT_ERROR,
    NOT_SUBMITTED_UNVERIFIED_TOKEN_COUNT,
    OUTCOMES,
    SKIPPED_SAMPLING,
    SUBMITTED,
    TOKENS_PROVIDER_USAGE,
    Outcome,
)
from .recorder import DEFAULT_BASE_URL, LOCAL_MODEL_CLASSES, FinRobotRecorder
from .settings import MeasuredSettings, measured_settings
from .version import __version__

__all__ = [
    "FinRobotRecorder",
    "MeasuredModel",
    "MeasuredSettings",
    "measured_settings",
    "Outcome",
    "OUTCOMES",
    "SUBMITTED",
    "SKIPPED_SAMPLING",
    "NOT_SUBMITTED_LOCAL_ONLY",
    "NOT_SUBMITTED_UNVERIFIED_TOKEN_COUNT",
    "NOT_SUBMITTED_LOCAL_MODEL",
    "NOT_SUBMITTED_STREAMED",
    "NOT_SUBMITTED_APPLICATION_ERROR",
    "NOT_SUBMITTED_TRANSPORT_ERROR",
    "NOT_SUBMITTED_INTERNAL_ERROR",
    "TOKENS_PROVIDER_USAGE",
    "LOCAL_MODEL_CLASSES",
    "DEFAULT_BASE_URL",
    "provider_token_count",
    "response_text",
    "__version__",
]

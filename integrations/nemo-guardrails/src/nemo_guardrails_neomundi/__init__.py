"""NeoMundi measurement connector for NVIDIA NeMo Guardrails.

Read-only, after the fact: it reads the ``GenerationLog`` a guarded turn
already produced and turns the application's own generation into at most
one NeoMundi observation. It never calls NeMo Guardrails, never changes a
rails configuration and never participates in the request path.

    from nemoguardrails import LLMRails, RailsConfig
    from nemo_guardrails_neomundi import NeMoGuardrailsRecorder, RECOMMENDED_LOG_OPTIONS

    rails = LLMRails(RailsConfig.from_path("./config"))
    recorder = NeMoGuardrailsRecorder(submit=False)   # no key, no socket

    response = rails.generate(
        messages=[{"role": "user", "content": question}],
        options=RECOMMENDED_LOG_OPTIONS,
    )
    print(recorder.record(response).prepared)
"""

from nemo_guardrails_neomundi.extract import extract
from nemo_guardrails_neomundi.models import (
    APPLICATION_TASKS,
    GuardedInteraction,
    Outcome,
    RailVerdict,
)
from nemo_guardrails_neomundi.recorder import (
    RECOMMENDED_LOG_OPTIONS,
    NeMoGuardrailsRecorder,
)
from nemo_guardrails_neomundi.version import __version__

__all__ = [
    "APPLICATION_TASKS",
    "RECOMMENDED_LOG_OPTIONS",
    "GuardedInteraction",
    "NeMoGuardrailsRecorder",
    "Outcome",
    "RailVerdict",
    "__version__",
    "extract",
]

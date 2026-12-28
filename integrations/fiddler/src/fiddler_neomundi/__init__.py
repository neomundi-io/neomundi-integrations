"""Fiddler x NeoMundi -- Fiddler as a source of observations, read after the fact.

What this package does, in one sentence: it reads the spans a Fiddler
application has **already stored**, over Fiddler's own REST API v3, measures
the model interactions among them with the NeoMundi API, and -- optionally --
writes the result back onto the same Fiddler span as Fiddler scores.

🔴 **Nothing in the observed application changes.** No instrumentation is
added, no span is re-emitted, no agent is redeployed, no SDK is installed
beside the host's. The connector is a reader of telemetry that already
exists, which is the only route that works for an application already in
production.

🔴 **This is NOT the other direction, and the other direction already
exists.** Carrying a NeoMundi ``request_id`` into Fiddler *at emission time*,
by fanning an OTLP exporter out to Fiddler's ``/v1/traces``, is covered by
``otel-neomundi`` -- see ``integrations/otel/examples/03_fiddler_recipe.py``
and the ``fiddler`` compatibility it is registered under. That route needs
the application instrumented; this one needs nothing but a read key. Pick by
which of those two you have, and read ``VALUE.md`` for the comparison.

Three objects, and that is the whole surface:

* :class:`FiddlerSpanReader` -- ``POST /v3/spans/query``, paged and bounded
* :class:`FiddlerMeasurementPipeline` -- span -> measurable interaction ->
  NeoMundi observation, with an explicit outcome for every span
* :class:`FiddlerScoreWriter` -- ``POST /v3/scores/bulk``, ``source: code``,
  with the server's withholding rule enforced

See ``README.md`` to start, ``LIMITATIONS.md`` for what this structurally
cannot do, and ``docs/ARCHITECTURE_DECISION.md`` for why a token count read
from a stored span attribute is submitted here and refused by
``otel-neomundi``.
"""

from __future__ import annotations

from fiddler_neomundi.extract import (
    TOKEN_SOURCE_SUM,
    TOKEN_SOURCE_TOTAL,
    MeasurableInteraction,
    Refusal,
    describe,
    extract,
    system_prompt,
)
from fiddler_neomundi.measure import (
    FiddlerMeasurementPipeline,
    MeasureOutcome,
    RunSummary,
)
from fiddler_neomundi.models import (
    SPAN_TYPES,
    EvaluatorScore,
    FiddlerSpan,
)
from fiddler_neomundi.reader import (
    MAX_PAGE_SIZE,
    SCORES_BULK_PATH,
    SPANS_QUERY_PATH,
    FiddlerSpanReader,
    ReadOutcome,
    span_type_filter,
)
from fiddler_neomundi.scores import (
    ANNOTATOR_ID,
    SCORE_PREFIX,
    SUMMARY_SCORE,
    FiddlerScoreWriter,
    PlannedScore,
    WriteOutcome,
    plan_scores,
)

__version__ = "0.1.0"

__all__ = [
    "ANNOTATOR_ID",
    "EvaluatorScore",
    "FiddlerMeasurementPipeline",
    "FiddlerScoreWriter",
    "FiddlerSpan",
    "FiddlerSpanReader",
    "MAX_PAGE_SIZE",
    "MeasurableInteraction",
    "MeasureOutcome",
    "PlannedScore",
    "ReadOutcome",
    "Refusal",
    "RunSummary",
    "SCORES_BULK_PATH",
    "SCORE_PREFIX",
    "SPANS_QUERY_PATH",
    "SPAN_TYPES",
    "SUMMARY_SCORE",
    "TOKEN_SOURCE_SUM",
    "TOKEN_SOURCE_TOTAL",
    "WriteOutcome",
    "describe",
    "extract",
    "plan_scores",
    "span_type_filter",
    "system_prompt",
    "__version__",
]

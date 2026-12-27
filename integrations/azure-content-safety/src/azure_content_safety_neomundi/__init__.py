"""NeoMundi measurement connector for Microsoft Azure AI Content Safety.

Read-only, after the fact: it reads the `AnalyzeTextResult` an analysis
already produced and turns the interaction that was analysed into at most
one NeoMundi observation. It never calls Content Safety and never imports
its SDK.

    from azure_content_safety_neomundi import (
        FOUR_LEVELS, ContentSafetyRecorder, read_analysis,
    )

    analysis = read_analysis(result, scale=FOUR_LEVELS, text=answer)
    recorder = ContentSafetyRecorder(submit=False)   # no key, no socket
    print(recorder.record(analysis).prepared)

🔴 An Azure severity is an integer whose meaning depends on a request
parameter the response does NOT echo: 0/2/4/6 under FourSeverityLevels,
0 to 7 under EightSeverityLevels. A stored severity without its scale is
uninterpretable, so this connector carries the scale in every payload and
refuses to name a band when the caller did not declare one.
"""

from azure_content_safety_neomundi.models import (
    CATEGORIES,
    EIGHT_LEVELS,
    FOUR_LEVEL_BANDS,
    FOUR_LEVELS,
    SCALE_VALUES,
    AnalysisResult,
    BlocklistHit,
    CategoryResult,
    Outcome,
)
from azure_content_safety_neomundi.read import read_analysis
from azure_content_safety_neomundi.recorder import ContentSafetyRecorder
from azure_content_safety_neomundi.version import __version__

__all__ = [
    "CATEGORIES",
    "EIGHT_LEVELS",
    "FOUR_LEVELS",
    "FOUR_LEVEL_BANDS",
    "SCALE_VALUES",
    "AnalysisResult",
    "BlocklistHit",
    "CategoryResult",
    "ContentSafetyRecorder",
    "Outcome",
    "__version__",
    "read_analysis",
]

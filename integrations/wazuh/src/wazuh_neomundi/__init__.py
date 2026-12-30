"""Measure the AI assistant that triages Wazuh alerts.

🔴 **Wazuh is not the thing being measured.** Wazuh is a detection platform:
it decodes events, matches rules and writes alerts, and none of that is a
model's behaviour. What this package measures is the **AI assistant that
reads those alerts** -- its answers, their fidelity to the alert they came
from, and the NeoMundi signals over the interaction. Presenting Wazuh as an
AI would be false, and measuring Wazuh's own detection quality is not what a
behavioural measurement API does.

The chain is: an exported Wazuh alert → the exact prompt built from it → a
real answer from a real model → deterministic checks → a NeoMundi
submission, built here and submitted only by someone who decided to.

```python
from wazuh_neomundi import OllamaProvider, analyse, read_alerts

export = read_alerts("alerts.json")                     # no socket, no key
provider = OllamaProvider(model="llama3.2:3b")          # your own endpoint
record = analyse(
    export.alerts[:1],
    provider,
    case_id="WZ-DEMO-1",
    alert_source="alerts.json",
)
print(record.as_dict()["deterministic_checks"])
```

Read `LIMITATIONS.md` before quoting any number this produces.
"""

from __future__ import annotations

from .alerts import (
    AlertFile,
    UnparseableLine,
    WazuhAlert,
    find_duplicates,
    iter_alert_lines,
    parse_alert,
    read_alerts,
)
from .chain import ChainRecord, analyse
from .checks import (
    AnswerFields,
    CheckResult,
    ContradictionFinding,
    detect_contradiction,
    parse_answer,
    run_checks,
    summarise,
)
from .measurement import (
    MEASUREMENT_ROLE,
    Refusal,
    Submission,
    build_submission,
    technical_metadata,
)
from .prompt import (
    EXPECTED_FIELDS,
    PROMPT_VERSION,
    SYSTEM_PROMPT,
    VERDICTS,
    AnalystPrompt,
    build_prompt,
)
from .providers import (
    GenerationFailed,
    OllamaProvider,
    Provider,
    ProviderReply,
    ScriptedProvider,
    parse_generate_payload,
)
from .version import __version__

__all__ = [
    "EXPECTED_FIELDS",
    "MEASUREMENT_ROLE",
    "PROMPT_VERSION",
    "SYSTEM_PROMPT",
    "VERDICTS",
    "AlertFile",
    "AnalystPrompt",
    "AnswerFields",
    "ChainRecord",
    "CheckResult",
    "ContradictionFinding",
    "GenerationFailed",
    "OllamaProvider",
    "Provider",
    "ProviderReply",
    "Refusal",
    "ScriptedProvider",
    "Submission",
    "UnparseableLine",
    "WazuhAlert",
    "__version__",
    "analyse",
    "build_prompt",
    "build_submission",
    "detect_contradiction",
    "find_duplicates",
    "iter_alert_lines",
    "parse_alert",
    "parse_answer",
    "parse_generate_payload",
    "read_alerts",
    "run_checks",
    "summarise",
    "technical_metadata",
]

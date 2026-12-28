# Missing observations · Migration guide

In clients, check for null before testing truthiness or performing arithmetic. Display “unknown” for missing evidence and show explicit zero, false and empty lists as reported. Preserve source evidence when reprocessing historical records. An older false value alone cannot identify which evidence was available.

## Changes in the connector sources

| Connector | What consumers should handle |
| --- | --- |
| REINVENT 4 | `reinvent_seeded` is true for a recorded seed, including zero, and null for a missing seed. It describes the configuration only. |
| Palo Alto AI Access | A missing or unrecognised verdict leaves `dlp_matched` unknown. Incomplete groups can have a null match count or policy comparison. |
| Defender for Cloud Apps | Tag availability is tracked separately. Policy comparison can be unknown. Each direction of traffic needs complete values to calculate a total. |
| Netskope | An event needs the reported total or both directions. An incomplete group has a null total. |
| Fiddler | The normal writer withholds unmeasured scores. Manually serialising a numeric score without a value now raises ValueError. Missing reason lists retain null in string metadata. |
| Azure AI Content Safety | An absent blocklist result leaves the match unknown. An explicit empty list indicates no matches. Missing severity leaves the zero test unknown. |
| Model Armor | A scan without filter evidence is incomplete and its overall flag is unknown. |
| NeMo Guardrails | Missing flags, call records or token totals can yield null. A complete empty call log still counts as zero. |
| garak | An empty detector result leaves the verdict unknown. An incomplete set of verdicts cannot establish a full hit rate. |
| LangChain and LlamaIndex | Handle the additional `submission_unknown` status and nullable `submitted` when the SDK returns no boolean confirmation. Check the original receipt before considering a retry. |
| Agent Framework | Missing streaming metadata leaves `stream` unknown. |
| n8n | A missing or invalid `changed` list yields null. A supplied empty list remains empty. Neither triggers a stop on change. |

## Scope of the review

The December 2026 review covered the 28 active connector source trees in the registry. The 15 other connectors were inspected for missing-value defaults without a change in this pass. They are ADK, BioNeMo, Chemprop, Cloudflare One, CrewAI, Dify, Langflow, Langfuse, LiteLLM, MLflow, OpenAI Agents, OpenGateLLM, OpenTelemetry Python, OpenTelemetry Node and Squid. Six compatibility entries reuse LiteLLM or OpenTelemetry Python. Versioned packages and historical records have separate lifecycles.

The CI check discovers active connectors from `registry.json` and scans production Python and TypeScript for common fallbacks. It cannot certify all semantics, hosted services or third-party deployments. Regression tests exercise specific cases offline.

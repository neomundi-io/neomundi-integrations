# What does NeoMundi add to each connector?

[Français](CONNECTOR_VALUE_FR.md) · [Technical catalogue](CATALOG.md)

A workflow can use a measurement to trigger review. A trace can link a model call to its measurement. A validation record can point to the observation behind a control.

## The 13 connectors

The execution records establish the documented behaviour of each connector. The comparison column describes the test to run or the published result. The n8n and LlamaIndex comparisons are reproducible.

| Tool on its own | What NeoMundi adds | Comparison | Available evidence |
| --- | --- | --- | --- |
| **CrewAI** orchestrates tasks and agents. | A GenAI span in the application's OpenTelemetry pipeline and a measurement of the task's model call. | Replay a crew and check that each call links to its task and an exported measurement. | [Connector run](integrations/crewai/evidence/e2_qualification_20261211T172149Z.json) |
| **Dify** runs LLM blocks and visual branches. | Measurement variables that can drive a review branch in the workflow. | Replay the same replies with the current Dify rule, then with the review branch. Count added detections and false alerts. | [Connector run](integrations/dify/evidence/e2_qualification_20261211T123917Z.json) |
| **Google ADK** traces agent turns and tools. | A trace link between the measurement ID, the model turn and the tool result it consumed. | Check whether a reply contradicting a tool result can be located and examined using the measurement and trace. | [Connector run](integrations/adk/evidence/e2_qualification_20261130T113205Z.json) |
| **LangChain** runs chains and agents. | One callback adds behavioural measurements to instrumented calls. | Replay two prompt versions and compare the regressions found with existing checks and with the added signals. | [Connector run](integrations/langchain/evidence/real_execution_20261125T234924Z.json) |
| **LangFlow** assembles and runs visual flows. | The measurement ID, status and stability score return to the flow alongside the reply. | Replay a labelled set with and without a signal-based review branch and compare where the cases are routed. | [Connector run](integrations/langflow/evidence/e2_qualification_20261211T135744Z.json) |
| **Langfuse** shows traces, cost, latency and configured scores. | Measured signals on the same trace, with a link to the NeoMundi record. | Inject a reply defect at similar latency and cost. Compare what an operator finds using existing scores and with the added signals. | [Langfuse readback](integrations/langfuse/evidence/langfuse_readback_20261126.json) |
| **LiteLLM** routes requests across providers. | A single attachment point measures eligible gateway calls and preserves provider-reported usage. | Replay a corpus over two routes and compare measurement coverage, available signals and reasons for gaps by provider. | [Connector run](integrations/litellm/evidence/e2_qualification_20261126T094917Z.json) |
| **LlamaIndex** retrieves passages and synthesises answers. | Measurements receive retrieved passages as context for the associated call. | On eight synthetic replies, citation checks found 1 of 5 errors. With NeoMundi, the workflow found all 5 without a false alert on three correct replies in either run. | [Reproducible REST comparison (French)](comparisons/llamaindex-support/README.md) · [Connector run](integrations/llamaindex/evidence/e2_qualification_20261211T170128Z.json) |
| **Microsoft Agent Framework** orchestrates agent calls and tools. | Middleware measures eligible calls and records missing provider usage. | Replay calls with and without provider usage. Check which yield a retrievable measurement and which report a reason for its absence. | [Connector run](integrations/agent-framework/evidence/e2_qualification_20261127T140858Z.json) |
| **MLflow** compares runs and traces. | A measurement ID and version on the trace of the run being compared. | Compare two runs of a fixed evaluation set. Check whether a reviewer can retrieve the measurement and version for each flagged call. | [Connector run](integrations/mlflow/evidence/e2_qualification_20261126T165539Z.json) |
| **n8n** reconciles booking receipts with the ledger in the pilot. | An additional review alert for the customer reply when the measurement exceeds the fixed threshold. | On ten synthetic cases, the receipt rule detected 3 of 7 anomalies. With NeoMundi it detected all 7, with one false alert, in both runs. | [Reproducible REST comparison](https://github.com/neomundi-io/neomundi-use-cases/blob/main/evidence/n8n-neomundi-reservations/README.md) · [Dedicated node evidence](integrations/n8n/evidence/e2_qualification_20261201T203138Z.json) |
| **OpenAI Agents SDK** traces model calls and tool use. | Measurements identify the agent and tools requested, including the model turn that resumes after a tool result. | Insert a defect before or after a tool call. Check whether the measurement and trace identify the turn to review. | [Connector run](integrations/openai-agents/evidence/e2_qualification_20261126T140137Z.json) |
| **OpenTelemetry** exports spans and their duration. | A measurement ID joins a GenAI span to its NeoMundi observation. | Start with an exported span and test the join to the measurement, including a span for which no measurement is available. | [Connector run](integrations/otel/evidence/e2_qualification_20261126T210719Z.json) |

The n8n booking comparison uses an HTTP node and the REST API. The dedicated node has its own execution evidence.

## The 4 compatibilities that reuse existing connectors

These recipes have offline evidence. The final column describes the checks to run against the service.

| Tool | What NeoMundi adds | Recipe and service check |
| --- | --- | --- |
| **OVHcloud AI Endpoints** via LiteLLM | Measure OVHcloud and other instrumented providers from the same gateway. | [Recipe](CATALOG.md#ovhcloud-ai-endpoints-litellm). Run live OVHcloud calls and check coverage by route and response mode. |
| **Fiddler** via OpenTelemetry | Carry the measurement ID in the trace sent to Fiddler. | [Recipe](integrations/otel/examples/03_fiddler_recipe.py). Check that the account receives and displays the span and that its ID retrieves the measurement. |
| **ValidMind** via OpenTelemetry and the ValidMind SDK | Attach measurement references to the correct model validation record. | [Recipe](integrations/otel/examples/04_validmind_recipe.py). Check receipt and readback from the model record. |
| **Credo AI** via OpenTelemetry and the Credo AI SDK | Link measurement references and the record checksum to a control or model. | [Recipe](integrations/otel/examples/05_credoai_recipe.py). Check attachment to the intended object, evidence type and readback in the service. |

## Datadog

**The reproducible results linked from this page establish no detection gain over Datadog.** The documented integration path uses OpenTelemetry. The NeoMundi processor can write the measurement ID into the GenAI span sent by the exporter to the tracing backend. The open-source evidence covers the processor and measurement linkage. Readback from a Datadog account and any added detection benefit still need documented evidence. [OpenTelemetry documentation](integrations/otel/README.md) · [Execution evidence](integrations/otel/evidence/e2_qualification_20261126T210719Z.json)

To measure the gain, replay the same labelled interactions using the configured Datadog evaluators and thresholds, then enable NeoMundi measurement. Record any additional defects found, false alerts, coverage and overhead.

## Shared protocol

Freeze the corpus, replies, versions and existing tool configuration. Run the same scenario with and without the integration. For alerts, publish true positives, false alerts and missing measurements. For traces and records, publish join and readback rates, together with errors or missing references. Save the commands, both outputs and the observed limits.

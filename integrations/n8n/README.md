# NeoMundi for n8n

Check whether a model provider reported token usage for a call your workflow already made. Try it without an API key, then choose which calls to send to NeoMundi for measurement.

**[Current installation guide](https://github.com/neomundi-io/n8n-nodes-neomundi#install-on-self-hosted-n8n)** · [n8n-nodes-neomundi on npm](https://www.npmjs.com/package/n8n-nodes-neomundi)

This directory preserves the historical **0.1.1** release and its tests on self-hosted n8n 2.50.5. New releases come from the dedicated repository linked above. NeoMundi is a verified community node on n8n Cloud.

**NeoMundi Agentic Metrology.** Version 0.2.0, used in [Campaign 001](https://station.neomundi.org/agentic-mission-001.html?lang=en), builds a manifest of mission steps and receipts and compares runs of the same mission. [Connector 0.2.2 on npm](https://www.npmjs.com/package/n8n-nodes-neomundi/v/0.2.2) clarifies the refusal message when the provider reports zero completion tokens. Even with a positive total, the node cannot verify the count. [Try the workflow without an API key](https://github.com/neomundi-io/n8n-nodes-neomundi/blob/main/README.md#neomundi-agentic-metrology) and find the `classify` step that goes from 151 to 152 synthetic tokens. Integrators can then offer premium monitoring for real calls using a NeoMundi key and credit-based measurements.

## 1. Install on self-hosted n8n

1. As an instance owner or admin, open **Settings → Community nodes → Install**.
2. Enter `n8n-nodes-neomundi`, review the community code notice and select **Install**.
3. Open a workflow and search for **NeoMundi** in the node picker.

If you manage n8n from the command line, run the following in the community nodes directory of the account running n8n (usually `~/.n8n/nodes`), then restart n8n. The host supplies `n8n-workflow`.

```sh
npm install --legacy-peer-deps --ignore-scripts n8n-nodes-neomundi
```

[Installation in the editor](https://docs.n8n.io/integrations/community-nodes/installation/gui-install/) · [Manual installation](https://docs.n8n.io/integrations/community-nodes/installation/manual-install/)

## 2. Try it without an API key

### Import a workflow with 5 simulated tokens

Open [the example on GitHub](https://github.com/neomundi-io/n8n-nodes-neomundi/blob/main/examples/00_local_token_usage.json) and select **Download raw file**. In the n8n editor, choose **⋯ → Import from File**, select the JSON file and click **Execute workflow**. Open **NeoMundi** to see 2 input tokens plus 3 output tokens. **Submit** is off. This example runs offline and makes no model or NeoMundi API calls.

### Build a workflow with 17 simulated tokens

Start a workflow with **Manual Trigger → Edit Fields (Set) → NeoMundi**.
In **Edit Fields**, select **JSON Output** and paste this sample.

```json
{"usage":{"prompt_tokens":10,"completion_tokens":7,"total_tokens":17}}
```

In **NeoMundi**, choose **Measure Model Interaction**. Keep **Token Count Source** on **Automatic**, set **Latency (Ms)** to `125` and leave **Submit** off. Run the workflow.

| Input | Expected result |
| --- | --- |
| The sample above | `not_submitted_local_only` and `tokenCount: 17` |
| AI Agent returns only `output` and hides the model's usage | `not_submitted_no_token_count` |
| n8n provides only `tokenUsageEstimate` | `not_submitted_unverified_token_count` |

All three checks run locally. The node sends nothing and uses no NeoMundi credits. The sample values are synthetic. For a live workflow, connect **HTTP Request** with the provider's original `usage` block and supply the measured duration. A plain AI Agent reply cannot tell you the token count.

### Send a measurement

Create a **NeoMundi API** credential and enter your [NeoMundi key](https://controltower.neomundi.io/welcome). Check the destination before saving. The production API is `https://api.neomundi.io`. Leave **Provider API Key** empty for this operation. Testing the credential reads `GET /v1/govern/esi-config` without using an observation.

Enable **Submit** only for real data you intend to send. A submitted measurement uses credits. This operation does not issue a signed contract.

[Examples](https://github.com/neomundi-io/neomundi-integrations/tree/main/integrations/n8n/examples) · [Limitations](https://github.com/neomundi-io/neomundi-integrations/blob/main/integrations/n8n/LIMITATIONS.md) · [Enterprise demo](https://github.com/neomundi-io/neomundi-integrations/blob/main/integrations/n8n/DEMO.md) · [Pilot guide](https://github.com/neomundi-io/neomundi-use-cases/blob/main/evidence/n8n/README.md)

## 3. Use it

```
Start Timer (Code)  ->  Call the model  ->  NeoMundi
```

| Field | Value |
| --- | --- |
| Token Count Source | `Automatic` — reads the provider's usage off the item |
| Latency (Ms) | `{{ Date.now() - $('Start Timer').first().json.startedAt }}` |
| Submit | **off** to start |

🟢 **Start with Submit off.** It needs no credential, opens no socket and
bills nothing — and it still tells you, per call, whether the interaction
*could* be measured. That makes "how much of my workflow is measurable at
all?" a free question.

A ready workflow is in
[`examples/01_http_request_provider_usage.json`](https://github.com/neomundi-io/neomundi-integrations/blob/main/integrations/n8n/examples/01_http_request_provider_usage.json).

## 4. What you get back

Every item produces an outcome. A refusal is a normal result, named:

```json
{
  "status": "not_submitted_local_only",
  "submitted": false,
  "requestId": null,
  "reason": "submit is off: the interaction IS measurable and nothing was sent, so nothing was billed.",
  "tokenCount": 37,
  "tokenSource": "provider_published",
  "latencyMs": 7506,
  "modelName": "llama3.2:3b"
}
```

That block is a real output, copied from the end-to-end run of 2026-12-01.

### The refusals, by name

| status | what happened |
| --- | --- |
| `not_submitted_unverified_token_count` | n8n wrote `tokenUsageEstimate`: the provider published nothing |
| `not_submitted_no_token_count` | no usage block on the item at all |
| `not_submitted_invalid_token_count` | a usage block that is not a usable positive integer |
| `not_submitted_no_latency` | no latency wired; it is never estimated here |
| `not_submitted_local_only` | measurable, and Submit was off |
| `not_submitted_transport_error` | the measurement API could not be reached; your workflow is untouched |

🔴 **A refusal omits the token count rather than reporting zero.** Zero is
the most favourable value, and a measurement that was never taken must not
be readable as a measurement of zero.

### The signal — what the API said, handed to your workflow

On a submitted observation the outcome carries a `signal` block. **Four
levels, each under its own name, including the two that are empty** — an
empty named slot is a statement, an omission is not.

```json
{
  "status": "submitted",
  "submitted": true,
  "requestId": "req-…",
  "signal": {
    "measurement": {
      "status": "partial",
      "measuredSignals": ["semantic_risk", "factual_hallucination_score"],
      "unmeasuredSignals": { "coherence_score": "coherence_service_unavailable" },
      "stabilityScore": null
    },
    "governance": {
      "decision": "FLAG",
      "decisionBasis": "incomplete_measurement",
      "reasons": ["Measurement incomplete: required signal(s) not measured (coherence_score)."]
    },
    "advisory": null,
    "enforcement": { "applied": false, "by": null },
    "measurementContext": { "id": "arm-b-signal-feedback", "source": "server_echo" }
  }
}
```

🔴 **No policy is imposed, and that is deliberate.** There is no
`shouldStop`, no `intervene`, no threshold and no severity ranking anywhere
in that block. NeoMundi measures and says so; **your workflow decides what a
`FLAG` is worth.** An `IF` node reading
`{{ $json.signal.governance.decision }}` is the whole mechanism — see
[`examples/02_two_arms_signal_feedback.json`](https://github.com/neomundi-io/neomundi-integrations/blob/main/integrations/n8n/examples/02_two_arms_signal_feedback.json).

**Three things to read correctly, each of which bites otherwise:**

| | |
| --- | --- |
| `stabilityScore: null` | 🔴 a **meaning**, not a missing value. The API withholds the aggregate when a required input was not measured. Treating `null` as `0` reads an evaluator outage as the worst quality on the scale |
| `decisionBasis` | 🔴 **both** a measured degradation and an incomplete measurement come back as `FLAG`. Only this field separates them, and escalating an outage as a content problem is the mistake it exists to prevent |
| `measurementContext.source` | `server_echo` means the API confirmed the lane. ⚠ `unavailable` means it did not — and the `id` is then `null`, **never** the value you typed. The API normalises what it receives, so your input is a request, not a fact |

**Isolating an experimental arm** needs one field: `Measurement Context ID`
under *Additional Fields*. It is written into
`metadata.measurement_context_id`, which the API already honours — no new
route, no new field on the server. Two arms with two different ids do not
share a baseline.

🟡 `advisory` is always `null` today: `POST /v1/govern` serves no
recommendation block. It is published as `null` rather than omitted so you
can tell *"no recommendation was made"* from *"a recommendation exists
somewhere I did not look"*.

## 5. 🔴 The coverage limit you must know before wiring this

**If your model call runs inside an AI Agent node with a Chat Model
sub-node, there is no count for this node to read.**

n8n [#26302](https://github.com/n8n-io/n8n/issues/26302) — **closed as not
planned on 2026-03-19** — establishes that the sub-node's `tokenUsage` is
never forwarded to the Agent's output. In the maintainer's words: *"The
tokenUsage data is already being returned by the LangChain layer... but not
forwarded upstream."*

So this is a lasting structural property of n8n, not a bug awaiting a fix,
and not a mistake in your wiring. The node says so in its refusal rather
than letting you hunt for a wiring error that is not there.

**What does work today:** a workflow whose model call goes through an
**HTTP Request** or **OpenAI** node, where the provider's own `usage` block
lands on the item. That is the topology measured end to end on 2026-12-01.

## 6. Intra-generation signals — `Observe Governed Generation`

🔴 **Experimental, and off by default.** This operation does something the
other one does not: it **runs** the generation through NeoMundi instead of
measuring one your workflow already made. So it needs your model-provider key,
and it bills **twice** — your provider for the generation, NeoMundi for the
measurement.

### What it is for

The `Measure Model Interaction` operation tells you what was measured **after**
a generation. This one hands you signals **while** it happens: coverage,
freshness, a provisional stability value, and what changed since the previous
emission — each stamped with the position in the generation and with the
`requestId` the closing observation will be persisted under.

### 🔴 The limit, stated before you wire it

**A branch in the n8n graph before the generation finishes is impossible.** An
ordinary n8n node returns its items at the **end** of its execution; there is
no mechanism for a node to emit halfway. This is a property of n8n, not a gap
in this node, and no version of this node will change it.

Measured on n8n 3.4.1's shipped source (2026-12-03), the three native paths
each fail for an independent reason:

| path | why it cannot |
| --- | --- |
| `SSE Trigger` | `inputs: []` — it is a trigger, nothing connects into it. Its only parameter is `url`, so it issues a **GET** and cannot carry the body of `POST /v1/govern/stream`. It wires `onmessage` only, so a **named** event like `governance_signal` is never delivered. And each event starts a new **execution**, not a branch in a running one. |
| `HTTP Request` | response formats are `autodetect` / `file` / `json` / `text`. None is a stream: it buffers. |
| `Code` | JavaScript always runs in `JsTaskRunnerSandbox`, out of process. `getNativeVariables()` is the exhaustive globals list — `Buffer`, the seven timers, `btoa`/`atob`, the four `Text*Coder*`, `FormData`. No `fetch`, no `EventSource`, no `http`, and `require` is empty by default. Its only network access buffers. |

**What this node does instead** is read the stream itself, inside n8n's own
process, and give you a branch in **your own execution path**: it stops reading
and closes the stream when a condition **you declare** occurs.

### 🔴 What stopping early costs

An early stop **abandons the generation**. There is therefore **no `done`
event and no persisted observation** for that turn. An arm that stops this way
produces turns **without a closing measurement**, so its averages are not
comparable to a complete arm's unless you say so. The result names the case:
`ending`, `stoppedEarly`, `stoppedOn`, and `requestId: null`.

### Setting it up

1. On your **NeoMundi credential**, fill **Provider API Key**. It lives on the
   credential rather than on the node on purpose: a node parameter is visible
   in the workflow, exported with it, and logged with its executions.
2. Set **Operation** to `Observe Governed Generation` and write a **Prompt**.
3. Leave **Run Generation** **off** first. In that state nothing is sent, no
   socket opens, and **nothing is billed** — the node returns what it *would*
   have requested, which is enough to verify the whole wiring including your
   experimental arm.
4. Turn it on when the wiring is right.

### Stop conditions

Read on `changed`, which the server publishes — **never** on `decision`.
Measured on 2026-12-02: `decision` is `ALLOW` on every window of all four
scenarios, real drift included, so a condition placed on it would never fire.

| value | fires when |
| --- | --- |
| `never` *(default)* | never. The only value that produces a complete observation. |
| `coverage` | the set of measurable signals changed |
| `freshness` | a measured input aged past its freshness bound |
| `stability` | the provisional stability value moved beyond the signal resolution |
| `any_signal` | the first signal arrives. Useful to measure reception latency; it abandons nearly every generation. |

NeoMundi recommends none of these and applies none of them. When one fires,
the server's signal still carries `enforcement.applied: false`, which remains
true — **NeoMundi** applied nothing. What acted is your workflow, and that is a
different field.

### What you get back

`Signal Output` chooses the shape:

- **One item for the whole stream** *(default)* — a single item with `signals`,
  `ending`, `signalCount`, `chunksSeen`, `totalMs`, `stoppedEarly`,
  `stoppedOn`, `done`, `requestId`.
- **One item per signal** — one item per signal (`status: 'signal'`,
  `receivedAfterMs`, `signal`) then a final item for the stream, so a `Switch`
  can route on each signal.

Each signal carries four named levels, the same discipline as the other
operation:

| level | field | note |
| --- | --- | --- |
| MEASURE | `measurement.signalsFresh` / `signalsStale` / `signalsAvailable` / `signalAge` | a property of the **instrument**, not of the content |
| MEASURE | `measurement.stabilityScore` | 🔴 **provisional**, labelled by `valueKind`. Computed on a window — **not** comparable to the closing aggregate. |
| DECISION | `governance.decision`, `decisionIsProvisional` | |
| RECOMMENDATION | `advisory` | always `null`, and said rather than omitted |
| ACTION | `enforcement.applied` | always `false`, and the **type** forbids anything else |

🔴 `null` is a meaning, never a missing value: the API withholds an aggregate
when a required input was not measured, and reading `null` as `0` would read an
outage as the worst possible quality.

🔴 An `enforcement.applied: true` arriving from the network **does not reach
your workflow**. The node rebuilds that block rather than copying it, so even a
future, altered or impersonated server cannot take the authority over action
away from you. The same holds for `advisory`.

### Reproducible experiment

`examples/03_intra_generation_two_arms.json` — arm A reads to the end, arm B
declares a stop condition, both lanes isolated by `measurementContextId`, and
`run: false` so you can verify everything before paying anything.

## 7. Cost

| Workflow setting | Effect on usage |
| --- | --- |
| A refusal | No submission |
| Submit off | No submission or credential required |
| A submitted observation | One measurement under your NeoMundi account terms |
| `Observe Governed Generation`, Run Generation **off** | No network request or provider key required |
| `Observe Governed Generation`, Run Generation **on** | The provider bills generation separately from the NeoMundi measurement |
| Early stop triggered by your condition | The provider may charge for generated output. No observation is persisted for later review. |

The API has no trace-only route. Check your account terms before enabling submission.

## 8. Status

| | |
| --- | --- |
| Evidence level | **E2** — 20 observations submitted against production, 20 re-read as persisted, `measurement_version 3.8.0` (2026-12-28, 11 real executions in n8n 2.50.20 with the **published** node 0.1.1). 20/20 verified **without a key** by a third party. Still **E2**, not E3: nobody outside has reproduced it. The 4 observations of 2026-12-01 are kept under `evidence/` as history. |
| Maturity | experimental |
| Target verified | `n8n` 2.50.20 (bounds 2.19.0 → <3.0); the shipped-source claims were measured on 2.50.5 and the stream limits on `n8n-workflow` 3.4.1 |
| Node | ≥ 20.19 |
| Offline tests | 142 (measured 2026-12-28, after porting `node_measurement_380.test.ts` from the canonical repository) |
| Run-time dependencies | **zero**, by n8n's verification rules |
| Licence | **MIT** — this directory only; the repository is Apache-2.0 (see [NOTICE](https://github.com/neomundi-io/neomundi-integrations/blob/main/integrations/n8n/NOTICE)) |
| n8n's own scanner | 🟢 **passes** `@n8n/scan-community-package` |
| Real-instance qualification | 🟢 **5/5** in a running n8n (see [LIMITATIONS](https://github.com/neomundi-io/neomundi-integrations/blob/main/integrations/n8n/LIMITATIONS.md) §20) |
| Historical release | [npm 0.1.0](https://www.npmjs.com/package/n8n-nodes-neomundi/v/0.1.0) |
| n8n Cloud | NeoMundi is a verified community node on n8n Cloud. |
| Signed contracts for the four historical observations | None. Re-reading them requires an API key. |

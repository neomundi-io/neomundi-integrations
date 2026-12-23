# n8n-nodes-neomundi

**[n8n results, evidence and pilot guide](https://github.com/neomundi-io/neomundi-use-cases/blob/main/evidence/n8n/README.md)** — booking checks and runtime, with their separate scopes and limitations.

[Français](README_FR.md) · [Catalogue](../../CATALOG.md) · [Limitations](LIMITATIONS.md) · [Value](VALUE.md) · [**Enterprise demo**](DEMO.md)

A community node that measures a model call your n8n workflow already made —
and **refuses any count n8n estimated rather than read from the provider**.

> **Evidence level: E2 — measured against production.** Four real
> observations submitted through this connector's own transport, four
> re-read as persisted, `measurement_version 3.5.0`, 0.12 CHF, on
> 2026-12-01. Verified against n8n **2.50.5**. Beyond that: a workflow run
> end to end inside a clean n8n, and a probe that reads n8n's shipped
> source rather than its documentation. See
> [LIMITATIONS.md](LIMITATIONS.md) for what E2 does **not** say — in
> particular, entering a real key through the n8n editor remains unverified.

---

## 1. The one thing this node is about

n8n's LLM tracer writes a model call's token counts under **one of two
different field names**, and the difference is the entire measurement
question:

| n8n writes | what the numbers are | this node |
| --- | --- | --- |
| `tokenUsage` | the counts the **provider returned** | 🟢 measures |
| `tokenUsageEstimate` | n8n's **own** local estimate | 🔴 refuses, by name |

That is not our interpretation. It is read from the shipped source of n8n
2.50.5, where the discriminator is literally:

```js
const isUsageReported = tokenUsage.completionTokens > 0;
if (isUsageReported) { response.tokenUsage = tokenUsage; }
else                 { response.tokenUsageEstimate = tokenUsageEstimate; }
```

So the refusal is **a field name, not a judgement** — and the two fields
are mutually exclusive. Run `node probe.mjs <dir-with-n8n>` to re-measure
this for yourself; it costs nothing and opens no socket.

🔴 **Why it matters.** An estimated token count submitted as a measurement
is a fabricated measurement. It is worse than a missing one, because it
looks like a result.

## 2. Install on self-hosted n8n

The package is awaiting its first npm publication. A tarball works with
self-hosted n8n. The node is not verified for n8n Cloud.

From the repository root, build the tarball with Node.js 24 and npm:

```bash
cd integrations/n8n
npm install --ignore-scripts --no-audit --no-fund
npm run build
npm test
npm run test:package
npm pack --ignore-scripts
```

If you already have the tarball, start here. Run this in the community
nodes directory of the n8n user, usually `~/.n8n/nodes`. Use the absolute
path to the file, then restart n8n.

```bash
npm install --legacy-peer-deps --ignore-scripts /path/to/n8n-nodes-neomundi-0.1.0.tgz
```

The host supplies the `n8n-workflow` peer. See the [n8n manual installation
guide](https://docs.n8n.io/integrations/community-nodes/installation/manual-install/).

**Check your workflow first.** HTTP Request can return provider usage
under `usage`. If AI Agent returns only `output` and hides its Chat Model's
usage, this node returns `not_submitted_no_token_count`. No observation
is sent. A standard measurement does not issue a signed contract.

To try the node locally, place it after an Edit Fields node in JSON mode.
Set the input to `{"usage":{"prompt_tokens":10,"completion_tokens":7,"total_tokens":17}}`.
Choose **Measure Model Interaction**, set **Latency (Ms)** to `125`, and leave
**Submit** off. Expect `not_submitted_local_only` with `tokenCount: 17`.
These are synthetic values. Switch to a real provider response and measured
latency before turning on submission.

For a real submission, create a **NeoMundi API** credential and enter the
NeoMundi key. Check that the selected API base is correct. The production
address is `https://api.neomundi.io`. Leave **Provider API Key** empty for
measurements. Testing the credential reads `GET /v1/govern/esi-config`
with your NeoMundi key. It consumes no observation. **Submit** sends
the selected data to NeoMundi and consumes credits.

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
[`examples/01_http_request_provider_usage.json`](examples/01_http_request_provider_usage.json).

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
[`examples/02_two_arms_signal_feedback.json`](examples/02_two_arms_signal_feedback.json).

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

| | |
| --- | --- |
| A refusal | **0.00** — no socket opens |
| Submit off | **0.00** — no credential needed |
| A submitted observation | **0.030 CHF** |
| `Observe Governed Generation`, Run Generation **off** | **0.00** — no socket, and no provider key needed |
| `Observe Governed Generation`, Run Generation **on** | your provider's generation **plus** 0.030 CHF |
| …stopped early by your condition | your provider still bills what it generated; **no observation is persisted**, so there is nothing to re-read |

There is no trace-only route on the API: a submitted observation *is* a
billed measurement.

## 8. Status

| | |
| --- | --- |
| Evidence level | **E2** — 4 observations submitted against production, 4 re-read as persisted, `measurement_version 3.5.0`, 0.12 CHF (2026-12-01) |
| Maturity | experimental |
| Target verified | `n8n` 2.50.5 (bounds 2.19.0 → <3.0); the stream limits were measured on `n8n` 3.4.1's shipped source |
| Node | ≥ 20.19 |
| Offline tests | 137 (measured 2026-12-08) |
| Run-time dependencies | **zero**, by n8n's verification rules |
| Licence | **MIT** — this directory only; the repository is Apache-2.0 (see [NOTICE](NOTICE)) |
| n8n's own scanner | 🟢 **passes** `@n8n/scan-community-package` |
| Real-instance qualification | 🟢 **5/5** in a running n8n (see [LIMITATIONS](LIMITATIONS.md) §20) |
| Published | 🔴 **DEFERRED** — authorised, tooled, not run (see §2) |
| n8n verified status | 🔴 **not granted** — submission and approval are separate from publication |
| RGC contracts on these 4 observations | 🔴 **0** — contract emission is frozen upstream (`EVPACK-040`) |

🔴 **The last row is the one to read twice.** These four observations are
persisted and re-readable *with a key*. None of them carries a signed RGC
contract, so **no third party can verify them without one**. That is not a
defect of this connector — the measurement path emits no contract today —
but it means no claim of independent verifiability may be built on these
four.

# Known limitations

Each item was measured on **2026-12-01**, not assumed. Unless stated
otherwise: `n8n` 2.50.5, `@n8n/ai-utilities` 2.50.5, `n8n-workflow` 3.4.1,
Node 24.22.1 on Windows, provider `ollama llama3.2:3b` on `127.0.0.1`.
The probe that established the host-mechanism points is
[`probe.mjs`](probe.mjs); its output is in
[`evidence/probe_n8n_2.50.5.json`](evidence/probe_n8n_2.50.5.json).

Read this before relying on any NeoMundi score produced through this node.

---

## 1. 🔴 An AI Agent node's model call cannot be measured by this node

n8n [#26302](https://github.com/n8n-io/n8n/issues/26302), **closed as not
planned on 2026-03-19**: the Chat Model sub-node's `tokenUsage` is not
forwarded to the Agent node's output. The Agent returns `{output,
intermediateSteps}` and `intermediateSteps` carries usage only for tool
calls, not for the primary model invocation.

**Consequence.** For the Agent-plus-sub-node topology there is nothing on
the item to read, and no search would find it. The node refuses with
`not_submitted_no_token_count` and names the issue, so the author does not
go looking for a wiring error that does not exist.

⚠ **This is the single largest coverage limit of this integration**, and it
sits in the most popular n8n AI topology.

## 2. 🔴 Latency is a workflow-level bracket, not the provider's duration

n8n does not publish a node's execution duration on the item, so the
latency is wired by the workflow — typically `Date.now()` minus a timestamp
set by an earlier Code node.

**Measured consequence.** In the end-to-end run of 2026-12-01 the bracket
reported **7506 ms** for a completion of **3 tokens**. The provider call
was nowhere near that long; the figure includes n8n's own node-to-node
overhead and the model's first-load time. The number submitted is
therefore an *upper bound on the provider call*, and the signals derived
from latency inherit that.

🔴 Do not compare a latency measured this way against one measured
in-process by `otel-neomundi` or `litellm-neomundi`. They are not the same
quantity.

## 3. n8n's credential plumbing is NOT exercised by the E2 proof

The four billed observations were submitted by the connector's own compiled
transport (`dist/core/submit.js`) with the key read from the environment
in-process. The key was never written to a credential import, a file, or
n8n's database.

The E2 run established the decision and transport against production.
The separate `npm run test:package` check installs the tarball offline and
uses synthetic credentials and a simulated API to check the header, local
mode and refusal paths. A complete test of editor entry, encrypted storage
and retrieval of a real API key remains outstanding.

## 4. 🟢 Lifted for the twenty receipts of 2026-12-28 — 🔴 still true for the four of 2026-12-01

Checked the same day on the public, keyless route
`GET /v1/rgc/verify/{request_id}`, with `curl`: **HTTP 404, "No RGC
contract on record"** for all four.

This is the expected state. `EVPACK-040` establishes that the measurement
path emits no contract, and act 2 of the E2 criterion is frozen by an
upstream ordering decision. So:

- these observations are verifiable **with a key**, by re-reading them;
- they are **not** verifiable by a third party **without** one;
- `items_signes` is **0** for these four, and no Evidence Pack dossier built
  on them may say otherwise.

🟢 **And this is no longer the integration's general state.** On
2026-12-28, twenty observations taken through the published node were given
contracts and then verified on the same keyless route: **20/20 HTTP 200**,
`valid: true`, `payload_hash_match: true`, `signature_valid: true`,
`reprojection_status: match`, key `neomundi-rgc-2026-01`, measurement version
`3.8.0`. No authorisation header was sent.

⚠ **What that does and does not mean.** Reading the **observation** still
needs a key (`GET /v1/govern/{request_id}` answers `422` without one).
Verifying the **contract** does not. But the contract has to be **emitted**
first, and emitting it needs a key — so the keyless route answers only for
receipts whose contract someone has already emitted. A third party cannot
conjure a contract for an observation nobody has sealed.

🔴 **The probe can say no**, which is why twenty identical `200`s are a
measurement and not an artefact: a well-formed but unknown `request_id`
returns **404** on that same route, and a wrong host returns no response at
all. Relevé: [`evidence/verification_sans_cle_20261228.json`](evidence/verification_sans_cle_20261228.json).

⚠ The instrument matters: a `Python-urllib` agent is refused by Cloudflare
with **403**, and a refusal is not a verdict. An unreadable response must
be recorded as `ILLISIBLE`, never as `SANS CONTRAT`.

## 5. The usage search is shallow, and deliberately so

Only these paths are read, in this order: `usage`, `response.tokenUsage`,
`tokenUsage`, then the estimate paths. Nothing is searched recursively.

**Consequence.** A workflow that keeps its counts somewhere else — inside
an array, under a vendor-specific wrapper — gets a refusal, and must point
at the field with `Declared` mode. That is the intended trade: a
measurement that will find a number *anywhere* in arbitrary JSON stops
meaning anything.

## 6. `Declared` mode is caller-declared, and says so

In `Declared` mode the author points at the count. The outcome records
`tokenSource: "caller_declared"`, because this layer did not see the
provider's response and cannot attest to it. It is the same honesty
`otel-neomundi` applies to a count declared by the application.

⚠ A count declared in this mode is only as good as the field it came from.
The node validates that it is a positive integer and nothing more.

## 7. What a single node cannot do

A community node is a node **in** a workflow. It cannot wrap, intercept or
instrument another node's model call, and nothing here pretends to. There
is no n8n hook by which a community node could observe the whole instance.

**Consequence.** Coverage is what the author wires, call by call. A
workflow with five model calls needs the measurement wired at five places,
or at the one place whose count reaches the main flow.

## 8. n8n's own OpenTelemetry tracing is not a route to a token count

n8n exports `workflow.execute`, `node.execute` and agent spans (Preview
from 2.19.0). Those spans carry no provider token count by default, and in
any case a count read from a span is never submitted — the same rule
`otel-neomundi` applies, because a span cannot establish where its number
came from.

🟢 Credit where it is due: n8n passes its **estimate** into its own GenAI
metadata as `isEstimated: true`, and keeps it out of the measured path.
n8n already makes the distinction this node depends on.

## 9. Provider-specific defects that reach this node as refusals

Read, not assumed, from n8n's issue tracker and confirmed against the
tracer's source:

| issue | effect | what this node does |
| --- | --- | --- |
| [#42452](https://github.com/n8n-io/n8n/issues/42452) | OpenAI "Responses API": usage sits in `usage_metadata`, the default parser reads `llmOutput.tokenUsage`, so usage is **always estimated** | refuses as `not_submitted_unverified_token_count` |
| [#43273](https://github.com/n8n-io/n8n/issues/43273) | AWS Bedrock: real usage never read; completion recorded as 0 | the `completionTokens > 0` discriminator routes it to the estimate branch, so it is refused |
| [#45239](https://github.com/n8n-io/n8n/issues/45239) | Custom Endpoint, Responses mode: provider `usage_metadata` ignored | refused as an estimate |

⚠ In every one of these, a connector that trusted "there is a number here"
would submit a wrong measurement that looked well-formed.

🔴 **And a defensive guard whose live path is NOT demonstrated:** the node
also refuses a `tokenUsage` whose `completionTokens` is not positive even
when a positive `totalTokens` sits beside it. Under n8n 2.50.5's tracer
that shape cannot arise, because `completionTokens > 0` is exactly what
routes a call to the real branch. The guard is depth against a parser that
writes `tokenUsage` by another path — it is **not** a defect observed in
this version, and it is not claimed as one.

## 10. Evidence level E2 — and what E2 does not say

E2 means: offline tests green, plus real execution against production with
the proof committed. Here that is 4 observations, 4 re-read as persisted,
`measurement_version 3.5.0`.

🔴 **E2 does not say** that n8n measurement is reproducible by anyone else
(that is E3, and it needs a third party with their own keys — not a second
run by us); that the integration works for a topology other than the one
measured; that four observations qualify anything statistically; or that
the signals themselves are fit for a given purpose.

⚠ And three claims are separate from all of it, and from each other:

| milestone | what it means | state |
| --- | --- | --- |
| **Publication** | The package can be installed from npm | [0.1.0](https://www.npmjs.com/package/n8n-nodes-neomundi/v/0.1.0), tested on self-hosted n8n 2.50.5 |
| **Submission** | n8n receives a request for community verification | No submission confirmed |
| **Approval** | n8n grants verified status | Availability on n8n Cloud is unconfirmed |

On 2026-12-23 the published version passed the n8n package scanner, including its provenance and source checks. Community verification requires a separate review by n8n.

## 11. The licence of this directory is not the licence of the repository

This directory is **MIT** (see [LICENSE](LICENSE) and [NOTICE](NOTICE)).
The repository, its shared tooling and its nine Python integrations are
**Apache-2.0**.

Why: n8n's verification guidelines require a package licence of MIT, and
`@n8n/scan-community-package` refuses anything else —
*"Update the `license` key to MIT in package.json"*. The choice was made by
the copyright holder on 2026-12-01 rather than submitting an Apache-2.0
package to be refused.

🟢 **The two do not mix**: this package has **zero run-time dependencies**,
so it redistributes none of the Apache-2.0 code around it.

## 12. The transport was changed by n8n's scanner, and the E2 proof re-taken

`@n8n/scan-community-package` refuses `globalThis` and the
`setTimeout`/`clearTimeout` pair, pointing at `sleep` / `sleepWithAbort`
from `n8n-workflow` — which this layer cannot import, because it must stay
dependency-free and testable without the host. The transport therefore uses
`AbortSignal.timeout`, which needs neither.

🔴 **The first E2 proof attested a transport that no longer ships**, so it
was **re-taken in full** rather than carried over: 4 observations, 4 re-read
as persisted, `measurement_version 3.5.0`. The superseded
file is kept under `evidence/`, because evidence outlives the code it
attests.

## 13. 🔴 The one line that hands the signal over is NOT covered by the suite

`L3`, 2026-12-02. The node now returns the measurement result to the
workflow, and the layer that assembles it — `submitObservation` — is covered
by fourteen cases, including one that **fails** if the measurement context is
ever taken from the caller's own metadata instead of the server's response
header.

⚠ **But the pass-through itself is a single line inside `measureOne`**, and
this suite deliberately never imports the host: `decide()` is separated from
`submit()` precisely so the policy can be proven without n8n, a key or a
provider. There is therefore **no test that drives the node object**, here or
in any sibling integration.

**So what is proved:** the signal is assembled correctly, interpreted
correctly, and refuses to invent a lane.
**What is not:** that n8n hands `measureOne`'s return value to the workflow
item unaltered. That path runs for the first time when a human adds the node
in the n8n editor — the same unverified boundary as the credential plumbing
in §3, and the same first thing an external pilot exercises.

🔴 Read it with §3: of the two boundaries a pilot touches on day one,
**neither is covered by an automated test.** That is a property of this
integration's test design, not an oversight to be discovered later.

## 14. The arms are isolated, and comparing them is NOT NeoMundi's job

`Measurement Context ID` keeps two arms from sharing a baseline — the API
isolates the lane and echoes which one it used. That is the whole of what the
platform provides.

🔴 **The comparison itself happens outside NeoMundi.** Reading back both
arms, pairing turns, and deciding whether an intervention helped is work for
the consuming system or an analyst. And `delta_g` is **not** the field for
it: it compares with the previous request of the same account *whatever the
question*, which `TECHNICAL_ARCHITECTURE.md` states explicitly is **not a
drift measure**.

⚠ And the honest bound on any such comparison: the false-event rate measured
on a `stable` control was **25 %**, and the obvious remedies were **tested
and do not work**. An arm whose intervention fires once in four for nothing
will show an effect that is not the one being looked for.

## 15. 🔴 A branch in the n8n graph before the generation ends is impossible

Not a gap in this node, and no version of it will change this. An ordinary n8n
node returns its items at the **end** of its execution; there is no mechanism
for a node to emit halfway through.

Measured on n8n 3.4.1's shipped source (`n8n-nodes-base` 3.4.1,
`@n8n/task-runner` 3.4.1) on 2026-12-03 — three native paths, three
independent blockers:

| path | measured blocker |
| --- | --- |
| `SseTrigger` | `inputs: []` — a trigger, nothing connects into it. Its only parameter is `url`, so it issues a **GET** and cannot carry the body of `POST /v1/govern/stream`. It wires `eventSource.onmessage` only, so a **named** event such as `governance_signal` is never delivered. And `this.emit([...])` starts one **execution** per event, not a branch in a running one. |
| `HttpRequest` V3 | response formats are `autodetect` / `file` / `json` / `text`. None streams: it buffers. |
| `Code` | JavaScript always runs in `JsTaskRunnerSandbox`, out of process. `getNativeVariables()` is the **exhaustive** globals list — `Buffer`, the seven timers, `btoa`/`atob`, the four `Text*Coder*`, `FormData`. No `fetch`, no `EventSource`, no `http`, no `ReadableStream`; `allowedBuiltInModules` / `allowedExternalModules` default to empty. Its only network access is `helpers.httpRequest*`, which buffers. |

🔴 **An earlier claim in this chantier's DIAG — "n8n has no SSE trigger" — was
wrong**, and is corrected here: `SseTrigger` exists in the 432-node catalogue.
Measuring its shipped source is what established that it still cannot do the
job, for the three reasons above rather than for the reason first asserted.

**What this node does instead:** a community node runs in n8n's own process,
where `fetch` is available (the scanner forbids `globalThis` and the timer
globals, not `fetch`). So the node reads the stream itself and offers a branch
in the **consumer's execution path** — it stops reading when a condition the
author declared occurs. The difference between the two matters, and
conflating them would promise something n8n cannot do.

## 16. 🔴 An early stop produces a turn with NO closing measurement

Measured on 2026-12-03, 15 isolated turns against the real server over a real
socket:

| arm | ending | fragments read | `done` | observation persisted |
| --- | --- | --- | --- | --- |
| `never` | `stream_completed` | 241 / 241 | 5/5 | **5/5** |
| `freshness` (degraded scenario) | `stream_stopped_by_workflow` | **140 / 241** | 0/5 | **0/5** |
| `any_signal` | `stream_stopped_by_workflow` | **20 / 241** | 0/5 | **0/5** |

Stopping **abandons the generation**. Your provider still bills what it
generated; NeoMundi persists **nothing**, so there is nothing to re-read and
no `requestId` to join on. An arm that stops this way therefore produces turns
**without a closing aggregate**, and comparing its averages to a complete
arm's compares two different populations.

## 17. ⚠ A `freshness` stop condition does nothing until an evaluator degrades

Measured the same day, same bench. In the **nominal** scenario the condition
fired **0/5**: with healthy evaluators nothing goes stale, so an arm declaring
`freshness` is byte-for-byte an arm declaring `never` — 3 signals, 241
fragments, a complete observation. In the **degraded** scenario (coherence
evaluator dead across evaluator calls 3→11) it fired **5/5**, on sequence 4.

So the condition is real but **conditional on a defect occurring**. A workflow
that declares it and sees no effect is not mis-wired; it is running on a
healthy instrument.

## 18. ⚠ What the real-socket qualification does NOT establish

The server in that bench is the real `govern-v3` router served by uvicorn, and
the consumer is the node's real compiled code. Three things are substituted,
and each bounds what the numbers mean:

- **The model provider** is a deterministic double — a real call would bill a
  third party, with no spending authorisation. Its fragment cadence is
  **regular** where a real provider's is irregular, so the reception latencies
  (first signal at 16–21 ms, 62–77 ms of stream still to come) are a **bound
  in regular conditions**, not a production prediction.
- **The evaluators** are the same doubles as the L1/L4 benches, so the
  scenarios stay reproducible.
- **n8n itself is absent.** The consumer is `consumeStream`, not the node
  loaded by a running n8n instance. Nothing here measures n8n's own execution
  overhead around the node.

## 19. 🔴 `Observe Governed Generation` could not obtain its credential — fixed

**The capability shipped in 0.1.0-unreleased was unusable in a real n8n
instance.** Measured on 2026-12-03 against n8n running in Docker with the
package installed as a custom extension: the three tests that open a stream all
failed with `NodeOperationError: Credentials not found`.

**Cause.** The credential was declared once, gated by
`displayOptions: { show: { submit: [true] } }`. `submit` belongs to the
`measure` operation; `observeStream` does not carry it. So the credential was
never *displayed* for the new operation, and n8n refuses to hand over a
credential whose description does not display — read in its own source,
`n8n-core/dist/execution-engine/node-execution-context.js:226`.

**And why two entries do not fix it.** The same source resolves the
description with

```js
nodeCredentialDescription =
  nodeType.description.credentials.find((c) => c.name === type);
```

`.find()` returns the **first** entry with that name. A second entry is never
evaluated — the first attempted fix declared two and failed identically, and
the real instance said so a second time. Since `displayOptions.show` ANDs
across different parameters, **no single declaration can express "required for
`submit` OR for `runStream`"**.

**Fix.** One entry, gated on the operation only:
`show: { operation: ['measure', 'observeStream', 'recordAction'] }`.
The field is optional in the editor so dry runs work without a key. The
node requires a credential before submitting or running a generation.

🔴 **Why the offline suite could not catch this.** Every node test doubles
`getCredentials`, so none of them ever reaches the declaration that makes a
credential available. **A test seam that replaces the host's mechanism cannot
exercise what the host requires.** A test now interrogates the *declaration* —
the only level at which the defect existed — and it reddens both on the
original gate and on the two-entry fix.

## 20. Qualified in a real n8n instance — five tests

Measured 2026-12-03, `docker.n8n.io/n8nio/n8n:latest`, package installed via
`N8N_CUSTOM_EXTENSIONS`, node type `CUSTOM.neoMundi` present in the instance's
970-type catalogue, govern-v3 reached at `host.docker.internal`.

| test | result |
| --- | --- |
| Run Generation **off** | 🟢 `not_submitted_local_only`, nothing billed, full `wouldRequest` returned |
| real generation read to the end | 🟢 `observed`, `stream_completed`, 185 chunks, a `requestId` |
| author-declared stop condition | 🟢 executes; the condition did not fire on this run (one signal only) |
| **one item per signal + a real `IF`** | 🟢 **2 items; the `IF` routed 1 to its TRUE branch and 1 to its FALSE branch** — the branch is exploitable in n8n's own graph |
| out-of-domain condition | 🟢 refused by name, no socket opened |

⚠ **One honest caveat on these numbers.** Each n8n run took ~51 s and produced
**one** signal, where the same server and provider produced ~2.9 signals in
~12 s under the measurement campaign. The campaign was running concurrently and
contending for the same local Ollama, so these two figures mix n8n's own
overhead with evaluator contention. The pass/fail verdicts above do not depend
on that; the latency and signal-count figures do, and are not a clean
measurement of the node inside n8n.

---

## 20. 🔴 Five things NeoMundi structurally refuses to do, and this node will not either

These are **not** gaps waiting for a release. They are refusals written into
the instrument's own reference architecture and repeated on every public
surface. A workflow author asking for any of them is asking for a different
product, and the honest answer is to say so rather than to roadmap it.

| 🔴 NeoMundi does not … | where the refusal is written |
| --- | --- |
| …provide a **threshold, an alert, an SLA engine or a drift measurement** | `ARCHITECTURE_FONCTIONNELLE_REFERENCE_2026-12-26.md` §1.2 of `neomundi-technical-architecture` |
| …say that an AI response was **true** | `TECHNICAL_ARCHITECTURE.md` §8, rule 1 |
| …**authorise, block, reroute or modify** any flow | `neomundi-measurement-interoperability` README §20 — `governance_boundary.execution_permission_changed` is **always** `false` |
| …replace the **consumer's policy engine** | idem |
| …offer a **trace-only route**: closing a trace **is** a billed measurement | `TECHNICAL_ARCHITECTURE.md` §8, rule 3 |

### What that means for an n8n workflow, concretely

- **The `IF` node is your alerting.** This node reports a measurement; the
  decision to alert, retry or stop is the workflow's, and stays the
  workflow's. That is the division of responsibility, not a missing feature.
- 🔴 **A signed receipt is not proof that the mission succeeded.** It proves
  that a measurement was taken, is attributable and can be verified by a third
  party. Whether the booking was really made, the email really sent, the
  refund really issued — that is the ledger's answer, never NeoMundi's. The
  booking use case states the same boundary: *« The ledger remains the
  authority for recorded actions. »*
- 🔴 **There is no "observe everything now, measure later".** Every submitted
  observation is billed, so a workflow that measures twenty steps produces
  twenty billed observations. There is no mission tariff. Size the window
  first — **Submit** off reports what *would* be submitted and opens no
  socket.
- **Drift over time is not computed here.** Two executions can be compared
  (see the mission manifest and the pass comparator), but no trend, no
  baseline and no regression threshold is produced by the instrument. A
  threshold is a judgement, and judgements belong to the consumer.

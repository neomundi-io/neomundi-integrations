# Runtime — continuous measurement, enabled with `runtime=True`

**[n8n results, evidence and pilot guide](https://github.com/neomundi-io/neomundi-use-cases/blob/main/evidence/n8n/README.md)** — booking checks and runtime, with their separate scopes and limitations.

[French version](RUNTIME_FR.md)

**Who this is for.** An n8n workflow author who wants to govern a generation
**while** it is happening, rather than assess it afterwards.

---

## 0. Quick Start — the decisive prerequisite

🔴 **First check that the instance you are calling serves this feature.**
Otherwise everything else is inert — without an error, which is worse than an error.

```
1. NeoMundi node · Observe Stream
2. Continuous Measurement (Runtime) = On
3. Run Generation = Off          ← no call, no billing
4. Execute, then inspect the output:

   done.runtime PRESENT → the instance serves continuous measurement. Continue.
   done.runtime ABSENT  → the instance PREDATES the feature.
                          No node setting will change this:
                          the server must be updated.
```

| Actual availability prerequisite | How to check it |
|---|---|
| The instance knows the option | `done.runtime` is **present** in the output |
| The platform and your account allow it | `done.runtime.resolved_from` ≠ `requete_refusee_par_plafond` |
| The channel ran | `done.runtime.enabled` is `true` |
| Signals arrived | `signalCount` > 0 — if it is `0`, read `done.runtime.silence_means` |

⚠ **Step 3 is deliberately set to `Off`.** An actual run may incur model-provider charges and uses a NeoMundi observation. The [self-service API trial](https://controltower.neomundi.io/welcome) includes 500 observations. Wire the workflow in dry-run mode, then enable execution.

---

## 1. In one minute

In the **NeoMundi** node, select the **Observe Stream** operation:

| Setting | Value |
|---|---|
| **Continuous Measurement (Runtime)** | `On` |
| **Run Generation** | `On` — may incur provider charges and uses a NeoMundi observation |
| **Stop Reading When** | Your condition, or `Never` |

For a direct API call, this is a field in the body of `POST /v1/govern/stream`:

```json
{
  "prompt": "…",
  "model": "gpt-4o-mini",
  "provider_api_key": "sk-…",
  "runtime": true
}
```

The stream then carries **`governance_signal`** events during generation, and
`done` contains a **`runtime`** block describing what was actually applied.

---

## 2. The three states, and why there are three

| `runtime` | What happens |
|---|---|
| **`true`** (`On`) | Active for every account when the platform is on. The production switch has been on since 2026-12-12. A request is refused and reported when the platform is off or your account opted out. |
| **`false`** (`Off`) | No signals for this execution, regardless of the configuration. |
| **omitted** (`Server Default`) | Inactive unless your account asked for the signal by default. Existing workflows receive no additional events. |

When the platform is off, it stops the channel for every account (`resolved_from: plateforme_eteinte`, or `requete_refusee_par_plafond` if you requested `true`).

🔴 **A refusal is never silent.** If `runtime: true` cannot be honored,
`done.runtime.resolved_from` is `requete_refusee_par_plafond`. Silently ignoring
an option is worse than not having one: you would think continuous measurement
was running when nothing was being measured.

---

## 3. The signal contract

### 🔴 Two naming conventions in the SAME workflow item

This is the most time-consuming pitfall, so it comes first:

| What you read | Convention | Example |
|---|---|---|
| `$json.signals[…].signal.*` and `$json.stoppedOn.signal.*` | **camelCase** — the node **normalizes** them | `signalContract`, `requestId`, `emittedAt`, `measurement.stabilityScore` |
| `$json.done.*` | **snake_case** — `done` is passed through **as is**, unfiltered | `request_id`, `signal_contract`, `measurement.status` |

This is not an inconsistency: `done` is deliberately left unfiltered so that
a field added on the server reaches you without waiting for a connector release.
Signals, on the other hand, are normalized for typing.

⚠ A **direct** API call only sees the wire format, so it uses **snake_case
throughout**. That is the format in the "On the wire" column below.

### Fields

| On the wire | In the node | Purpose |
|---|---|---|
| `signal_contract` | `signalContract` | **`neomundi.govern.signal/1.0`** — the event format. Versioned separately from `measurement_version`, which describes the **semantics of the numbers**. A consumer reads both. |
| `request_id` | `requestId` | The **same** identifier as in `done`, and therefore the persisted observation |
| `sequence` | `sequence` | Monotonic, starting at 1 — detect **lost** events without a clock |
| `emitted_at` | `emittedAt` | The emission timestamp |
| `at_token` / `at_token_unit` | `atToken` / `atTokenUnit` | Position within generation, in `fragments` |
| `measurement_version` | `measurementVersion` | The semantics of the numbers being transported |
| `measurement` | `measurement` | Status, stability, `valueKind`, missing required signals |
| `change_causes` | `changeCauses` | **Why** the signal was emitted — a closed domain |
| — | `receivedAfterMs` | ⚠ Added by the **consumer**: when *you* saw the signal. This is **not** server emission latency; the difference from `emittedAt` is transport time. |

🔴 **A signal represents a CHANGE, not a cadence.** Signals are not emitted
at fixed intervals: they are emitted when something has changed since the
previous window. This is intentional — a cadence repeats information, and
seven to nine windows out of twelve contained nothing new.

⚠ **Intra-generation values are PROVISIONAL**, as explicitly stated in both
`measurement.value_kind` and `governance.decision_is_provisional`. They are
**not** comparable to the aggregate in `done`.

---

**A signal carries no score until a measurement exists.** The first signal often has `measurement.status: "not_attempted"` and `measurement.stability_score: null`. Check for `null` before applying a threshold. Before the 2026-12-12 fix (`RUNTIME-SIGNAL-VALEUR-01`), the first signal reported `1.0` without a measurement.

## 4. The `done.runtime` block

It exists for a specific reason: **without it, "no signal" is ambiguous.**

| Field | Meaning |
|---|---|
| `enabled` | Whether the channel was active |
| `resolved_from` | Where the state comes from. See the table below. |
| `requested` | What you requested (`null` if omitted) |
| `platform_and_account_allow` | Whether the platform is on and the account has stayed opted in |
| `windows_considered` / `signals_emitted` / `windows_suppressed` | Actual counts |
| `silence_means` | **A sentence** explaining why no signal was emitted |

| `resolved_from` | `enabled` | Meaning |
|---|---|---|
| `requete_active` | `true` | The request set `runtime: true`, and it was honored. |
| `compte` | `true` | The request omitted the flag and the account asks for signals by default. |
| `requete_desactive` | `false` | The request set `runtime: false`. |
| `non_demande` | `false` | The request omitted the flag. `silence_means` explains how to opt in. |
| `requete_refusee_par_plafond` | `false` | The request set `runtime: true`, but the platform is off or the account opted out. |
| `plateforme_eteinte` | `false` | The request omitted the flag and the platform is off. |

The former `plafond` value for omitted flags was replaced on 2026-12-12 by `compte` and `non_demande`. Update any `Switch` that still tests for `plafond`.

```json
"runtime": {
  "enabled": true,
  "resolved_from": "requete_active",
  "signals_emitted": 0,
  "silence_means": "le canal est ACTIF et aucune fenetre n a porte de changement -- le silence est un resultat, pas une panne"
}
```

The literal server response above means: "The channel is ACTIVE and no window
contained a change — silence is a result, not a failure."

### 🔴 What if `done.runtime` is **absent**?

The instance you are calling **predates this feature**.

This has been **measured**: the server request model **ignores** fields it
does not recognize (undeclared `extra` → Pydantic's default "ignore").
An older instance receiving `runtime: true` therefore does **not** return
a `422` error — it silently **does nothing**.

| What you observe | What it means |
|---|---|
| `done.runtime` **present**, `enabled: true` | The channel is running |
| `done.runtime` **present**, `enabled: false` | Read `resolved_from`. You may have opted out, omitted the flag, or hit a platform or account restriction. |
| `done.runtime` **absent** | 🔴 The instance does not know the option — **update the server**; no node setting will change this |

🟢 **Reassuring consequence**: enabling the setting cannot break a workflow
pointing to an older instance. It will be inert, and the absence of the block
will tell you so.

---

## 5. A runtime governance scenario

```
Manual Trigger
  → NeoMundi (Observe Stream, Runtime = On, Stop Reading When = Decision)
      → IF   {{ $json.stoppedEarly }}
            TRUE  → your stop / alert action
            FALSE → normal workflow continuation
```

What this demonstrates: an external consumer receives a signal **before
generation ends** and **decides** — here by abandoning the read. The node
returns `stoppedEarly` and `stoppedOn`, describing **what your workflow did**,
never what NeoMundi supposedly decided on your behalf.

🔴 **`done` is `null` when the stream does not run to completion**, and that
fact must be recorded: an early stop means **no observation was persisted**
for that turn. Do not compare the averages of an arm that stops with those
of a complete arm — they are different populations.

⚠ **Branching WITHIN THE GRAPH before generation ends remains impossible**:
an n8n node returns its items at the end. What is possible is branching within
the **consumer's execution path**. These two mechanisms are not the same.

---

## 5 bis. Your decision record — and the three-way `Switch`

The node returns a **`decision`** block, which is always present. It describes
what **your workflow** did, never what NeoMundi supposedly did.

| Field | Meaning |
|---|---|
| `decisionContract` | **`neomundi.consumer.decision/1.0`** — versioned separately from the signal contract: the two axes evolve independently |
| `policy` | The condition you declared, verbatim |
| `outcome` | **`no_policy`** · **`declared_not_satisfied`** · **`satisfied`** |
| `action` | `kept_reading` or `stopped_reading` |
| `satisfiedBy` | `sequence`, `requestId`, `receivedAfterMs`, `atToken`, `changed` — or `null` |
| `signalsConsidered` | How many signals were evaluated against your policy |
| `neomundiApplied` | **Always `false`** |
| `effectMeasured` | **Always `null`** |

### 🔴 Why three outcomes rather than a Boolean?

`stoppedEarly` is a Boolean, and its `false` value used to cover **two
opposite situations**:

- You declared **no** policy — `false` tells you nothing about the stream.
- You declared a policy and **nothing** satisfied it — `false` then says
  something meaningful: nothing in this generation reached your threshold.

`outcome` distinguishes the two. This is the same correction as the server's
`silence_means`, applied on the consumer side. And this is **the** field on
which to branch a `Switch`:

```
NeoMundi (Runtime=On, Stop=Stability)
  → Switch  {{ $json.decision.outcome }}
       "satisfied"               → your governance action
       "declared_not_satisfied"  → normal continuation, threshold never reached
       "no_policy"               → observation only, no policy armed
```

### 🔴 What the record refuses to claim

`neomundiApplied: false` and `effectMeasured: null` are not default values:
they make a separation **structural** that would otherwise exist only in
documentation.

| Axis | Responsible party | Status |
|---|---|---|
| **Signal production** | The server | 🟢 Demonstrated |
| **Consumer decision** | Your workflow, recorded here | 🟢 Demonstrated |
| **Intervention effectiveness** | No party | 🔴 **Not measured** |

Receiving a signal correctly and acting on it **says nothing** about the
effect of that action. Measuring an effect requires a comparison arm and a
declared noise floor — see §6.

🟢 **`satisfiedBy.sequence` and `satisfiedBy.requestId` exist for this purpose**:
they join the decision to the persisted observation, making a future
qualification of effectiveness possible. Without them, there would be
nothing to join.

---

## 5 ter. Record what you DID — and have it checked

The `decision` block describes what you **decided**. It says nothing about
what you **did next**: the action occurs after the stream closes, in your
graph. The **Record Consumer Action** operation records it.

🟢 **It opens no socket and incurs no charge.** It checks your declaration
against the decision that precedes it.

### 🔴 The rule that matters

> **A declared action is not an executed action.**

An `Executed` status is retained **only** if you supply a **NeoMundi
observation identifier** attesting to it. Otherwise it is **downgraded to
`attempted`**, and the record explains why.

The reason for this requirement: a `request_id` is persisted by the server
and **retrievable** from its registry. It constitutes evidence independent of
your declaration. Three other approaches were rejected, and are named here
so they are not reused:

| Rejected approach | Why |
|---|---|
| Request `metadata` | Accepted by the API, documented as "forwarded for tracing", and **never read** on the server side: a link placed there would be silently lost |
| `measurement_context_id` | This is the **isolation scope** of `delta_g` and `esi_q` — repurposing it would change what is measured |
| Your word alone | This is precisely what the attestation is intended not to accept |

### The five states and their closed domain

| State | Meaning |
|---|---|
| `requested` | Declared; nothing has been attempted yet |
| `attempted` | Initiated; result not confirmed |
| `executed` | Confirmed — **requires** an attestation |
| `refused` | Declined by its target, including a human |
| `failed` | Attempted; ended in error |

`actionStatus` is exposed at the top level of the output, like
`decision.outcome`: a `Switch` can route on it without navigating into
the record.

### The tested rerouting scenario

```
NeoMundi (Observe Stream, Runtime = On, Stop = Any Signal)
  → IF  {{ $json.decision.outcome === "satisfied" }}
       TRUE  → NeoMundi (Observe Stream)      ← REROUTING: a second,
       │        on your fallback model         measured generation
       │      → NeoMundi (Record Consumer Action)
       │            What the Workflow Did  = "reroute to fallback"
       │            Action Status          = Executed
       │            Attested by Observation ID = {{ $json.requestId }}
       FALSE → normal continuation
```

🟢 This is what distinguishes **rerouting** from a simple interruption:
the first stream stops *and* a second treatment runs, with its own
observation `request_id`.

### 🔴 Preparing to measure the consequences without claiming them

The `observation` block stores only **identifiers** and **time information** —
never compared values:

| Field | Meaning |
|---|---|
| `beforeRequestId` / `afterRequestId` | The **before** and **after** states, identified by their observation IDs |
| `windowMs` | The observation window you declare |
| `arm` | `control` · `experimental` · `unassigned` — **declared, never inferred**: an arm chosen after the fact is not an arm |
| `comparability` | What makes before and after comparable, one condition per line |
| `sufficientForComparison` | Whether there is enough information for a **later** comparison |
| `whatIsMissing` | If not, **what is missing**, explicitly named |

⚠ **`effectMeasured` is always `null`.** Having enough information to compare
is not the same as having performed the comparison. A measured variation would
not itself establish causality either, and the **10.6%** noise floor observed
across 284 paired turns is an **experimental datum**, not a universal threshold.

---

## 6. Known instrumental limitations

🔴 **No predictive capability has been demonstrated.** A signal indicates that
a **situation has changed**. It does **not** indicate that degradation will
follow. Detection is not prediction.

🔴 **No intervention effectiveness has been demonstrated.** A campaign of
**1,260 paid turns** established the opposite of an easy benefit: *a policy
that destroys the measurement cannot be evaluated using the measurement it
destroys*. And across 284 paired turns where the conditioned arm never
stopped, the two arms — **the same configuration** — disagreed on the
decision by **10.6%** through resampling alone. Any difference smaller than
this noise floor measures nothing.

🔴 **A measurement channel can fail without recovering.** `RUNTIME-EXT-30`,
**open**: a degraded coherence channel **never** recovers — neither while
idle, nor ten hours later, nor on a fresh request. An affected instance then
flags 100% of its traffic on a healthy instrument, **until it is restarted**.

🟢 **The measurement contract holds under this failure**: no number is
fabricated. The aggregate is **withheld** (`null`, never `0`),
`decision_basis` is `incomplete_measurement`, `measurement.status` is
`partial`, and coverage drops. All three axes agree. A `null` conveys
**meaning**; it is not merely a missing value.

⚠ **Unavailable measurements are explicitly reported, not guessed**:
`measured_signals`, `unmeasured_signals`, `measurement.missing_required`
and `evaluators.*.reason` identify each absence and its cause.

---

### Production qualification on 2026-12-12

The preregistered pilot `RUNTIME-QUALIF-PROD-P01` examined 160 streams. Mid-stream stability did not establish final stability (Spearman ρ 0.20, 95% CI −0.09 to 0.51). Final measurement flagged 19 of 20 invented topics. The intra-generation signal scored them as stable (0.84) because the factual evaluator runs at completion. For contradictions and topic switches, the last signal was within a few thousandths of the final score. Responses without drift averaged 2.45 reported changes per stream. `runtime: true` returned signals in 80 of 80 trials and omitting the flag returned none in 80 trials. No added latency was measured. Use the `done` decision for invention detection in this workflow.

## 7. What has been measured, and how to replay it

The chain was tested **end to end over a real socket** —
`test/e2e/runtime_chain.mjs`, 7 cases, all passing:

| What is established | Measurement |
|---|---|
| A signal arrives **before the end** | 3 signals, the first at **7 ms** over **102 ms** of reading, **264 fragments** seen |
| The contract is versioned and joinable | `neomundi.govern.signal/1.0`, `sequence` **1..3**, `requestId` = `done.request_id` |
| `runtime=false` makes the channel inert **without hiding the authorization ceiling** | 0 signals, `platform_and_account_allow` remains `true` |
| **Backward compatibility**: sending nothing = previous behavior | `resolved_from: "plafond"` in the original run (`non_demande` today), 0 signals, and the **stream vocabulary is identical** — 8 events, none added, none missing |
| A refusal is never silent | `resolved_from: "requete_refusee_par_plafond"`, `requested: true`, `enabled: false` |
| A consumer **decides before the end** | Stop at **15 ms** after 20 fragments, `ending: "stream_stopped_by_workflow"`, `done: null` |

```sh
# in govern-v3 — a real server, test doubles only at the network boundaries
python scripts/l10_serveur_de_chaine_reelle.py --port 8099 --plafond ouvert
python scripts/l10_serveur_de_chaine_reelle.py --port 8100 --plafond ferme
# here
npm run build && node test/e2e/runtime_chain.mjs
```

⚠ **The generation provider and the three evaluators are test doubles** —
otherwise the test would incur charges. Everything else is real: the route,
tri-state resolution, assembly of `done`, SSE framing, the socket, and
`consumeStream` as **published**.

🔴 **What this does not establish**: **propagation** is neither predictive
capability, intervention effectiveness, nor endurance qualification.
See §6.

---

## See also

- [`LIMITATIONS.md`](LIMITATIONS.md) — connector limitations, point by point
- [`examples/04_runtime_gouvernance_en_execution.json`](examples/04_runtime_gouvernance_en_execution.json) — the importable scenario above
- [`examples/03_intra_generation_two_arms.json`](examples/03_intra_generation_two_arms.json) — two arms for comparison

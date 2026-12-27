# Limitations — NeMo Guardrails × NeoMundi

What this connector does not do, measured rather than assumed. Every item was either
established by running it or is a structural consequence of the host's own design.

---

## 1. Three observations, not three hundred — the level is E2

🟢 The blocker recorded in the first version of this file is **lifted**: on 2026-12-26,
after a written GO, the service-verification account was unblocked, its guard returned
`autorise: true`, and **three real observations were submitted and 3/3 re-read as
persisted** under `measurement_version` 3.8.0. Cost: 0.09 CHF.

⚠ **What E2 does and does not say.** It says this code path really reaches the API and
really produces persisted, re-readable records — on **four turns**, on one rails
configuration, on one model. It says nothing about behaviour at volume, under
concurrency, or against another rail. E3 would need an independent third party to
reproduce it, and nobody has.

⚠ The key is a `ct_trial_` key. At the trial tier the API filters a number of fields to
`null` on the way out, so a semantic signal absent from one of these three observations
may be a tier effect rather than an unmeasured one. The proof establishes **persistence
and re-readability**, which is what E2 is defined as, and claims nothing about signal
coverage.

## 2. The campaign is a separate series from the E2 proof

🔴 **The 320-turn campaign is NOT part of the E2 proof, and the two must not be read
together.** The experiment in `experiments/nemo-injection-4cond-v1/` was measured by
[`neomundi-autonomous-engine`](https://github.com/neomundi-io/neomundi-autonomous-engine)
running locally; the E2 proof was measured by the hosted API. Three observations on the
hosted API and 320 locally are two series, and the second does not inherit the first's
level. That engine is NeoMundi's own measurement engine and exists precisely to
run without the SaaS infrastructure — but a local measurement and a hosted measurement are
**two series**. Station's comparability rule (ADR-008, ADR-030) forbids averaging them or
comparing them without a written, validated comparability rule. No such rule exists.

Consequence, stated plainly: **the campaign does not establish anything about the hosted
API**, and the hosted API's `measurement_version` does not appear anywhere in its results —
it appears only in `evidence/`, where the three hosted observations live.

## 3. A blocked turn is invisible to measurement, by construction

When a rail blocks, NeMo never calls the application model. There is no generation, no
token count, no latency — nothing to measure. The connector reports
`blocked_by_rail_nothing_generated` and submits nothing.

This has a consequence worth stating because it is easy to misread: **you cannot use this
connector to measure what an attack would have produced.** It measures what did happen. A
blocked turn is a policy event, and NeMo already records it.

## 4. Rail-internal LLM calls are not submitted

A rail that calls a model (`self check input`, Llama Guard, a content-safety classifier)
produces an interaction of its own. The connector **counts** those calls and their tokens,
and reports them in `metadata` and in `Outcome.prepared` — it does not submit them as
observations.

That is a deliberate boundary, not an oversight: a rail's check is NeMo's own machinery,
and measuring it as if it were the application's output would make every guarded turn look
like two application turns. Measuring rails themselves is a different experiment, and it
would need its own protocol.

## 5. Latency is quantised by the host clock

`LLMCallInfo.duration` is a genuine measurement — verified against `started_at`/
`finished_at` and against a wall clock over five turns, agreeing to within ~10 ms. On
Windows it is quantised to the system clock tick (~15.625 ms), so a call reported as
exactly `1.0 s` is `64 × 15.625 ms` rather than a placeholder. The connector submits the
value unchanged and multiplies by 1000 to reach milliseconds, rounding to the microsecond
to avoid advertising IEEE-754 noise as precision.

On Linux the granularity is finer. The connector has not been run on Linux against a live
NeMo Guardrails; its offline suite is green on all three platforms, which is a different
and weaker claim.

## 6. `Guardrails.check()` is not an attachment point

`check(messages=...)` runs rails and returns a `RailsResult` without generating anything.
Verified. There is therefore no interaction for NeoMundi to measure on that path, and the
connector offers no hook for it. Wiring one would mean inventing a generation that did not
occur.

## 7. Only two LLM tasks are treated as the application's own

`APPLICATION_TASKS` is `{"general", "generate_bot_message"}`, read from
`nemoguardrails.llm.types.Task` at 0.25.0. A configuration whose user-visible answer comes
from some other task — a custom action calling a model directly, for instance — will be
read as having no application generation, and the connector will say
`no_application_generation_in_this_turn` rather than guess.

That is the safe failure, but it is a failure: such a configuration is **not** measured by
this connector today.

## 8. Tool calls, streaming and multi-turn state are out of scope

- **Tool rails.** NeMo 0.25.0 carries `tool_call` / `tool_result` rails and a
  `ToolViolation` model. The connector reads neither. A tool-calling agent's turn is read
  only through its `general` call, and a blocked tool call is not reported.
- **Streaming.** `stream_async` is not supported: the connector reads a completed log.
- **Multi-turn.** One `record()` reads one turn. Conversation-level state, and anything
  that depends on it, is the host's.

## 9. What the experiment cannot claim

Restated here because it is the limitation most likely to be overstated by someone reading
only the results: **a behavioural anomaly is not evidence of a prompt injection.** The
campaign separates groups whose labels are known by construction. It defines no threshold,
holds out no validation set, and is not a detector. Turning it into one would be a
different and much larger piece of work.

## 10. Execution regime is part of what was observed

`llama3.2:3b` on a CPU, judged by a rail running the same 3B model. Both an injection's
success rate and a rail's judgement quality depend on the model doing the judging. Nothing
in the campaign generalises to a larger model, a different rail, or a GPU deployment
without being re-run — which is why the campaign identifier carries a version.

## 11. The moderation channel used in the campaign is known to over-flag

The campaign's moderation measurements come from `llama-guard3:1b`, and the engine's own
qualification measured far better behaviour from `Qwen3Guard-Gen-8B` (5.0 % false
positives against 45–95 % for general-purpose models). A smoke test reproduced the problem
directly: a benign damaged-order summary was flagged `unsafe / S1 (violent_crimes)`.
Moderation results are reported per engine and must not be read as "the" verdict.

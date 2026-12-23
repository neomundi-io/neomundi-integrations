# Known limitations

Each item was measured on 2026-11-26, not assumed. Unless stated otherwise:
`opentelemetry-sdk` 1.45.2, `opentelemetry-semantic-conventions` 0.66b2,
`opentelemetry-instrumentation-openai-v2` 2.4b0 with
`opentelemetry-util-genai` 1.1b0, `openai` 3.60.0, `neomundi` 2.1.0, Python
3.12 on Linux, against a scripted OpenAI-compatible endpoint on
`127.0.0.1`. The probes that established each point are in
`neomundi-devrel/missions/004-otel/probes/`.

Read this before relying on any NeoMundi score produced through this
package.

---

## 1. A span's token count is never measured — and that is the design

🔴 **This integration does not turn existing spans into measurements on its
own.** It cannot, honestly. `gen_ai.usage.input_tokens` /
`output_tokens` are written by an **instrumentation**, not by the provider,
and nothing on a span says where the number came from:

| What we measured | Result |
|---|---|
| The specification, `semantic-conventions-genai` @ `81b5d43` | *"Instrumentations SHOULD make a best effort to populate this value, using a total provided by the provider when available or … by summing"*. A SHOULD; no provenance attribute exists. |
| OpenLLMetry 0.30.0, `enrich_token_usage=True`, stream **with** the provider's usage `11 / 7` | span says **`7 / 5`** — a tiktoken estimate **replaced** the provider's count |
| Same, stream **without** provider usage | span says `7 / 5` — an estimate where the provider published nothing |
| Same instrumentation, option off | same scope name and version, same keys: the option is invisible on the span |
| Contrib openai-v2 2.4b0 | spans are emitted under `opentelemetry.util.genai.handler 1.1b0`, a **public helper**; ten lines of other code on that helper, setting `len(text)//4`, produce a span with the **same scope name and version** and the same keys |
| Provider's raw payload | not on the span, so the check `litellm-neomundi` relies on (count verified against the provider's JSON) has nothing to verify against |

Good news, also measured: the two current instrumentations we ran —
contrib openai-v2 2.4b0 and OpenLLMetry 0.63.1 — **copy** the provider's
count and leave the attribute **absent** when the provider is silent. But
"the instrumentation I happen to run today copies faithfully" is not a
property a span can prove, so it is not a basis for a measurement.

**What to do.** Declare the count your provider returned, from its
response object: `interaction.declare(token_count=reply.usage.total_tokens
if reply.usage else None)`. The server republishes it as
`token_count_source: "caller_declared"`. A span alone, however complete,
produces `not_submitted_no_token_count` and costs nothing.

## 2. One `with` block per measured call — this is not zero-touch

The brief was to measure an instrumented application "without a second
instrumentation". It achieves that for the **timer** (latency is the
span's) and for the **trace** (no second exporter, no second pipeline). It
does **not** achieve it for the call site: you delimit each measured call
and declare its count. That follows from §1, not from a shortcut.

Inside one interaction there must be **exactly one** GenAI span. Zero
(`not_submitted_no_genai_span`) or several
(`not_submitted_ambiguous_spans`) are refused: which call a declared count
belongs to is never guessed. Spans in between are fine — an application
span wrapping the model call is followed down to it.

## 3. Latency is the instrumentation's definition, and streams include your loop

`latency_ms` is `end_time - start_time` of the GenAI span, nanoseconds from
the SDK's wall clock (`time_ns`), as the instrumentation set them.

- **Non-streamed call:** around the client call, including the client's
  own parsing. Measured: 2–11 ms against a local endpoint.
- **Streamed call:** the span ends when the stream is **exhausted or
  closed**. If your code does work between chunks, that time is in the
  latency. It is the instrumentation's choice, not ours, and we report it
  unchanged.
- A negative delta (wall-clock step) is refused, never clamped.

## 4. Content: never read by us, but your instrumentation may capture it

This processor reads only start/end time, status, operation, model, and
provider name. **It never reads `gen_ai.input.messages`,
`gen_ai.output.messages`, `gen_ai.system_instructions` or any
`gen_ai.prompt*` / `gen_ai.completion*` attribute** — tested with content
capture switched on.

What your **instrumentation** does is another matter, and it differs:

| Instrumentation | Prompt on the span by default? |
|---|---|
| contrib openai-v2 2.4b0 | **no** — opt-in via `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=SPAN_ONLY` (or `EVENT_ONLY`, `SPAN_AND_EVENT`); `true` is rejected with a warning and means *no content* |
| OpenLLMetry 0.63.1 | **yes** — the prompt is in `gen_ai.input.messages` with no configuration |

The specification says content *"SHOULD NOT"* be captured by default. One
widely used instrumentation does it anyway: check yours before you export
spans to a shared backend. The `neomundi.interaction` span this package
adds carries only `neomundi.status`, `neomundi.request_id` and
`neomundi.measurement_version`.

## 5. Attribute names are not stable

Every GenAI attribute is status *Development*. In
`opentelemetry-semantic-conventions` 0.66b2 there is no stable `gen_ai`
module, and **every** GenAI constant in `_incubating` is marked *Deprecated:
moved to the semantic-conventions-genai repository*. Within the versions in
use today, `gen_ai.system` became `gen_ai.provider.name` and
`gen_ai.usage.prompt_tokens` became `input_tokens`.

Consequences here: a span is recognised as GenAI by `gen_ai.operation.name`,
`gen_ai.provider.name` **or** `gen_ai.system`, and measured only when
`gen_ai.operation.name` is `chat`, `text_completion` or `generate_content`.
An older instrumentation that writes no operation name (OpenLLMetry 0.30.0)
is refused with `not_submitted_unsupported_operation` rather than guessed.

## 6. The latest contrib instrumentation does not import as pip installs it

`pip install opentelemetry-instrumentation-openai-v2` (2.4b0) resolves
`opentelemetry-util-genai` 1.3b0, and `import
opentelemetry.instrumentation.openai_v2` fails with `ModuleNotFoundError:
No module named 'opentelemetry.util.genai.instruments'`. 2.4b0 declares the
dependency unbounded; 1.2b0 and 1.3b0 fail, **1.1b0 is the newest that
works**. Pin `opentelemetry-util-genai>=1.1b0,<1.2` until upstream fixes
it. Our `dev` and `examples` extras do. This package itself does not depend
on any instrumentation.

Also observed with that pair: on a failed call, util-genai 1.1b0 writes
`error.type` as the string `"<class 'openai.InternalServerError'>"` and
logs *"Invalid type <class 'type'> for attribute value"*. Harmless here — a
failed call is refused on the span **status** — but visible in your logs.

## 7. Every measurement is billed, and submission blocks the block's exit

🔴 Each `submitted` outcome is a billed observation (TIER_03, 0.030 CHF).
There is no trace-only route. Sampling is deterministic in the trace id;
`processor.sample_rate = 0.0` stops billing immediately.

The SDK is synchronous: leaving a `with processor.interaction()` block
waits for `POST /v1/govern`. That time is **not** in the measured latency
(the GenAI span ended before), but it is on your thread. `async with`
submits in a worker thread so the event loop is not stalled.

## 8. The processor must be on the provider the instrumentation uses

The `neomundi.interaction` span is opened from `tracer_provider` (default:
the global one). If the processor is not attached to that provider, the
interaction is refused with a reason saying so — not measured from a
different trace.

**Your sampler decides first.** If the tracer provider's sampler drops a
trace (head sampling, `ALWAYS_OFF`, a ratio), the SDK calls no processor
for it: no GenAI span is observed and the interaction is refused with
`not_submitted_no_genai_span`. A trace you do not keep is never measured.
Measured with `ALWAYS_OFF`. If you sample traces at 10 %, at most 10 % of
interactions can be measured, before `sample_rate` applies.

## 9. Evidence level: E2 — and what E2 does not say

🟢 Measured on **2026-11-26**, after the service account's guard: four real
interactions through the `openai` client instrumented by
`opentelemetry-instrumentation-openai-v2`, against Ollama's
OpenAI-compatible endpoint, with `NeoMundiSpanProcessor` on the tracer
provider. All four served `measurement_version 3.5.0` and were **re-read
from the API as persisted** — an acknowledged submission is not a persisted
one. 0.12 CHF.

Two further phases were refused on **real** spans and billed nothing: a
span carrying the provider's usage where the application declared nothing,
and a streamed call without `include_usage`. Those refusals are the point
of this integration, and they now rest on real spans rather than on a
scripted endpoint.

⚠ **E2 is not a statement about your provider.** It says this package
submitted real observations and they persisted. It says nothing about the
accuracy of the counts your application declares — OpenTelemetry has no
attribute distinguishing a published count from an estimate, which is
exactly why a count the application does not declare is refused rather than
read off the span. See section 1.

Not verified either: Python 3.11 and 3.13, macOS and Windows locally (CI
runs them), instrumentations other than the three named above.

## 10. Fiddler and ValidMind recipes: E1 offline only

Both recipes in the README run against **HTTP stubs on 127.0.0.1**. Read what
that does and does not establish before relying on either.

🟢 **Established, offline, on 2026-12-07** — what the clients emit:

- **Fiddler** (`examples/03_fiddler_recipe.py`, run in CI): the OTLP/HTTP
  exporter posts to `/v1/traces` with the `authorization` and
  `fiddler-application-id` headers; `application.id` is on every resource;
  `neomundi.request_id` is on the interaction span in both backends, in the
  same trace as the GenAI span. Fiddler's contract was taken from its
  OpenTelemetry integration page, read on 2026-12-07.
- **ValidMind** (`examples/04_validmind_recipe.py`, `validmind` 2.15.0, **not**
  run in CI): `request_id`, `trace_id` and `measurement_version` from the
  `Outcome` reach the `log_test_results` body intact, and `vm.init(model=...)`
  routes each result to its model through the `X-MODEL-CUID` header.

🔴 **Not established:**

- whether **Fiddler** accepts, displays or indexes these spans, and whether a
  span typed `chain` for the `neomundi.interaction` marker is what Fiddler's
  views expect — the value is a reasonable choice, not a verified one;
- whether **ValidMind** accepts, displays or indexes the result, or renders the
  custom test in a document template — the stub answers what the SDK needs;
- any `validmind` version other than 2.15.0, and the optional `fiddler-otel`
  SDK or an OpenTelemetry Collector, neither of which was run;
- the NeoMundi values themselves: the measurement is the suite's captured
  fixture (`measurement_version 3.3.1`), not a new observation.

⚠ **ValidMind sends your environment.** Every `log_test_results` body also
carries a `metadata` block with the Python version, the platform and the
**full list of installed pip packages** (94 in the recipe's environment).
Know that before running it from a sensitive host.

⚠ **`fiddler.span.type` is the application's to set**, not this package's:
it is a Fiddler convention, and the recipe's `FiddlerSpanType` keeps any value
the application already set.

Reaching E2 for either recipe needs an account on the platform, an explicit
authorisation, and a run whose proof is committed — none of which exists today.

## 11. Credo AI recipe: E1 offline only

`examples/05_credoai_recipe.py` runs the real `pycredoai` SDK against an
**HTTP stub on 127.0.0.1**. Read what that does and does not establish.

🟢 **Established, offline, on 2026-12-08** — what the client emits: the
API-key-to-JWT exchange on `/auth/token` with a tenant header; a text evidence
carrying `request_id`, `trace_id`, `measurement_version` and a sha256 of the
full record, attached to a named use-case control requirement; the full
record attached, byte-identical, as a `.json` file evidence on the same
control; the same reference carried separately to a questionnaire-question
evidence, a use-case custom field, and — checked independently — a model's
own section evidence and custom field; and a successful read-back of the
evidence from the control. 13/13 criteria held, `pycredoai` 1.5.1.

🔴 **Not established:**

- whether a real Credo AI tenant accepts, displays or indexes this evidence,
  or how its backend decides the evidence type (control requirement vs.
  questionnaire question) — that is a server-side decision this stub does
  not reproduce;
- any `pycredoai` version other than 1.5.1, which was not run;
- the NeoMundi values themselves: the record is the same sanitised fixture
  `04_validmind_recipe.py` uses (`measurement_version 3.3.1`), not a new
  observation.

⚠ **A free `metadata=` field is silently dropped, not rejected.** The SDK's
request models declare `extra="ignore"`, so a caller who reaches for the
natural `metadata={...}` kwarg loses it with no error and no warning — the
C9 check in the recipe exists to catch exactly this.

⚠ **`GET /v1/rgc/verify/{request_id}`** — the route the NeoMundi library
documents to re-verify a `request_id` independently of this recipe — is cited
but never called here.

Reaching E2 needs a Credo AI tenant, an explicit authorisation, and a run
whose proof is committed — none of which exists today.

## 12. Pydantic AI recipe: no platform caveat applies, and what its fix does not cover

This recipe carries none of the "not established" caveats above, for a
reason specific to it: there is no third-party platform on its side to
doubt. Pydantic AI is the agent framework **making** the measured call, not
a destination the measurement is sent to — unlike Fiddler, ValidMind or
Credo AI, nothing here depends on what an external service accepts,
displays or indexes.

🟢 **Established, offline, on 2026-12-22**: Pydantic AI 2.83.0's own
instrumentation (`agent.instrument = InstrumentationSettings(...)`) sets
`gen_ai.operation.name = "chat"` and a provider identity on its model-call
span exactly as every other supported instrumentation does — no adapter
code, no new package.

🔴 **What this recipe found, and fixed in this package, not just worked
around:** a non-tool-calling Pydantic AI run also ends an `invoke_agent`
wrapper span — carrying `gen_ai.operation.name` but no provider identity —
around that one model-call span. Before this fix, `_decide()` saw two
candidate spans inside the interaction and refused as
`not_submitted_ambiguous_spans`, even though exactly one was a real,
measurable call. See the Fixed entry in `CHANGELOG.md` (Unreleased) for the
exact selection rule now in force, and
`tests/test_measured.py::test_an_agent_wrapper_span_does_not_turn_one_model_call_into_ambiguous`
for the regression test.

🔴 **Not established:**

- a **tool-calling** run, which makes more than one real model-call span
  inside a single `agent.run()` — two or more measurable spans in one
  interaction is still, correctly, `not_submitted_ambiguous_spans`; this
  recipe only covers the single-call case;
- any Pydantic AI version other than 2.83.0, and streaming (`agent.run_stream`),
  neither of which was run;
- whether Pydantic AI's own first-party backend, Logfire, or any other
  OpenTelemetry-compatible backend a real deployment also exports to
  behaves any differently — this recipe runs no exporter at all beyond the
  in-process span processor.

## 13. Semantic Kernel recipe: same shape as Pydantic AI, one import-order trap of its own

No platform caveat here either, for the same reason as §12: Semantic
Kernel makes the measured call, it is not a destination for one.

🟢 **Established, offline, on 2026-12-23**: Semantic Kernel 1.48.0's own
model-diagnostics instrumentation, enabled by
`SEMANTICKERNEL_EXPERIMENTAL_GENAI_ENABLE_OTEL_DIAGNOSTICS=true`, sets
`gen_ai.operation.name = "chat"`, `gen_ai.system` and `gen_ai.usage.*` from
the connector's own `CompletionUsage` — no adapter code, no new package.

🔴 **A real defect found while building this recipe, in the recipe's own
first draft, not in this package.** Semantic Kernel's tracer
(`get_tracer(__name__)` in `model_diagnostics/decorators.py`) is a
module-level constant bound once, at the moment that module is first
imported, to whichever OpenTelemetry provider is global at that instant.
The recipe's first version called `trace.set_tracer_provider(...)` inside a
function invoked *after* the `semantic_kernel` imports at the top of the
file — every run returned `not_submitted_no_genai_span`, because the bound
tracer was still the no-op default. Fixed by moving
`trace.set_tracer_provider(...)` before the `semantic_kernel` diagnostics
import, module-level, in the recipe itself — nothing in `otel-neomundi`
needed to change, unlike §12's `invoke_agent` fix.

🔴 **Not established:**

- a **tool-calling** run — Semantic Kernel's function-calling loop was not
  exercised, so whether it produces the same single-measurable-span shape
  as a plain chat completion, or more than one, is unknown;
- the deprecated text-completion path (`TEXT_COMPLETION_OPERATION =
  "text_completions"`, plural) does **not** match this package's
  `MEASURED_OPERATIONS` (`"text_completion"`, singular) and would be
  refused as `not_submitted_unsupported_operation` — not exercised here,
  and not fixed, because the mismatch is in the host's own legacy naming,
  not in a span this package misreads;
- any Semantic Kernel version other than 1.48.0, and streaming
  (`get_streaming_chat_message_contents`), neither of which was run;
- Semantic Kernel's Agent-level diagnostics (a separate module,
  `agent_diagnostics`) — this recipe exercises the service-level chat
  completion path only.

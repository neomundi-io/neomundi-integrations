# Known limitations

Each item below was established by reading OpenGateLLM's own source and
documentation (see [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md)
for citations), not assumed. Read this before drawing a conclusion from
anything this connector produces.

---

## 1. Content (prompt/completion text) is never available — by the host's own design

OpenGateLLM states explicitly, in its own documentation, that prompt and
response content is excluded from both its request logs
(`docs/.../features/usage/inference_monitoring.mdx`) and its optional
Langfuse integration (`docs/.../langfuse.mdx`). No attachment point inside
this stack — the `usage` table, `/metrics`, `GET /v1/usage`, or Langfuse —
ever carries text. This connector can verify routing, token accounting,
cost and latency behaviour; it cannot verify content-level claims (e.g.
"did provider X actually receive prompt Y"). That would require
instrumenting at the HTTP layer in front of the gateway instead — a
separate, still non-intrusive, attachment point, not built here and not
planned unless a concrete need for it is confirmed.

**Concrete consequence on the NeoMundi side**: `MeasurementSink` calls
`NeoMundiClient.govern()` without `llm_prompt`/`llm_response` — those
parameters are what trigger NeoMundi's own semantic/governance checks
(coherence, moderation, factuality). Every observation this connector
submits is therefore, structurally and always, one where
`result.measurement_incomplete` is true and semantic signals read
`not_attempted` — never a defect of a given call, a property of this
connector's entire traffic. Anyone reading its measurements should expect
`stability_score`/`g_final`/`governance.decision` to never reflect content
quality here; only the token/latency/cost signals this connector actually
has are meaningful.

## 2. The token count comes from the host, and the host only records successes

`usage` rows carry `prompt_tokens`/`completion_tokens`/`total_tokens` as
reported by the upstream provider through OpenGateLLM's own accounting —
this connector never estimates a count OpenGateLLM did not already record.
More importantly: **OpenGateLLM's `usage` table is populated only for
requests that complete successfully** (confirmed by reading
`api/infrastructure/postgres/_postgresusagerepository.py` and the usage
monitoring docs). A failed, errored, or timed-out call leaves no row at
all. This connector therefore measures a gateway's *successful* traffic
only — it cannot currently surface an error rate, a timeout rate, or any
failure-mode signal from the `usage` table alone. The `/metrics` Prometheus
endpoint does carry a `status_code` label and could, in principle, serve as
a secondary cross-check for failure volume (aggregate only, no per-request
detail) — not yet wired in.

## 3. Every measurement is billed

There is no trace-only route. No sampling policy has been set yet (see
`INTEGRATION.yaml` → `billing`); this must be decided, and a kill switch
put in place, before pointing this connector at any instance with
sustained traffic.

## 4. What is not measured at all

- **OpenGateLLM's internal routing decision logic** (why a given router
  picked a given provider) — the `usage` row records the outcome
  (`provider_model_name`), not the decision process.
- **OpenFGA authorization outcomes** — out of scope; this connector never
  touches the authorization layer.
- **Anything about the institutional Albert API instance.** This connector
  is built and qualified exclusively against a self-hosted test instance.
- **Truth.** NeoMundi verifies the integrity and authenticity of a record.
  It does not verify that the answer was correct.

## 5. No index on `created` — the cursor is `id`, not a timestamp

A real `\d usage` against a running instance (2026-12-24) showed the only
index on this table is the primary key, `usage_pkey PRIMARY KEY
btree(id)` — there is **no index on `created`**, composite or otherwise.
An earlier revision of this connector paginated on `(created, id)`,
which would force a sort or sequential scan on every poll as the table
grows. The poller now paginates on `id` alone (a plain auto-increment
integer, also confirmed against the real schema — not the UUID an
earlier revision assumed it might be), which is both correct for "observe
after execution" (insertion order) and the one query shape that actually
uses the existing index. See
[docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §9.

## 6. Independent readback — established 2026-12-24, same day as E2

`GET /v1/govern/{request_id}` independently re-fetches a stored
observation — undocumented in the SDK's own method list
(`govern`/`govern_stream`/`stream`/`trace`/`verify`/
`verify_audit_certificate`), found by trying the REST-symmetric
counterpart of the route that created the observation. All 5 real
observations were re-fetched this way: HTTP 200, `latency_ms` matching
the original submission exactly for every one. `NeoMundiClient.verify()`
answers a different question (RGC contract signature validity, not plain
existence) and correctly returns `valid=None` since no contract was ever
requested — that is not a readback failure, just the wrong tool for this
question. See `evidence/e2_qualification_20261224T140600Z.json` →
`readback` for the full method search, including the four other routes
tried that do not work for this.

## 8. Duplicate prevention is scoped to one cursor store, never cross-instance

Confirmed by tripping it for real (2026-12-24, not a planted test): a
second poller process started against the same `usage` table with a
fresh, empty cursor **genuinely re-submitted** 10 already-measured rows
as 10 new, distinct NeoMundi observations with new `request_id`s.
`POST /v1/govern` is documented as non-idempotent (the SDK's own
README: "each call creates an observation and debits a quota") and does
not deduplicate by OpenGateLLM `usage.id` or by content — there is
nothing on NeoMundi's side to catch this. Deduplication holds *only*
within the single `FileCursorStore` path a deployment actually shares
across every restart; running two pollers (or one restarted against the
wrong/missing cursor file) against the same OpenGateLLM instance **will**
double-bill. Operational guidance: exactly one cursor-store path per
OpenGateLLM instance, never zero (defaults to in-memory, replays
everything on restart — see §2 above), never two. See
`docs/QUALIFICATION_PLAN.md` §2 for the full experiment.

## 9. Maturity

19 offline tests, green on all 6 CI matrix legs (Linux/macOS/Windows ×
Python 3.12/3.13 — run 51533576341, 2026-12-24). **5 real observations**,
submitted 2026-12-24 against a self-hosted OpenGateLLM test instance
(OVHcloud) via the NeoMundi service-verification account, independently
re-fetched and confirmed persisted — see
`evidence/e2_qualification_20261224T140600Z.json`. Evidence level **E2**:
real execution against production, proof committed, readback closed.
Five real defects found and fixed by running, not by review: a
latency-unit assumption, an `id`-type/cursor-indexing assumption, a
read-only-role enforcement gap (closed same day — see
`docs/QUALIFICATION_PLAN.md` §1), an upstream `compose.example.yml`
gap (the `playground` service has no path to the real `REDIS_PASSWORD`,
causing it to come up `unhealthy` the moment a non-default password is
used — fixed on this deployment's own `compose.yml`, not upstream), and
a documentation error of this connector's own (§2 above still claimed
`/metrics` was unauthenticated; it requires a Bearer token, corrected in
`docs/ARCHITECTURE_DECISION.md` §11 as a dated addendum rather than a
silent edit). See
[docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §9-§12 and
[CHANGELOG.md](CHANGELOG.md). Reaching **E3** requires independent
reproduction, not attempted yet.

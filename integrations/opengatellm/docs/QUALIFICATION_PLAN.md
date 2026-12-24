# Qualification plan

Written as a **protocol** before any test instance existed, so that
qualification was not designed after the fact to fit whatever happened
to run. See [docs/ARCHITECTURE_DECISION.md](ARCHITECTURE_DECISION.md) for
why the `usage` table was chosen, and [LIMITATIONS.md](../LIMITATIONS.md)
for what this connector structurally cannot measure (content, failed
requests).

🟢 **First real pass run 2026-12-24** against a self-hosted OVHcloud test
instance — see `evidence/e2_qualification_20261224T140600Z.json` and
[docs/ARCHITECTURE_DECISION.md](ARCHITECTURE_DECISION.md) §9. Checked
items below are marked `[x]` with what was actually established; unmarked
items remain genuinely open, including one this first run exposed itself:

🟢 **Gap found and closed the same day**: the first real run connected
as the `postgres` superuser (the only credential the deployment had
created). Before calling axis 1 closed, a dedicated `ro_user` role was
created (`GRANT SELECT ON usage TO ro_user`, nothing else) and two
things were confirmed separately: raw SQL `INSERT`/`DELETE` against
`usage` as `ro_user` both returned `permission denied for table usage`
from Postgres itself (not just "the code never tries to"), and the
connector's own `UsageTablePoller` connects and queries successfully
under that same role. Both items of §1 are now genuinely closed.

The mission asks for five qualification axes. Each gets a concrete,
falsifiable check below — not a promise, a test.

## 1. Non-intrusion

**Claim to verify**: zero modification of OpenGateLLM, zero participation
in the request path.

- [x] **2026-12-24.** Diff the deployed OpenGateLLM image/config against
  the stock `ghcr.io/etalab-ia/opengatellm/api:latest` +
  `compose.example.yml`: identical except two deliberate, documented
  deployment-side changes — `env_file: .env` added to `api`/`db-migrate`
  (required for the custom `POSTGRES_PASSWORD` to actually reach them;
  see ARCHITECTURE_DECISION.md §9) and every port bound to `127.0.0.1`
  instead of `0.0.0.0`. No OpenGateLLM source file was touched.
- [x] **2026-12-24.** Confirm a dedicated read-only role refuses a
  write: `ro_user` created (`GRANT SELECT ON usage`, nothing else). Raw
  SQL `INSERT`/`DELETE` against `usage` as `ro_user`: both
  `permission denied for table usage`, from Postgres itself. The
  connector's own `UsageTablePoller` connects and queries successfully
  under the same role (0 rows expected and returned — cursor already
  past the 5 real rows from the first run).
- [x] **2026-12-24, real concurrent load.** 20 real requests
  (concurrency 5) against OpenGateLLM alone: `mean=11.16s p50=10.61
  p90=18.34 max=24.03 min=2.52`. A second batch of 20, **with the real
  connector genuinely polling concurrently** (confirmed by timestamp
  overlap, not assumed — see `docs/EXPERIMENTATION_MATRIX.md` "timing
  correction" for the first attempt that was NOT actually concurrent and
  was redone): `mean=11.37s p50=11.07 p90=19.72 max=21.60 min=2.65`.
  Distributions are statistically indistinguishable (instrumented is
  marginally faster on several percentiles — normal LLM-inference
  variance, not a real effect). OpenGateLLM's own `/metrics` confirms
  65/65 requests at `2xx` across the whole session, no discrepancy.
- [x] **2026-12-24.** `pg_stat_activity` filtered to `usename='ro_user'`
  showed **zero held connections** between polls — `UsageTablePoller`
  opens one connection per `run_once()` and closes it in a `finally`
  block, so there is never a long-lived read lock to contend with
  `PostgresUsageRepository.save_record()`'s own fire-and-forget write.

## 2. Traceability

**Claim to verify**: every submitted NeoMundi observation can be traced
back, unambiguously, to the exact OpenGateLLM `usage` row it came from,
and vice versa.

- [x] **2026-12-24, 5/5 rows.** `SubmissionResult.request_id` (NeoMundi)
  and the source row's `request_id`/`id` (OpenGateLLM), plus the
  client-observed `response_id` from the original HTTP call, all
  recorded together per row in `evidence/e2_qualification_20261224T140600Z.json`
  → `records[]` — a full, joinable chain:
  NeoMundi `request_id` ↔ `usage.id` ↔ OpenGateLLM `request_id` ↔
  client `response_id`, not separate unlinked logs.
- [x] **2026-12-24, confirmed by a real mistake, not a planted test.**
  A second poller process was started with a **fresh, empty cursor
  file** (`after=0`) against the same `usage` table already measured by
  a first poller with its own persisted cursor. Result: rows 1-10 were
  **genuinely re-submitted as 10 new, distinct NeoMundi observations**
  with new `request_id`s — the NeoMundi API does not deduplicate by
  underlying content or by OpenGateLLM `usage.id`; `POST /v1/govern` is
  documented as non-idempotent (SDK README: "each call creates an
  observation and debits a quota"), and that is exactly what happened.
  **Real finding, not hidden**: duplicate prevention is scoped to *one*
  cursor store shared across every poller instance — the connector
  gives no cross-instance or cross-cursor-store protection. Operating
  more than one poller (or restarting one with the wrong/missing cursor
  file) against the same `usage` table **will** double-bill. Documented
  in `LIMITATIONS.md` §8 and the deployment guidance now says exactly
  one `FileCursorStore` path per OpenGateLLM instance, never zero, never
  two.
- [x] **2026-12-24, genuine kill + restart, not simulated.** A poller
  (`batch_size=1`, so one row per cycle) was interrupted mid-batch via
  a real process termination (not a mock) after committing 7 of 10
  fresh rows (cursor persisted at the 7th). A **brand-new process**,
  same cursor file, resumed and processed exactly the remaining 3 rows
  (8th, 9th, 10th) — confirmed by distinct OS process IDs in the log
  (28876 killed → 31116 resumed) and by the cursor file's content at
  each step. Total: 10/10 processed, **zero loss, zero duplication**,
  for this correctly-seeded single-cursor case (contrast with the
  cross-instance case above).

## 3. Resilience

**Claim to verify**: a failure in either dependency (OpenGateLLM's DB, the
NeoMundi measurement backend) degrades predictably and recovers without
data loss or silent corruption.

- [x] **2026-12-24, real process kill.** See §2 above (same experiment
  covers both axes): a real `TaskStop` (process termination) mid-batch
  left the cursor at the last *confirmed* row, never advanced onto the
  interrupted one; a fresh process resumed from exactly there.
- [x] **2026-12-24, real invalid credential, real network call.** The
  poller was pointed at the real NeoMundi API with a deliberately wrong
  key: raised `neomundi.AuthenticationError` (real HTTP 401, real
  `request_id` from the server), propagated — not swallowed — and the
  cursor stayed at its pre-call value. This is the real failure mode
  `INTEGRATION.yaml`'s refusal table names ("measurement backend
  unreachable... the same rows are retried on the next cycle").
- [x] **2026-12-24, real container restart.** `docker compose restart
  postgres` was run against the live stack. Postgres recovered to
  `healthy` before the next poll attempt landed (the restart itself was
  faster than the follow-up call could be issued), so the **exact**
  connection-refused instant was not captured directly — honestly
  flagged, not papered over. What **was** confirmed: the whole stack
  (`api`, `openfga`, `playground`, `redis`) stayed `healthy` throughout
  and never itself restarted, and the poller's very next real call
  succeeded cleanly against the recovered database with no manual
  intervention. The invalid-credential test above already demonstrates
  the connector's actual behaviour on a real failure (raise, no cursor
  advance) -- poller.py has no except around either the DB connect or
  the per-row submit, by design: an unhandled exception simply stops
  before self._after is ever reassigned, whether it originates in the
  DB connection or in the NeoMundi call.

## 4. No regression

**Claim to verify**: running this connector does not change OpenGateLLM's
own observable behaviour or its own reported metrics.

- [x] **2026-12-24.** `docker compose ps` / `curl /health` checked
  repeatedly across ~3 hours of connector activity (load tests,
  interruption tests, a Postgres restart): `api`, `openfga`, `redis`,
  `postgres` stayed `healthy` throughout; `playground` needed one real
  fix unrelated to the connector (the `compose.example.yml` Redis-auth
  gap — see ARCHITECTURE_DECISION.md §10), after which it too stayed
  `healthy`. No image file ships a separate test suite to run here.
- [x] **2026-12-24.** OpenGateLLM's own `/metrics` after the full
  session: `ogl_inference_requests_total{status_code="2xx"} = 65.0`,
  `ogl_http_requests_total{handler="/metrics",status="4xx"} = 2.0` (the
  two *unauthenticated* probes made before discovering `/metrics`
  itself requires a Bearer token — a real correction to this connector's
  own earlier assumption that it was open; see `docs/
  ARCHITECTURE_DECISION.md` §11). 65 real client-side requests were
  sent across the session; 65 is exactly what OpenGateLLM reports —
  no discrepancy, no connection-pool exhaustion signal.

## 5. Performance

**Claim to verify**: the connector's own resource use and the delay
between a request completing and its measurement being submitted
("freshness") are both acceptable and reported honestly, not assumed.

- [x] **2026-12-24, real timings across 38+ cycles.** `batch_size=50`,
  2s poll interval, under concurrent real load: `poll_duration_s`
  min=0.098s max=11.392s mean=0.415s (the max corresponds to a cycle
  that had to submit several backlog rows sequentially — each
  `govern()` call is a real network round-trip, so N rows in one cycle
  costs roughly N network calls, not a batched write). `batch_size=1`
  cycles (the interruption test): consistently sub-second per row.
- [x] **2026-12-24.** End-to-end freshness measured directly from the
  interruption-test log: a row's `usage.created` to its confirmed
  `SubmissionResult` was consistently **under 2 seconds** (bounded by
  the poll interval itself, since each cycle immediately processes
  whatever is new) — this is the number to quote for "how stale can a
  measurement be": `poll_interval + one_submission_call`, not the
  `created`-to-now wall clock a naive read might suggest.
- Not captured this session: direct OS-level CPU/RSS sampling of the
  poller process (`tasklist`/`wmic` could not catch it mid-run from
  this environment, tried twice) — `poll_duration_s` is the resource
  proxy actually measured; the process is a single-threaded Python
  client making one DB query and N sequential HTTPS calls per cycle,
  no heavy computation, but that description is not a measurement.
- [x] **2026-12-24.** Confirmed the real schema has **no index on
  `created`** at all (`\d usage`: only `usage_pkey PRIMARY KEY
  btree(id)` plus FK indexes) — the original `(created, id)` cursor
  would have forced a sort or sequential scan on every poll as the
  table grows. Fixed by pivoting the cursor to `id` alone, which uses
  the primary key index. Not yet done: an `EXPLAIN ANALYZE` of the
  actual `id`-based query at a realistic row count (5 rows is too few
  to show a plan difference) — worth re-checking once real traffic
  volume exists.

## What this plan deliberately does not cover

- Content-level fidelity (LIMITATIONS.md §1) — out of reach by
  construction, not a qualification gap to close here.
- Anything about the institutional Albert API instance.
- A sampling/cost policy (VALUE.md §4) — sized only once real traffic
  volume from a test instance is observed, not guessed in advance.

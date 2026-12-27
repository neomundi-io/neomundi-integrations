# Changelog

Published [opengatellm-neomundi 0.1.0](https://pypi.org/project/opengatellm-neomundi/0.1.0/) on 2026-12-27.

## 0.1.1

Correct the PyPI installation instructions. The package is available with `pip install opengatellm-neomundi`. No runtime changes.

## Development notes (2026-12-24 evening — deep qualification + experimentation)

- **Deep qualification, real measurements** (`docs/QUALIFICATION_PLAN.md`
  fully filled in): real concurrent load test (20 req × concurrency 5)
  with a *verified-overlapping* instrumented run (the first attempt was
  not actually concurrent — caught via timestamps, redone); real
  process-kill-and-resume interruption test (7+3=10/10, zero loss, zero
  duplication); a real cross-instance duplicate-submission finding
  (tripped by accident, documented as a real scoped limitation, not
  hidden); a real invalid-credential resilience test; a real Postgres
  container restart; `pg_stat_activity` confirming no held locks;
  OpenGateLLM's own `/metrics` cross-checked (65/65 requests match).
- **A 5th real bug**: `/metrics` requires a Bearer token — a correction
  to this connector's own earlier (wrong) claim that it was open.
- **`docs/EXPERIMENTATION_MATRIX.md`**: the strategic-priority
  OpenGateLLM-alone-vs-NeoMundi comparison. A separate, client-side,
  content-aware harness (not the connector, not deployed to production)
  found real, citable factual errors in 6 of 8 identical real calls
  about RSA paperwork — including three different runs citing three
  different (therefore wrong) Cerfa form numbers for the same real
  form, confirmed by reading the raw response text, not just the
  evaluator's score. Raw data committed under `experiments/`.
- `LIMITATIONS.md` §8 (cross-instance duplicate prevention) added;
  `ARCHITECTURE_DECISION.md` §11-§12 added.

## Development notes (2026-12-24 afternoon)

- **Independent readback closed.** `GET /v1/govern/{request_id}`
  (undocumented in the SDK) independently re-fetches a stored
  observation. All 5 real observations re-confirmed, `latency_ms`
  matching the submission exactly. `observations_verified_persisted`
  raised 0 → 5 in `INTEGRATION.yaml` and in the evidence file.
- **Fourth real bug, found by re-checking container health**:
  `playground` came up `unhealthy` (`Unable to connect to Redis:
  invalid username-password pair`) — upstream `compose.example.yml`
  never gives that service a path to the real `REDIS_PASSWORD`. Fixed
  on this deployment's own `compose.yml`.
- **Infra hardening**: `ufw` enabled (was inactive — port-binding to
  `127.0.0.1` was the only control); confirmed SSH key-only, no lockout.
  Dedicated `ro_user` Postgres role created and confirmed to refuse
  writes; the real poller re-run successfully under it.
- Audited and merged all open PRs (#1-#3 superseded by #4, now merged;
  `neomundi-technical-architecture` #460 and #461 fixed — a genuine dead
  link `registre_controles.py` control 6 correctly refused — and
  merged).
- Cost estimate for keeping the instance through 2027-01-13: **~€53.71
  incl. VAT**, from OVHcloud's own public catalog price for `c3-8`
  (€0.0913/h excl. tax), not a guess.

## Initial development

- Repository created. Scaffolded from `neomundi-integrations/templates/integration/`,
  following that catalogue's conventions. No code yet — design only.
- `docs/ARCHITECTURE_DECISION.md`: integration point chosen (OpenGateLLM's
  `usage` Postgres table, read-only, external, post-hoc) after auditing
  `etalab-ia/OpenGateLLM` directly. Evidence level: E0.
- `INTEGRATION.yaml`, `README.md`/`README_FR.md`, `LIMITATIONS.md`,
  `VALUE.md` written to catalogue conventions, honestly marked as
  pre-execution.
- First implementation: `UsageRow`, `MeasurementSink` (thin, injectable
  client of `neomundi.NeoMundiClient`, never sends `llm_prompt`/
  `llm_response` since OpenGateLLM never makes content available),
  `UsageTablePoller` (read-only, cursor-based, retry-safe on backend
  failure). 12 offline tests, all passing locally, no key/network/DB
  required (`PYTHONPATH=src python -m pytest tests`). CI matrix added
  (Linux/macOS/Windows × Python 3.12/3.13).
- `examples/01_dry_run.py`: runnable, offline demonstration of one poll
  cycle against in-memory fakes — explicitly not a measured result.
- Evidence level raised **E0 → E1**: CI run
  [51533576341](https://github.com/neomundi-io/neomundi-opengatellm-connector/actions/runs/51533576341)
  confirmed green on all 6 matrix legs (ubuntu/windows/macos × Python
  3.12/3.13), not just the local run. E2 needs real execution against a
  running OpenGateLLM instance — blocked on infra, not engineering.
- `docs/QUALIFICATION_PLAN.md`: the five mission qualification axes
  (non-intrusion, traceability, resilience, no regression, performance)
  written as a falsifiable protocol, before any test instance exists —
  nothing in it is a result.
- `cursor_store.py` (`CursorStore`, `InMemoryCursorStore`,
  `FileCursorStore`): closes a resilience gap the qualification plan
  named while writing it — `UsageTablePoller` now persists its cursor
  after each confirmed row, so a process restart resumes instead of
  replaying everything. 7 new offline tests (19 total, still green
  locally; CI re-run pending on this branch).
- `docs/USE_CASE_DRAFT.md`: drafts the eventual public Use Case catalogue
  entry, explicitly marked not-for-publication until a real DINUM
  engagement is confirmed — see the file for why publishing it now would
  itself violate the mission's own constraint.
- **Evidence level raised E1 → E2, 2026-12-24.** Deployed a real
  self-hosted OpenGateLLM test instance (OVHcloud Public Cloud, GRA11,
  flavor `c3-8`, isolated from production and from `neomundi-assistant`'s
  own resources), sent 5 synthetic public-administration-style prompts
  through it, and ran the actual connector against the real `usage`
  table and the real NeoMundi API via the service-verification account.
  5/5 submitted. Proof: `evidence/e2_qualification_20261224T140600Z.json`.
  Three real bugs found and fixed by this run, not by review:
  - **Latency unit**: `usage.latency` is already milliseconds; a
    previous revision wrongly multiplied by 1000.
  - **`id` type and cursor indexing**: `usage.id` is a plain
    auto-increment integer (not a UUID), and the real schema has **no
    index on `created`** — only the primary key on `id`. The poller's
    cursor was redesigned around `id` alone, which both matches reality
    and uses the existing index; `models.py`/`cursor_store.py`/tests
    updated to match (19 offline tests, all still green).
  - **Read-only enforcement gap, found and closed the same day**: the
    first real run used the Postgres superuser, not a dedicated
    read-only role. A `ro_user` role (`GRANT SELECT` only) was created;
    raw SQL `INSERT`/`DELETE` against it both returned `permission
    denied for table usage` from Postgres itself, and the connector's
    own poller was re-run successfully under that same role.
  - Also fixed on the deployment side (not upstream): OpenGateLLM's own
    `compose.example.yml` needs `env_file: .env` added to `api`/
    `db-migrate` for a custom `POSTGRES_PASSWORD` to actually reach
    those services; the OVHcloud AI Endpoints provider URL must be the
    bare base, not `/v1`-suffixed (OpenGateLLM's adapter appends it).
  - The provisioning OVHcloud API token was revoked (`POST /auth/logout`)
    immediately after the instance reached ACTIVE and passed its first
    health check, and the revocation was independently confirmed by a
    follow-up call failing — before any qualification traffic was sent.
  - Independent readback (re-fetching one observation by `request_id`
    through a second, separate API call) was **not** established this
    session — named as an open item in the evidence file and in
    `LIMITATIONS.md` §6, not hidden.

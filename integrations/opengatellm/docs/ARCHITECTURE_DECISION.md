# Architecture decision — minimal integration point, and the future autonomous-engine hook

Dated 2026-12-24. Status: **exercised against a real self-hosted
instance the same day** — see §9. The canonical, consigned copy of this
decision lives in `neomundi-technical-architecture` (`architecture/`) per
the permanent consignment rule — this file is the connector-local copy,
kept in sync by hand until that PR is merged.

## 1. Why this connector exists

Groundwork for a pilot proposal to DINUM (target: 2027-01-13), building a
NeoMundi connector for OpenGateLLM, the open-source engine behind Albert
API. Non-negotiables from the mission brief: no modification of
OpenGateLLM's core if an external integration suffices; no modification of
NeoMundi production; no claim about the institutional Albert API instance;
DINUM not presented as a partner; no invented results.

## 2. What was actually read, not assumed

Audited directly against `https://github.com/etalab-ia/OpenGateLLM`
(`main` branch, 2026-12-24) via `gh api` / raw file fetches — not inferred
from general LLM-gateway knowledge. Confirmed:

- **Architecture**: native FastAPI implementation (not a LiteLLM/vLLM-router
  fork), clean-architecture layering (`api/domain/`, `api/use_cases/`,
  `api/infrastructure/`). `pyproject.toml`: `fastapi==0.165.2`,
  `sqlalchemy[asyncio]==2.1.10`, `langfuse==5.3.0`,
  `prometheus-fastapi-instrumentator==8.1.0`, `redis==8.2.0`,
  `sentry-sdk[fastapi]==3.0.2`.
- **No OpenTelemetry, no webhook, no plugin system.** GitHub code search
  for `opentelemetry`/`otel`/`webhook`/`audit` inside the repo: zero
  matches, all four terms, confirmed 2026-12-24.
- **`api/infrastructure/fastapi/_requesttracer.py`**: an abstract
  `RequestTracer` port (`start(record)`/`end(record)`), explicitly
  documented not to raise. Default implementation is a no-op; the only
  concrete implementation is `_langfuserequesttracer.py`, optional.
- **The `usage` table** (`api/infrastructure/postgres/models.py`, lines
  29–67): one row per request, columns `id, created, user_id, key_id,
  router_id, provider_id, user_email, key_name, router_name,
  provider_model_name, request_id, endpoint, latency, ttft, status,
  prompt_tokens, completion_tokens, total_tokens, cost, kwh, kgco2eq`.
  Written by `api/infrastructure/postgres/_postgresusagerepository.py`
  (`PostgresUsageRepository.save_record()`), fire-and-forget
  (`asyncio.create_task`), **never blocking the response it records**.
- **`GET /v1/usage`** (`api/infrastructure/fastapi/endpoints/usage.py`):
  daily-aggregated buckets, not per-request.
- **`/metrics`** (`api/infrastructure/fastapi/monitoring.py`): Prometheus,
  namespace `ogl_` — `ogl_inference_requests_total`,
  `ogl_inference_requests_duration_seconds`,
  `ogl_inference_ttft_milliseconds`, `ogl_inference_tokens_total`,
  `ogl_inference_output_tokens_per_second`. Labels: endpoint, model,
  status_code. No per-request IDs.
- **Content is never stored anywhere in this stack.**
  `docs/src/content/docs/.../features/usage/inference_monitoring.mdx`:
  "Sensitive information such as the prompt or response content is not
  included in the logs." `docs/.../langfuse.mdx`: "Prompts and completions
  are not sent to Langfuse." Verified in code: neither `UsageRecord`
  (`api/domain/usage/entities.py`) nor the Langfuse update payload carries
  text.
- **License**: MIT, `Copyright (c) 2024 DINUM` (confirmed via
  `gh api repos/etalab-ia/OpenGateLLM/license` → `spdx_id: MIT`). Permits
  core modification; not required here regardless.
- **Self-hosting**: `compose.example.yml` — services `api`
  (`ghcr.io/etalab-ia/opengatellm/api:latest`), `db-migrate`, `playground`,
  `openfga` + `openfga-migrate`, `postgres:16.5`, `redis/redis-stack-server`.
  No vector DB, no queue. `make quickstart` bootstraps
  `config.example.yml`→`config.yml`, `.env.example`→`.env`,
  `compose.example.yml`→`compose.yml`. Bootstrap admin `admin`/`changeme`.
- **Provider config**: `config.yml` → `models:` → each model has a
  `providers:` list, each with `type` (`ProviderType`: `ALBERT, OPENAI,
  MISTRAL, TEI, VLLM, EDENAI`), `url`, optional `key`.

**Not verified** (flagged, not guessed): exact Kubernetes/Helm manifest
content; the exact DI wiring in `api/dependencies.py` that selects
`NoOpRequestTracer` vs `LangfuseRequestTracer`; whether any other raw-log
sink exists beyond what `_requestlogmiddleware.py` was read to confirm.

**Corrected against the live schema, 2026-12-24** (see §9 for how): the
source read above lists column *names* correctly, but two assumptions
drawn from it about column *types* were wrong, and only real execution
caught them. `\d usage` against the running instance shows `id` is a
plain auto-increment `integer` (not a string/UUID — only `request_id` is
a UUID-shaped string), as are `user_id`/`key_id`/`router_id`/
`provider_id`; `latency`/`ttft` are `integer` **milliseconds**, confirmed
by matching client-measured wall-clock time; `completion_tokens` is
`double precision` while `prompt_tokens`/`total_tokens` stay `integer`
(an inconsistency in OpenGateLLM's own schema). The table has **no index
on `created`** — only `usage_pkey PRIMARY KEY btree(id)` plus indexes on
`key_id`/`provider_id`/`request_id`/`router_id`/`user_id`. See §9.

## 3. The decision: read the `usage` table, externally, read-only, post-hoc

**Chosen attachment point: OpenGateLLM's PostgreSQL `usage` table, read
through a dedicated read-only database role, polled on a cursor over
`id`** (not `created` — see §9 for why that changed after real execution).

Why this one, and not the alternatives:

| Candidate | Per-request granularity | Requires core change | Covers failures | Verdict |
|---|---|---|---|---|
| **`usage` table (chosen)** | Yes — one row per request, with `request_id` | No — read-only external client | No (successes only — see LIMITATIONS.md §2) | Minimal, durable, zero optional dependency, satisfies "observe after execution" literally |
| `GET /v1/usage` | No — daily-aggregated buckets | No | No | Too coarse for a per-call signed measurement; kept as a secondary cross-check candidate, not wired in |
| `/metrics` (Prometheus) | No — aggregate counters/histograms | No | Partial (status_code label, aggregate) | Good for aggregate behavioural cross-check; no per-request IDs to anchor a signed record to |
| Langfuse | Yes, including failures | No, but requires standing up an extra optional service not required by core | Yes | Richer, but adds a dependency OpenGateLLM itself treats as optional; not the *minimal* point the brief asks for |
| HTTP reverse-proxy in front of the gateway | Yes, and the only one that could see content | No (sits in front, not inside) | Yes | Would be needed only if content-level verification is ever required (see LIMITATIONS.md §1) — deliberately not built now, since nothing in the mission asks for content verification and OpenGateLLM never retains content to cross-check against anyway |

This satisfies every constraint in the brief: **zero code change inside
OpenGateLLM**; the connector **purely observes, after execution**, since
the row only exists once `PostgresUsageRepository.save_record()` has
already run as a fire-and-forget task outside the request path; it is
**always-on** (no optional service to configure, unlike Langfuse); and it
carries the identifiers (`request_id`, `router_name`,
`provider_model_name`, token counts, `latency`, `ttft`, `cost`, `kwh`,
`kgco2eq`) needed to build the same "signed, independently verifiable
behavioural measurement of every completion routed" pattern already used
for the `litellm-neomundi` connector — the closest existing architectural
analog in `neomundi-integrations` (both are gateway/proxy connectors).

**Structural difference from `litellm-neomundi` to design around**:
OpenGateLLM's `usage` table records successes only, and no attachment
point in this stack ever carries prompt/completion text (by the host's own
explicit design, not an oversight this connector works around). Both are
stated plainly in LIMITATIONS.md rather than hidden, matching
`litellm-neomundi`'s own documented pattern of naming vocabulary and
coverage gaps rather than smoothing over them.

## 4. Why not core modification

The brief prefers external integration when it suffices, and it does:
MIT licensing would permit a core patch, but nothing here needs one. A
core patch would also be the more intrusive, harder-to-maintain-across-upstream-releases
choice for no added capability.

## 5. The future autonomous-engine hook — configurable, not duplicated

Per the mission brief: "préparer le raccordement configurable au futur
moteur autonome, sans dupliquer sa logique." `neomundi-autonomous-engine`
is, as of 2026-12-24, mid-construction (layer 1 of 7 merged; see that
repo's `docs/ARCHITECTURE.md` and `docs/LAYER_01_AUDIT.md`) and does not
yet expose any installable local API — that is layer 7, the last one.

This connector's submission side is therefore designed as a single
`MeasurementSink` abstraction, configured by `base_url` + `api_key` +
`mode`, speaking the **RGC JSON contract**
(`neomundi-io/neomundi-measurement-interoperability`) — the same contract
`neomundi-autonomous-engine`'s own layer 5 (`rgc/`, Ed25519 + JWS signing,
already confirmed 100% offline with no KMS dependency per that repo's
layer-1 audit §6) is extracting directly from the production engine, not
reinventing. Today `base_url` points at NeoMundi's hosted measurement API.
Once `neomundi-autonomous-engine` reaches layer 7 and exposes a local
endpoint speaking the same contract, pointing this connector at it is a
configuration change (`base_url` + `mode`), not a redesign — the same
"provider/engine configurable, generic `base_url`/`model`/`api_key`"
pattern already established as doctrine for that engine's own evaluator
abstraction (see memory note `ollama-chemin-ferme-moteur-autonome`: the
qualified local pattern is the configurable orchestrator/catalogue
abstraction, never a hardcoded backend). This connector does not implement
RGC signing itself — it is a client of it, exactly as `litellm-neomundi`
and every other catalogue connector is a client of the `neomundi` SDK
rather than a reimplementation of it.

## 6. Deployment target for the test instance

Self-hosted via `compose.example.yml` (Postgres + Redis + OpenFGA), on a
minimal, isolated OVHcloud Public Cloud instance — separate from NeoMundi
production, separate from the `neomundi-assistant` prototype's own
resources (different compute instance in the same `NeoMundi-Lab` project;
billing stays on the same NeoMundi OVHcloud Startup account, per
Sébastien's explicit authorization 2026-12-24).

🟢 **Deployed 2026-12-24**: `neomundi-opengatellm-test-01`, flavor `c3-8`
(4 vCPU / 8 GB, matching the project's existing `neomundi-lab-exec-01`
sizing), region **GRA11**, image **Ubuntu 24.04 - UEFI** (matching both
pre-existing instances in the project). A fresh, dedicated SSH keypair
was generated for this instance alone. Every container port (api,
playground, openfga, postgres, redis) is bound to `127.0.0.1` only on the
instance — reachable exclusively via SSH tunnel, never on the instance's
public IP, as defense in depth beyond the random per-deployment
passwords. The provisioning API token (application key / secret /
consumer key, Public Cloud Compute rights only, no `DELETE` beyond
`instance/*`) was created by Sébastien at
`https://eu.api.ovh.com/createToken/` and deposited in
`neomundi-assistant/.env`; it was revoked (`POST /auth/logout`) and the
revocation **independently confirmed** (a follow-up control call
returned "This credential is not valid") immediately after the instance
reached `ACTIVE` and passed its first health check — before any
qualification traffic was sent, per the instruction to revoke as soon as
provisioning itself was done.

## 7. Path to the public catalogue

🟢 **Done, 2026-12-24.** This connector was built and qualified in its
own dedicated private repository (`neomundi-io/neomundi-opengatellm-connector`,
kept as the canonical history of the E2 run and the deep-qualification/
experimentation work) while the DINUM pilot remained unconfirmed, then
ported — unchanged, per the plan below — into
`neomundi-integrations/integrations/opengatellm/` once the decision was
made to publish. The migration was exactly what this section predicted:
`INTEGRATION.yaml` moved as-is; only path-dependent prose (install line,
license link, the "private repository" framing itself) needed editing.

## 8. Qualification account

Real execution (§9) used the `NEOMUNDI_VERIFICATION_KEY`
service-verification-account path (per `CLAUDE.md` §"Accès technique de
vérification"), through `govern-v3/scripts/verification_account_guard.py`
— AUTORISE, offline check, before the first call — never the campaign key
(`NEOMUNDI_API_KEY`), consistent with how `litellm-neomundi`'s own E2
qualification proof documents its account
(`evidence/e2_qualification_20261126T094917Z.json` → `account` field).

## 9. Real execution, 2026-12-24 — E2 reached

Five synthetic, French public-administration-style prompts ("quels
documents pour renouveler ma carte d'identité", a permit-application
summary request, a draft email about an incomplete file, RSA supporting
documents, the difference between an *attestation d'accueil* and a
long-stay visa — no real citizen data) were sent through the deployed
instance's `/v1/chat/completions`, routed by OpenGateLLM to the free
OVHcloud AI Endpoints `Olala-v1.0-mini-7A1B` model (reusing the existing,
already-authorized `OVHCLOUD_AI_ENDPOINTS_API_KEY` from
`neomundi-assistant/.env` — inference only, not provisioning, and the
same free model that account already uses, so nothing new was created or
spent). All 5 succeeded (HTTP 200), and all 5 produced a real `usage` row.

**Two real bugs found and fixed by this run, not by review:**

1. **Latency unit.** `sink.py` multiplied `usage.latency` by 1000 on an
   unverified assumption that it was seconds. The real rows read back as
   2234/2857/6623/8825/9063 against client-measured 2.23s/2.86s/6.62s/
   8.83s/9.06s — already milliseconds. The multiplication would have
   inflated every submitted `latency_ms` by 1000×. Removed.
2. **`id` type and cursor indexing.** `models.py` declared `id: str` and
   the poller paginated on `(created, id)`, assuming `id` might be a
   UUID with no inherent order. `\d usage` against the real instance
   showed `id` is a plain auto-increment `integer`, and — more
   importantly — **there is no index on `created` at all**, only
   `usage_pkey PRIMARY KEY btree(id)`. The original query would have
   forced a sort or sequential scan on every poll as the table grows,
   exactly the performance risk QUALIFICATION_PLAN.md §5 flagged
   speculatively before this run. Fixed by pivoting the cursor to `id`
   alone (`WHERE id > :after_id ORDER BY id`), which is both correct
   (insertion order) and the one shape that uses the existing index.

**A third, deliberate correction found in the same run, not a bug**: the
provider URL for OVHcloud AI Endpoints had to be the bare base
(`https://oai.endpoints.kepler.ai.cloud.ovh.net`), not the
`/v1`-suffixed one `neomundi-assistant` uses for its own OpenAI-SDK
calls — OpenGateLLM's `openai`-type provider adapter appends `/v1/...`
itself, and the suffixed form 404'd on `GET /v1/v1/models`. Also: the
official `compose.example.yml`'s `api`/`db-migrate` services carry no
`environment:`/`env_file:` of their own, so a custom `POSTGRES_PASSWORD`
(instead of the default `changeme`) silently fails authentication unless
`env_file: .env` is added to those two services explicitly — done on
this deployment's `compose.yml`, not upstream.

**Readback, closed the same day** (see §10): `GET /v1/govern/{request_id}`
independently re-fetches a stored observation — undocumented in the
SDK's own method list, found by trying the REST-symmetric counterpart of
the write route. All 5 re-fetched, `latency_ms` matching the submission
exactly for every one.

Full proof: `evidence/e2_qualification_20261224T140600Z.json`. Image
digest actually running:
`ghcr.io/etalab-ia/opengatellm/api@sha256:963c281a0d883ca32b0819f4f5c86227acc291e950f648395ddbae5e20ed45b9`
(revision `237a9dfc04a8a85a0c00cb28f9a9f33ed51be27b`) — read from the
image itself, never from the `:latest` tag, per `CLAUDE.md`.

## 10. Continued qualification, same day — infra hardening, readback closed, a fourth real bug

Per the mission's continuation (preparation for the 2027-01-13 DINUM
meeting): the instance is kept running through that date; the three
open pull requests (this repo's #1-#3, consolidated into #4, plus
`neomundi-technical-architecture` #460/#461) were audited and merged
after fixing what CI actually caught, not by overriding it.

**Independent readback, closed**: `GET /v1/govern/{request_id}` — see
§9 above and `evidence/e2_qualification_20261224T140600Z.json` →
`readback` for the full method search (five routes tried, one works,
four honestly documented as not working for this and why).

**A fourth real bug, found by re-checking container health, not by
review**: `opengatellm-playground-1` came up `unhealthy` after the
instance had been running an hour. Its logs: `Unable to connect to
Redis: invalid username-password pair or user is disabled.` Root cause,
confirmed by reading `playground/rxconfig.py` and
`playground/app/core/configuration/_configuration.py`: the playground
service reads `dependencies.redis.url` from `/config.yml` (default path
`../config.yml`, overridable by `CONFIG_FILE`), exactly like `api` and
`db-migrate` — but unlike those two, `compose.example.yml`'s
`playground` service has **neither** the config volume mount **nor**
`env_file: .env`. With a non-default `REDIS_PASSWORD` (this deployment
never used `changeme`), the playground's Redis connection has no way to
learn the real password. Fixed on this deployment's own `compose.yml`
(added both `env_file: .env` and the config volume mount to
`playground`, mirroring `api`/`db-migrate`) — not upstream. Confirmed:
all 5 containers `healthy` after the fix, `GET /v1/chat/completions`
still works, no data lost.

**Security hardening applied, each verified not just asserted**:
- `ufw` was **inactive** — the only thing preventing public exposure of
  Postgres/Redis/OpenFGA/the API was the `127.0.0.1:` port binding in
  `compose.yml` (correct, but a single control, not defense-in-depth).
  Enabled `ufw` (default deny incoming, allow outgoing, SSH allowed) —
  confirmed SSH and `GET /health` both still reachable immediately
  after, so this did not lock out access or break the app.
- SSH confirmed key-only (`sshd -T`: `passwordauthentication no`,
  `pubkeyauthentication yes`, `kbdinteractiveauthentication no`,
  `permitrootlogin without-password`), one key in `authorized_keys`.
  `fail2ban` is not installed — a real, minor residual gap (SSH
  brute-force rate-limiting), but password auth is already disabled, so
  the primary attack vector this would mitigate does not exist here.
- **Real-only DB access gap, found and closed** (see §9, "non-intrusion"
  axis): the first E2 run connected as the Postgres superuser. A
  dedicated `ro_user` role (`GRANT SELECT` on `usage` only) was created;
  raw SQL `INSERT`/`DELETE` against it both returned `permission denied
  for table usage` from Postgres itself, and `UsageTablePoller` was
  re-run successfully under that same role.

**Cost, from OVHcloud's own public (unauthenticated) catalog, not
estimated from memory**: `c3-8.consumption` = €0.0913/hour excl. tax
(`https://api.ovh.com/1.0/order/catalog/public/cloud?ovhSubsidiary=FR`,
queried 2026-12-24, addon `planCode` match, `formattedPrice: "0.09 €"`).
Retained through 2027-01-13 23:59 UTC ≈ 490 hours ≈ **€53.71 incl. VAT**
(**€44.76 excl.**) for compute alone; storage/bandwidth for this flavor
tier are negligible at this traffic level. This is a catalog-price
estimate, not a verified invoice line: the provisioning API token was
revoked (§6) and not recreated, so the account-authenticated billing API
could not be queried this session. No other NeoMundi-owned OVHcloud
resource was touched; `neomundi-ci-01` and `neomundi-lab-exec-01`
(pre-existing, same `NeoMundi-Lab` project) were identified during
inventory and left untouched throughout.

## 11. Deep qualification, same day — real experiments, not unit tests

Per the mission's second continuation: "ne te contente pas de tests
unitaires ou de revues de code. Mesure les résultats." Every claim below
is a real measurement against the live instance; see
`docs/QUALIFICATION_PLAN.md` for the full per-axis detail and
`docs/EXPERIMENTATION_MATRIX.md` for the separate, strategic-priority
experimentation program (NeoMundi's added value).

- **Non-intrusion under real concurrent load**: confirmed, with a
  documented false start. The first attempt measured two load batches
  that were **not actually concurrent** (a ~12-minute real-world gap
  between launching the background poller and the second batch
  executing meant the poller had already finished) — caught by checking
  the `usage.created` timestamps against the poller's own log, not
  assumed correct. Redone with verified timestamp overlap: instrumented
  vs. baseline latency distributions are statistically indistinguishable
  (`docs/QUALIFICATION_PLAN.md` §1).
- **A fifth real bug, found correcting this very write-up**: `/metrics`
  is **not** unauthenticated, contrary to what §2 above states (the
  original audit read `monitoring.py`'s setup code, not its auth
  wiring). `curl http://localhost:8000/metrics` with no token returns
  HTTP 401, `WWW-Authenticate: Bearer`; with a valid API key it returns
  the real Prometheus text. Corrected here rather than silently in
  place — §2's original claim is left as written, per the "don't
  rewrite a dated record" convention; this is the addendum.
- **Duplicate prevention, real limitation found by actually tripping
  it**: starting a second poller with a fresh cursor re-submitted 10
  already-measured rows as 10 new NeoMundi observations. Not a bug in
  the sense of "code did something wrong" — `POST /v1/govern` is
  documented as non-idempotent and the poller did exactly what it was
  told — but a real, now-documented scope limit: deduplication holds
  *within* one shared cursor store, never across independent ones. See
  `LIMITATIONS.md` §8.
- **Interruption/recovery, genuine process kill**: a real `TaskStop`
  mid-batch, a real new process resuming from the persisted cursor —
  7+3=10/10 rows, zero loss, zero duplication, for the correctly-seeded
  single-cursor case (contrast with the point above).
- **A real Postgres restart** (`docker compose restart postgres`)
  confirmed the whole stack recovers to `healthy` with no manual
  intervention; the exact connection-refused instant was not captured
  (the restart outran the follow-up probe) — flagged as a measurement
  gap, not claimed as covered.
- **A real invalid-credential call** confirmed the connector's actual
  failure handling: `neomundi.AuthenticationError` raised, propagated,
  cursor untouched.

## 12. Experimentation (strategic priority) — see docs/EXPERIMENTATION_MATRIX.md

The mission's explicit strategic priority — demonstrating NeoMundi's
value-add beyond what OpenGateLLM's own `usage` table can show — hit a
structural wall worth recording here: **the qualified production
connector can never run these experiments**, because it deliberately
never sends `llm_prompt`/`llm_response` (§3, §9; `LIMITATIONS.md` §1).
NeoMundi's semantic evaluators (coherence, moderation, hallucination
detection, stability/drift) are gated behind that content, confirmed by
direct test: a `govern()` call with real content returned
`measurement_incomplete: false` and real evaluator output (coherence via
`BAAI/bge-multilingual-gemma2`, moderation via a Mistral model,
hallucination detection via `mistral24b`, all served through
`api.infomaniak.com`) — the same call without content returns
`not_attempted` for every one of those signals, exactly as documented.

The experimentation program therefore uses a **second, separate,
client-side harness** — not the connector, not deployed, not qualified
for production — that captures the prompt/response pairs it itself sent
to OpenGateLLM and submits them to NeoMundi directly, from the local
orchestrating machine (never from the OVHcloud instance: the
verification key is deliberately never copied there, blocked once by
the session's own safety classifier and respected rather than worked
around). Full results, protocol, raw data and honest limits:
`docs/EXPERIMENTATION_MATRIX.md`.

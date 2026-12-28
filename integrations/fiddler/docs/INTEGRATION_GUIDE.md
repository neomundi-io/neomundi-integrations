# Integration guide — permissions, keys, and the conditions of a real run

[README](../README.md) · [Limitations](../LIMITATIONS.md) · [Feasibility study](FEASIBILITY.md)

Everything a Fiddler Org Admin needs to decide, and the smallest permission
that makes this connector work. Read from Fiddler's published access-control
documentation on 2026-12-28.

---

## 1. What you need, in full

| | |
| --- | --- |
| the tenant address | `https://<your-instance>.fiddler.ai` — the one you open in a browser to sign in. Fiddler publishes no shared host; every deployment has its own. |
| a Fiddler API key | a **service-account** key, `fks_…` — see §2 for the scope |
| the application UUID | from Fiddler's own API (`GET /v3/applications`) or its UI. This connector never guesses or discovers it. |
| a NeoMundi API key | only to submit; `submit=False` needs none |

---

## 2. 🔴 The minimum permission, and nothing above it

Fiddler service accounts come in two scopes, and the right one here is the
narrower:

| | |
| --- | --- |
| scope | **Specific Projects** — *not* Entire Org |
| role, to read and measure | **Project Viewer** on the single project holding the application. Read-only. |
| role, to also write scores back | **Project Writer** on that same project ⚠ |
| keys per account | each key inherits the account's grants and cannot manage service accounts |
| expiry | fixed at creation; changing it means rotating the key |

⚠ **On the writer role, be precise about what is verified.** Fiddler documents
Project Writer as "can view and edit most project resources" and Project Viewer
as read-only. That the scores API specifically requires Writer is read **at the
role level**, from that description — it has not been verified against a
tenant, because there is no tenant (see [`FEASIBILITY.md`](FEASIBILITY.md) §5).
Start with Viewer, confirm the read half, then raise to Writer only if the
write-back is wanted.

### Explicitly **not** required

| | why not |
| --- | --- |
| `traces:ingest` | that capability is for *sending* traces to Fiddler. This connector sends none. |
| **Entire Org** scope | it would grant access to every application in the organisation, for a connector that reads one. |
| **Project Admin** | it manages access and settings. Nothing here does. |
| a **personal** API key | it acts as the person who created it, and breaks when they change role or leave. Fiddler's own documentation says to use a service account for automated work. |

### How an Org Admin creates it

Fiddler UI → Settings → Service Accounts → Create. Select **Specific Projects**,
add the one project, choose **Project Viewer** on its row, then issue an API
key. **The full token (`key_id.secret`) is shown once and cannot be retrieved
again.**

---

## 3. Handling the key

- Pass it as `api_key=` to `FiddlerSpanReader` / `FiddlerScoreWriter`, read from
  the environment or a secret store. The connector writes it into one HTTP
  header and never reads it back.
- 🔴 **Never pass it as a command argument and never print it.** No outcome,
  reason, log line or `repr` in this package contains it, and a test asserts
  that for both objects.
- Rotate rather than extend: a key's expiry is fixed at creation. To change it,
  issue a new key and revoke the old one — and Fiddler requires a key to be
  *disabled* before it can be revoked.
- Disabling the account stops all of its keys, usually at once, but allow up to
  5 minutes (10 with multi-application trace routing).

---

## 4. The order to do things in

```python
from neomundi import NeoMundiClient
from fiddler_neomundi import FiddlerMeasurementPipeline, FiddlerScoreWriter, FiddlerSpanReader

reader = FiddlerSpanReader(
    base_url="https://your-instance.fiddler.ai",
    api_key=FIDDLER_API_KEY,
    application_id=APPLICATION_UUID,
)

# 1. Free: does the key work, and what is in the window?
free = FiddlerMeasurementPipeline(reader, None, submit=False)
_, summary = free.run(start_time=START, end_time=END)
print(summary.read_statuses, summary.spans_read, summary.billed_observations)
```

**Read `summary.read_statuses` before anything else.** `http_error` with a 401
or 403 is an access problem, not an empty window, and the outcome carries
Fiddler's own documented meaning for that status.

```python
# 2. Measure, once the free run shows a sane count. EVERY submission is billed.
pipeline = FiddlerMeasurementPipeline(
    reader,
    NeoMundiClient(api_key=NEOMUNDI_KEY, base_url="https://api.neomundi.io"),
    submit=True,
    sample_rate=0.1,  # deterministic in the Fiddler trace id
)
measured, summary = pipeline.run(start_time=START, end_time=END)

# 3. Write back — dry_run first, always.
writer = FiddlerScoreWriter(
    base_url="https://your-instance.fiddler.ai",
    api_key=FIDDLER_API_KEY,
    application_id=APPLICATION_UUID,
    dry_run=True,
)
for outcome in (o for o in measured if o.measured):
    plan = writer.write(outcome)
    print(plan.signals_written, dict(plan.signals_withheld))
```

Only then set `dry_run=False`. Writing scores is visible to everyone who can
open that Fiddler application.

---

## 5. Sizing a window

| | |
| --- | --- |
| Fiddler's **default** limit on the read | 10 req/s, 120 req/min on `POST /v3/spans/query`; a 429 comes back as an outcome with `Retry-After` on the response. ⚠ A **default**: an administrator can tune it per environment, and rate limiting can be disabled per deployment |
| Fiddler's limit on the write-back | ⚠ **none published.** `POST /v3/scores/bulk` is in no category of Fiddler's rate-limit table, so the write-back's throughput cannot be predicted from the documentation — measure it on your own deployment |
| page size | max **200** per request, clamped by the connector |
| offset | max **10 000**; past that, narrow the window by time rather than paging |
| NeoMundi cost | one billed observation per submitted span. `summary.billed_observations` is the number that matters, and `submit=False` gives it for free |

---

## 6. Conditions under which this connector is appropriate

🟢 **Appropriate when:** an application is already in production and already
reporting to Fiddler; instrumentation cannot be changed or redeployed; a
retrospective window needs measuring; or an audit needs records a third party
can verify without access to the Fiddler deployment.

🔴 **Not appropriate when:** the spans carry no token count (every one is
refused); Fiddler is configured not to retain span content (likewise); the
question is about tool calls, retries or workflow structure (Fiddler answers
those natively and better); or the application is new and can simply be
instrumented — in which case
[`integrations/otel` recipe 03](../../otel/examples/03_fiddler_recipe.py) puts
the correlation key on the first span, with no second system reading anything.

---

## 7. What is still unproven, and must be said to anyone adopting this

Everything in §2 through §5 is read from Fiddler's published contracts and
exercised against stubs that honour them. **No step of it has run against a
real Fiddler deployment**, because Fiddler has no self-serve sign-up and
contacting Fiddler was outside this mission's scope.

A first real run should therefore be treated as a qualification, not a
deployment: one narrow window, `submit=False`, and a look at
`summary.read_statuses` before anything is measured or written.

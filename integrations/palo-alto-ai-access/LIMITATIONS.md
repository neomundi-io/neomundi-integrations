# Known limitations

Each item below was established by reading Palo Alto's own Strata
Logging Service field-reference page directly (see
[docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) for
citations), not assumed. Read this before drawing a conclusion from
anything this connector produces.

---

## 1. Content is never read — by design, not by technical necessity

Unlike every other candidate audited in this backlog, Palo Alto's real
"AI Conversation Log" schema **does** carry real conversational text:
`content` (truncated prompt/response, first 1000 characters) and
`content_extracted` (a URI to the full text in object storage). **This
package never parses either field.** `models.py` does not declare them;
`parser.py` never reads them from the raw JSON object, even when
present. Proven, not just claimed: `tests/test_parser.py::
test_never_reads_content_fields_even_when_present` feeds a record
carrying realistic-looking content and asserts it never appears in the
parsed output or anywhere reachable from it.

**Why this is a refusal, not a limit**: reading this content would
require Palo Alto's own SSL/TLS decryption of users' traffic to already
be enabled on their platform — a capability this connector does not
need to exercise to read the other, metadata-only fields. The backlog
this connector comes from (`neomundi-team` issue #20) states explicitly:
no decryption of private conversations. This package keeps that line
even though the schema would technically allow crossing it — same
discipline `squid` applies to an HTTP path it could technically parse
but doesn't.

## 2. Never a measurement of an AI interaction, for a second, independent reason

Even setting §1 aside entirely: `NeoMundiClient.govern()` requires a
real `token_count`. Palo Alto's own schema does not report one anywhere
— not even alongside the content fields this connector refuses to read.
So there are two separate, independent reasons this connector never
calls the NeoMundi API, at any evidence level: the content refusal
(§1), and the missing `token_count` (this item) — fixing one would not
be enough on its own.

## 3. Palo Alto's own verdicts are read and trusted, never re-derived

`verdict` (Palo Alto's DLP scan match/no-match) and `app_classification`
(Sanctioned/Unsanctioned/Tolerated) are Palo Alto's own computed labels.
This connector reads and reports them as-is — it never re-runs or
second-guesses the detection that produced them, and `dlp_matched`
being `False` because the field was absent (no DLP profile applied) is
not distinguished from `False` because a profile ran and found nothing.
See `models.AIConversationLogRecord.dlp_matched`'s own docstring.

## 4. A policy absence is not a "forbidden" verdict

Same convention as `squid`/`cloudflare-one`: an empty `AccessPolicy()`
reports every observed access as `unauthorized`, meaning "not
reviewed", never "a violation" — independent of what Palo Alto's own
`app_classification` says for the same row, though
`VendorSummary.disagrees_with_palo_alto` compares the two explicitly.

## 5. No byte-volume or token-usage field in the documented schema

Same genuine finding as `cloudflare-one`: the metadata fields this
connector reads carry no total byte count and no token count anywhere.

## 6. What is not measured or detected at all

- **Any traffic not routed through Palo Alto's own Prisma Access / NGFW
  data path.** A device or network path that bypasses it is invisible
  to this connector.
- **Any AI vendor absent from the reference list**, for the subset of
  traffic where `url`'s host is the only classification signal (Palo
  Alto's own `app_name` is read but not currently cross-validated field
  by field against the reference list's vendor names — see
  `docs/ARCHITECTURE_DECISION.md` §4).
- **Content, intent beyond Palo Alto's own `prompt_intents` labels, or
  whether an access was authorized** — see §1 and §4.
- **Whether Palo Alto's own DLP/classification engine is itself
  accurate.** This connector trusts what it reports, never
  independently verifies it.

## 7. Maturity

42 offline tests (`pytest -q`), no key, no network socket opened at any
point (asserted directly: `tests/test_pipeline.py::
test_scan_file_never_opens_a_network_socket`). Evidence level **E1**:
offline tests green; no real execution against a live Palo Alto tenant
has been recorded, and reaching one requires costing the licensing
stack first. Reaching **E3** (independent reproduction) has not been
attempted.

# Architecture decision — the richest schema of five, and a refusal kept on purpose

Dated 2026-12-25. Status: **built and offline-qualified the same day**,
E1. The canonical, consigned copy of this decision lives in
`neomundi-technical-architecture` (`architecture/`) per the permanent
consignment rule — this file is the connector-local copy.

## 1. Why a refusal, not a technical limit — read first

[`neomundi-team` issue #20](https://github.com/neomundi-io/neomundi-team/issues/20)
names Palo Alto AI Access Security as the last of five Shadow AI
candidates. The audit
([neomundi-technical-architecture#478](https://github.com/neomundi-io/neomundi-technical-architecture/pull/478))
found Palo Alto's own Strata Logging Service "AI Conversation Log" —
[`docs.paloaltonetworks.com/strata-logging-service/log-reference/ai-access-logs/ai-access-ai-conversation-log-log`](https://docs.paloaltonetworks.com/strata-logging-service/log-reference/ai-access-logs/ai-access-ai-conversation-log-log)
(read 2026-12-25) — to be the technically richest schema of all five
candidates: a dedicated log row per conversation turn, confirmed real
per-record attribution (`user_id`, an email), and two fields —
`content` (truncated prompt/response, first 1000 characters) and
`content_extracted` (a URI to the full text in object storage) — that
carry **real conversational content**, categorically different from
every other candidate in this backlog.

**This is the one point in the whole backlog where a design choice was
made on purpose rather than forced by what the schema can offer.** Every
other connector in this catalogue (`squid`, `cloudflare-one`) stops
short of content for a structural reason: the data simply does not
exist in their source. Here it does, and this connector still never
reads it. `models.py` does not declare `content`/`content_extracted`;
`parser.py` never reads them from the raw JSON object, even when
present in the input — proven, not just documented, by
`tests/test_parser.py::test_never_reads_content_fields_even_when_present`,
which feeds a record carrying realistic-looking sensitive text and
asserts it never surfaces anywhere in the parsed output.

**Why**: reading `content`/`content_extracted` for real would require
Palo Alto's own SSL/TLS decryption of users' traffic to already be
enabled on their platform. Issue #20 states explicitly: no decryption
of private conversations. That non-negotiable was raised again, by
Sébastien, specifically for this connector — with the explicit
instruction not to let it block construction of "the richest" schema.
The resolution reached in session: build everything this schema offers
**except** the two content fields, which stay refused by design, the
same discipline `squid` already applies to an HTTP path it could
technically parse but doesn't. Nothing about the refusal was weakened;
what changed is that every other field — which the earlier audit had
not fully distinguished from the content fields — is now built on.

## 2. A second, independent reason `govern()` is still unreachable

Separately from §1: `NeoMundiClient.govern()` requires a real
`token_count`, with no default and no trace-only route (confirmed by
reading `neomundi-python-sdk-v2/src/neomundi/client.py` directly, same
finding as `squid`/`cloudflare-one`). Palo Alto's schema reports no
token count anywhere — not alongside `content`, not alongside any
metadata field. So even in a hypothetical world where this connector
did read real content, it still could not honestly call `govern()`:
inventing a token count from real text (e.g. via a local tokenizer)
would still be the exact fabrication the SDK's own first refusal
("nothing is invented") forbids, since it would not be the number the
*provider* actually reported. `evidence.level: e1` in `INTEGRATION.yaml`
reflects this second, independent ceiling — the content refusal in §1
is not the only thing standing between this connector and E2.

## 3. What was confirmed, not assumed, about the metadata fields actually used

Read directly from Palo Alto's own field reference (2026-12-25), not
reused from the earlier audit's summary:

| Field | What it is |
|---|---|
| `time_generated`, `time_generated_high_res`, `log_time` | ISO 8601, millisecond-resolution timestamp fields, data-plane-generated |
| `user_id` | "Email address of the user who submitted the prompt" |
| `app_name`, `app_id`, `vendor_name`, `url` | Palo Alto's own GenAI app/vendor identification, and the destination API endpoint |
| `conversation_id`, `session_key` | Correlation identifiers for one exchange/session |
| `action.value` | Allow / Block / Alert |
| `verdict.value` | Palo Alto's own DLP scan result: MATCHED / NOT_MATCHED |
| `app_classification.value` | Palo Alto's own governance call: Sanctioned / Unsanctioned / Tolerated |
| `prompt_intents`, `prompt_topics` | Palo Alto's own detected categories — derived labels, never the prompt itself |

**A genuine finding this reading turned up**: no byte-count or
token-usage field exists anywhere in this schema either — the same gap
`cloudflare-one` has, independently confirmed here rather than assumed
to transfer.

## 4. Design choice: Palo Alto's own verdict is read and cross-checked, never re-derived

`VendorSummary.disagrees_with_palo_alto` is the one genuinely new
capability this connector adds to the catalogue: it compares this
connector's own `AccessPolicy` verdict against Palo Alto's own
`app_classification`, flagging exactly the rows where the two disagree
— a domain Palo Alto calls `Sanctioned` that isn't in the configured
allow-list, or the reverse. Neither `squid` nor `cloudflare-one` can
offer this, because neither of their sources carries any governance
verdict of its own.

`app_name` already names the vendor (e.g. `openai-chatgpt`,
`claude-post`) — Palo Alto has effectively done the classification this
connector's own `ai_domains.yaml` list exists to do. This connector
still classifies by `url`'s host against the shared reference list
(ported from `squid`/`cloudflare-one`, same provenance), rather than
building a second mapping from Palo Alto's own `app_name` strings to
this catalogue's vendor names — a cross-validation between the two
sources is named as a real, scoped improvement in `VALUE.md` §5, not
attempted here.

## 5. Path to the public catalogue

Built directly in `neomundi-integrations/integrations/palo-alto-ai-access/`,
same as `squid` and `cloudflare-one` — nothing here is pilot-specific.

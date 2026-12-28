"""Data shapes read from Palo Alto's own "AI Conversation Log" -- metadata only.

Field names, types and descriptions are read directly from Palo Alto's
own Strata Logging Service reference page (read 2026-12-25), not from
memory:
https://docs.paloaltonetworks.com/strata-logging-service/log-reference/ai-access-logs/ai-access-ai-conversation-log-log

🔴 **This module deliberately never models `content` or
`content_extracted`.** Both exist in Palo Alto's real schema and carry
real prompt/response text (truncated inline, or a URI to the full text
in object storage) -- see ../../docs/ARCHITECTURE_DECISION.md §1 for why
reading either would require Palo Alto's own SSL decryption of users'
traffic, and why this connector refuses that on principle rather than on
technical necessity, same as this catalogue's `squid` connector refuses
to read a path it could technically parse. This is a boundary this
package enforces by never parsing those two fields at all, not a
promise a caller has to keep on its own.

A genuine finding this schema *does* offer, used throughout this
connector instead: Palo Alto's own DLP engine and classification already
compute `verdict`/`app_classification`/`prompt_intents`/`prompt_topics`
-- derived labels, never the content that produced them. Reading those
is reading Palo Alto's own verdict, not decrypting anything ourselves.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class AIConversationLogRecord:
    """One row of Palo Alto's `AI Conversation Log` -- metadata fields only.

    `is_prompt`/`is_response` are intentionally not modelled: on the real
    log they distinguish which half of the exchange a row describes, but
    that distinction only matters once you are reading `content` -- which
    this module never does. Every other metadata field describes the
    exchange, not its content, so grouping by `conversation_id` already
    gives a shadow-AI review what it needs without that flag.
    """

    time_generated: datetime
    time_generated_high_res: datetime
    user_id: str | None
    app_name: str | None
    app_id: str | None
    vendor_name: str | None
    url: str | None
    conversation_id: str | None
    session_key: str | None
    action: str
    verdict: str | None
    app_classification: str | None
    prompt_intents: tuple[str, ...]
    prompt_topics: tuple[str, ...]
    channel: str | None

    @property
    def dlp_matched(self) -> bool | None:
        """True only when Palo Alto's own DLP scan reports a match.

        `verdict` is `None` when the field was absent (no DLP profile
        applied to this request) -- never treated as "not matched".
        """
        return {"MATCHED": True, "NOT_MATCHED": False}.get(self.verdict)


def parse_palo_alto_datetime(raw: str) -> datetime:
    """Parse `time_generated`/`time_generated_high_res`/`log_time`.

    Palo Alto documents the format as
    `YYYY-MM-DDTHH:MM:SS[.DDDDDD]Z` for all three fields -- RFC 3339 with
    an optional fractional-second component, always UTC (`Z`).
    """
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    return datetime.fromisoformat(text)

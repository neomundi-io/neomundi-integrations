"""Read spans back out of a Fiddler application, over its REST API v3.

Two endpoints and nothing else:

* ``POST /v3/spans/query`` -- search, filter and paginate spans
  (rate limit published by Fiddler: 10 req/s, 120 req/min)
* ``POST /v3/scores/bulk`` -- see ``scores.py``

🔴 **No exception from this module reaches the caller.** Every failure --
transport, HTTP status, malformed body, a row that is not a span -- comes
back as a ``ReadOutcome`` with a reason. That is acceptance criterion 3 of
CONTRIBUTING.md, and it is the criterion that decides whether a connector is
safe to point at someone's production telemetry.

🔴 **No key is ever logged, echoed or placed in an outcome.** The token is
held once, in the HTTP client's headers, and nothing in this module ever
reads it back.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import httpx

from fiddler_neomundi.models import FiddlerSpan

__all__ = [
    "FiddlerSpanReader",
    "ReadOutcome",
    "SPANS_QUERY_PATH",
    "SCORES_BULK_PATH",
    "MAX_PAGE_SIZE",
    "MAX_OFFSET",
    "READ_OK",
    "READ_TRANSPORT_ERROR",
    "READ_HTTP_ERROR",
    "READ_MALFORMED_BODY",
    "READ_NOT_CONFIGURED",
]

#: Paths, exactly as the served OpenAPI document declares them.
SPANS_QUERY_PATH = "/v3/spans/query"
SCORES_BULK_PATH = "/v3/scores/bulk"

#: Bounds the request schema declares. Sending more is a 400, so the reader
#: clamps rather than discovers it at runtime.
MAX_PAGE_SIZE = 200
MAX_OFFSET = 10_000
MAX_SCORES_PER_BULK = 100

READ_OK = "ok"
READ_TRANSPORT_ERROR = "transport_error"
READ_HTTP_ERROR = "http_error"
READ_MALFORMED_BODY = "malformed_body"
READ_NOT_CONFIGURED = "not_configured"


@dataclass(frozen=True)
class ReadOutcome:
    """What one call to Fiddler produced. Always explicit, never silent."""

    status: str
    spans: tuple[FiddlerSpan, ...] = ()
    total: int | None = None
    offset: int = 0
    page_size: int = 0
    #: Rows the server returned that could not be read as spans. Counted and
    #: named rather than repaired or dropped in silence.
    unreadable_rows: int = 0
    reason: str | None = None
    http_status: int | None = None
    error_type: str | None = None

    @property
    def ok(self) -> bool:
        return self.status == READ_OK


@dataclass(frozen=True)
class _Request:
    """The body of one ``/v3/spans/query`` call, built and bounded."""

    application_id: str
    start_time: str
    end_time: str
    filter: Mapping[str, Any] | None = None
    search: Mapping[str, Any] | None = None
    ordering: str = "-start_time"
    page_size: int = 50
    offset: int = 0

    def as_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "application_id": self.application_id,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "ordering": self.ordering,
            "page_size": max(1, min(int(self.page_size), MAX_PAGE_SIZE)),
            "offset": max(0, min(int(self.offset), MAX_OFFSET)),
        }
        if self.filter:
            payload["filter"] = dict(self.filter)
        if self.search:
            payload["search"] = dict(self.search)
        return payload


def span_type_filter(*span_types: str) -> dict[str, Any]:
    """A ``QueryCondition`` selecting one or more Fiddler span types.

    Built here rather than hand-written at each call site, because the filter
    tree has published bounds -- depth 3, at most 10 rules -- and one rule
    that respects them is better than ten that might not.
    """
    values = [t for t in span_types if t]
    return {
        "condition": "AND",
        "rules": [{"field": "span_type", "operator": "IN", "value": values}],
    }


class FiddlerSpanReader:
    """Pull spans from one Fiddler application.

    The application is identified by its UUID, which Fiddler's own API and UI
    both expose; this package never guesses or discovers it.

    ``base_url`` is the address of your own Fiddler site -- the one you open
    in a browser to sign in. Fiddler publishes no shared host: every
    deployment has its own.
    """

    def __init__(
        self,
        *,
        base_url: str | None = None,
        api_key: str | None = None,
        application_id: str | None = None,
        timeout: float = 30.0,
        transport: httpx.BaseTransport | None = None,
        http_client: httpx.Client | None = None,
        user_agent: str = "fiddler-neomundi",
    ) -> None:
        self._application_id = application_id
        self._owns_client = http_client is None
        if http_client is not None:
            self._client: httpx.Client | None = http_client
        elif base_url:
            headers = {"user-agent": user_agent, "content-type": "application/json"}
            if api_key:
                # The only place the key is ever written. Nothing reads it back.
                headers["authorization"] = f"Bearer {api_key}"
            self._client = httpx.Client(
                base_url=base_url.rstrip("/"),
                headers=headers,
                timeout=timeout,
                transport=transport,
            )
        else:
            self._client = None

    # -- lifecycle ---------------------------------------------------------

    def close(self) -> None:
        if self._client is not None and self._owns_client:
            self._client.close()

    def __enter__(self) -> FiddlerSpanReader:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # -- reading -----------------------------------------------------------

    def query(
        self,
        *,
        start_time: str,
        end_time: str,
        application_id: str | None = None,
        span_types: Sequence[str] | None = ("llm",),
        filter: Mapping[str, Any] | None = None,
        search: Mapping[str, Any] | None = None,
        ordering: str = "-start_time",
        page_size: int = 50,
        offset: int = 0,
    ) -> ReadOutcome:
        """One page of spans, or an outcome saying why there is none."""
        app_id = application_id or self._application_id
        if self._client is None or not app_id:
            return ReadOutcome(
                status=READ_NOT_CONFIGURED,
                reason=(
                    "no Fiddler address, key or application_id was given: nothing was "
                    "called and nothing was invented"
                ),
            )
        if filter is None and span_types:
            filter = span_type_filter(*span_types)
        request = _Request(
            application_id=app_id,
            start_time=start_time,
            end_time=end_time,
            filter=filter,
            search=search,
            ordering=ordering,
            page_size=page_size,
            offset=offset,
        )
        return self._post(request)

    def iter_spans(
        self,
        *,
        start_time: str,
        end_time: str,
        application_id: str | None = None,
        span_types: Sequence[str] | None = ("llm",),
        filter: Mapping[str, Any] | None = None,
        page_size: int = 50,
        max_spans: int | None = None,
    ) -> Iterator[FiddlerSpan]:
        """Walk pages until the server stops returning rows.

        Stops at ``MAX_OFFSET`` because the request schema refuses a larger
        offset: a window that needs more than 10 000 spans is narrowed by
        time, not by paging past a published bound.
        """
        seen = 0
        offset = 0
        while offset <= MAX_OFFSET:
            outcome = self.query(
                start_time=start_time,
                end_time=end_time,
                application_id=application_id,
                span_types=span_types,
                filter=filter,
                page_size=page_size,
                offset=offset,
            )
            if not outcome.ok or not outcome.spans:
                return
            for span in outcome.spans:
                if max_spans is not None and seen >= max_spans:
                    return
                yield span
                seen += 1
            if len(outcome.spans) < outcome.page_size:
                return
            offset += outcome.page_size

    # -- the one network call ---------------------------------------------

    def _post(self, request: _Request) -> ReadOutcome:
        assert self._client is not None  # guarded by query()
        payload = request.as_payload()
        try:
            response = self._client.post(SPANS_QUERY_PATH, json=payload)
        except Exception as exc:  # noqa: BLE001 -- criterion 3: nothing escapes
            return ReadOutcome(
                status=READ_TRANSPORT_ERROR,
                reason="Fiddler could not be reached; the caller was not affected",
                error_type=type(exc).__name__,
                offset=payload["offset"],
                page_size=payload["page_size"],
            )
        if response.status_code >= 400:
            return ReadOutcome(
                status=READ_HTTP_ERROR,
                reason=_http_reason(response.status_code),
                http_status=response.status_code,
                offset=payload["offset"],
                page_size=payload["page_size"],
            )
        try:
            body = response.json()
        except Exception as exc:  # noqa: BLE001
            return ReadOutcome(
                status=READ_MALFORMED_BODY,
                reason="the response body is not JSON",
                error_type=type(exc).__name__,
                http_status=response.status_code,
                offset=payload["offset"],
                page_size=payload["page_size"],
            )
        return _parse(body, offset=payload["offset"], page_size=payload["page_size"])


def _http_reason(status: int) -> str:
    """Fiddler's own documented meaning for the statuses this endpoint returns."""
    if status == 401:
        return (
            "401: Fiddler did not accept the key -- missing, mistyped, expired, disabled or revoked"
        )
    if status == 403:
        return (
            "403: the key was accepted but is not allowed to query this application; "
            "a Specific Projects service account needs a role on its project"
        )
    if status == 404:
        return "404: no such application, or the key cannot see it"
    if status == 429:
        return "429: rate limited (Fiddler publishes 10 req/s, 120 req/min on this endpoint)"
    if status >= 500:
        return f"{status}: Fiddler reported a server error"
    return f"{status}: Fiddler refused the query"


def _parse(body: Any, *, offset: int, page_size: int) -> ReadOutcome:
    """Read the paginated envelope the API serves, and nothing beyond it."""
    if not isinstance(body, Mapping):
        return ReadOutcome(
            status=READ_MALFORMED_BODY,
            reason="the response body is not an object",
            offset=offset,
            page_size=page_size,
        )
    data = body.get("data")
    if not isinstance(data, Mapping):
        return ReadOutcome(
            status=READ_MALFORMED_BODY,
            reason="the response carries no `data` object",
            offset=offset,
            page_size=page_size,
        )
    items = data.get("items")
    if items is None:
        items = []
    if not isinstance(items, Sequence) or isinstance(items, (str, bytes)):
        return ReadOutcome(
            status=READ_MALFORMED_BODY,
            reason="`data.items` is not a list of spans",
            offset=offset,
            page_size=page_size,
        )
    spans: list[FiddlerSpan] = []
    unreadable = 0
    for entry in items:
        parsed = FiddlerSpan.from_payload(entry) if isinstance(entry, Mapping) else None
        if parsed is None:
            unreadable += 1
            continue
        spans.append(parsed)
    total = data.get("total")
    served_page_size = data.get("page_size")
    return ReadOutcome(
        status=READ_OK,
        spans=tuple(spans),
        total=total if isinstance(total, int) and not isinstance(total, bool) else None,
        offset=offset,
        page_size=(
            served_page_size
            if isinstance(served_page_size, int) and not isinstance(served_page_size, bool)
            else page_size
        ),
        unreadable_rows=unreadable,
    )


@dataclass(frozen=True)
class ReadSummary:
    """Aggregate of a multi-page walk, for the examples and the notebook."""

    pages: int = 0
    spans: int = 0
    unreadable_rows: int = 0
    statuses: tuple[str, ...] = field(default_factory=tuple)

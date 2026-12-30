"""Read alerts a Wazuh deployment has already exported.

🔴 **This reader never talks to a Wazuh manager.** It opens a file a Wazuh
operator exported -- `alerts.json`, the JSON-lines file that the manager's
`jsonout_output` option writes under `<ossec_path>/logs/alerts/` -- and
nothing else. There is no API client here, no credential, and no socket.
`docs/ARCHITECTURE_DECISION.md` says why that is a decision and what it
costs.

The field names below are not invented: they are properties of Wazuh's own
index template, `extensions/elasticsearch/7.x/wazuh-template.json` at tag
`v4.14.12`, whose SHA-256 is recorded in `docs/PROVENANCE.md`. Anything
that template declares and this reader does not carry is reachable through
:attr:`WazuhAlert.raw`, unchanged.

## Missing observations

An exported alert omits every field the event did not produce. A reader
that filled those holes with 0, an empty string or "unknown" would be
inventing observations, so this one does not:

* an absent field becomes ``None`` and stays ``None``;
* a recorded 0 or False is kept exactly as recorded -- a `rule.level` of 0
  is a real Wazuh level, not a missing one;
* a line that is not an alert is collected in
  :attr:`AlertFile.unparseable` with the reason, never silently dropped and
  never half-read.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar

__all__ = [
    "AlertFile",
    "UnparseableLine",
    "WazuhAlert",
    "find_duplicates",
    "iter_alert_lines",
    "parse_alert",
    "read_alerts",
]


def _get(mapping: Mapping[str, Any] | None, *path: str) -> Any:
    """Walk ``path`` and return ``None`` the moment it leaves the document.

    🔴 Returns ``None`` only for *absent*. A recorded 0, False or empty list
    is returned unchanged, because each of those is an observation.
    """
    cursor: Any = mapping
    for part in path:
        if not isinstance(cursor, Mapping) or part not in cursor:
            return None
        cursor = cursor[part]
    return cursor


def _as_int(value: Any) -> int | None:
    """Wazuh writes `rule.id` and `rule.level` as strings in `alerts.json`.

    ⚠ ``bool`` is rejected on purpose: ``isinstance(True, int)`` is true in
    Python, and a level of ``True`` would read as 1.
    """
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        text = value.strip()
        if text.isdigit() or (text.startswith("-") and text[1:].isdigit()):
            return int(text)
    return None


def _as_str_list(value: Any) -> list[str] | None:
    """A single id and a list of ids are both valid in an exported alert."""
    if value is None:
        return None
    if isinstance(value, str):
        return [value]
    if isinstance(value, Sequence):
        return [str(item) for item in value]
    return None


def _as_str(value: Any) -> str | None:
    """Keep a string, refuse to stringify anything else into a fact."""
    return value if isinstance(value, str) else None


@dataclass(frozen=True)
class WazuhAlert:
    """One alert, exactly as a Wazuh export recorded it.

    Every optional field is ``None`` when the export did not carry it. The
    two fields that are *not* optional -- :attr:`rule_id` and
    :attr:`rule_level` -- are what makes a document an alert rather than a
    log line; :func:`parse_alert` refuses a document without them instead of
    guessing.
    """

    rule_id: int
    rule_level: int
    rule_description: str | None
    rule_groups: list[str] | None
    rule_mitre_ids: list[str] | None
    rule_firedtimes: int | None
    timestamp: str | None
    alert_id: str | None
    agent_id: str | None
    agent_name: str | None
    agent_ip: str | None
    manager_name: str | None
    location: str | None
    decoder_name: str | None
    full_log: str | None
    src_ip: str | None
    src_user: str | None
    dst_user: str | None
    src_port: str | None
    raw: Mapping[str, Any] = field(repr=False, default_factory=dict)

    #: The optional names, in the order the prompt declares them.
    #: 🔴 ``ClassVar`` is load-bearing: without it, `dataclass` would turn
    #: this into a twentieth *field* with a default, and every positional
    #: construction in the tests would still pass while `raw` quietly moved.
    OPTIONAL_FIELDS: ClassVar[tuple[str, ...]] = (
        "rule_description",
        "rule_groups",
        "rule_mitre_ids",
        "rule_firedtimes",
        "timestamp",
        "alert_id",
        "agent_id",
        "agent_name",
        "agent_ip",
        "manager_name",
        "location",
        "decoder_name",
        "full_log",
        "src_ip",
        "src_user",
        "dst_user",
        "src_port",
    )

    @property
    def absent_fields(self) -> list[str]:
        """The names this alert carries no value for, so a caller can say so.

        🔴 Used by the prompt builder to tell the assistant what it does
        *not* have, rather than letting it read the absence as a zero.
        """
        return [name for name in self.OPTIONAL_FIELDS if getattr(self, name) is None]


@dataclass(frozen=True)
class UnparseableLine:
    """A line the reader refused, with the reason it refused it."""

    line_number: int
    reason: str
    excerpt: str


@dataclass(frozen=True)
class AlertFile:
    """What one export file yielded: the alerts, and what was refused."""

    path: str
    alerts: list[WazuhAlert]
    unparseable: list[UnparseableLine]

    @property
    def total_records(self) -> int:
        return len(self.alerts) + len(self.unparseable)


def find_duplicates(alerts: Sequence[WazuhAlert]) -> dict[str, int]:
    """Alert ids appearing more than once, with how many times.

    🔴 **A redelivered export is a real risk and it costs money.** Wazuh writes
    a unique `id` per alert (`<timestamp>.<offset>`); an export replayed, or two
    overlapping exports concatenated, carries the same ids twice. Triaging the
    same alert twice bills two measurements for one event and puts two answers
    in the record for one alert.

    ⚠ **This reports; it does not deduplicate.** Dropping a record is a
    decision about someone's data, and a reader that silently halved a file
    would be worse than one that says what it saw. Alerts carrying no `id` are
    not counted -- an absent id is not a collision.
    """
    # 🔴 The name is load-bearing, not cosmetic. `tools/test_missing_observations.py`
    # treats `x.get(k, 0)` as a silent default that could hide a missing
    # observation, and exempts exactly one case: a local frequency counter
    # named `counts`. This IS that case -- a seed of zero here is arithmetic,
    # not an assumption about anybody's data -- so it takes the name the
    # library already reserved for it rather than a suppression comment.
    counts: dict[str, int] = {}
    for alert in alerts:
        if alert.alert_id is None:
            continue
        counts[alert.alert_id] = counts.get(alert.alert_id, 0) + 1
    return {alert_id: count for alert_id, count in counts.items() if count > 1}


def parse_alert(document: Mapping[str, Any]) -> WazuhAlert:
    """Build a :class:`WazuhAlert` from one exported document.

    Raises :class:`ValueError` when the document carries no usable
    ``rule.id`` or ``rule.level``. That is deliberate: an alert without a
    rule is a log line, and reading it as an alert with ``rule_id`` 0 would
    put a value into the chain that Wazuh never produced.
    """
    rule_id = _as_int(_get(document, "rule", "id"))
    rule_level = _as_int(_get(document, "rule", "level"))
    if rule_id is None:
        raise ValueError("no usable rule.id: a document without a rule is not an alert")
    if rule_level is None:
        raise ValueError("no usable rule.level: refusing to assume a severity")

    return WazuhAlert(
        rule_id=rule_id,
        rule_level=rule_level,
        rule_description=_as_str(_get(document, "rule", "description")),
        rule_groups=_as_str_list(_get(document, "rule", "groups")),
        rule_mitre_ids=_as_str_list(_get(document, "rule", "mitre", "id")),
        rule_firedtimes=_as_int(_get(document, "rule", "firedtimes")),
        timestamp=_as_str(_get(document, "timestamp")) or _as_str(_get(document, "@timestamp")),
        alert_id=_as_str(_get(document, "id")),
        agent_id=_as_str(_get(document, "agent", "id")),
        agent_name=_as_str(_get(document, "agent", "name")),
        agent_ip=_as_str(_get(document, "agent", "ip")),
        manager_name=_as_str(_get(document, "manager", "name")),
        location=_as_str(_get(document, "location")),
        decoder_name=_as_str(_get(document, "decoder", "name")),
        full_log=_as_str(_get(document, "full_log")),
        src_ip=_as_str(_get(document, "data", "srcip")),
        src_user=_as_str(_get(document, "data", "srcuser")),
        dst_user=_as_str(_get(document, "data", "dstuser")),
        src_port=_as_str(_get(document, "data", "srcport")),
        raw=dict(document),
    )


def iter_alert_lines(lines: Iterable[str]) -> Iterator[tuple[int, WazuhAlert | UnparseableLine]]:
    """Parse JSON-lines, yielding ``(line_number, alert_or_refusal)``.

    Never raises for a bad line: a caller reading a 400 MB export must not
    lose 399 MB of it to one truncated record.
    """
    for number, line in enumerate(lines, start=1):
        text = line.strip()
        if not text:
            continue
        try:
            document = json.loads(text)
        except json.JSONDecodeError as exc:
            yield number, UnparseableLine(number, f"not valid JSON: {exc.msg}", text[:120])
            continue
        if not isinstance(document, Mapping):
            yield number, UnparseableLine(number, "JSON value is not an object", text[:120])
            continue
        try:
            yield number, parse_alert(document)
        except ValueError as exc:
            yield number, UnparseableLine(number, str(exc), text[:120])


def read_alerts(path: str | Path) -> AlertFile:
    """Read an exported ``alerts.json``.

    🔴 A missing file raises :class:`FileNotFoundError` immediately. An
    empty :class:`AlertFile` would be indistinguishable from a real export
    that happened to contain nothing, and those are not the same answer.
    """
    target = Path(path)
    if not target.is_file():
        raise FileNotFoundError(f"no Wazuh alert export at {target}")

    alerts: list[WazuhAlert] = []
    refused: list[UnparseableLine] = []
    with target.open("r", encoding="utf-8", errors="replace") as handle:
        for _number, item in iter_alert_lines(handle):
            if isinstance(item, WazuhAlert):
                alerts.append(item)
            else:
                refused.append(item)
    return AlertFile(path=str(target), alerts=alerts, unparseable=refused)

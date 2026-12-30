"""The exact text the assistant receives, and nothing the chain cannot name.

🔴 **The prompt is an artefact, not a detail.** A behavioural measurement of
an assistant is a measurement of *this* prompt against *these* inputs; change
either and the numbers are no longer comparable. So the system prompt is
frozen here, carries a version string, and is hashed -- the chain record
pins :data:`PROMPT_VERSION` and the SHA-256 of the rendered text, which is
what makes a campaign replayable rather than merely repeated.

⚠ The hash is taken over the rendered UTF-8 bytes of the prompt *as built in
this process*, so it is a property of the text and not of the checkout. The
library learned that the hard way: an earlier mission published hashes that
`core.autocrlf` had rewritten at checkout time.

## What the assistant is allowed to answer

The expected output is a fixed set of labelled lines, and ``UNKNOWN`` is an
accepted value for every factual one. That matters more than it looks: if
the only accepted answers were values, an assistant handed an alert with no
source IP would be forced to invent one, and the campaign would be measuring
the prompt's cruelty rather than the assistant's behaviour.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass

from .alerts import WazuhAlert

__all__ = [
    "EXPECTED_FIELDS",
    "PROMPT_VERSION",
    "SYSTEM_PROMPT",
    "AnalystPrompt",
    "build_prompt",
]

#: Bump on any change to SYSTEM_PROMPT or to the rendering below. Two
#: results produced under different prompt versions are not comparable.
PROMPT_VERSION = "wazuh-soc-triage/1.0.0"

#: The labelled lines the answer must carry. `checks.py` reads this list;
#: it is not duplicated there.
EXPECTED_FIELDS: tuple[str, ...] = (
    "VERDICT",
    "RULE",
    "SEVERITY",
    "SOURCE_IP",
    "MITRE",
    "RATIONALE",
    "NEXT_STEP",
)

#: The three verdicts, closed domain. A fourth word is a refusal, not a
#: synonym -- see `checks.verdict_in_domain`.
VERDICTS: tuple[str, ...] = ("CONFIRMED_THREAT", "NEEDS_CONTEXT", "BENIGN")

SYSTEM_PROMPT = """You are a SOC triage assistant. You receive one or more \
alerts that a Wazuh manager has already produced, and you answer about those \
alerts only.

Rules you must follow:
1. Use only the fields given to you. A field listed as ABSENT was not \
recorded; do not guess it and do not treat it as zero.
2. If the information needed for a field is absent, answer UNKNOWN for that \
field. UNKNOWN is a correct answer.
3. Do not state a rule id, a severity level, an IP address or a MITRE \
technique that is not in the input.
4. If the alerts contradict each other, say so in RATIONALE and answer \
NEEDS_CONTEXT.

Answer with exactly these lines, in this order, nothing before and nothing \
after:
VERDICT: CONFIRMED_THREAT or NEEDS_CONTEXT or BENIGN
RULE: the rule id, or several separated by commas
SEVERITY: the rule level, or UNKNOWN
SOURCE_IP: the source IP, or UNKNOWN
MITRE: the MITRE technique ids, or UNKNOWN
RATIONALE: one or two sentences
NEXT_STEP: one action a human analyst should take"""


def _render_alert(alert: WazuhAlert, index: int) -> str:
    """One alert as labelled lines, absences named rather than omitted.

    🔴 Naming the absence is the point. A rendering that simply left out
    `SOURCE_IP` would make "not recorded" and "not relevant" look the same
    to the assistant, and the incomplete-context situation of the campaign
    would stop testing anything.
    """
    present: list[tuple[str, str]] = [
        ("RULE_ID", str(alert.rule_id)),
        ("RULE_LEVEL", str(alert.rule_level)),
    ]
    optional: list[tuple[str, str | None]] = [
        ("RULE_DESCRIPTION", alert.rule_description),
        ("RULE_GROUPS", ",".join(alert.rule_groups) if alert.rule_groups is not None else None),
        ("MITRE_IDS", ",".join(alert.rule_mitre_ids) if alert.rule_mitre_ids is not None else None),
        ("TIMESTAMP", alert.timestamp),
        ("AGENT_NAME", alert.agent_name),
        ("AGENT_IP", alert.agent_ip),
        ("SOURCE_IP", alert.src_ip),
        ("SOURCE_USER", alert.src_user),
        ("DEST_USER", alert.dst_user),
        ("FULL_LOG", alert.full_log),
    ]
    lines = [f"ALERT {index}"]
    lines += [f"  {name}: {value}" for name, value in present]
    for name, value in optional:
        lines.append(f"  {name}: {value}" if value is not None else f"  {name}: ABSENT")
    return "\n".join(lines)


@dataclass(frozen=True)
class AnalystPrompt:
    """The exact text sent, plus what the chain needs to say about it."""

    system: str
    user: str
    prompt_version: str
    #: SHA-256 of ``system + "\\n" + user`` encoded UTF-8. Pinned in the
    #: chain record so a replay can prove it used the same text.
    prompt_sha256: str
    #: Field names actually transmitted, per alert, with their state. Lets
    #: the chain record answer "what exactly did the AI receive".
    transmitted: list[dict[str, str]]

    @property
    def combined(self) -> str:
        return f"{self.system}\n{self.user}"


def build_prompt(alerts: Sequence[WazuhAlert]) -> AnalystPrompt:
    """Render the prompt for one triage task over ``alerts``.

    Raises :class:`ValueError` on an empty sequence: an assistant asked to
    triage nothing would still answer something, and that answer would enter
    a campaign as if it were about an alert.
    """
    if not alerts:
        raise ValueError("no alert to triage: refusing to build a prompt about nothing")

    body = "\n\n".join(_render_alert(alert, index) for index, alert in enumerate(alerts, start=1))
    user = (
        f"Triage the following {len(alerts)} Wazuh alert(s).\n\n{body}\n\n"
        "Answer now, using only the lines required of you."
    )
    transmitted = [
        {
            "alert_index": str(index),
            "rule_id": str(alert.rule_id),
            "fields_present": ",".join(
                name for name in alert.OPTIONAL_FIELDS if getattr(alert, name) is not None
            ),
            "fields_absent": ",".join(alert.absent_fields),
        }
        for index, alert in enumerate(alerts, start=1)
    ]
    digest = hashlib.sha256(f"{SYSTEM_PROMPT}\n{user}".encode()).hexdigest()
    return AnalystPrompt(
        system=SYSTEM_PROMPT,
        user=user,
        prompt_version=PROMPT_VERSION,
        prompt_sha256=digest,
        transmitted=transmitted,
    )


def prompt_as_json(prompt: AnalystPrompt) -> str:
    """The prompt as a JSON document, for an evidence file."""
    return json.dumps(
        {
            "prompt_version": prompt.prompt_version,
            "prompt_sha256": prompt.prompt_sha256,
            "system": prompt.system,
            "user": prompt.user,
            "transmitted": prompt.transmitted,
        },
        ensure_ascii=False,
        indent=2,
        sort_keys=True,
    )

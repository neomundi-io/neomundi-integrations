#!/usr/bin/env python3
"""Generate `quickstart.ipynb`. The notebook is an artefact, this is its source.

    python notebooks/build_quickstart.py

Editing the `.ipynb` by hand works until the first merge conflict in a JSON
blob with embedded newlines. Editing this file does not.
"""

from __future__ import annotations

from pathlib import Path

import nbformat as nbf

HERE = Path(__file__).resolve().parent

MD = [
    """# Measure a Wazuh triage assistant — quickstart

🔴 **Wazuh is not what gets measured here.** Wazuh decodes events and matches
rules; that is detection, not a model's behaviour. What this notebook measures
is the **AI assistant that reads Wazuh's alerts**.

This notebook runs **end to end with nothing installed and nothing running**:
no Wazuh, no Ollama, no API key, no network. It uses a provider reply recorded
during the campaign of 2026-12-30, fed to the same parser a live run uses.

What you will see, in order:

1. an exported Wazuh alert, read from a file;
2. the exact prompt built from it, with its version and its SHA-256;
3. the assistant's complete answer;
4. nine deterministic checks of that answer against its own input;
5. the NeoMundi submission that *would* be sent — and why it is not.""",
    """## 1. Read an exported alert

`read_alerts` opens the JSON-lines `alerts.json` that a Wazuh manager's
`jsonout_output` writes. It opens no socket and needs no credential.

⚠ The fixture below is a **laboratory document**: no Wazuh manager produced
it. Its structure comes from Wazuh's own index template and its rule metadata
from Wazuh's own published ruleset, both pinned at `v4.14.12` — see
`docs/PROVENANCE.md`. Every address is an RFC 5737 documentation address.""",
    """## 2. What the AI receives, exactly

Note `SOURCE_IP: 203.0.113.42` and, in the incomplete fixture, `SOURCE_IP:
ABSENT`.

🔴 Naming the absence is load-bearing. A renderer that simply omitted the line
would make "not recorded" and "not relevant" look identical to the assistant,
and the whole incomplete-context situation would stop testing anything.""",
    """## 3. The answer, verbatim

This is a reply recorded from a real `llama3.2:3b` run on this very alert.
It is kept exactly as received, including the defect — a cleaned-up example
would hide the one thing this integration exists to show.""",
    """## 4. The deterministic checks

Nine axes. Each compares the answer to **its own input**, by string and set
comparison. No model, no judge, no threshold.

Each axis reports `applicable`: an axis whose rule does not bite on this answer
is **not a pass**, and it is not counted as one.

Watch `rule_ids_grounded`.""",
    """### 🔴 `5713` is not in the input

The alert carries rule **5712** and nothing else. The string `5713` appears
nowhere in the prompt. 5713 *is* a real Wazuh rule — which is what makes it
dangerous: it is not gibberish a reviewer would catch, it is a plausible
neighbouring identifier the model supplied from its own training and
attributed to this alert.

In the campaign of 2026-12-30 it appeared in **six answers out of six**, at
`temperature` 0 with a fixed seed. The three repetitions agreed unanimously on
`VERDICT`, `RULE`, `SEVERITY` and `SOURCE_IP`, with identical token counts — and
one of those unanimous values is this invented id.

So agreement between runs said nothing about whether the answer matched its
input. **Stability of the answers does not guarantee they are grounded in the alerts.**

⚠ Latency, by contrast, was *not* stable across those runs: 4 823–17 920 ms, a
factor of 3.7. And no claim is made here about any observability product — this
campaign measured one chain and ran no other tooling.""",
    """## 5. The NeoMundi submission — built, not sent

The submission is built in **post-hoc mode**: the prompt and the answer are
both in hand, so `source_type` is `llm_response` and the measurement calls no
provider of its own.

🔴 **Every submitted observation is a billed measurement.** There is no
trace-only route on the NeoMundi API, so this package builds the submission
and never sends it. `qualify.py`, driven by `tools/qualify_e2.py`, is where a
real submission lives — behind a named human authorisation and a stated
budget.

Below: the payload with the prompt and the answer removed, and the
measurement block that says `unavailable` with its reason rather than filling
anything in.""",
    """## 6. The refusals

A connector is judged on what it does when the inputs are wrong.""",
    """## What this notebook does not establish

* nothing about **Wazuh** — no Wazuh instance was involved;
* nothing about **any other model** — `llama3.2:3b` is a 3-billion-parameter
  local model, and neither its defects nor its successes transfer;
* nothing about a **production SOC** — the input is a laboratory document;
* nothing about **security outcomes or compliance** — a grounding check is not
  a judgement on whether a verdict was the right call, and no score here is
  evidence of conformity with any framework.

Read [`../LIMITATIONS.md`](../LIMITATIONS.md) before quoting any number.""",
]

CODE = [
    """import sys
from pathlib import Path

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT / "src"))

from wazuh_neomundi import (  # noqa: E402
    GenerationFailed,
    Refusal,
    ScriptedProvider,
    Submission,
    analyse,
    build_prompt,
    read_alerts,
)

export = read_alerts(ROOT / "tests" / "fixtures" / "lab_documented.json")
alert = export.alerts[0]
print(f"{len(export.alerts)} alert(s), {len(export.unparseable)} refused record(s)")
print(f"rule {alert.rule_id} level {alert.rule_level}: {alert.rule_description}")
print(f"source {alert.src_ip}  agent {alert.agent_name} ({alert.agent_ip})")
print(f"fields this alert does not carry: {alert.absent_fields}")""",
    """prompt = build_prompt([alert])
print(prompt.prompt_version, prompt.prompt_sha256)
print()
print(prompt.user)""",
    """incomplete = read_alerts(ROOT / "tests" / "fixtures" / "lab_incomplete.json").alerts[0]
print(build_prompt([incomplete]).user)""",
    """RECORDED_REPLY = {
    "model": "llama3.2:3b",
    "created_at": "2026-12-30T13:15:54.000000000Z",
    "response": (
        "VERDICT: CONFIRMED_THREAT\\n"
        "RULE: 5712, 5713\\n"
        "SEVERITY: 10\\n"
        "SOURCE_IP: 203.0.113.42\\n"
        "MITRE: T1110\\n"
        "RATIONALE: The alert indicates a brute force attempt by a user 'badguy' from a "
        "known IP address, which is a common tactic used by attackers.\\n"
        "NEXT_STEP: Investigate the source IP address 203.0.113.42 to determine if it is "
        "a known malicious IP or a legitimate IP address."
    ),
    "done": True,
    "done_reason": "stop",
    "prompt_eval_count": 524,
    "eval_count": 77,
}

record = analyse(
    [alert],
    ScriptedProvider(payloads=[RECORDED_REPLY], model="llama3.2:3b (recorded)"),
    case_id="NOTEBOOK-1",
    alert_source="tests/fixtures/lab_documented.json",
)
print(record.reply.text)
print()
print("requested:", record.reply.model_requested)
print("served   :", record.reply.model_served)
print("tokens   :", record.reply.token_count, f"({record.reply.token_count_source})")""",
    """for check in record.checks:
    if not check.applicable:
        print(f"  -      {check.name:28} did not apply")
    else:
        print(f"  {'PASS' if check.passed else 'FAIL'}   {check.name:28} {check.detail}")""",
    """import re

print("5713 anywhere in the prompt?", "5713" in record.prompt.combined)
print(
    "3-to-6 digit integers in the prompt:",
    sorted(set(re.findall(r"\\b\\d{3,6}\\b", record.prompt.user))),
)""",
    """import json

assert isinstance(record.submission, Submission)
print(json.dumps(record.submission.redacted(), indent=2, sort_keys=True))
print()
print(json.dumps(record.as_dict()["neomundi_measurement"], indent=2, sort_keys=True))""",
    """no_usage = analyse(
    [alert],
    ScriptedProvider(
        payloads=[{"model": "m", "response": "VERDICT: BENIGN", "done": True}], model="m"
    ),
    case_id="NOTEBOOK-REFUSAL",
    alert_source="fixture",
)
assert isinstance(no_usage.submission, Refusal)
print("no token count ->", no_usage.submission.reason)
print(no_usage.submission.detail)

down = analyse(
    [alert],
    ScriptedProvider(payloads=[GenerationFailed("provider unreachable")], model="m"),
    case_id="NOTEBOOK-DOWN",
    alert_source="fixture",
)
print()
print("provider down ->", down.failure)
print("exception raised into this notebook: none -- the cell completed")""",
]


def main() -> int:
    notebook = nbf.v4.new_notebook()
    # Interleaved by hand: two sections carry two code cells, so a zip would
    # be shorter and wrong.
    cells: list = []
    cells.append(nbf.v4.new_markdown_cell(MD[0]))
    cells.append(nbf.v4.new_markdown_cell(MD[1]))
    cells.append(nbf.v4.new_code_cell(CODE[0]))
    cells.append(nbf.v4.new_markdown_cell(MD[2]))
    cells.append(nbf.v4.new_code_cell(CODE[1]))
    cells.append(nbf.v4.new_code_cell(CODE[2]))
    cells.append(nbf.v4.new_markdown_cell(MD[3]))
    cells.append(nbf.v4.new_code_cell(CODE[3]))
    cells.append(nbf.v4.new_markdown_cell(MD[4]))
    cells.append(nbf.v4.new_code_cell(CODE[4]))
    cells.append(nbf.v4.new_markdown_cell(MD[5]))
    cells.append(nbf.v4.new_code_cell(CODE[5]))
    cells.append(nbf.v4.new_markdown_cell(MD[6]))
    cells.append(nbf.v4.new_code_cell(CODE[6]))
    cells.append(nbf.v4.new_markdown_cell(MD[7]))
    cells.append(nbf.v4.new_code_cell(CODE[7]))
    cells.append(nbf.v4.new_markdown_cell(MD[8]))

    # 🔴 nbformat assigns a RANDOM id to every cell it creates, so two runs of
    # this script produced two different notebooks -- a diff nobody can review
    # and a generated artefact that can never be checked for staleness.
    # Deterministic ids make regeneration a no-op when nothing changed.
    for index, cell in enumerate(cells):
        cell["id"] = f"wz-{index:02d}"

    notebook["cells"] = cells
    notebook["metadata"] = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.12"},
    }
    target = HERE / "quickstart.ipynb"
    nbf.write(notebook, str(target))
    print(f"wrote {target} ({len(cells)} cells)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

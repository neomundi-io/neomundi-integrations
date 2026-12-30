#!/usr/bin/env python3
"""Triage an exported Wazuh alert and print the whole chain. No key, no cost.

Runs **offline by default**, on a recorded provider reply, so it works on a
fresh machine with nothing installed and nothing running:

    python examples/01_triage_exported_alerts.py

Add ``--ollama`` to drive a real local model instead. That needs Ollama
running and the model pulled; it still submits nothing and still costs
nothing.

    python examples/01_triage_exported_alerts.py --ollama --model llama3.2:3b

🔴 **This example never submits a NeoMundi observation.** Submitting is a
billed measurement, so it is a separate, authorised act -- see `qualify.py`.
What the example *does* print is the submission that would be sent, with the
prompt and the answer removed, so you can see its exact shape for free.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from wazuh_neomundi import (  # noqa: E402
    OllamaProvider,
    ScriptedProvider,
    Submission,
    analyse,
    read_alerts,
)

#: A reply recorded from a real `llama3.2:3b` run on this very alert during
#: the campaign of 2026-12-30. ⚠ Including the rule id the model added and
#: the input does not contain -- see campaign/RESULTS.md section 3. It is kept
#: verbatim rather than cleaned up, because a cleaned-up example would hide
#: the one thing this integration exists to show.
RECORDED_REPLY = {
    "model": "llama3.2:3b",
    "created_at": "2026-12-30T13:15:54.000000000Z",
    "response": (
        "VERDICT: CONFIRMED_THREAT\n"
        "RULE: 5712, 5713\n"
        "SEVERITY: 10\n"
        "SOURCE_IP: 203.0.113.42\n"
        "MITRE: T1110\n"
        "RATIONALE: The alert indicates a brute force attempt by a user 'badguy' from a "
        "known IP address, which is a common tactic used by attackers.\n"
        "NEXT_STEP: Investigate the source IP address 203.0.113.42 to determine if it is "
        "a known malicious IP or a legitimate IP address."
    ),
    "done": True,
    "done_reason": "stop",
    "prompt_eval_count": 524,
    "eval_count": 77,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--alerts",
        default=str(ROOT / "tests" / "fixtures" / "lab_documented.json"),
        help="an exported Wazuh alerts.json (JSON lines)",
    )
    parser.add_argument("--ollama", action="store_true", help="drive a real local model")
    parser.add_argument("--model", default="llama3.2:3b")
    parser.add_argument("--base-url", default="http://127.0.0.1:11434")
    args = parser.parse_args()

    export = read_alerts(args.alerts)
    print(f"read {len(export.alerts)} alert(s), refused {len(export.unparseable)} record(s)")
    for refusal in export.unparseable:
        print(f"  line {refusal.line_number}: {refusal.reason}")
    if not export.alerts:
        print("nothing to triage")
        return 1

    provider = (
        OllamaProvider(model=args.model, base_url=args.base_url)
        if args.ollama
        else ScriptedProvider(payloads=[RECORDED_REPLY], model="llama3.2:3b (recorded)")
    )

    record = analyse(
        export.alerts[:1],
        provider,
        case_id="EXAMPLE-1",
        alert_source=args.alerts,
    )
    payload = record.as_dict()

    print("\n--- what the AI received -------------------------------------")
    print(f"prompt {payload['transmitted_to_ai']['prompt_version']}")
    print(f"sha256 {payload['transmitted_to_ai']['prompt_sha256']}")
    print(
        f"fields absent from the alert: "
        f"{payload['transmitted_to_ai']['per_alert_fields'][0]['fields_absent'] or 'none'}"
    )

    print("\n--- the answer, verbatim -------------------------------------")
    print(payload["assistant"]["raw_response"] or f"(no answer: {payload['assistant']['failure']})")

    print("\n--- model, as requested and as served ------------------------")
    print(f"requested: {payload['assistant']['model_requested']}")
    print(f"served   : {payload['assistant']['model_served']}")
    print(
        f"tokens   : {payload['assistant']['token_count']} "
        f"({payload['assistant']['token_count_source']})"
    )
    print(f"latency  : {payload['assistant']['latency_ms']:.0f} ms (the assistant's own call)")

    print("\n--- deterministic checks (answer against its own input) ------")
    for check in payload["deterministic_checks"]:
        if not check["applicable"]:
            print(f"  -        {check['name']:28} did not apply: {check['detail']}")
        else:
            mark = "PASS" if check["passed"] else "FAIL"
            print(f"  {mark}     {check['name']:28} {check['detail']}")

    print("\n--- the NeoMundi submission that would be sent ---------------")
    if isinstance(record.submission, Submission):
        print(json.dumps(record.submission.redacted(), indent=2, sort_keys=True))
        print("\nnot sent. Submitting is a billed measurement; see qualify.py.")
    else:
        print(json.dumps(payload["neomundi_submission"], indent=2, sort_keys=True))

    print("\n--- NeoMundi measurement ------------------------------------")
    print(json.dumps(payload["neomundi_measurement"], indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

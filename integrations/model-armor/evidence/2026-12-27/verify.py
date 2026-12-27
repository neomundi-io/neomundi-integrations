"""Offline replay. Run with the pinned connector source on PYTHONPATH."""
import hashlib
import json
from pathlib import Path
from model_armor_neomundi import ModelArmorRecorder, read_sanitization_result

root = Path(__file__).resolve().parent
record = json.loads((root / "record.json").read_bytes())


def load(name):
    raw = (root / (name + ".json")).read_bytes()
    if hashlib.sha256(raw).hexdigest() != record[name + "_sha256"]:
        raise ValueError(name)
    return json.loads(raw)


plan = load("protocol")
response = load("response")
verdict = read_sanitization_result(response, text=plan["text"],
                                    operation=plan["operation"], template=plan["template"])
outcome = ModelArmorRecorder(submit=False).record(verdict)
actual = dict(complete=verdict.is_complete, flagged=verdict.flagged,
              skipped=list(verdict.skipped_filters), invocation=verdict.invocation_result,
              submitted=outcome.submitted)
if actual != record["verdict"] or outcome.submitted:
    raise ValueError("verdict mismatch")
print(json.dumps(actual))

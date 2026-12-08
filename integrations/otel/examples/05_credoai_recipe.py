"""Recipe: Credo AI, through its official SDK -- E1 offline, no new package.

Question: through the official SDK, what is the smallest surface that attaches
a NeoMundi evidence reference to an existing Credo AI USE CASE control
requirement, and, checked separately, to a MODEL -- and which identifiers
survive the trip?

What is real: the ``pycredoai`` package (its real ``CredoAI`` client, its real
API-key -> JWT exchange, its real Pydantic request models and httpx
transport). What is simulated: the Credo AI backend -- an HTTP stub on
127.0.0.1 that records every request, stores what it is given and serves it
back. No Credo AI account, no model provider, no NeoMundi call.

The NeoMundi record is the same sanitised fixture used by
``04_validmind_recipe.py`` -- ``tests/fixtures/rest_complete_allow.json``, a
real production ``/v1/govern`` response with identifiers replaced by fictive
ones -- because Credo AI attaches evidence to a record an application
ALREADY HOLDS, from any NeoMundi-measured interaction, rather than performing
the measurement itself.

What this establishes: what the CLIENT emits and how it parses a reply. What
it does NOT establish: what a real Credo AI tenant accepts, displays, indexes,
or how its backend types the evidence (control requirement / question type
are decided server-side).

🔴 E1: ``pycredoai`` is NOT in this package's extras -- it is a niche SDK and
nothing in ``otel-neomundi`` depends on it. Install it yourself:

    pip install -e ".[examples]" pycredoai==1.5.1
    python examples/05_credoai_recipe.py

Exit code 0 means all thirteen criteria held.
"""

from __future__ import annotations

import hashlib
import json
import socket
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

#: Guard: nothing may leave the loopback. Proves the recipe is offline.
_real_connect = socket.socket.connect
OUTBOUND_REFUSED: list[str] = []


def _guarded_connect(self, addr):
    host = addr[0] if isinstance(addr, tuple) else str(addr)
    if host not in ("127.0.0.1", "localhost", "::1"):
        OUTBOUND_REFUSED.append(host)
        raise OSError(f"E1 guard: outbound connection to {host} refused")
    return _real_connect(self, addr)


socket.socket.connect = _guarded_connect

#: Fictive tenant objects -- this recipe invents nothing a server would.
TENANT = "tenant-fictif"
USE_CASE_ID = "uc_fictif_0001"
CONTROL_ID = "ctl_fictif_0001"
CONTROL_REQ_ID = "creq_fictif_0001"
SECTION_ID = "sec_fictif_0001"
QUESTION_ID = "q_fictif_0001"
MODEL_ID = "mdl_fictif_0001"
MODEL_SECTION_ID = "sec_fictif_0002"
MODEL_QUESTION_ID = "q_fictif_0002"

CAPTURED: list[dict] = []
STORE: dict[str, list[dict]] = {}


class CredoAIStub(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _body(self) -> bytes:
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n) if n else b""

    def _record(self, body: bytes) -> None:
        headers = dict(self.headers.items())
        for key in list(headers):
            if key.lower() in ("authorization", "x-api-key"):
                headers[key] = "<fictive, redacted>"
        CAPTURED.append(
            {"method": self.command, "path": self.path, "headers": headers, "body": body}
        )

    def _reply(self, payload: dict, code: int = 200) -> None:
        data = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        body = self._body()
        self._record(body)
        path = self.path.split("?")[0]
        if path.endswith("/auth/token"):
            return self._reply({"access_token": "jwt-fictif", "token_type": "bearer"})
        if path.endswith("/file_evidences"):
            ev = {
                "id": "ev_fictif_file",
                "type": "file",
                "data": {
                    "url": "https://stub.invalid/files/neomundi_record.json",
                    "filename": "neomundi_record.json",
                },
            }
            STORE.setdefault(path.replace("/file_evidences", "/evidences"), []).append(ev)
            return self._reply(ev, 201)
        if path.endswith("/evidences"):
            req = json.loads(body)
            ev = {
                "id": "ev_fictif_text",
                "type": "text",
                "question_id": req.get("question_id"),
                "control_requirement_id": req.get("control_requirement_id"),
                "data": req["data"],
                "generated_at": req.get("generated_at"),
            }
            STORE.setdefault(path, []).append(ev)
            return self._reply(ev, 201)
        return self._reply({}, 404)

    def do_PATCH(self):
        body = self._body()
        self._record(body)
        req = json.loads(body)
        path = self.path.split("?")[0]
        object_id = path.rsplit("/", 1)[-1]
        custom_fields = [
            {"custom_field_id": "cf_fictif_0001", **field}
            for field in req.get("custom_fields") or []
        ]
        return self._reply(
            {"id": object_id, "name": "objet fictif", "custom_fields": custom_fields}
        )

    def do_GET(self):
        self._record(b"")
        items = STORE.get(self.path.split("?")[0], [])
        return self._reply({"data": items})


def neomundi_reference(record: dict, record_bytes: bytes) -> dict:
    """The NeoMundi evidence reference, built only from fields the API already returns."""
    audit = record.get("audit") or {}
    return {
        "request_id": record["request_id"],
        "trace_id": audit.get("trace_id"),
        "measurement_version": audit.get("measurement_version"),
        "record_sha256": hashlib.sha256(record_bytes).hexdigest(),
    }


def ref_text(ref: dict) -> str:
    return (
        "NeoMundi evidence -- request_id={request_id}; trace_id={trace_id}; "
        "measurement_version={measurement_version}; record_sha256={record_sha256}"
    ).format(**ref)


def main() -> int:
    fixture = (
        Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "rest_complete_allow.json"
    )
    record_bytes = fixture.read_bytes()
    record = {k: v for k, v in json.loads(record_bytes).items() if not k.startswith("_fixture_")}
    record_bytes = json.dumps(record).encode()
    ref = neomundi_reference(record, record_bytes)

    server = HTTPServer(("127.0.0.1", 0), CredoAIStub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"

    from importlib.metadata import version

    pycredoai_version = version("pycredoai")
    from credoai import CredoAI
    from credoai.models import (
        ControlEvidenceCreate,
        CustomFieldValueUpdate,
        EvidenceCreate,
        ModelUpdate,
        TextData,
        UseCaseCustomField,
        UseCaseUpdate,
    )

    print("pycredoai", pycredoai_version)
    client = CredoAI(base_url=base, api_key="cle-fictive", tenant=TENANT)
    text = ref_text(ref)

    # 1. Use case -- control requirement evidence (the governance anchor).
    client.use_case_evidence.create_use_case_control_evidence(
        USE_CASE_ID,
        CONTROL_ID,
        ControlEvidenceCreate(control_requirement_id=CONTROL_REQ_ID, data=TextData(value=text)),
    )
    # 2. Use case -- the full record as a .json file, on the same control.
    client.use_case_evidence.create_use_case_control_file_evidence(
        USE_CASE_ID,
        CONTROL_ID,
        file=("neomundi_record.json", record_bytes, "application/json"),
        control_requirement_id=CONTROL_REQ_ID,
    )
    # 3. Use case -- questionnaire question evidence (alternative anchor).
    client.use_case_evidence.create_use_case_section_evidence(
        USE_CASE_ID,
        SECTION_ID,
        EvidenceCreate(question_id=QUESTION_ID, data=TextData(value=text)),
    )
    # 4. Use case -- custom field (requires the tenant to define it).
    client.use_cases.update(
        USE_CASE_ID,
        UseCaseUpdate(
            custom_fields=[UseCaseCustomField(name="neomundi_request_id", value=ref["request_id"])]
        ),
    )
    # 5. Model -- checked separately: section evidence + custom field.
    client.model_evidence.create_model_section_evidence(
        MODEL_ID,
        MODEL_SECTION_ID,
        EvidenceCreate(question_id=MODEL_QUESTION_ID, data=TextData(value=text)),
    )
    client.models.update(
        MODEL_ID,
        ModelUpdate(
            custom_fields=[
                CustomFieldValueUpdate(name="neomundi_request_id", value=ref["request_id"])
            ]
        ),
    )
    # 6. Negative: a free `metadata` key, the natural reflex, on both levels.
    before = len(CAPTURED)
    client.use_case_evidence.create_use_case_control_evidence(
        USE_CASE_ID,
        CONTROL_ID,
        ControlEvidenceCreate(
            control_requirement_id=CONTROL_REQ_ID,
            data=TextData(value="probe", metadata=ref),
            metadata=ref,
        ),
    )
    negative_body = CAPTURED[before]["body"]
    # 7. Negative: unnamed bytes refused client-side.
    try:
        client.use_case_evidence.create_use_case_section_file_evidence(
            USE_CASE_ID, SECTION_ID, file=record_bytes, question_id=QUESTION_ID
        )
        unnamed_refused = False
    except TypeError:
        unnamed_refused = True
    # 8. Retrieval: read back from the use case control, re-find the request_id.
    listed = client.use_case_evidence.list_use_case_control_evidence(USE_CASE_ID, CONTROL_ID)
    found = [
        e for e in listed if getattr(e.data, "value", None) and ref["request_id"] in e.data.value
    ]
    # 9. Outbound attempt must be refused by the guard (proves the guard works).
    try:
        socket.create_connection(("203.0.113.1", 443), timeout=0.1)  # TEST-NET-3
    except OSError:
        pass
    server.shutdown()

    def hit(method: str, suffix: str) -> list[dict]:
        return [
            c
            for c in CAPTURED
            if c["method"] == method and c["path"].split("?")[0].endswith(suffix)
        ]

    api = "/api/v1/integration"
    uc_control = hit("POST", f"{api}/use_cases/{USE_CASE_ID}/controls/{CONTROL_ID}/evidences")
    uc_file = hit("POST", f"{api}/use_cases/{USE_CASE_ID}/controls/{CONTROL_ID}/file_evidences")
    uc_section = hit(
        "POST", f"{api}/use_cases/{USE_CASE_ID}/questionnaire_sections/{SECTION_ID}/evidences"
    )
    uc_custom_field = hit("PATCH", f"{api}/use_cases/{USE_CASE_ID}")
    model_section = hit(
        "POST", f"{api}/models/{MODEL_ID}/questionnaire_sections/{MODEL_SECTION_ID}/evidences"
    )
    model_custom_field = hit("PATCH", f"{api}/models/{MODEL_ID}")
    first = json.loads(uc_control[0]["body"]) if uc_control else {}
    blob = first.get("data", {}).get("value", "")

    checks = {}
    checks["C1 auth: API key exchanged on POST /auth/token, tenant header sent"] = bool(
        hit("POST", f"{api}/auth/token")
    ) and all(c["headers"].get("X-Tenant") == TENANT for c in CAPTURED)
    checks["C2 use case control evidence: path names use case + control"] = len(uc_control) >= 1
    checks["C3 body = {control_requirement_id, data:{value}} and nothing else"] = (
        sorted(first) == ["control_requirement_id", "data"]
        and first.get("control_requirement_id") == CONTROL_REQ_ID
    )
    checks["C4 request_id, trace_id, measurement_version, sha256 all in value"] = all(
        str(ref[k]) in blob
        for k in ("request_id", "trace_id", "measurement_version", "record_sha256")
    )
    checks["C5 full record attached as .json file on the control, bytes intact"] = (
        len(uc_file) == 1
        and record_bytes in uc_file[0]["body"]
        and b'filename="neomundi_record.json"' in uc_file[0]["body"]
    )
    checks["C6 questionnaire question evidence on the use case carries the ref"] = (
        len(uc_section) == 1 and ref["request_id"] in uc_section[0]["body"].decode()
    )
    checks["C7 use case custom field carries request_id"] = len(
        uc_custom_field
    ) == 1 and json.loads(uc_custom_field[0]["body"])["custom_fields"][0] == {
        "name": "neomundi_request_id",
        "value": ref["request_id"],
    }
    checks["C8 model path (separate): section evidence + custom field carry request_id"] = (
        len(model_section) == 1
        and ref["request_id"] in model_section[0]["body"].decode()
        and len(model_custom_field) == 1
        and ref["request_id"] in model_custom_field[0]["body"].decode()
    )
    checks["C9 negative: free `metadata` key silently dropped by the SDK (both levels)"] = (
        b"metadata" not in negative_body and ref["request_id"].encode() not in negative_body
    )
    checks["C10 negative: unnamed file bytes refused client-side (TypeError)"] = unnamed_refused
    checks["C11 retrieval: list on the control re-finds the request_id"] = len(found) >= 1
    checks["C12 no NeoMundi record field leaks into headers"] = all(
        ref["request_id"] not in json.dumps(c["headers"]) for c in CAPTURED
    )
    checks["C13 E1 guard: only loopback reached, outbound attempt refused"] = OUTBOUND_REFUSED == [
        "203.0.113.1"
    ]

    print("\n## the NeoMundi evidence reference")
    print(json.dumps(ref, indent=1))
    print(f"\n## {sum(checks.values())}/{len(checks)} criteria held.")
    for label, held in checks.items():
        print(("PASS  " if held else "FAIL  ") + label)

    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())

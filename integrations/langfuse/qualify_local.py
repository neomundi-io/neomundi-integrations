"""Local proof for ``confirm()``: a real Langfuse server, no account, no cost.

Runs against a **self-hosted** Langfuse started locally (``docker compose
up`` from Langfuse's own repository, with ``LANGFUSE_INIT_*`` throwaway
keys). It never contacts NeoMundi: the measurement is the recorded server
response in ``tests/fixtures``, parsed by the real SDK. Spend: 0 CHF.

Four facts, each read back from the server rather than assumed:

1. a ``queued`` write confirms as ``persisted``, every score by its id;
2. writing the same measurement again is idempotent -- still one score per
   id, still ``persisted`` (Langfuse upserts on the id);
3. overwriting one id with another value is caught as ``divergent``;
4. a write whose ingestion was refused -- unknown keys, so Langfuse
   answers 401, logs and drops -- is never reported ``persisted``; read
   with valid keys, its ids are absent and it confirms ``not_persisted``.

    LANGFUSE_HOST=http://localhost:3000 \\
    LANGFUSE_PUBLIC_KEY=pk-lf-... LANGFUSE_SECRET_KEY=sk-lf-... \\
    python qualify_local.py

Refuses any host that is not ``localhost``/``127.0.0.1``: this script is the
local proof, and must not be mistaken for the cloud one (``qualify.py``).
"""

from __future__ import annotations

import datetime as dt
import json
import os
import sys
import time
import uuid
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "src"))

from langfuse import Langfuse  # noqa: E402
from neomundi import GovernResult  # noqa: E402

from langfuse_neomundi import (  # noqa: E402
    DIVERGENT,
    NOT_PERSISTED,
    PERSISTED,
    QUEUED,
    NeoMundiLangfuseBridge,
)

FIXTURE = HERE / "tests" / "fixtures" / "rest_complete_allow.json"


def _client(host: str, public: str, secret: str) -> Langfuse:
    return Langfuse(public_key=public, secret_key=secret, base_url=host, flush_at=1)


def _rows_per_id(lf: Langfuse, trace_id: str, ids: list[str]) -> dict[str, int]:
    page = lf.api.scores.get_many(id=",".join(ids), trace_id=trace_id, limit=100)
    counts = dict.fromkeys(ids, 0)
    for row in page.data:
        counts[row.id] = counts.get(row.id, 0) + 1
    return counts


def main() -> int:
    host = os.environ.get("LANGFUSE_HOST", "http://localhost:3000")
    if urlparse(host).hostname not in ("localhost", "127.0.0.1"):
        print(f"refused: {host!r} is not a local server", file=sys.stderr)
        return 2
    public = os.environ.get("LANGFUSE_PUBLIC_KEY", "")
    secret = os.environ.get("LANGFUSE_SECRET_KEY", "")
    if not public or not secret:
        print("refused: LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY not set", file=sys.stderr)
        return 2

    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    payload = {k: v for k, v in payload.items() if not k.startswith("_fixture_")}
    measurement = GovernResult.from_dict(payload)

    lf = _client(host, public, secret)
    health = lf.api.health.health()
    trace_id = Langfuse.create_trace_id(seed=f"e31-{uuid.uuid4().hex}")
    with lf.start_as_current_observation(
        name="e31-confirm-local", trace_context={"trace_id": trace_id}
    ):
        pass

    bridge = NeoMundiLangfuseBridge(lf)
    steps: list[dict] = []

    def step(name, expectation, written, confirmed, **extra):
        steps.append(
            {
                "step": name,
                "expectation": expectation,
                "write_status": written.status,
                "confirm_status": confirmed.status,
                "persisted": list(confirmed.persisted),
                "missing": list(confirmed.missing),
                "divergent": list(confirmed.divergent),
                "reads": confirmed.reads,
                "reason": confirmed.reason,
                "error_type": confirmed.error_type,
                **extra,
            }
        )

    # 1. write, then confirm
    first = bridge.write(measurement, trace_id=trace_id)
    c1 = bridge.confirm(first, timeout_s=90, interval_s=2)
    ids = [s.score_id for s in first.scores]
    step("1_write_then_confirm", "persisted", first, c1, scores_planned=len(ids))

    # 2. the same measurement again: idempotent on the id
    again = bridge.write(measurement, trace_id=trace_id)
    c2 = bridge.confirm(again, timeout_s=90, interval_s=2)
    per_id = _rows_per_id(lf, trace_id, ids)
    step(
        "2_same_measurement_rewritten",
        "persisted, one row per id",
        again,
        c2,
        ids_identical=[s.score_id for s in again.scores] == ids,
        max_rows_per_id=max(per_id.values()),
        min_rows_per_id=min(per_id.values()),
    )

    # 3. something overwrites one id with another value
    target = next(s for s in first.scores if s.data_type == "NUMERIC")
    lf.create_score(
        name=target.name,
        value=float(target.value) + 0.5,
        trace_id=trace_id,
        score_id=target.score_id,
        data_type="NUMERIC",
    )
    lf.flush()
    c3 = None
    for _ in range(45):
        c3 = bridge.confirm(first, timeout_s=0, interval_s=0)
        if c3.status == DIVERGENT:
            break
        time.sleep(2)
    step("3_one_id_overwritten", "divergent", first, c3, overwritten=target.name)

    # 4. ingestion refused: wrong keys, the client drops and logs.
    # 🔴 BOTH keys must differ. Langfuse shares one client per PUBLIC key, so
    # a "wrong secret" under the same public key silently reused the valid
    # client: the first run of this script saw 6 scores land and reported
    # `persisted` -- a probe defect, kept as
    # evidence/local_confirm_20261202T042343Z_probe_defect.json. The server
    # itself answers 401 to a wrong secret (checked with curl).
    bad = _client(host, "pk-lf-unknown-" + uuid.uuid4().hex, "sk-lf-wrong-" + uuid.uuid4().hex)
    bad_bridge = NeoMundiLangfuseBridge(bad)
    trace_bad = Langfuse.create_trace_id(seed=f"e31-bad-{uuid.uuid4().hex}")
    dropped = bad_bridge.write(measurement, trace_id=trace_bad)
    c4 = bad_bridge.confirm(dropped, timeout_s=6, interval_s=2)
    # And read with the GOOD key: did anything land on that trace?
    landed = sum(_rows_per_id(lf, trace_bad, [s.score_id for s in dropped.scores]).values())
    step(
        "4_ingestion_refused_wrong_key",
        "queued, never persisted",
        dropped,
        c4,
        rows_landed_read_with_valid_key=landed,
    )
    # 4b. the same dropped write, confirmed by a bridge that CAN read:
    # the read works and the ids are absent -- `not_persisted`, named.
    c4b = bridge.confirm(dropped, timeout_s=6, interval_s=2)
    step("4b_dropped_write_confirmed_with_valid_keys", "not_persisted", dropped, c4b)
    bad.shutdown()
    lf.shutdown()

    checks = {
        "1_persisted": first.status == QUEUED and c1.status == PERSISTED,
        "2_idempotent": c2.status == PERSISTED
        and max(per_id.values()) == 1
        and min(per_id.values()) == 1,
        "3_divergent": c3 is not None
        and c3.status == DIVERGENT
        and list(c3.divergent) == [target.name],
        "4_never_persisted": dropped.status == QUEUED and c4.status != PERSISTED and landed == 0,
        "4b_not_persisted": c4b.status == NOT_PERSISTED and len(c4b.missing) == len(dropped.scores),
    }
    import langfuse
    import neomundi

    record = {
        "proof": "langfuse-neomundi confirm(): queued -> persisted, read back by score id "
        "from a LOCAL self-hosted Langfuse",
        "run_at_utc": dt.datetime.now(dt.UTC).isoformat(),
        "server": {
            "host": host,
            "version": getattr(health, "version", None),
            "self_hosted": True,
            "account": "none (LANGFUSE_INIT_* throwaway keys)",
        },
        "versions": {
            "langfuse": langfuse.__version__,
            "neomundi": neomundi.__version__,
            "python": sys.version.split()[0],
        },
        "measurement_source": "tests/fixtures/rest_complete_allow.json (recorded response, "
        "no NeoMundi call)",
        "billed_observations": 0,
        "cost_chf": 0.0,
        "trace_id": trace_id,
        "steps": steps,
        "checks": checks,
        "passed": all(checks.values()),
    }
    out = (
        HERE
        / "evidence"
        / ("local_confirm_" + dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%SZ") + ".json")
    )
    out.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"checks": checks, "passed": record["passed"], "evidence": out.name}))
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

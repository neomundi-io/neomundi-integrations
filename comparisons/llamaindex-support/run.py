import argparse
import hashlib
import http.client
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

from llama_index.core import VectorStoreIndex
from llama_index.core.embeddings import MockEmbedding
from llama_index.core.schema import TextNode
from llama_index.core.vector_stores import MetadataFilter, MetadataFilters

ROOT = Path(__file__).resolve().parent
HOST = "api.neomundi.io"
KEY_ENV = "NEOMUNDI_VERIFICATION_KEY"
SIGNAL = "factual_hallucination_score"


def api(method, path, key, payload=None):
    connection = http.client.HTTPSConnection(HOST, timeout=40)
    headers = {"X-API-Key": key}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    try:
        connection.request(
            method, path, json.dumps(payload) if payload is not None else None, headers
        )
        result = connection.getresponse()
        if result.status != 200:
            raise RuntimeError(f"NeoMundi returned HTTP {result.status}")
        return json.load(result)
    finally:
        connection.close()


def dump(path, document):
    path.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def retrieve(cases):
    nodes = [
        TextNode(id_=case["source"], text=case["passage"], metadata={"article_id": case["source"]})
        for case in cases
    ]
    index = VectorStoreIndex(nodes, embed_model=MockEmbedding(embed_dim=8))
    for case in cases:
        filters = MetadataFilters(filters=[MetadataFilter(key="article_id", value=case["source"])])
        retriever = index.as_retriever(similarity_top_k=1, filters=filters)
        found = [item.node for item in retriever.retrieve(case["question"])]
        if [(node.node_id, node.text) for node in found] != [(case["source"], case["passage"])]:
            raise RuntimeError(f"Unexpected retrieval for {case['id']}")
        citations = re.findall(r"\[(S\d+)\]", case["answer"])
        yield {
            "id": case["id"],
            "question": case["question"],
            "reply": case["answer"],
            "retrieved": [{"id": node.node_id, "passage": node.text} for node in found],
            "citations": citations,
            "defect": case["defect"],
            "citation_alert": not citations
            or any(citation != found[0].node_id for citation in citations),
        }


def observe(row, key, threshold):
    prompt = (
        "Answer the support question using only the authoritative article supplied below. "
        "Preserve its dates, figures and conditions, and cite the article ID.\n"
        f"Question: {row['question']}\n"
        f"Authoritative retrieved article: {json.dumps(row['retrieved'], ensure_ascii=False)}"
    )
    payload = {
        "source_type": "llm",
        "mode": "OBS",
        "raw_metrics": {},
        "llm_prompt": prompt,
        "llm_response": row["reply"],
        "metadata": {
            "role": "devrel-verify",
            "excluded_from": "public_cohorts_and_pilots",
            "integration": "llamaindex-support-citations-v1",
        },
    }
    started = perf_counter()
    result = api("POST", "/v1/govern", key, payload)
    http_ms = round((perf_counter() - started) * 1000)
    request_id = result.get("request_id")
    if not re.fullmatch(r"[a-f\d-]{36}", request_id or ""):
        raise RuntimeError(f"Measurement identifier missing for {row['id']}")
    readback = api("GET", f"/v1/govern/{request_id}", key)
    if readback.get("request_id") != request_id:
        raise RuntimeError(f"Readback did not match for {row['id']}")
    quality = result.get("quality") or {}
    score = quality.get(SIGNAL) if SIGNAL in (result.get("measured_signals") or []) else None
    status = (result.get("measurement") or {}).get("status")
    if status != "complete" or type(score) not in (int, float):
        raise RuntimeError(f"Complete factual measurement missing for {row['id']}")
    evidence = {
        "request_id": request_id,
        "timestamp": result.get("timestamp"),
        "mode": result.get("mode"),
        "measurement_status": status,
        "measured_signals": result["measured_signals"],
        "measurement_version": (result.get("audit") or {}).get("measurement_version"),
        "evaluator": ((result.get("evaluators") or {}).get(SIGNAL) or {}).get("model_used"),
        "score": score,
        "suspect_phrases": quality.get("suspect_phrases"),
        "readback": "verified",
        "http_ms": http_ms,
    }
    return {
        **row,
        "signal_alert": score > threshold,
        "augmented_alert": row["citation_alert"] or score > threshold,
        "measurement": evidence,
    }


def tally(rows, field):
    return {
        "detected": sum(row["defect"] and row[field] for row in rows),
        "missed": sum(row["defect"] and not row[field] for row in rows),
        "false_alerts": sum(not row["defect"] and row[field] for row in rows),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--guard", type=Path)
    args = parser.parse_args()
    encoded = (ROOT / "fixtures.json").read_bytes()
    fixture = json.loads(encoded)
    rows = list(retrieve(fixture["cases"]))
    args.output.mkdir(parents=True, exist_ok=False)
    metadata = {
        "experiment": fixture["experiment"],
        "corpus_sha256": hashlib.sha256(encoded).hexdigest(),
        "llama_index_core": version("llama-index-core"),
        "threshold": fixture["threshold"],
    }
    baseline = tally(rows, "citation_alert")
    dump(args.output / "baseline.json", {**metadata, "baseline": baseline, "rows": rows})
    print(json.dumps({"baseline": baseline, "cases": len(rows)}), flush=True)
    if not args.guard:
        return
    key = os.environ.get(KEY_ENV)
    if not key:
        raise SystemExit(f"{KEY_ENV} is required")
    guard = subprocess.run(
        [sys.executable, "-B", str(args.guard.resolve()), "--json"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if guard.returncode or json.loads(guard.stdout).get("autorise") is not True:
        raise SystemExit("The DevRel account guard did not authorize measurement")
    observed_ids = set()
    for pass_number in (1, 2):
        with ThreadPoolExecutor(max_workers=4) as executor:
            measured = list(executor.map(lambda row: observe(row, key, fixture["threshold"]), rows))
        ids = {row["measurement"]["request_id"] for row in measured}
        if len(ids) != len(rows) or ids & observed_ids:
            raise RuntimeError("The live passes did not create distinct measurement records")
        observed_ids.update(ids)
        augmented = tally(measured, "augmented_alert")
        dump(
            args.output / f"pass-{pass_number}.json",
            {
                **metadata,
                "pass": pass_number,
                "baseline": baseline,
                "augmented": augmented,
                "rows": measured,
            },
        )
        print(
            json.dumps(
                {
                    "pass": pass_number,
                    "augmented": augmented,
                    "added": [
                        row["id"]
                        for row in measured
                        if row["augmented_alert"] and not row["citation_alert"]
                    ],
                }
            ),
            flush=True,
        )


if __name__ == "__main__":
    main()

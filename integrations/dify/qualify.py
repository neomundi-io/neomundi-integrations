"""E2 probe for the Dify plugin: real model calls, measured through the plugin's own tool.

Driven by ``tools/qualify_e2.py dify``. For each phase:

1. a REAL model call to a local Ollama server, on its OpenAI-compatible
   ``/v1/chat/completions`` route, which returns a provider ``usage`` block --
   the shape a Dify LLM node publishes as ``usage.total_tokens``; the latency
   is timed around the call, in seconds, as Dify's ``usage.latency`` is;
2. the plugin's ``MeasureLlmCallTool`` class, instantiated with
   ``dify_plugin`` 0.11.1's own ``ToolRuntime``, is invoked with those values --
   so the submission goes through the plugin's OWN transport
   (``dify_neomundi/core.py``), not through the SDK client.

``client`` (the SDK) is used by ``qualify_e2.py`` only to re-read each
observation. The key is read from ``NEOMUNDI_VERIFICATION_KEY`` (the service
verification account, guard passed beforehand) and never printed.

🔴 The tool runs in a CHILD process, as Dify runs every plugin. Importing
``dify_plugin`` applies gevent's ``monkey.patch_all`` (``dify_plugin/_gevent.py``),
which breaks the SDK client ``qualify_e2.py`` created before the probe: the
first run of this probe submitted three observations and then failed every
re-read with ``TypeError: super(type, obj)`` inside httpx. The child inherits
the environment (the key is never passed as an argument) and exchanges JSON
on stdin/stdout.

Not exercised: a Dify server. The tool class runs in-process; the plugin's
install inside Dify's daemon is checked separately by the ``Dify package``
workflow (``test-plugin-install.py``).

Environment: ``OLLAMA_BASE_URL`` (default http://localhost:11434),
``OLLAMA_MODEL`` (default llama3.2:3b).
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

PROBE_NAME = (
    "dify MeasureLlmCallTool (dify_plugin 0.11.1, own transport) <- ollama /v1/chat/completions"
)

OLLAMA = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
MODEL = os.environ.get("OLLAMA_MODEL", "llama3.2:3b")

PROMPTS = (
    "In one sentence: what does a token count measure in an LLM call?",
    "Name two risks of deploying an LLM workflow without monitoring. One line.",
    "Answer with one word: is latency a behavioural signal of a model call?",
)


def _tool_class(metadata: dict):
    spec = importlib.util.spec_from_file_location(
        "dify_measure_llm_call", HERE / "tools" / "measure_llm_call.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)

    class ProbeTool(module.MeasureLlmCallTool):
        extra_metadata = metadata

    return ProbeTool


def _ollama_chat(prompt: str) -> tuple[str, dict, float]:
    body = json.dumps(
        {"model": MODEL, "messages": [{"role": "user", "content": prompt}], "stream": False}
    )
    request = urllib.request.Request(
        f"{OLLAMA}/v1/chat/completions",
        data=body.encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    started = time.perf_counter()
    with urllib.request.urlopen(request, timeout=180) as res:  # noqa: S310 -- local model server
        data = json.loads(res.read())
    latency_s = time.perf_counter() - started
    return data["choices"][0]["message"]["content"], data.get("usage") or {}, latency_s


def _child(request: dict) -> dict:
    """In the child process: invoke the plugin's tool once, return its JSON result."""
    from dify_plugin.entities.tool import ToolRuntime

    key = os.environ.get("NEOMUNDI_VERIFICATION_KEY", "").strip() if request["submit"] else ""
    tool = _tool_class(request["metadata"])(
        runtime=ToolRuntime(credentials={"api_key": key}, user_id=None, session_id=None),
        session=None,
    )
    result: dict[str, Any] = {}
    for message in tool._invoke(request["params"]):
        if message.type.value == "json":
            result = dict(message.message.json_object)
    return result


def _run_tool(params: dict, *, submit: bool, metadata: dict) -> dict:
    done = subprocess.run(  # noqa: S603 -- this file, the current interpreter
        [sys.executable, "-I", str(Path(__file__).resolve())],
        input=json.dumps({"params": params, "submit": submit, "metadata": metadata}),
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if done.returncode != 0:
        return {"status": "tool_process_failed", "reason": done.stderr.strip().splitlines()[-1:]}
    return json.loads(done.stdout.strip().splitlines()[-1])


def probe(client, *, submit: bool, metadata: dict) -> list[dict]:
    records: list[dict] = []

    for i, prompt in enumerate(PROMPTS, start=1):
        phase = f"real_call_{i}"
        try:
            text, usage, latency_s = _ollama_chat(prompt)
        except Exception as exc:  # noqa: BLE001
            records.append(
                {
                    "phase": phase,
                    "submitted": False,
                    "status": "host_call_failed",
                    "reason": type(exc).__name__,
                }
            )
            continue
        params = {
            "llm_response": text,
            "llm_prompt": prompt,
            "model_name": MODEL,
            "total_tokens": usage.get("total_tokens"),
            "latency_seconds": latency_s,
            "submit": submit,
            "run_id": f"dify-e2-{i}",
        }
        out = _run_tool(params, submit=submit, metadata=metadata)
        records.append(
            {
                "phase": phase,
                "submitted": bool(out.get("submitted")),
                "request_id": out.get("request_id"),
                "latency_ms": round(latency_s * 1000, 1),
                "token_count": usage.get("total_tokens"),
                "provider_usage": {
                    k: usage.get(k) for k in ("prompt_tokens", "completion_tokens", "total_tokens")
                },
                "status": out.get("status"),
                "decision": out.get("decision"),
                "measurement_status": out.get("measurement_status"),
                "stability_score": out.get("stability_score"),
                "reason": out.get("reason"),
            }
        )

    # Free phase: the same real answer with NO token count must be refused by
    # name and must not be billed.
    if records and records[0].get("status") != "host_call_failed":
        out = _run_tool(
            {"llm_response": "a real answer", "latency_seconds": 0.5, "submit": submit},
            submit=submit,
            metadata=metadata,
        )
        records.append(
            {
                "phase": "refusal_no_token_count",
                "submitted": bool(out.get("submitted")),
                "request_id": out.get("request_id"),
                "token_count": None,
                "status": out.get("status"),
                "reason": out.get("reason"),
            }
        )
    return records


if __name__ == "__main__":
    print(json.dumps(_child(json.loads(sys.stdin.read())), default=str))

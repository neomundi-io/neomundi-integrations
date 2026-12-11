"""Run the NeoMundi Dify tool in-process, with no key and no Dify server.

    pip install dify_plugin==0.11.1
    python examples/00_five_minutes_no_key.py

It feeds the tool what a Dify LLM node publishes (`text`, `usage.total_tokens`,
`usage.latency`) and prints what the workflow would receive. Without a key,
nothing leaves the process and nothing is billed.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dify_plugin.entities.tool import ToolRuntime  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "measure_llm_call", ROOT / "tools" / "measure_llm_call.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

tool = module.MeasureLlmCallTool(
    runtime=ToolRuntime(credentials={}, user_id=None, session_id=None), session=None
)

llm_node = {
    "text": "Paris is the capital of France.",
    "usage": {"total_tokens": 31, "latency": 0.84},
}
calls = {
    "a measurable call": {
        "llm_response": llm_node["text"],
        "llm_prompt": "Capital of France?",
        "total_tokens": llm_node["usage"]["total_tokens"],
        "latency_seconds": llm_node["usage"]["latency"],
        "model_name": "gpt-4o-mini",
    },
    "no token count mapped": {"llm_response": llm_node["text"], "latency_seconds": 0.84},
}
for label, params in calls.items():
    for message in tool._invoke(params):
        if message.type.value == "text":
            print(f"{label}: {message.message.text}")
        elif message.type.value == "json" and message.message.json_object.get("payload"):
            print(
                "  payload that WOULD be sent:",
                json.dumps(message.message.json_object["payload"]["raw_metrics"]),
            )

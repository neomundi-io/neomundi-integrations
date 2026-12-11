"""Run the NeoMundi LangFlow component in-process, with no key and no LangFlow server.

    pip install "lfx>=1.14,<2"
    python examples/00_five_minutes_no_key.py

A stand-in chat model answers with a provider usage block, exactly as a real
provider's LangChain model does. The component calls it, times the call, reads
the usage, and prints what the flow would receive. Without a key, nothing
leaves the process and nothing is billed.

To call a real local model instead, connect any LangChain chat model, for
example ``langchain_ollama.ChatOllama(model="llama3.2:3b")``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel  # noqa: E402
from langchain_core.messages import AIMessage  # noqa: E402
from langflow_neomundi.component import NeoMundiMeasuredModelComponent  # noqa: E402


def stand_in_model(usage):
    answer = AIMessage(
        content="Paris is the capital of France.",
        usage_metadata=usage,
        response_metadata={"model_name": "stand-in-model"},
    )
    return GenericFakeChatModel(messages=iter([answer]))


cases = {
    "a measurable call": {"input_tokens": 9, "output_tokens": 7, "total_tokens": 16},
    "a provider that reports no usage": None,
}
for label, usage in cases.items():
    component = NeoMundiMeasuredModelComponent()
    component.set(llm=stand_in_model(usage), input_value="Capital of France?")
    print(f"{label}:")
    print("  Model Response:", component.model_response().text)
    measurement = component.measurement_data().data
    print("  Measurement   :", measurement["summary"])
    if measurement.get("payload"):
        raw = dict(measurement["payload"]["raw_metrics"])
        raw["latency_ms"] = "<timed>"
        print("  payload that WOULD be sent:", json.dumps(raw))

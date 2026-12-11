"""E2 probe for the LangFlow component: real model calls, measured by the component itself.

Driven by ``tools/qualify_e2.py langflow``. For each phase the component
``NeoMundiMeasuredModelComponent`` (``lfx`` 1.14) is given a REAL chat model --
``langchain_openai.ChatOpenAI`` pointed at a local Ollama server's
OpenAI-compatible route, the way a LangFlow OpenAI model component can be --
and:

1. calls it once and times the call itself;
2. reads the provider's token count with LangFlow's ``extract_usage_from_message``;
3. submits through its OWN transport (``langflow_neomundi/core.py``), not
   through the SDK client.

``client`` (the SDK) is used by ``qualify_e2.py`` only to re-read each
observation. The key is read from ``NEOMUNDI_VERIFICATION_KEY`` (service
verification account, guard passed beforehand) and never printed.

Not exercised: a LangFlow server. The component runs in-process; LangFlow's
folder loader is checked by the offline suite.

Environment: ``OLLAMA_BASE_URL`` (default http://localhost:11434),
``OLLAMA_MODEL`` (default llama3.2:3b).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

PROBE_NAME = (
    "langflow NeoMundiMeasuredModelComponent (lfx 1.14, own transport) <- ChatOpenAI -> ollama /v1"
)

OLLAMA = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
MODEL = os.environ.get("OLLAMA_MODEL", "llama3.2:3b")

PROMPTS = (
    "In one sentence: why measure the behaviour of an LLM call in production?",
    "Give one example of a silent drift in an LLM workflow. One line.",
    "Answer with one word: is a token count a property of the provider or of the client?",
)


def _component(metadata: dict, *, submit: bool):
    from langchain_openai import ChatOpenAI
    from langflow_neomundi.component import NeoMundiMeasuredModelComponent

    key = os.environ.get("NEOMUNDI_VERIFICATION_KEY", "").strip() if submit else ""
    llm = ChatOpenAI(model=MODEL, base_url=f"{OLLAMA}/v1", api_key="ollama", timeout=180)
    # lfx reads a component class's source from its module, so the probe sets
    # the technical metadata on the instance rather than subclassing here.
    component = NeoMundiMeasuredModelComponent()
    component.extra_metadata = dict(metadata)
    component.set(llm=llm, neomundi_api_key=key, send_measurement=submit)
    return component


def probe(client, *, submit: bool, metadata: dict) -> list[dict]:
    records: list[dict] = []
    for i, prompt in enumerate(PROMPTS, start=1):
        phase = f"real_call_{i}"
        component = _component(metadata, submit=submit)
        component.set(input_value=prompt, run_id=f"langflow-e2-{i}")
        try:
            answer = component.model_response().text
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
        out = component.measurement_data().data
        records.append(
            {
                "phase": phase,
                "submitted": bool(out.get("submitted")),
                "request_id": out.get("request_id"),
                "latency_ms": out.get("latency_ms"),
                "token_count": out.get("token_count"),
                "answer_length": len(answer),
                "status": out.get("status"),
                "decision": out.get("decision"),
                "measurement_status": out.get("measurement_status"),
                "stability_score": out.get("stability_score"),
                "reason": out.get("reason"),
            }
        )

    # Free phase: a model that reports NO usage must be refused by name and
    # must not be billed -- the component never counts tokens itself.
    from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
    from langchain_core.messages import AIMessage
    from langflow_neomundi.component import NeoMundiMeasuredModelComponent

    component = NeoMundiMeasuredModelComponent()
    component.extra_metadata = dict(metadata)
    component.set(
        llm=GenericFakeChatModel(messages=iter([AIMessage(content="an answer without usage")])),
        input_value="hi",
        neomundi_api_key=os.environ.get("NEOMUNDI_VERIFICATION_KEY", "").strip() if submit else "",
        send_measurement=submit,
    )
    out = component.measurement_data().data
    records.append(
        {
            "phase": "refusal_no_provider_usage",
            "submitted": bool(out.get("submitted")),
            "request_id": out.get("request_id"),
            "token_count": None,
            "status": out.get("status"),
            "reason": out.get("reason"),
        }
    )
    return records

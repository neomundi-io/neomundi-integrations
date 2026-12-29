"""Build `quickstart.ipynb` from one source of truth.

A notebook kept by hand drifts from the README it illustrates. This
script writes it, and the suite executes it, so both stay true.

    python notebooks/build_quickstart.py
"""

from __future__ import annotations

from pathlib import Path

import nbformat as nbf

HERE = Path(__file__).resolve().parent

INTRO = """\
# FinRobot × NeoMundi — quickstart

**No key. No provider. No network. No FinRobot checkout. Nothing billed.**

This notebook measures a model call the way a FinRobot V2 workflow makes
it, with the provider played by a scripted OpenAI-compatible body over
`httpx.MockTransport`. Everything else — the `openai` client, the
PydanticAI `OpenAIChatModel`, the wrapper under test — is the real thing.

🔴 It does **not** show a real submission. That is `evidence/`, and it
costs 0.030 CHF per observation.
"""

SETUP = """\
import os

# pydantic-ai 2.85.0 prints a banner and checks for updates over the
# network once a day. A notebook that must open no socket says so first.
os.environ["PYDANTIC_AI_NO_BANNER"] = "1"
os.environ["PYDANTIC_AI_NO_VERSION_CHECK"] = "1"

import json

import httpx
from openai import AsyncOpenAI
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

from finrobot_neomundi import FinRobotRecorder, measured_settings

ANSWER = (
    "Management announced revenue of 120 million EUR for 2025, against "
    "100 million EUR in 2024 [Excerpt 1]. The 2025 figures are provisional "
    "and unaudited."
)


def scripted_model(usage):
    \"\"\"The route FinRobot builds for every openai-compatible provider.\"\"\"

    def handler(request):
        body = {
            "id": "chatcmpl-nb",
            "object": "chat.completion",
            "created": 1_767_000_000,
            "model": "notebook-model-served",
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": ANSWER},
                    "finish_reason": "stop",
                }
            ],
        }
        if usage is not None:
            body["usage"] = usage
        return httpx.Response(200, json=body)

    client = AsyncOpenAI(
        api_key="not-a-credential-this-transport-is-local",
        base_url="http://127.0.0.1:11434/v1",
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        max_retries=0,
    )
    return OpenAIChatModel("notebook-model", provider=OpenAIProvider(openai_client=client))


print("ready")\
"""

MEASURE_MD = """\
## 1. A measured call

`submit=False` reads no key, opens no socket and bills nothing — and
still establishes the token count, the latency and the lengths.
"""

MEASURE = """\
recorder = FinRobotRecorder(submit=False, run_id="notebook-001")
model = recorder.measure(
    scripted_model({"prompt_tokens": 412, "completion_tokens": 58, "total_tokens": 470})
)
agent = Agent(model, instructions="You are a senior financial analyst.")

with recorder.step("qa:FIN-001"):
    result = await agent.run("What revenue did management announce for 2025?")

o = recorder.last_outcome
print("status     :", o.status)
print("tokens     :", o.token_count, "(source:", o.token_source, ")")
print("model      :", o.model_requested, "->", o.model_served)
print("step       :", o.step, "| sequence:", o.sequence)
assert o.token_count == 470\
"""

REFUSE_MD = """\
## 2. A refusal, which is the interesting half

The provider publishes no `usage`. Nothing is submitted and **nothing is
estimated** — no tokenizer runs in this package.
"""

REFUSE = """\
silent = recorder.measure(scripted_model(None))
agent_silent = Agent(silent, instructions="You are a senior financial analyst.")

with recorder.step("qa:FIN-002"):
    await agent_silent.run("What revenue did management announce for 2025?")

o = recorder.last_outcome
print("status :", o.status)
print("tokens :", o.token_count)
print("reason :", o.reason)
assert o.token_count is None\
"""

SETTINGS_MD = """\
## 3. The binding a FinRobot workflow actually sees

A V2 workflow takes `settings` and calls `settings.create_model()`.
`measured_settings` wraps that one method and forwards everything else.
"""

SETTINGS = """\
from types import SimpleNamespace

plain = scripted_model({"prompt_tokens": 503, "completion_tokens": 44, "total_tokens": 547})
settings = SimpleNamespace(create_model=lambda *a, **k: plain, model_name="openai:notebook-model")
measured = measured_settings(settings, recorder)


async def a_workflow(settings_arg, question):
    \"\"\"Shaped like finrobot.engine.analysis.qa.run_qa: returns a str.\"\"\"
    agent = Agent(settings_arg.create_model(), instructions="You are a senior financial analyst.")
    out = await agent.run(question)
    return out.output


with recorder.step("qa:FIN-003"):
    answer = await a_workflow(measured, "What was the 2024 revenue?")

print("answer type :", type(answer).__name__, "<- the usage is gone for the caller")
print("measured    :", recorder.last_outcome.token_count, "tokens, read inside the Model")
print("model_name forwarded:", measured.model_name)\
"""

RECORD_MD = """\
## 4. The record you keep

The API does not persist `metadata`, so the durable join between a step
of your workflow and an observation is `(run_id, sequence) ->
request_id`, kept on your side.
"""

RECORD = """\
print(
    json.dumps(
        [
            {
                "sequence": o.sequence,
                "step": o.step,
                "status": o.status,
                "token_count": o.token_count,
                "prompt_length": o.prompt_length,
                "response_length": o.response_length,
            }
            for o in recorder.outcomes
        ],
        indent=2,
    )
)\
"""

CLOSING = """\
## Where to go next

* [`LIMITATIONS.md`](../LIMITATIONS.md) — eleven measured limits. §1 first.
* [`docs/EXPERIMENT_PROTOCOL.md`](../docs/EXPERIMENT_PROTOCOL.md) and
  [`docs/OBSERVATION_RESULTS.md`](../docs/OBSERVATION_RESULTS.md) — the
  bounded observation, written before the run, and what both its arms
  returned — including the arm that could not answer the question, kept
  as the control.
* `evidence/` — the E2 proof: three real calls, three re-read as
  persisted.
"""


def notebook() -> nbf.NotebookNode:
    """The notebook as the builder defines it. Writes nothing."""
    nb = nbf.v4.new_notebook()
    nb.cells = [
        nbf.v4.new_markdown_cell(INTRO),
        nbf.v4.new_code_cell(SETUP),
        nbf.v4.new_markdown_cell(MEASURE_MD),
        nbf.v4.new_code_cell(MEASURE),
        nbf.v4.new_markdown_cell(REFUSE_MD),
        nbf.v4.new_code_cell(REFUSE),
        nbf.v4.new_markdown_cell(SETTINGS_MD),
        nbf.v4.new_code_cell(SETTINGS),
        nbf.v4.new_markdown_cell(RECORD_MD),
        nbf.v4.new_code_cell(RECORD),
        nbf.v4.new_markdown_cell(CLOSING),
    ]
    nb.metadata["kernelspec"] = {
        "display_name": "Python 3",
        "language": "python",
        "name": "python3",
    }
    nb.metadata["language_info"] = {"name": "python", "version": "3.12"}
    return nb


def build() -> Path:
    """Write it to disk. Only this function writes."""
    target = HERE / "quickstart.ipynb"
    nbf.write(notebook(), target)
    return target


if __name__ == "__main__":
    print(f"written: {build()}")

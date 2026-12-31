"""E2 probe — a real LangGraph graph, measured through the LangChain handler.

Contract: `tools/qualify_e2.py` owns the budget, the ceiling, the re-read and
the evidence. This file only says how to drive this host.

🔴 **WHAT THIS PROBE QUALIFIES, AND WHAT IT DOES NOT.** `langchain` the
connector is already E2 on its own proof
(`evidence/real_execution_20261125T234924Z.json`). This probe exists for the
**LangGraph compatibility** declared under `value.compatibilities`. The
evidence it writes is renamed to `langgraph_e2_qualification_*.json`
afterwards, so it can never be mistaken for -- or cited as -- `langchain`'s
own proof.

⚠ And one honesty note the catalogue cannot enforce: a compatibility's
`evidence_level` is **declared**, not computed. `check_conformance.py`
verifies a proof file for a connector's level and does **not** do so for a
compatibility's. The level is only as good as the proof named beside it, and
that is exactly why this file writes one.

🔴 **Why the token counts here are legitimate.** `ChatOllama` relays what
Ollama itself reported, as `usage_metadata` on the message -- the first
source `_extract_token_count` reads. No estimate is involved, and a provider
that published no count produces `not_submitted_no_token_count` rather than a
fabricated number. An offline stand-in reports nothing of the sort, which is
why only the real-provider path may be submitted.

The graph is the one frozen in `docs/EXPERIMENT_PROTOCOL.md`: four steps, of
which **three** call the model and one is deterministic. The deterministic
step sits between two model-calling nodes on purpose -- a measurement that
leaked onto it would show up as a fourth observation.

Always driven FROM the registered OVH inference VM, whatever the model
service. Two providers, selected by `NEOMUNDI_QUALIFY_PROVIDER`:

* `ollama` (default) -- Ollama on the VM's own loopback, the historical path.
* `openai_compatible` -- a remotely hosted model over an OpenAI-compatible
  endpoint, declared by `NEOMUNDI_QUALIFY_BASE_URL` and
  `NEOMUNDI_QUALIFY_MODEL`, with its key read from
  `NEOMUNDI_QUALIFY_MODEL_API_KEY` in the environment and never from an
  argument.

🔴 **Why the second provider exists, measured rather than assumed.** On
2026-12-31 the pinned VM did **not** expose Ollama on its own loopback: the
container runs inside a pod whose network is `none`, publishes no port, and
from inside that namespace `https://api.neomundi.io` is unreachable (`000`,
against `200` from the host). One process needs both the model and the
measurement API, so a local-only model service cannot satisfy this probe on
that host as configured.

`langgraph` and the chosen provider's client are not dependencies of the
shipped package.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from typing import Any, TypedDict

#: Which model service the probe drives. `ollama` is the historical path and
#: stays the default so the 2026-12-31 protocol keeps describing what it ran.
#: `openai_compatible` exists because the registered OVH inference VM does NOT
#: expose Ollama on its own loopback -- measured 2026-12-31: the Ollama
#: container runs inside a pod whose network is `none`, with no published
#: port, and from inside that namespace the measurement API is unreachable
#: (`000` against `200` from the host). A probe needs the model AND the API
#: from one process, so a remotely hosted, OpenAI-compatible model is the
#: configuration that satisfies both.
PROVIDER = os.environ.get("NEOMUNDI_QUALIFY_PROVIDER", "ollama")
PROVIDERS = ("ollama", "openai_compatible")

OLLAMA = "http://127.0.0.1:11434"
MODEL = os.environ.get("NEOMUNDI_QUALIFY_MODEL", "llama3.2:3b")
#: Required for `openai_compatible`. Declared, never guessed -- a default
#: base URL would silently point a qualification at the wrong service.
MODEL_BASE_URL = os.environ.get("NEOMUNDI_QUALIFY_BASE_URL", "")
#: 🔴 Read from the environment, never from an argument: `ps` and shell
#: history keep arguments. The caller is responsible for putting it there
#: without it ever reaching a command line, a log or a file.
MODEL_API_KEY_ENV = "NEOMUNDI_QUALIFY_MODEL_API_KEY"

PROBE_NAME = "langchain / LangGraph compatibility: one real 4-step graph, 3 model calls, " + (
    "against Ollama on the registered OVH inference VM"
    if PROVIDER == "ollama"
    else f"from the registered OVH inference VM against {MODEL} over an OpenAI-compatible endpoint"
)

#: One question per model-calling node, in graph order.
QUESTIONS = {
    "plan": "Name the capital of France. One word only.",
    "verify": "Reply with the number {total} and nothing else.",
    "summarise": "Reply with the single word: done.",
}

#: The deterministic step's inputs. Arithmetic, no external effect.
ADDEND_A = 17
ADDEND_B = 25

#: How many nodes of the frozen graph call the model. The control record
#: carries it into the evidence so H1 is checkable from the proof alone.
MODEL_CALLING_NODES = 3


class _State(TypedDict):
    # 🔴 Each node APPENDS explicitly, reading `state["said"]`, rather than
    # declaring `Annotated[list[str], operator.add]`. Two reasons, both
    # measured on 2026-12-31:
    #   1. Without a reducer, a node returning `{"said": [reply]}` REPLACES
    #      the key instead of extending it -- the first dry run reported one
    #      reply for three model calls.
    #   2. `Annotated` in a TypedDict under `from __future__ import
    #      annotations` is resolved by `get_type_hints`, which looks the
    #      module up in `sys.modules`. A probe loaded by
    #      `spec_from_file_location` is not there, so it raised
    #      `NameError: name 'Annotated' is not defined`. The harness now
    #      registers the module, but this probe does not rely on it.
    said: list[str]
    total: int | None


def _build_graph(chat_model: Any):
    """Compile the frozen four-step graph around ``chat_model``.

    ``chat_model`` is a parameter so the offline suite can drive this probe
    against a stand-in with no socket. Everything downstream -- LangGraph's
    own callback propagation, the handler, the refusals -- is the real
    thing. A probe whose logic is only ever exercised on a machine that
    happens to run Ollama is a probe nobody can review.
    """
    from langchain_core.messages import HumanMessage
    from langgraph.graph import END, START, StateGraph

    def plan(state: _State) -> dict:
        reply = chat_model.invoke([HumanMessage(QUESTIONS["plan"])])
        return {"said": [*state["said"], str(reply.content)]}

    def compute(state: _State) -> dict:
        # Deterministic, in Python, with no model call and no external
        # effect. Its presence is the control: no observation may be
        # attributed to it.
        return {"total": ADDEND_A + ADDEND_B}

    def verify(state: _State) -> dict:
        prompt = QUESTIONS["verify"].format(total=state["total"])
        reply = chat_model.invoke([HumanMessage(prompt)])
        return {"said": [*state["said"], str(reply.content)]}

    def summarise(state: _State) -> dict:
        reply = chat_model.invoke([HumanMessage(QUESTIONS["summarise"])])
        return {"said": [*state["said"], str(reply.content)]}

    builder = StateGraph(_State)
    builder.add_node("plan", plan)
    builder.add_node("compute", compute)
    builder.add_node("verify", verify)
    builder.add_node("summarise", summarise)
    builder.add_edge(START, "plan")
    builder.add_edge("plan", "compute")
    builder.add_edge("compute", "verify")
    builder.add_edge("verify", "summarise")
    builder.add_edge("summarise", END)
    return builder.compile()


def _default_chat_model():
    # 🔴 The host check runs for EVERY provider, not only the local one. The
    # restriction is about where a qualification is driven from, which stays
    # true when the model itself is remote.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
    from qualification_host import require_ovh_model_host

    require_ovh_model_host()

    if PROVIDER == "ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=MODEL,
            base_url=OLLAMA,
            temperature=0,
            num_predict=24,
            client_kwargs={"trust_env": False, "follow_redirects": False},
        )

    if PROVIDER == "openai_compatible":
        # 🔴 The configuration checks come BEFORE the client import, and the
        # order is not cosmetic: with the import first, a machine missing the
        # optional `langchain-openai` dies on ModuleNotFoundError and the
        # operator is told the wrong thing -- the refusal they actually earned
        # never fires. The same ordering defect was caught by CI once already,
        # in `examples/01_minimal.py`, and `tests/test_qualify_provider.py`
        # now locks this one.
        if not MODEL_BASE_URL:
            raise SystemExit(
                "REFUSED: NEOMUNDI_QUALIFY_BASE_URL is not set. A default base "
                "URL would silently point a qualification at the wrong service."
            )
        api_key = os.environ.get(MODEL_API_KEY_ENV, "").strip()
        if not api_key:
            raise SystemExit(f"REFUSED: {MODEL_API_KEY_ENV} is not set in the environment.")

        try:
            from langchain_openai import ChatOpenAI
        except ModuleNotFoundError as exc:  # pragma: no cover - environment, not logic
            raise SystemExit(
                "REFUSED: provider 'openai_compatible' needs `langchain-openai`. "
                "Install it: pip install langchain-openai"
            ) from exc

        return ChatOpenAI(
            model=MODEL,
            base_url=MODEL_BASE_URL,
            api_key=api_key,
            temperature=0,
            max_tokens=24,
        )

    raise SystemExit(f"REFUSED: NEOMUNDI_QUALIFY_PROVIDER={PROVIDER!r} is not one of {PROVIDERS}.")


def probe(
    client: Any,
    *,
    submit: bool,
    metadata: dict[str, Any],
    chat_model: Any | None = None,
) -> list[dict[str, Any]]:
    from langchain_neomundi import NeoMundiCallbackHandler

    model = chat_model if chat_model is not None else _default_chat_model()
    graph = _build_graph(model)

    handler = NeoMundiCallbackHandler(
        client if submit else None,
        submit=submit,
        metadata=dict(metadata),
    )

    started = time.perf_counter()
    # ONE graph run, handler attached at invoke time only: attaching a
    # second, DISTINCT instance at compile time would bill the same
    # interaction twice. Measured, and written up in LIMITATIONS.md.
    final = graph.invoke({"said": [], "total": None}, config={"callbacks": [handler]})
    wall_ms = round((time.perf_counter() - started) * 1000, 1)

    outcomes = handler.outcomes
    records: list[dict[str, Any]] = []
    for index, outcome in enumerate(outcomes, start=1):
        records.append(
            {
                "phase": f"langgraph-model-call-{index}",
                # 🔴 `is not None`, never `if outcome`: `Outcome.__bool__`
                # returns `submitted`, so a plain truth test reads every
                # refusal as a missing outcome. That exact mistake cost a
                # day on the Pydantic AI compatibility.
                "submitted": bool(outcome.submitted) if outcome is not None else False,
                "request_id": outcome.request_id if outcome is not None else None,
                "latency_ms": outcome.latency_ms if outcome is not None else None,
                "token_count": outcome.token_count if outcome is not None else None,
                "status": outcome.status if outcome is not None else "no_outcome",
                "reason": outcome.reason if outcome is not None else "handler produced no outcome",
                "model_name": outcome.model_name if outcome is not None else None,
                "model_source": outcome.model_source if outcome is not None else None,
                "measurement_version": (
                    outcome.measurement_version if outcome is not None else None
                ),
                "langgraph_run_id": outcome.run_id if outcome is not None else None,
                "host": "langchain-neomundi handler, unmodified, inside LangGraph",
            }
        )
        time.sleep(0.25)  # stay well under the API's rate limit

    # 🔴 The control, carried INTO the evidence rather than asserted beside
    # it: how many model calls the graph made, how many observations came
    # back, and that the deterministic step ran. A reader checks H1 and H4
    # from the proof file alone.
    records.append(
        {
            "phase": "graph-control",
            "submitted": False,
            "request_id": None,
            "latency_ms": None,
            "token_count": None,
            "status": "control_not_an_observation",
            "reason": (
                "Not an observation: the graph's own result, so H1 and H4 are "
                "checkable from this file."
            ),
            "provider": PROVIDER,
            "model_requested": MODEL,
            "model_base_url": MODEL_BASE_URL or OLLAMA,
            "model_calling_nodes": MODEL_CALLING_NODES,
            "outcomes_recorded": len(outcomes),
            "deterministic_step_result": final.get("total"),
            "deterministic_step_expected": ADDEND_A + ADDEND_B,
            "node_replies_collected": len(final.get("said") or []),
            "graph_wall_ms": wall_ms,
            "host": "langchain-neomundi handler, unmodified, inside LangGraph",
        }
    )
    return records

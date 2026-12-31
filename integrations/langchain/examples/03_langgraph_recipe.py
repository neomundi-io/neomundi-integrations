#!/usr/bin/env python3
"""LangGraph, measured by this package unchanged. No key, no provider, no network.

    pip install langchain-neomundi langgraph
    python 03_langgraph_recipe.py

🟢 **What this shows.** A real LangGraph graph of four steps -- three that call
a model, one that computes -- driven once, with `NeoMundiCallbackHandler`
passed in `config={"callbacks": [...]}`. LangGraph delivers the callback to the
chat models *inside the nodes*: no adapter, no `langgraph-neomundi` package, no
line of LangGraph-specific code.

🔴 **What this does NOT show**: a NeoMundi measurement. `submit=False`, so
nothing leaves this process. `prepared` shows the payload that *would* be
submitted, in lengths and never in text.

⚠ The model is `langchain_core`'s fake chat model, so this file runs with no
provider key and no socket. Plug yours in -- `ChatOllama`, `ChatOpenAI`,
anything that is a LangChain chat model -- and nothing else changes. The E2
qualification of 2026-12-31 drove this same graph against a real local Ollama:
see `docs/EXPERIMENT_PROTOCOL.md` and
`evidence/langgraph_e2_qualification_20261231T105756Z.json`.

🔴 **And one trap this file demonstrates rather than describes**: two
*distinct* handler instances, one attached when the graph is compiled and one
when it is invoked, each produce an outcome -- two billed measurements of one
interaction. The *same* instance attached twice is de-duplicated and bills
once.
"""

from __future__ import annotations

from typing import TypedDict

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph import END, START, StateGraph

from langchain_neomundi import NeoMundiCallbackHandler

ADDEND_A, ADDEND_B = 17, 25


def _answers(*messages: AIMessage) -> GenericFakeChatModel:
    """A fake chat model that will answer each `invoke` in turn."""
    return GenericFakeChatModel(messages=iter(messages))


def _declared(content: str, total: int) -> AIMessage:
    """An answer whose provider DECLARED its token count."""
    return AIMessage(
        content=content,
        usage_metadata={"input_tokens": total - 2, "output_tokens": 2, "total_tokens": total},
    )


class State(TypedDict):
    said: list[str]
    total: int | None


def build_graph(model) -> object:
    """The graph frozen in `docs/EXPERIMENT_PROTOCOL.md`: four steps, three calls."""

    def plan(state: State) -> dict:
        reply = model.invoke([HumanMessage("Name the capital of France. One word only.")])
        return {"said": [*state["said"], str(reply.content)]}

    def compute(state: State) -> dict:
        # 🔴 Deterministic: Python arithmetic, no model call, no external
        # effect. It sits between two model-calling nodes on purpose -- a
        # measurement that leaked onto it would appear as a fourth outcome.
        return {"total": ADDEND_A + ADDEND_B}

    def verify(state: State) -> dict:
        reply = model.invoke([HumanMessage(f"Reply with the number {state['total']} only.")])
        return {"said": [*state["said"], str(reply.content)]}

    def summarise(state: State) -> dict:
        reply = model.invoke([HumanMessage("Reply with the single word: done.")])
        return {"said": [*state["said"], str(reply.content)]}

    builder = StateGraph(State)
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


def _run(model, handler, *, compile_time_handler=None):
    graph = build_graph(model)
    if compile_time_handler is not None:
        graph = graph.with_config({"callbacks": [compile_time_handler]})
    # ⚠ `ls_model_name` is the metadata LangChain itself attaches for a real
    # chat model. It is set here only because the fake model declares none --
    # with `ChatOllama`, `ChatOpenAI` or any other it arrives on its own, and
    # the handler then reads the model the host says actually ANSWERED.
    # 🟢 Set on the GRAPH's config, it reaches the nodes' model calls: the
    # same propagation the callback itself relies on.
    return graph.invoke(
        {"said": [], "total": None},
        config={"callbacks": [handler], "metadata": {"ls_model_name": "fake-chat-model"}},
    )


def _report(title: str, handler, final) -> None:
    print(f"\n--- {title}")
    print(f"    graph ran to the end : total={final['total']}, {len(final['said'])} replies")
    print(f"    NeoMundi outcomes    : {len(handler.outcomes)} for 3 model calls")
    for outcome in handler.outcomes:
        print(
            f"      {outcome.status:34} "
            f"tokens={str(outcome.token_count):>5}  model={outcome.model_name}"
        )


# ---------------------------------------------------------------------------
# 1. The nominal case: one handler, attached at invoke time.
#    🔴 Aucune cle. Aucun `base_url`. `submit=False` and nothing leaves.
# ---------------------------------------------------------------------------
handler = NeoMundiCallbackHandler(submit=False)
final = _run(
    _answers(_declared("Paris.", 14), _declared("42", 12), _declared("done.", 11)),
    handler,
)
_report("One handler, three model calls, one deterministic step", handler, final)
print("    the deterministic step produced NO outcome: it generates nothing.")

# ---------------------------------------------------------------------------
# 2. A node whose provider declares no token count. 🔴 Nothing is estimated.
# ---------------------------------------------------------------------------
refusing = NeoMundiCallbackHandler(submit=False)
final = _run(
    _answers(_declared("Paris.", 14), AIMessage(content="42"), _declared("done.", 11)),
    refusing,
)
_report("The middle model call reports no token count", refusing, final)
print("    the graph still answered: a refusal measures nothing and breaks nothing.")

# ---------------------------------------------------------------------------
# 3. Sampling at zero: no socket, nothing billed, and an explicit status.
# ---------------------------------------------------------------------------
sampled_out = NeoMundiCallbackHandler(submit=False, sample_rate=0.0)
final = _run(
    _answers(_declared("Paris.", 14), _declared("42", 12), _declared("done.", 11)),
    sampled_out,
)
_report("sample_rate=0.0", sampled_out, final)

# ---------------------------------------------------------------------------
# 4. 🔴 The duplication trap, demonstrated rather than described.
# ---------------------------------------------------------------------------
same = NeoMundiCallbackHandler(submit=False)
final = _run(
    _answers(_declared("Paris.", 14), _declared("42", 12), _declared("done.", 11)),
    same,
    compile_time_handler=same,
)
_report("The SAME instance attached at compile time AND at invoke time", same, final)
print("    de-duplicated by langchain-core: one interaction, one measurement.")

at_compile = NeoMundiCallbackHandler(submit=False)
at_invoke = NeoMundiCallbackHandler(submit=False)
final = _run(
    _answers(_declared("Paris.", 14), _declared("42", 12), _declared("done.", 11)),
    at_invoke,
    compile_time_handler=at_compile,
)
print("\n--- TWO DISTINCT instances, one at each level")
print(f"    graph ran to the end : total={final['total']}, {len(final['said'])} replies")
print(f"    compile-time handler : {len(at_compile.outcomes)} outcome(s)")
print(f"    invoke-time  handler : {len(at_invoke.outcomes)} outcome(s)")
print("    Each one would bill. Attach ONE handler, at ONE level.")

print()
print(handler.summary())

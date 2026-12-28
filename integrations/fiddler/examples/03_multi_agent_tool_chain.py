"""A multi-agent trace: the tool-call chain, and where measurement applies.

One Fiddler trace from a two-agent workflow -- a router agent that calls a
billing agent, four tool calls between them, three model calls. The example
reconstructs the chain from `parent_span_id`, attributes each span to its
agent, and then says, span by span, which ones NeoMundi can measure.

🔴 **The honest part, and it is the point of this file.** Of eleven spans,
**three** are measurable. A tool span is not one prompt and one completion;
an agent or chain span is a container. NeoMundi measures model interactions,
not orchestration -- and a connector that pretended otherwise would submit
fabricated observations for spans that carry no interaction.

So the complementarity is specific, not general: Fiddler keeps the structure
of the workflow -- who called whom, with what arguments, in what order, how
long each step took. NeoMundi adds a signed behavioural measurement of the
model calls inside it, each one carrying back the `trace_id`, `session_id`
and agent name that place it in that structure.

    pip install -e .
    python examples/03_multi_agent_tool_chain.py

Exit code 0 means the expected pattern held: 11 spans, 3 measurable, and
every measurable one attributed to an agent.
"""

from __future__ import annotations

import sys

from fiddler_neomundi import FiddlerSpan, MeasurableInteraction, extract

TRACE = "4bf92f3577b34da6a3ce929d0e0e4736"
SESSION = "conversation-8f12"


def span(
    span_id: str,
    name: str,
    span_type: str,
    *,
    parent: str | None = None,
    agent: str | None = None,
    duration_ms: int = 100,
    attributes: dict | None = None,
    status: str = "Ok",
) -> FiddlerSpan:
    """One span in the shape `POST /v3/spans/query` serves it."""
    payload = {
        "span_id": span_id,
        "trace_id": TRACE,
        "parent_span_id": parent,
        "session_id": SESSION,
        "name": name,
        "span_type": span_type,
        "status_code": status,
        "start_time": "2026-12-27T09:15:00Z",
        "duration": duration_ms * 1_000_000,
        "agent_name": agent,
        "span_attributes": {
            "fiddler.span.type": span_type,
            **({"gen_ai.agent.name": agent} if agent else {}),
            **(attributes or {}),
        },
        "semantic_mapping": {"total_tokens": "gen_ai.usage.total_tokens"},
        "evaluators": [],
    }
    built = FiddlerSpan.from_payload(payload)
    assert built is not None
    return built


def llm_attributes(prompt: str, completion: str, tokens: str | None) -> dict:
    attributes = {
        "gen_ai.request.model": "llama3.2:3b",
        "gen_ai.system": "openai",
        "gen_ai.llm.input.user": prompt,
        "gen_ai.llm.output": completion,
    }
    if tokens is not None:
        attributes["gen_ai.usage.total_tokens"] = tokens
    return attributes


#: Eleven spans, one trace, two agents. The shape a LangGraph or Strands
#: application produces once Fiddler has ingested it.
SPANS = [
    span("1000000000000000", "support_workflow", "chain", duration_ms=3_140),
    span(
        "1100000000000000",
        "router_agent",
        "agent",
        parent="1000000000000000",
        agent="support-router",
        duration_ms=1_020,
    ),
    span(
        "1110000000000000",
        "chat classify_intent",
        "llm",
        parent="1100000000000000",
        agent="support-router",
        duration_ms=412,
        attributes=llm_attributes("Classify this ticket: I was charged twice.", "billing", "48"),
    ),
    span(
        "1120000000000000",
        "lookup_customer",
        "tool",
        parent="1100000000000000",
        agent="support-router",
        duration_ms=85,
        attributes={
            "gen_ai.tool.name": "lookup_customer",
            "gen_ai.tool.input": '{"email": "a@example.com"}',
            "gen_ai.tool.output": '{"id": 4412, "plan": "pro"}',
        },
    ),
    span(
        "1200000000000000",
        "billing_agent",
        "agent",
        parent="1000000000000000",
        agent="billing-agent",
        duration_ms=2_010,
    ),
    span(
        "1210000000000000",
        "list_invoices",
        "tool",
        parent="1200000000000000",
        agent="billing-agent",
        duration_ms=140,
        attributes={
            "gen_ai.tool.name": "list_invoices",
            "gen_ai.tool.output": '[{"id": "inv_1"}, {"id": "inv_2"}]',
        },
    ),
    span(
        "1220000000000000",
        "chat explain_charges",
        "llm",
        parent="1200000000000000",
        agent="billing-agent",
        duration_ms=905,
        attributes=llm_attributes(
            "Explain these two charges to the customer.",
            "You were billed twice for January; the second charge is being refunded.",
            "612",
        ),
    ),
    span(
        "1230000000000000",
        "issue_refund",
        "tool",
        parent="1200000000000000",
        agent="billing-agent",
        duration_ms=320,
        attributes={
            "gen_ai.tool.name": "issue_refund",
            "gen_ai.tool.input": '{"invoice": "inv_2", "amount": 49.0}',
        },
        status="Error",
    ),
    span(
        "1240000000000000",
        "issue_refund",
        "tool",
        parent="1200000000000000",
        agent="billing-agent",
        duration_ms=295,
        attributes={
            "gen_ai.tool.name": "issue_refund",
            "gen_ai.tool.output": '{"refund": "re_9"}',
        },
    ),
    span(
        "1250000000000000",
        "chat confirm_to_customer",
        "llm",
        parent="1200000000000000",
        agent="billing-agent",
        duration_ms=350,
        attributes=llm_attributes(
            "Write the confirmation message.",
            "Your refund of 49.00 is on its way.",
            "121",
        ),
    ),
    span(
        "1260000000000000",
        "chat summarise_for_log",
        "llm",
        parent="1200000000000000",
        agent="billing-agent",
        duration_ms=180,
        # 🔴 No token attribute: the instrumentation did not record usage on
        # this call. It is refused, not estimated.
        attributes=llm_attributes("Summarise the resolution.", "Duplicate charge refunded.", None),
    ),
]


def chain(spans: list[FiddlerSpan]) -> dict[str | None, list[FiddlerSpan]]:
    children: dict[str | None, list[FiddlerSpan]] = {}
    for item in spans:
        children.setdefault(item.parent_span_id, []).append(item)
    return children


def walk(children, parent: str | None, depth: int, lines: list[str]) -> None:
    for item in children.get(parent, []):
        read = extract(item)
        measurable = isinstance(read, MeasurableInteraction)
        mark = "MEASURABLE" if measurable else "          "
        tokens = f"{read.token_count:>5} tok" if measurable else "        "
        lines.append(
            f"  {mark} {'  ' * depth}{item.span_type:<6} {item.name:<26} "
            f"{item.duration_ms:>8.0f} ms {tokens}  {item.agent_name or '-'}"
        )
        if not measurable:
            lines.append(f"             {'  ' * depth}  -> {read.status}")
        walk(children, item.span_id, depth + 1, lines)


def main() -> int:
    print(f"## one trace, {len(SPANS)} spans, session {SESSION}")
    print(f"trace_id : {TRACE}")
    print()
    lines: list[str] = []
    walk(chain(SPANS), None, 0, lines)
    print("\n".join(lines))
    print()

    measurable = [s for s in SPANS if isinstance(extract(s), MeasurableInteraction)]
    refusals: dict[str, int] = {}
    for item in SPANS:
        read = extract(item)
        if not isinstance(read, MeasurableInteraction):
            refusals[read.status] = refusals.get(read.status, 0) + 1

    print("## what NeoMundi measures in this trace, and what it does not")
    print(f"spans in the trace          : {len(SPANS)}")
    print(f"measurable model calls      : {len(measurable)}")
    for status, count in sorted(refusals.items()):
        print(f"  {status:<38} {count}")
    print()

    print("## tool-call chain, which Fiddler keeps and NeoMundi does not measure")
    tools = [s for s in SPANS if s.span_type == "tool"]
    for tool in tools:
        name = tool.attribute("gen_ai.tool.name")
        print(
            f"  {name:<20} {tool.duration_ms:>7.0f} ms  "
            f"{'FAILED' if tool.is_error else 'ok':<6}  agent {tool.agent_name}"
        )
    retried = [t.attribute("gen_ai.tool.name") for t in tools if t.is_error]
    print(
        f"  -> {len(tools)} tool calls, {len(retried)} failed and retried: "
        f"{', '.join(n for n in retried if n) or 'none'}"
    )
    print(
        "  -> this is Fiddler's contribution, read as data rather than restated: "
        "NeoMundi submits no observation for any of it"
    )
    print()

    print("## how each measured call is placed back in the workflow")
    for item in measurable[:1]:
        read = extract(item)
        assert isinstance(read, MeasurableInteraction)
        for key, value in read.metadata(
            application_id="550e8400-e29b-41d4-a716-446655440000"
        ).items():
            print(f"  {key:<30} {value}")
    print()

    attributed = all(
        isinstance(extract(s), MeasurableInteraction) and s.agent_name for s in measurable
    )
    held = (
        len(SPANS) == 11
        and len(measurable) == 3
        and attributed
        and refusals.get("not_measurable_not_an_llm_span") == 7
        and refusals.get("not_measurable_no_token_count") == 1
    )
    print(f"expected pattern (11 spans, 3 measurable, each attributed to an agent): {held}")
    return 0 if held else 1


if __name__ == "__main__":
    sys.exit(main())

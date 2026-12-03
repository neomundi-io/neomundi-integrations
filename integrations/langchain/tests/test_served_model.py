"""#208: submit the model that SERVED the call, when the host says which.

Acceptance criteria, written before the patch:

- on a plain and on a streamed ``ChatOpenAI`` result, the submitted
  ``raw_metrics.model_name`` and ``Outcome.model_name`` are the SERVED name;
- when the host gives no served name, they are the ASKED name -- nothing is
  invented -- and ``Outcome.model_source`` says ``"asked"``;
- when the host gives two different served names for one run, the handler
  does not pick one: it keeps the asked name;
- reading the served name can never break the host.

The ``LLMResult`` shapes below are the ones measured on the e30 bench
(``langchain-openai`` 1.8.5 against a loopback answering
``model: served-model-zz-0613`` to a request for ``asked-model-aa``):

- plain:  ``llm_output["model_name"]`` and
  ``generations[0][0].message.response_metadata["model_name"]``;
- stream: ``generations[0][0].generation_info["model_name"]`` and the same
  ``response_metadata`` path; ``llm_output`` carries no model.

Assertions are on the request body the transport saw and on the Outcome --
never on handler internals.
"""

from __future__ import annotations

from typing import Any

from conftest import run_chat
from langchain_core.messages import AIMessage
from langchain_core.messages.ai import UsageMetadata
from langchain_core.outputs import ChatGeneration, LLMResult

from langchain_neomundi import (
    NOT_SUBMITTED_NO_TOKEN_COUNT,
    SUBMITTED,
    NeoMundiCallbackHandler,
)

ASKED = "asked-model-aa"
SERVED = "served-model-zz-0613"


def _message(*, response_metadata: dict[str, Any] | None = None, usage: bool = True) -> AIMessage:
    kwargs: dict[str, Any] = {"content": "Paris."}
    if usage:
        kwargs["usage_metadata"] = UsageMetadata(input_tokens=11, output_tokens=3, total_tokens=14)
    if response_metadata is not None:
        kwargs["response_metadata"] = response_metadata
    return AIMessage(**kwargs)


def plain_result(served: str = SERVED) -> LLMResult:
    """What ``ChatOpenAI.invoke`` hands ``on_llm_end`` on the bench."""
    return LLMResult(
        generations=[[ChatGeneration(message=_message(response_metadata={"model_name": served}))]],
        llm_output={"model_name": served, "token_usage": {"total_tokens": 14}},
    )


def stream_result(served: str = SERVED) -> LLMResult:
    """What ``ChatOpenAI.stream`` hands ``on_llm_end`` on the bench."""
    return LLMResult(
        generations=[
            [
                ChatGeneration(
                    message=_message(response_metadata={"model_name": served}),
                    generation_info={"model_name": served, "finish_reason": "stop"},
                )
            ]
        ],
        llm_output=None,
    )


def _submitted_model(recorder: Any) -> Any:
    (body,) = recorder.bodies()
    return body["raw_metrics"].get("model_name")


# ------------------------------------------------------------- the criteria


def test_plain_call_submits_the_served_model(client, recorder):
    handler = NeoMundiCallbackHandler(client, raise_errors=True)

    run_chat(handler, model=ASKED, result=plain_result())

    assert _submitted_model(recorder) == SERVED
    outcome = handler.last_outcome
    assert outcome.status == SUBMITTED
    assert outcome.model_name == SERVED
    assert outcome.model_source == "served"


def test_streamed_call_submits_the_served_model(client, recorder):
    handler = NeoMundiCallbackHandler(client, raise_errors=True)

    run_chat(handler, model=ASKED, result=stream_result())

    assert _submitted_model(recorder) == SERVED
    assert handler.last_outcome.model_name == SERVED
    assert handler.last_outcome.model_source == "served"


def test_generation_info_alone_is_enough(client, recorder):
    """A host that fills ``generation_info`` but not ``response_metadata``."""
    result = LLMResult(
        generations=[[ChatGeneration(message=_message(), generation_info={"model_name": SERVED})]]
    )
    handler = NeoMundiCallbackHandler(client, raise_errors=True)

    run_chat(handler, model=ASKED, result=result)

    assert _submitted_model(recorder) == SERVED


def test_llm_output_alone_is_enough(client, recorder):
    result = LLMResult(
        generations=[[ChatGeneration(message=_message())]], llm_output={"model_name": SERVED}
    )
    handler = NeoMundiCallbackHandler(client, raise_errors=True)

    run_chat(handler, model=ASKED, result=result)

    assert _submitted_model(recorder) == SERVED


def test_no_served_name_falls_back_to_the_asked_one(client, recorder):
    """No invention: a host that says nothing leaves the declared name."""
    result = LLMResult(generations=[[ChatGeneration(message=_message())]])
    handler = NeoMundiCallbackHandler(client, raise_errors=True)

    run_chat(handler, model=ASKED, result=result)

    assert _submitted_model(recorder) == ASKED
    assert handler.last_outcome.model_name == ASKED
    assert handler.last_outcome.model_source == "asked"


def test_no_name_at_all_stays_absent(client, recorder):
    handler = NeoMundiCallbackHandler(client, raise_errors=True)
    from uuid import uuid4

    from conftest import messages

    rid = uuid4()
    handler.on_chat_model_start({}, messages(), run_id=rid)
    handler.on_llm_end(LLMResult(generations=[[ChatGeneration(message=_message())]]), run_id=rid)

    assert _submitted_model(recorder) is None
    assert handler.last_outcome.model_name is None
    assert handler.last_outcome.model_source is None


def test_two_different_served_names_are_not_arbitrated(client, recorder):
    """Two generations, two servers: picking one would be an invention."""
    result = LLMResult(
        generations=[
            [
                ChatGeneration(message=_message(response_metadata={"model_name": "served-a"})),
                ChatGeneration(message=_message(response_metadata={"model_name": "served-b"})),
            ]
        ]
    )
    handler = NeoMundiCallbackHandler(client, raise_errors=True)

    run_chat(handler, model=ASKED, result=result)

    assert _submitted_model(recorder) == ASKED
    assert handler.last_outcome.model_source == "asked"


def test_served_equal_to_asked_is_still_reported_as_served(client, recorder):
    handler = NeoMundiCallbackHandler(client, raise_errors=True)

    run_chat(handler, model=ASKED, result=plain_result(served=ASKED))

    assert _submitted_model(recorder) == ASKED
    assert handler.last_outcome.model_source == "served"


def test_empty_or_non_string_served_values_are_ignored(client, recorder):
    result = LLMResult(
        generations=[
            [
                ChatGeneration(
                    message=_message(response_metadata={"model_name": ""}),
                    generation_info={"model_name": 42},
                )
            ]
        ],
        llm_output={"model_name": None},
    )
    handler = NeoMundiCallbackHandler(client, raise_errors=True)

    run_chat(handler, model=ASKED, result=result)

    assert _submitted_model(recorder) == ASKED
    assert handler.last_outcome.model_source == "asked"


def test_refusal_without_token_count_reports_the_served_model(client, recorder):
    result = LLMResult(
        generations=[
            [
                ChatGeneration(
                    message=_message(response_metadata={"model_name": SERVED}, usage=False)
                )
            ]
        ]
    )
    handler = NeoMundiCallbackHandler(client, raise_errors=True)

    run_chat(handler, model=ASKED, result=result)

    assert recorder.count == 0
    assert handler.last_outcome.status == NOT_SUBMITTED_NO_TOKEN_COUNT
    assert handler.last_outcome.model_name == SERVED
    assert handler.last_outcome.model_source == "served"


# --------------------------------------------- never break the host (rule 2)


class _Hostile:
    """A generation whose metadata explodes when read."""

    text = "Paris."

    @property
    def message(self) -> Any:
        return _message()

    @property
    def generation_info(self) -> Any:
        raise RuntimeError("host bug")


class _HostileResult:
    def __init__(self) -> None:
        self.generations = [[_Hostile()]]

    @property
    def llm_output(self) -> Any:
        raise RuntimeError("host bug")


def test_a_hostile_result_does_not_reach_the_host(client, recorder):
    handler = NeoMundiCallbackHandler(client)  # raise_errors=False: production

    run_chat(handler, model=ASKED, result=_HostileResult())  # type: ignore[arg-type]

    assert handler.last_outcome.status == SUBMITTED
    assert _submitted_model(recorder) == ASKED
    assert handler.last_outcome.model_source == "asked"

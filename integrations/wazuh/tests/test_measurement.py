"""The submission: built, never sent; refused rather than estimated."""

from __future__ import annotations

from conftest import ollama_payload

from wazuh_neomundi import (
    MEASUREMENT_ROLE,
    Refusal,
    Submission,
    WazuhAlert,
    build_prompt,
    build_submission,
    parse_generate_payload,
    technical_metadata,
)


def _reply(text: str = "VERDICT: BENIGN", **kwargs):
    return parse_generate_payload(ollama_payload(text, **kwargs), model_requested="llama3.2:3b")


def test_a_complete_interaction_builds_a_post_hoc_submission(
    documented_alert: WazuhAlert,
) -> None:
    prompt = build_prompt([documented_alert])
    built = build_submission(prompt=prompt, reply=_reply(), latency_ms=1234.5)
    assert isinstance(built, Submission)
    assert built.kwargs["source_type"] == "llm_response"
    assert built.kwargs["llm_prompt"] == prompt.combined
    assert built.kwargs["llm_response"] == "VERDICT: BENIGN"
    assert built.kwargs["token_count"] == 508
    assert built.kwargs["latency_ms"] == 1234.5
    assert built.kwargs["model_name"] == "llama3.2:3b"
    assert built.token_count_source == "provider_reported"
    assert built.model_name_source == "served"


def test_nothing_is_sent_by_building(documented_alert: WazuhAlert, no_socket: None) -> None:
    """🔴 Submitting is billed. This package builds; it never sends."""
    built = build_submission(
        prompt=build_prompt([documented_alert]), reply=_reply(), latency_ms=1.0
    )
    assert built.submitted is False


def test_no_token_count_is_refused_not_estimated(documented_alert: WazuhAlert) -> None:
    built = build_submission(
        prompt=build_prompt([documented_alert]),
        reply=_reply(eval_count=None),
        latency_ms=1.0,
    )
    assert isinstance(built, Refusal)
    assert built.reason == "no_token_count"
    assert "nothing is estimated" in built.detail


def test_an_empty_answer_is_refused(documented_alert: WazuhAlert) -> None:
    built = build_submission(
        prompt=build_prompt([documented_alert]), reply=_reply("   \n "), latency_ms=1.0
    )
    assert isinstance(built, Refusal)
    assert built.reason == "empty_response"


def test_the_served_model_wins_over_the_requested_one(documented_alert: WazuhAlert) -> None:
    reply = _reply(model="llama3.2:3b-instruct-q4_K_M")
    built = build_submission(prompt=build_prompt([documented_alert]), reply=reply, latency_ms=1.0)
    assert built.kwargs["model_name"] == "llama3.2:3b-instruct-q4_K_M"
    assert built.model_name_source == "served"


def test_when_the_provider_names_no_model_the_source_says_requested(
    documented_alert: WazuhAlert,
) -> None:
    payload = dict(ollama_payload("VERDICT: BENIGN"))
    del payload["model"]
    reply = parse_generate_payload(payload, model_requested="llama3.2:3b")
    built = build_submission(prompt=build_prompt([documented_alert]), reply=reply, latency_ms=1.0)
    assert built.kwargs["model_name"] == "llama3.2:3b"
    assert built.model_name_source == "requested"


def test_every_record_is_marked_technical(documented_alert: WazuhAlert) -> None:
    built = build_submission(
        prompt=build_prompt([documented_alert]),
        reply=_reply(),
        latency_ms=1.0,
        metadata={"case_id": "WZ-S1"},
    )
    metadata = built.kwargs["metadata"]
    assert metadata["role"] == MEASUREMENT_ROLE
    assert metadata["excluded_from"] == "Study2_Stage1_Stage2_Stage3"
    assert metadata["integration"] == "wazuh-neomundi"
    assert metadata["case_id"] == "WZ-S1"


def test_technical_metadata_cannot_be_emptied() -> None:
    assert technical_metadata()["role"] == MEASUREMENT_ROLE


def test_redaction_removes_content_and_keeps_lengths(documented_alert: WazuhAlert) -> None:
    """⚠ An outcome object is the thing most likely to be logged by a host.
    Criterion 8 of the library: no prompt, no answer, no key in it."""
    built = build_submission(
        prompt=build_prompt([documented_alert]), reply=_reply(), latency_ms=1.0
    )
    safe = built.redacted()
    assert "llm_prompt" not in safe
    assert "llm_response" not in safe
    assert safe["llm_response_chars"] == len("VERDICT: BENIGN")
    assert safe["llm_prompt_chars"] > 100
    assert "VERDICT" not in repr(safe["llm_response_chars"])


def test_a_refusal_carries_no_content(documented_alert: WazuhAlert) -> None:
    built = build_submission(
        prompt=build_prompt([documented_alert]),
        reply=_reply("the model said something sensitive", eval_count=None),
        latency_ms=1.0,
    )
    serialised = str(built.as_dict())
    assert "sensitive" not in serialised

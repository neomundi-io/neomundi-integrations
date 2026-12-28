from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from palo_alto_ai_access_neomundi.parser import ParseError, extract_domain, parse_line


def test_parses_a_record(conversation_record_factory):
    record = parse_line(conversation_record_factory())

    assert record.time_generated == datetime(2026, 12, 25, 9, 0, 0, tzinfo=UTC)
    assert record.time_generated_high_res == datetime(2026, 12, 25, 9, 0, 0, 123456, tzinfo=UTC)
    assert record.user_id == "alice@example.com"
    assert record.app_name == "openai-chatgpt"
    assert record.url == "https://api.openai.com/v1/chat/completions"
    assert record.conversation_id == "conv-0001"
    assert record.action == "Allow"
    assert record.verdict == "NOT_MATCHED"
    assert record.app_classification == "Sanctioned"
    assert record.prompt_intents == ("question_answering",)
    assert record.prompt_topics == ("general",)
    assert record.channel == "prisma_access"
    assert record.dlp_matched is False


def test_dlp_matched_true_when_verdict_matched(conversation_record_factory):
    record = parse_line(conversation_record_factory(verdict={"value": "MATCHED"}))
    assert record.dlp_matched is True


def test_dlp_matched_unknown_when_verdict_absent(conversation_record_factory):
    record = parse_line(conversation_record_factory(verdict={}))
    assert record.verdict is None
    assert record.dlp_matched is None


def test_missing_identity_fields_become_none(conversation_record_factory):
    record = parse_line(conversation_record_factory(user_id="", app_name="", url=""))
    assert record.user_id is None
    assert record.app_name is None
    assert record.url is None


def test_time_generated_high_res_falls_back_to_time_generated(conversation_record_factory):
    raw = json.loads(conversation_record_factory())
    del raw["time_generated_high_res"]
    record = parse_line(json.dumps(raw))
    assert record.time_generated_high_res == record.time_generated


def test_extract_domain_from_url(conversation_record_factory):
    record = parse_line(conversation_record_factory())
    assert extract_domain(record) == "api.openai.com"


def test_extract_domain_case_insensitive_and_strips_path(conversation_record_factory):
    record = parse_line(
        conversation_record_factory(url="HTTPS://API.OpenAI.COM:443/v1/chat/completions?x=1")
    )
    assert extract_domain(record) == "api.openai.com"


def test_extract_domain_none_when_no_url(conversation_record_factory):
    record = parse_line(conversation_record_factory(url=""))
    assert extract_domain(record) is None


def test_never_reads_content_fields_even_when_present(conversation_record_factory):
    """The central refusal this connector exists to prove, not just assert.

    A real Palo Alto record carries `content` (truncated prompt/response
    text) and `content_extracted` (a URI to the full text). This test
    feeds both, with realistic-looking values, and asserts neither ever
    surfaces anywhere in the parsed `AIConversationLogRecord` -- not as
    an attribute, not in its repr, not anywhere reachable from it.
    """
    raw = json.loads(conversation_record_factory())
    raw["content"] = "My social security number is 123-45-6789, please summarise my finances."
    raw["content_extracted"] = "s3://palo-alto-logs/tenant-42/conv-0001/full-content.json"
    raw["is_prompt"] = True
    raw["is_response"] = False

    record = parse_line(json.dumps(raw))

    assert not hasattr(record, "content")
    assert not hasattr(record, "content_extracted")
    assert not hasattr(record, "is_prompt")
    assert not hasattr(record, "is_response")
    rendered = repr(record)
    assert "123-45-6789" not in rendered
    assert "s3://" not in rendered
    assert "finances" not in rendered


@pytest.mark.parametrize(
    "broken",
    [
        "",
        "   ",
        "not json at all",
        "[1, 2, 3]",
        json.dumps({"time_generated": "2026-12-25T09:00:00Z"}),  # missing action.value
        json.dumps({"action": {"value": "Allow"}}),  # missing time_generated
    ],
)
def test_refuses_malformed_records_rather_than_guessing(broken):
    with pytest.raises(ParseError):
        parse_line(broken)


def test_refuses_unparseable_time_generated(conversation_record_factory):
    with pytest.raises(ParseError):
        parse_line(conversation_record_factory(time_generated="not-a-date"))

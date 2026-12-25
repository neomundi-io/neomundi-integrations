from __future__ import annotations

import json

import pytest

_DEFAULTS = dict(
    time_generated="2026-12-25T09:00:00Z",
    time_generated_high_res="2026-12-25T09:00:00.123456Z",
    log_time="2026-12-25T09:00:01Z",
    user_id="alice@example.com",
    app_name="openai-chatgpt",
    app_id="12345",
    vendor_name="OpenAI",
    url="https://api.openai.com/v1/chat/completions",
    conversation_id="conv-0001",
    session_key="sess-0001",
    action={"value": "Allow"},
    verdict={"value": "NOT_MATCHED"},
    app_classification={"value": "Sanctioned"},
    prompt_intents=["question_answering"],
    prompt_topics=["general"],
    channel={"value": "prisma_access"},
)


def conversation_record(**overrides) -> str:
    fields = dict(_DEFAULTS)
    fields.update(overrides)
    return json.dumps(fields)


@pytest.fixture
def conversation_record_factory():
    return conversation_record

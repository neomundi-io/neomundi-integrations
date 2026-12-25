from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from defender_cloud_apps_neomundi.models import parse_defender_datetime
from defender_cloud_apps_neomundi.parser import ParseError, extract_domains, parse_report


def test_parses_odata_envelope(app_row_factory, envelope_factory):
    rows, unparseable = parse_report(envelope_factory([app_row_factory()]))
    assert len(rows) == 1
    assert unparseable == []
    app = rows[0]
    assert app.id == "app-1"
    assert app.display_name == "ChatGPT"
    assert app.domains == ("chatgpt.com",)
    assert app.risk_score == 7
    assert app.upload_bytes == 1024
    assert app.download_bytes == 4096


def test_parses_bare_array(app_row_factory):
    text = json.dumps([app_row_factory()])
    rows, unparseable = parse_report(text)
    assert len(rows) == 1
    assert unparseable == []


def test_rejects_non_json():
    with pytest.raises(ParseError, match="not valid JSON"):
        parse_report("not json")


def test_rejects_object_without_value_list():
    with pytest.raises(ParseError, match="top-level 'value' list"):
        parse_report(json.dumps({"value": "not-a-list"}))


def test_rejects_scalar_top_level():
    with pytest.raises(ParseError, match="expected a JSON object or array"):
        parse_report(json.dumps(42))


@pytest.mark.parametrize(
    "missing_field",
    [
        "id",
        "displayName",
        "riskScore",
        "transactionCount",
        "ipAddressCount",
        "userCount",
        "lastSeenDateTime",
    ],
)
def test_missing_required_field_is_unparseable_not_fatal(
    app_row_factory, envelope_factory, missing_field
):
    row = app_row_factory()
    del row[missing_field]
    rows, unparseable = parse_report(envelope_factory([row, app_row_factory(id="app-2")]))
    assert len(rows) == 1
    assert rows[0].id == "app-2"
    assert len(unparseable) == 1


def test_unparseable_lastseen_is_recorded(app_row_factory, envelope_factory):
    row = app_row_factory(lastSeenDateTime="not-a-date")
    rows, unparseable = parse_report(envelope_factory([row]))
    assert rows == []
    assert len(unparseable) == 1
    assert "lastSeenDateTime" in unparseable[0]


def test_domains_must_be_a_list(app_row_factory, envelope_factory):
    row = app_row_factory(domains="chatgpt.com")
    rows, unparseable = parse_report(envelope_factory([row]))
    assert rows == []
    assert "'domains' must be a list" in unparseable[0]


def test_tags_must_be_a_list(app_row_factory, envelope_factory):
    row = app_row_factory(tags="Sanctioned")
    rows, unparseable = parse_report(envelope_factory([row]))
    assert rows == []
    assert "'tags' must be a list" in unparseable[0]


def test_tags_defaults_to_empty_when_absent(app_row_factory, envelope_factory):
    row = app_row_factory(tags=None)
    rows, unparseable = parse_report(envelope_factory([row]))
    assert unparseable == []
    assert rows[0].tags == ()


def test_sanctioned_tag_is_read(app_row_factory, envelope_factory):
    rows, _ = parse_report(envelope_factory([app_row_factory(tags=["Sanctioned"])]))
    assert rows[0].sanctioned is True


def test_missing_tag_is_not_sanctioned(app_row_factory, envelope_factory):
    rows, _ = parse_report(envelope_factory([app_row_factory(tags=[])]))
    assert rows[0].sanctioned is False


def test_category_missing_is_none(app_row_factory, envelope_factory):
    row = app_row_factory(category=None)
    rows, _ = parse_report(envelope_factory([row]))
    assert rows[0].category is None


def test_bytes_missing_is_none_not_zero(app_row_factory, envelope_factory):
    row = app_row_factory(uploadNetworkTrafficInBytes=None, downloadNetworkTrafficInBytes=None)
    rows, unparseable = parse_report(envelope_factory([row]))
    assert unparseable == []
    assert rows[0].upload_bytes is None
    assert rows[0].download_bytes is None


def test_multiple_domains_on_one_app_are_all_kept(app_row_factory, envelope_factory):
    rows, _ = parse_report(
        envelope_factory([app_row_factory(domains=["chatgpt.com", "api.openai.com"])])
    )
    assert rows[0].domains == ("chatgpt.com", "api.openai.com")


def test_parse_defender_datetime_is_utc():
    dt = parse_defender_datetime("2026-11-01T00:00:00Z")
    assert dt == datetime(2026, 11, 1, tzinfo=UTC)


def test_extract_domains_lowercases_and_strips_trailing_dot(app_row_factory, envelope_factory):
    rows, _ = parse_report(
        envelope_factory([app_row_factory(domains=["ChatGPT.com.", "API.OpenAI.com"])])
    )
    assert extract_domains(rows[0]) == ("chatgpt.com", "api.openai.com")


def test_extract_domains_skips_empty_entries(app_row_factory, envelope_factory):
    rows, _ = parse_report(envelope_factory([app_row_factory(domains=["chatgpt.com", ""])]))
    assert extract_domains(rows[0]) == ("chatgpt.com",)

from __future__ import annotations


def test_has_token_usage_true_when_total_tokens_present(row_factory):
    row = row_factory(total_tokens=128)
    assert row.has_token_usage is True


def test_has_token_usage_false_when_total_tokens_none(row_factory):
    row = row_factory(total_tokens=None)
    assert row.has_token_usage is False


def test_has_token_usage_is_not_fooled_by_zero(row_factory):
    # A real, reported zero is not an absence -- only None means "not reported".
    row = row_factory(total_tokens=0)
    assert row.has_token_usage is True

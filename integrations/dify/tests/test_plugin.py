"""The plugin files, loaded with dify_plugin's own models, and the tool run in-process."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

dify_plugin = pytest.importorskip("dify_plugin")
from dify_plugin.entities.tool import ToolConfiguration, ToolProviderConfiguration  # noqa: E402


def load(path: str) -> dict:
    return yaml.safe_load((ROOT / path).read_text(encoding="utf-8"))


def test_manifest_declares_what_the_marketplace_checks():
    m = load("manifest.yaml")
    assert m["author"] == "neomundi" and m["name"] == "neomundi"
    assert m["privacy"] == "PRIVACY.md" and (ROOT / "PRIVACY.md").is_file()
    assert (ROOT / "_assets" / m["icon"]).is_file()
    assert m["network"]["domains"] == ["api.neomundi.io"]
    allowed = {
        "agent",
        "business",
        "design",
        "education",
        "entertainment",
        "finance",
        "image",
        "news",
        "other",
        "productivity",
        "rag",
        "search",
        "social",
        "travel",
        "utilities",
        "videos",
        "weather",
        "llm",
        "model_provider",
        "audio",
        "document",
        "devtools",
        "database",
        "security",
        "translation",
    }
    assert 1 <= len(m["tags"]) <= 3 and set(m["tags"]) <= allowed
    # The packager (dify-plugin-daemon 0.6.17) accepts fewer tags than the curation policy lists.
    packager = {
        "search",
        "image",
        "videos",
        "weather",
        "finance",
        "design",
        "travel",
        "social",
        "news",
        "medical",
        "productivity",
        "education",
        "business",
        "entertainment",
        "utilities",
        "agent",
        "rag",
        "other",
        "trigger",
    }
    assert set(m["tags"]) <= packager
    assert m["meta"]["runner"]["version"] == "3.12"


def test_provider_and_tool_yaml_parse_with_dify_models():
    ToolProviderConfiguration(**load("provider/neomundi.yaml"))
    ToolConfiguration(**load("tools/measure_llm_call.yaml"))


def test_requirements_pin_only_the_sdk():
    lines = [
        line.strip()
        for line in (ROOT / "requirements.txt").read_text().splitlines()
        if line.strip()
    ]
    assert lines == ["dify_plugin==0.11.1"]


def load_tool_class():
    spec = importlib.util.spec_from_file_location(
        "measure_llm_call", ROOT / "tools" / "measure_llm_call.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.MeasureLlmCallTool


def run_tool(params: dict, credentials: dict):
    cls = load_tool_class()
    from dify_plugin.entities.tool import ToolRuntime

    tool = cls(
        runtime=ToolRuntime(credentials=credentials, user_id=None, session_id=None), session=None
    )
    return list(tool._invoke(params))


def test_tool_runs_without_a_key_and_sends_nothing(monkeypatch):
    from dify_neomundi import core

    monkeypatch.setattr(core, "_default_opener", lambda *a: pytest.fail("a socket was opened"))
    monkeypatch.setattr(
        core.urllib.request, "urlopen", lambda *a, **k: pytest.fail("a socket was opened")
    )
    messages = run_tool({"llm_response": "Paris.", "total_tokens": 42, "latency_seconds": 0.8}, {})
    texts = [m.message.text for m in messages if m.type.value == "text"]
    assert texts and "prepared_not_submitted" in texts[0]
    variables = {
        m.message.variable_name: m.message.variable_value
        for m in messages
        if m.type.value == "variable"
    }
    assert variables["status"] == "prepared_not_submitted" and variables["submitted"] is False


def test_tool_names_a_missing_count():
    messages = run_tool({"llm_response": "Paris.", "latency_seconds": 0.8}, {"api_key": "k"})
    variables = {
        m.message.variable_name: m.message.variable_value
        for m in messages
        if m.type.value == "variable"
    }
    assert variables["status"] == "not_submitted_no_token_count"


def test_guard_really_trips_when_a_key_is_set(monkeypatch):
    """The no-socket guard above is not vacuous: with a key, the same guard fires."""
    from dify_neomundi import core

    monkeypatch.setattr(
        core, "_default_opener", lambda *a: (_ for _ in ()).throw(RuntimeError("socket"))
    )
    with pytest.raises(RuntimeError, match="socket"):
        run_tool(
            {"llm_response": "Paris.", "total_tokens": 42, "latency_seconds": 0.8}, {"api_key": "k"}
        )

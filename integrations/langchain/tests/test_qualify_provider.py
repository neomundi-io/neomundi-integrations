"""The E2 probe's provider switch, exercised offline: no key, no socket, no cost.

🔴 **Why this file exists.** `qualify.py` claims two things that are easy to
assert in prose and easy to break in code: that the OVH host check runs on
**every** provider, and that an `openai_compatible` run refuses rather than
guesses when its base URL or key is missing. A claim about a refusal is worth
nothing unless a test fails when the refusal stops happening.

⚠ The host check is made deterministic here by pointing its identity file at a
path that cannot exist, so the refusal is a property of the code rather than of
whichever machine runs the suite.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest
from conftest import UsageFakeChatModel

ROOT = Path(__file__).resolve().parents[1]
QUALIFY = ROOT / "qualify.py"
TOOLS = ROOT.parents[1] / "tools"

#: 🔴 This module drives a REPOSITORY artifact -- `qualify.py` ships in no
#: wheel. Guarded, like `test_examples.py`, so an installed-wheel run skips
#: it instead of failing on a missing file.
pytestmark = pytest.mark.skipif(
    not QUALIFY.is_file(), reason="drives qualify.py, a repository artifact absent from a wheel"
)

pytest.importorskip("langgraph", reason="langgraph is an optional test dependency")


def load_qualify(monkeypatch: pytest.MonkeyPatch, **env: str) -> Any:
    """Import `qualify.py` fresh, with the environment it should read.

    🔴 Registered in `sys.modules` before execution. `typing.get_type_hints`
    resolves deferred annotations against `sys.modules[cls.__module__]`, and a
    module loaded only through `spec_from_file_location` is absent from it --
    which raised `NameError` inside `StateGraph` once already.
    """
    for key in (
        "NEOMUNDI_QUALIFY_PROVIDER",
        "NEOMUNDI_QUALIFY_MODEL",
        "NEOMUNDI_QUALIFY_BASE_URL",
        "NEOMUNDI_QUALIFY_MODEL_API_KEY",
    ):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)

    name = "qualify_under_test"
    sys.modules.pop(name, None)
    spec = importlib.util.spec_from_file_location(name, QUALIFY)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def unreachable_host(monkeypatch: pytest.MonkeyPatch):
    """Make the OVH host check refuse, deterministically, on any machine."""
    sys.path.insert(0, str(TOOLS))
    import qualification_host

    monkeypatch.setattr(qualification_host, "_INSTANCE_ID", Path("/nonexistent-instance-id"))
    return qualification_host


# ------------------------------------------------------- the host restriction


@pytest.mark.parametrize(
    ("env", "label"),
    [
        ({}, "ollama-default"),
        (
            {
                "NEOMUNDI_QUALIFY_PROVIDER": "openai_compatible",
                "NEOMUNDI_QUALIFY_BASE_URL": "https://example.invalid/v1",
                "NEOMUNDI_QUALIFY_MODEL_API_KEY": "not-a-real-key",
            },
            "openai-compatible",
        ),
    ],
)
def test_the_host_check_runs_for_every_provider(monkeypatch, unreachable_host, env, label):
    """🔴 Both paths, not only the local one. A remote model is still a run."""
    module = load_qualify(monkeypatch, **env)
    with pytest.raises(SystemExit) as caught:
        module._default_chat_model()
    assert "registered OVH inference VM" in str(caught.value), label


# ----------------------------------------------------------- the refusals


@pytest.fixture
def host_check_satisfied(monkeypatch: pytest.MonkeyPatch):
    """Let the host gate pass, so the NEXT refusal is the one under test.

    🔴 Without this, the two tests below would pass on the host refusal and
    never reach the refusal they claim to assert -- green for the wrong
    reason, which is the same family of defect as a success that cannot fail.
    """
    sys.path.insert(0, str(TOOLS))
    import qualification_host

    monkeypatch.setattr(qualification_host, "require_ovh_model_host", lambda: None)
    return qualification_host


def test_openai_compatible_refuses_without_a_base_url(monkeypatch, host_check_satisfied):
    """A default base URL would silently point a qualification elsewhere."""
    module = load_qualify(
        monkeypatch,
        NEOMUNDI_QUALIFY_PROVIDER="openai_compatible",
        NEOMUNDI_QUALIFY_MODEL_API_KEY="not-a-real-key",
    )
    assert module.MODEL_BASE_URL == "", "no base URL was declared, so none must be assumed"
    with pytest.raises(SystemExit) as caught:
        module._default_chat_model()
    assert "NEOMUNDI_QUALIFY_BASE_URL" in str(caught.value)


def test_openai_compatible_refuses_without_a_key(monkeypatch, host_check_satisfied):
    """No key means no call -- not a call attempted without one."""
    module = load_qualify(
        monkeypatch,
        NEOMUNDI_QUALIFY_PROVIDER="openai_compatible",
        NEOMUNDI_QUALIFY_BASE_URL="https://example.invalid/v1",
    )
    with pytest.raises(SystemExit) as caught:
        module._default_chat_model()
    assert "NEOMUNDI_QUALIFY_MODEL_API_KEY" in str(caught.value)


def test_an_unknown_provider_is_refused_when_the_model_is_built(monkeypatch, host_check_satisfied):
    """Named in the refusal, so the operator sees what they actually set."""
    module = load_qualify(monkeypatch, NEOMUNDI_QUALIFY_PROVIDER="guesswork")
    with pytest.raises(SystemExit) as caught:
        module._default_chat_model()
    assert "guesswork" in str(caught.value)


def test_an_unknown_provider_is_refused_by_name(monkeypatch):
    module = load_qualify(monkeypatch, NEOMUNDI_QUALIFY_PROVIDER="guesswork")
    assert module.PROVIDER == "guesswork"
    assert module.PROVIDER not in module.PROVIDERS


def test_the_probe_name_says_which_service_answered(monkeypatch):
    local = load_qualify(monkeypatch)
    assert "Ollama" in local.PROBE_NAME

    remote = load_qualify(
        monkeypatch,
        NEOMUNDI_QUALIFY_PROVIDER="openai_compatible",
        NEOMUNDI_QUALIFY_MODEL="some-model-2512",
    )
    assert "some-model-2512" in remote.PROBE_NAME
    assert "OpenAI-compatible" in remote.PROBE_NAME


def test_the_api_key_is_read_from_the_environment_not_an_argument(monkeypatch):
    """`ps` and shell history keep arguments; an environment variable is the contract."""
    module = load_qualify(monkeypatch, NEOMUNDI_QUALIFY_PROVIDER="openai_compatible")
    assert module.MODEL_API_KEY_ENV == "NEOMUNDI_QUALIFY_MODEL_API_KEY"
    source = QUALIFY.read_text(encoding="utf-8")
    assert "os.environ.get(MODEL_API_KEY_ENV" in source


# ------------------------------------------------- the probe, driven offline


def test_the_probe_measures_three_calls_and_carries_its_provider(monkeypatch):
    """The real probe, real graph, a chat model under control, nothing submitted."""
    module = load_qualify(
        monkeypatch,
        NEOMUNDI_QUALIFY_PROVIDER="openai_compatible",
        NEOMUNDI_QUALIFY_MODEL="some-model-2512",
        NEOMUNDI_QUALIFY_BASE_URL="https://example.invalid/v1",
    )
    records = module.probe(
        None,
        submit=False,
        metadata={"role": "devrel-verify"},
        chat_model=UsageFakeChatModel(input_tokens=9, output_tokens=6),
    )

    calls = [r for r in records if r["phase"].startswith("langgraph-model-call-")]
    assert len(calls) == module.MODEL_CALLING_NODES == 3
    assert all(r["submitted"] is False for r in calls), "submit=False must submit nothing"
    assert all(r["token_count"] == 15 for r in calls), "the provider's own count, unchanged"

    control = records[-1]
    assert control["status"] == "control_not_an_observation"
    assert control["provider"] == "openai_compatible"
    assert control["model_requested"] == "some-model-2512"
    assert control["model_base_url"] == "https://example.invalid/v1"
    assert control["outcomes_recorded"] == 3
    assert control["deterministic_step_result"] == 42
    assert control["node_replies_collected"] == 3


def test_the_control_record_reports_the_local_endpoint_when_ollama_is_selected(monkeypatch):
    module = load_qualify(monkeypatch)
    records = module.probe(None, submit=False, metadata={}, chat_model=UsageFakeChatModel())
    control = records[-1]
    assert control["provider"] == "ollama"
    assert control["model_base_url"] == module.OLLAMA

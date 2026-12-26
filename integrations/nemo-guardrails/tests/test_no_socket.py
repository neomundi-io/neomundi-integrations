"""The suite's own guarantee: no test in it ever opens a network socket.

A connector whose "free, local, no-key" claim is only prose is a claim
nobody checked. This asserts it, by making socket creation itself fail.
"""

from __future__ import annotations

import socket

import pytest

from nemo_guardrails_neomundi import NeMoGuardrailsRecorder


@pytest.fixture
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("a socket was opened, and this suite forbids it")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def test_the_default_path_opens_no_socket(no_network, clean_passed, injected_blocked):
    recorder = NeMoGuardrailsRecorder(submit=False)
    for case in (clean_passed, injected_blocked):
        assert recorder.record(case).submitted is False
    assert "2 turn(s) read" in recorder.summary()


def test_sampling_at_zero_opens_no_socket_even_with_submit_true(no_network, clean_passed):
    recorder = NeMoGuardrailsRecorder(
        submit=True, api_key="not-a-real-key", sample_rate=0.0
    )
    assert recorder.record(clean_passed).reason == "excluded_by_sampling"


def test_a_blocked_turn_opens_no_socket_even_with_submit_true(no_network, injected_blocked):
    recorder = NeMoGuardrailsRecorder(submit=True, api_key="not-a-real-key")
    out = recorder.record(injected_blocked)
    assert out.reason == "blocked_by_rail_nothing_generated"


def test_the_connector_imports_without_nemoguardrails_installed():
    """The host is not a dependency: nothing here imports it.

    🔴 Read from the **syntax tree**, not from the text. A first version of
    this test matched on line prefixes and failed on its own documentation:
    the usage example in `__init__.py`'s docstring contains the line
    `from nemoguardrails import Guardrails, RailsConfig`, which is prose
    showing a reader what to type -- not an import. A text match cannot tell
    those apart; `ast` can, and a lazy import inside a function still shows
    up in the tree, which is why reading `sys.modules` would not do either.
    """
    import ast
    from pathlib import Path

    import nemo_guardrails_neomundi

    root = Path(nemo_guardrails_neomundi.__file__).parent
    offenders: list[str] = []
    for path in sorted(root.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            for name in names:
                head = name.split(".")[0]
                if head == "nemoguardrails":
                    offenders.append(f"{path.name}:{node.lineno} imports {name}")
    assert offenders == []

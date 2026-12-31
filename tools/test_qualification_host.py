import sys

import pytest
import qualification_host
import qualify_e2


@pytest.mark.parametrize("contents", [None, b"", b"unregistered-instance\n"])
def test_missing_or_unregistered_cloud_identity_refuses(tmp_path, monkeypatch, contents):
    path = tmp_path / "instance-id"
    if contents is not None:
        path.write_bytes(contents)
    monkeypatch.setattr(qualification_host, "_INSTANCE_ID", path)
    with pytest.raises(SystemExit, match="registered OVH inference VM"):
        qualification_host.require_ovh_model_host()


def test_registered_instance_is_accepted(tmp_path, monkeypatch):
    from hashlib import sha256

    path = tmp_path / "instance-id"
    path.write_text("Test-Instance\n")
    monkeypatch.setattr(qualification_host, "_INSTANCE_ID", path)
    monkeypatch.setattr(qualification_host, "_INSTANCE_PIN", sha256(b"test-instance").hexdigest())
    qualification_host.require_ovh_model_host()


@pytest.mark.parametrize("extra", [[], ["--dry-run"]])
def test_langgraph_cli_refuses_before_importing_probe(monkeypatch, tmp_path, extra):
    monkeypatch.setattr(qualification_host, "_INSTANCE_ID", tmp_path / "missing")
    monkeypatch.setenv("OLLAMA_HOST", "http://localhost:11434")
    monkeypatch.delenv("NEOMUNDI_VERIFICATION_KEY", raising=False)
    monkeypatch.setattr(qualify_e2, "load_probe", lambda slug: pytest.fail("probe loaded"))
    monkeypatch.setattr(
        sys,
        "argv",
        ["qualify_e2", "langchain", "--authorised-by", "test", "--budget-chf", "0.12", *extra],
    )
    with pytest.raises(SystemExit, match="registered OVH inference VM"):
        qualify_e2.main()


def test_direct_langgraph_model_factory_checks_host(monkeypatch, tmp_path):
    monkeypatch.setattr(qualification_host, "_INSTANCE_ID", tmp_path / "missing")
    with pytest.raises(SystemExit, match="registered OVH inference VM"):
        qualify_e2.load_probe("langchain")._default_chat_model()

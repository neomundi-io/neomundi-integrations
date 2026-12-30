"""The source digest a rescoring records must verify in every environment.

🔴 **The defect this pins, measured on 2026-12-30.** `rescore.py` recorded
`sha256(source.read_bytes())`. With `core.autocrlf=true` -- the default on
Windows -- those are the bytes of the WORKING COPY, not of the stored object.
Both rescored arms of the 2026-12-29 campaign therefore carry a digest that the
stored bytes do not reproduce, and converting those bytes to CRLF reproduces it
exactly.

⚠ **The historical artifacts are NOT rewritten and are not touched here.** A
recorded measurement is not edited after the fact. These tests cover what the
tool writes from now on.
"""

from __future__ import annotations

import hashlib
import importlib.util
import sys
from pathlib import Path

import pytest

OBSERVATION = Path(__file__).resolve().parents[1] / "observation"
pytestmark = pytest.mark.skipif(
    not OBSERVATION.is_dir(), reason="requires the FinRobot source tree observation tools"
)


def _rescore():
    sys.path.insert(0, str(OBSERVATION))
    spec = importlib.util.spec_from_file_location("rescore_under_test", OBSERVATION / "rescore.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


BODY = b'{\n  "a": 1,\n  "b": [\n    2\n  ]\n}\n'


def test_the_same_content_hashes_the_same_whatever_the_line_endings(tmp_path):
    """🔴 The property the old code did not have, stated as the first test."""
    rescore = _rescore()
    lf = tmp_path / "lf.json"
    crlf = tmp_path / "crlf.json"
    cr = tmp_path / "cr.json"
    lf.write_bytes(BODY)
    crlf.write_bytes(BODY.replace(b"\n", b"\r\n"))
    cr.write_bytes(BODY.replace(b"\n", b"\r"))

    digests = {rescore.source_digest(p) for p in (lf, crlf, cr)}
    assert len(digests) == 1, "a checkout's line endings must not change the digest"


def test_the_digest_is_the_one_a_linux_clone_computes(tmp_path):
    """It equals SHA-256 of the LF form -- what the repository stores."""
    rescore = _rescore()
    crlf = tmp_path / "crlf.json"
    crlf.write_bytes(BODY.replace(b"\n", b"\r\n"))
    assert rescore.source_digest(crlf) == hashlib.sha256(BODY).hexdigest()


def test_the_old_definition_and_the_new_one_differ_on_a_crlf_file(tmp_path):
    """The counter-proof: on the shape that bit us, the two disagree.

    If they agreed here the fix would be untested, and a later refactor could
    quietly restore `read_bytes()` with every test still green.
    """
    rescore = _rescore()
    crlf = tmp_path / "crlf.json"
    crlf.write_bytes(BODY.replace(b"\n", b"\r\n"))
    ancienne = hashlib.sha256(crlf.read_bytes()).hexdigest()
    assert rescore.source_digest(crlf) != ancienne


def test_a_file_without_line_endings_is_untouched(tmp_path):
    """The normalisation must not alter content that has nothing to normalise."""
    rescore = _rescore()
    flat = tmp_path / "flat.json"
    flat.write_bytes(b'{"a":1}')
    assert rescore.source_digest(flat) == hashlib.sha256(b'{"a":1}').hexdigest()


def test_the_profile_is_declared_and_names_what_is_hashed():
    """🔴 A digest without the definition of its bytes is not verifiable."""
    rescore = _rescore()
    assert rescore.SOURCE_DIGEST_PROFILE == "sha256-over-lf-normalised-bytes/1"
    assert "source_sha256_profile" in (OBSERVATION / "rescore.py").read_text(encoding="utf-8")


def test_the_historical_artifacts_are_not_rewritten():
    """Their digests stay as recorded, and this test is what keeps them so.

    ⚠ The two 2026-12-29 arms carry a working-copy digest and NO profile field.
    That is the record of what happened, and it is evidence. Repairing it would
    destroy the only trace of the defect.
    """
    evidence = Path(__file__).resolve().parents[1] / "evidence"
    import json

    for name in (
        "observation_20261229T183109Z_rescored_v6.0.0.json",
        "observation_20261229T183748Z_rescored_v6.0.0.json",
    ):
        path = evidence / name
        if not path.is_file():
            pytest.skip(f"{name} is not in this checkout")
        recorded = json.loads(path.read_text(encoding="utf-8"))
        assert "source_sha256" in recorded
        assert "source_sha256_profile" not in recorded, (
            "a historical artifact must not be back-filled: its unprofiled digest is "
            "the evidence of the defect"
        )

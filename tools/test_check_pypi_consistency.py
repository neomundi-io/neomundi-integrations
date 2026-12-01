#!/usr/bin/env python3
"""The three modes of the PyPI consistency guard, exercised on real sentences.

**Why this suite exists.** On 2026-12-01, five of the library's ten published
packages carried a page on pypi.org asserting they were not on pypi.org. The
repository was already correct in all five cases, so no test was red: the
defect lived in the artefact that had been uploaded, which nothing read.

🔴 **Every denial asserted here is a verbatim sentence from a real published
page**, taken from the wheels built at `langfuse-v0.1.0`, `mlflow-v0.1.0`,
`openai-agents-v0.1.0`, `agent-framework-v0.1.0` and `adk-v0.1.0`. A guard
tested against invented phrasings catches invented defects.

🔴 **No test here opens a connection.** `_fetch` is replaced in every case
that needs an answer from the index, and one test checks that it is.
"""

from __future__ import annotations

import importlib.util
import io
import tarfile
import zipfile
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent


def _load():
    """Import `check_pypi_consistency.py`, a script rather than a module."""
    spec = importlib.util.spec_from_file_location(
        "check_pypi_consistency_under_test", HERE / "check_pypi_consistency.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cpc = _load()
registry = importlib.import_module("registry")


# ---------------------------------------------------------------------------
# The sentences that were actually published
# ---------------------------------------------------------------------------

PUBLISHED_DENIALS = {
    "langfuse": (
        "Not on PyPI yet -- `pip install langfuse-neomundi` does not work. Install\n"
        "from this repository:"
    ),
    "mlflow": "Not on PyPI yet, so `pip install mlflow-neomundi` does not work. Install",
    "openai-agents": (
        "Not on PyPI yet, so `pip install openai-agents-neomundi` does not work.\nInstall"
    ),
    "agent-framework": (
        "\U0001f7e1 **Not published on PyPI yet.** `pip install agent-framework-neomundi`\n"
        "does not work today. Install from this repository:"
    ),
    "adk-banner": (
        "> \U0001f534 **Not published.** This package is not on PyPI, and publication is\n"
        "> blocked by a `Private :: Do Not Upload` classifier."
    ),
    "adk-heading": "## \U0001f534 Install: you cannot, yet",
    "adk-body": ("**This package is not on PyPI, so there is no install command to copy.**"),
    "adk-fr": ("> \U0001f534 **Cette version n'est pas publiee.** Ce paquet n'est pas sur PyPI."),
}


@pytest.mark.parametrize("name", sorted(PUBLISHED_DENIALS))
def test_every_published_denial_is_refused(name: str) -> None:
    text = " ".join(line.strip() for line in PUBLISHED_DENIALS[name].splitlines())
    found = cpc.denials(text, install="pip install", package=f"{name}-neomundi")
    assert found, f"{name}: this sentence reached PyPI and must be refused"


# ---------------------------------------------------------------------------
# A mention is not an assertion
# ---------------------------------------------------------------------------

ALLOWED = (
    # The corrected `adk` page quotes the sentence it replaced. Deleting the
    # history to satisfy a linter would be the worse outcome.
    "⚠ **This section said « Install: you cannot, yet » until 2026-11-30**, two "
    "days after the package reached the index.",
    # The honest shape for a package not yet released: nothing here becomes
    # false the moment the upload succeeds.
    "Read it from the repository until the first release lands on the index.",
    # A statement about a different index entirely.
    "The conformance corpus is not in the PyPI wheel; it lives in the repository.",
    # The published page of a sibling package, named and linked.
    "It depends on `otel-neomundi`, published on PyPI since 2026-11-28.",
)


@pytest.mark.parametrize("text", ALLOWED)
def test_a_quotation_or_a_neighbour_is_not_a_denial(text: str) -> None:
    assert cpc.denials(text, install="pip install", package="adk-neomundi") == []


def test_paragraphs_join_across_the_line_break_the_defect_always_had() -> None:
    markdown = (
        "## Install\n"
        "\n"
        "\U0001f7e1 **Not published on PyPI yet.** `pip install agent-framework-neomundi`\n"
        "does not work today. Install from this repository:\n"
        "\n"
        "Python 3.11 or newer.\n"
    )
    paragraphs = cpc._paragraphs(markdown)
    assert [number for number, _ in paragraphs] == [1, 3, 6]
    # The denial and its command are in one paragraph, which is the only way
    # the pairing can be seen at all.
    assert cpc.denials(paragraphs[1][1], install="pip install", package="agent-framework-neomundi")


# ---------------------------------------------------------------------------
# The source mode, on a synthetic integration
# ---------------------------------------------------------------------------

INSTALL_OK = "## Install\n\n```bash\npip install demo-neomundi\n```\n\nPython 3.11 or newer.\n"
INSTALL_DENIED = (
    "## Install\n\nNot on PyPI yet, so `pip install demo-neomundi` does not work.\n\n"
    "```bash\npip install 'git+https://example.invalid/demo'\n```\n"
)
INSTALL_PROSE_ONLY = "## Install\n\nRun pip install demo-neomundi in your shell.\n"


def _integration(tmp_path: Path, *, published: str, readme: str, url: str | None) -> object:
    directory = tmp_path / "demo"
    directory.mkdir(exist_ok=True)
    for name in ("README.md", "README_FR.md"):
        (directory / name).write_text(readme, encoding="utf-8")
    package: dict[str, object] = {"name": "demo-neomundi", "version": "1.0.0"}
    package["published_on"] = published
    if url is not None:
        package["pypi_url"] = url
    return registry.Integration(slug="demo", path=directory, data={"package": package})


def test_published_and_coherent_passes(tmp_path: Path) -> None:
    integration = _integration(
        tmp_path,
        published="pypi",
        readme=INSTALL_OK,
        url="https://pypi.org/project/demo-neomundi/",
    )
    assert cpc.check_source(integration) == []


def test_published_but_the_page_denies_it_is_refused(tmp_path: Path) -> None:
    integration = _integration(
        tmp_path,
        published="pypi",
        readme=INSTALL_DENIED,
        url="https://pypi.org/project/demo-neomundi/",
    )
    problems = cpc.check_source(integration)
    # Per README: the missing copyable command, then two denials -- the bare
    # sentence, and the same sentence paired with the command it refuses.
    assert len(problems) == 6
    denied = [p for p in problems if "asserts the package is not on pypi" in p]
    assert len(denied) == 4
    assert any("does not work" in p for p in denied)


def test_prose_is_not_a_copyable_install(tmp_path: Path) -> None:
    """🔴 The French `adk` page carried no fenced command at all, in any version."""
    integration = _integration(
        tmp_path,
        published="pypi",
        readme=INSTALL_PROSE_ONLY,
        url="https://pypi.org/project/demo-neomundi/",
    )
    problems = cpc.check_source(integration)
    assert len(problems) == 2
    assert all("no copyable `pip install demo-neomundi` in a fenced block" in p for p in problems)


def test_an_unpublished_package_is_left_to_check_install_honesty(tmp_path: Path) -> None:
    """The opposite direction is already guarded, and twice is once too many."""
    integration = _integration(tmp_path, published="none", readme=INSTALL_DENIED, url=None)
    assert cpc.check_source(integration) == []


def test_a_missing_project_url_is_refused(tmp_path: Path) -> None:
    """Measured on `agent-framework` on 2026-12-01: eight manifests had it, one did not."""
    integration = _integration(tmp_path, published="pypi", readme=INSTALL_OK, url=None)
    problems = cpc.check_source(integration)
    assert len(problems) == 1
    assert "pypi_url is absent" in problems[0]


def test_a_wrong_project_url_is_refused(tmp_path: Path) -> None:
    integration = _integration(
        tmp_path, published="pypi", readme=INSTALL_OK, url="https://pypi.org/p/demo/"
    )
    problems = cpc.check_source(integration)
    assert len(problems) == 1
    assert "but the project page is" in problems[0]


# ---------------------------------------------------------------------------
# The dist mode: the artefact, not the manifest
# ---------------------------------------------------------------------------


def _metadata(description: str) -> bytes:
    return (
        "Metadata-Version: 2.4\n"
        "Name: demo-neomundi\n"
        "Version: 1.0.0\n"
        "Description-Content-Type: text/markdown\n"
        "\n" + description
    ).encode("utf-8")


def test_the_long_description_is_read_from_the_body() -> None:
    text = cpc._long_description(_metadata("# Demo\n\nNot on PyPI yet.\n"))
    assert "Not on PyPI yet." in text


def test_the_long_description_is_also_read_from_the_header() -> None:
    """Both spellings are legal core metadata, so both are read, not assumed."""
    blob = b"Metadata-Version: 2.1\nName: demo\nVersion: 1.0.0\nDescription: Not on PyPI yet.\n\n"
    assert "Not on PyPI yet." in cpc._long_description(blob)


def _build_fake_dist(directory: Path, description: str) -> None:
    dist = directory / "dist"
    dist.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dist / "demo_neomundi-1.0.0-py3-none-any.whl", "w") as archive:
        archive.writestr("demo_neomundi-1.0.0.dist-info/METADATA", _metadata(description))
    buffer = io.BytesIO(_metadata(description))
    with tarfile.open(dist / "demo_neomundi-1.0.0.tar.gz", "w:gz") as archive:
        info = tarfile.TarInfo("demo_neomundi-1.0.0/PKG-INFO")
        info.size = len(buffer.getvalue())
        archive.addfile(info, io.BytesIO(buffer.getvalue()))


def test_dist_reads_both_distributions(tmp_path: Path) -> None:
    _build_fake_dist(tmp_path / "demo", "# Demo\n\nPublished on PyPI.\n")
    read = cpc._dist_descriptions(tmp_path / "demo")
    assert [name for name, _ in read] == [
        "demo_neomundi-1.0.0-py3-none-any.whl",
        "demo_neomundi-1.0.0.tar.gz",
    ]


PYPROJECT = '[project]\nname = "demo-neomundi"\nversion = "1.0.0"\n'


def test_the_package_name_comes_from_pyproject_not_the_manifest(tmp_path: Path) -> None:
    """🔴 Paid on the first CI run of this guard: the build job installs no `pyyaml`.

    `--dist` must judge an artefact on the standard library alone, so the name
    is read from `pyproject.toml` -- never from `INTEGRATION.yaml`, which
    would pull in `registry` and therefore `yaml`. All nine distribution jobs
    died on `ModuleNotFoundError: No module named 'yaml'` before this.
    """
    directory = tmp_path / "demo"
    directory.mkdir()
    (directory / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    assert cpc._package_name(directory) == "demo-neomundi"


def test_a_missing_or_broken_pyproject_is_not_an_exception(tmp_path: Path) -> None:
    assert cpc._package_name(tmp_path / "absent") is None
    directory = tmp_path / "broken"
    directory.mkdir()
    (directory / "pyproject.toml").write_text("this is not toml = = =", encoding="utf-8")
    assert cpc._package_name(directory) is None


def test_check_dist_holds_when_the_registry_cannot_be_imported(monkeypatch, tmp_path) -> None:
    """The guard must survive exactly the environment that broke it."""
    import builtins

    real_import = builtins.__import__

    def refuse_registry(name, *args, **kwargs):
        if name in {"registry", "yaml"}:
            raise ModuleNotFoundError(f"No module named {name!r}")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", refuse_registry)
    directory = tmp_path / "demo"
    directory.mkdir()
    (directory / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    _build_fake_dist(directory, "# Demo\n\nNot published on PyPI yet.\n")
    problems = cpc.check_dist(directory)
    assert problems, "the denial must still be refused"
    assert all("asserting the package is not on the index" in p for p in problems)


def test_dist_refuses_a_distribution_that_denies_the_index(tmp_path: Path) -> None:
    _build_fake_dist(tmp_path / "demo", "# Demo\n\nNot published on PyPI yet.\n")
    read = cpc._dist_descriptions(tmp_path / "demo")
    assert read
    for _, description in read:
        assert cpc.denials(description, install="pip install", package="demo-neomundi")


# ---------------------------------------------------------------------------
# The served mode: what the index actually serves
# ---------------------------------------------------------------------------


def test_only_installable_versions_count() -> None:
    payload = {
        "releases": {
            "1.0.0": [{"yanked": False}],
            "1.0.1": [{"yanked": True}],
            "1.0.2": [],
            "1.0.3": [{"yanked": True}, {"yanked": False}],
        }
    }
    assert cpc._installable_versions(payload) == {"1.0.0", "1.0.3"}


def _served(monkeypatch, answers: dict[str, dict | None]) -> None:
    monkeypatch.setattr(cpc, "_fetch", lambda url: answers.get(url, None))


def test_a_version_ahead_of_the_index_is_a_release_window_not_a_defect(
    tmp_path, monkeypatch, capsys
) -> None:
    """Measured on `openai-agents` on 2026-12-01: manifest 0.1.1, index 0.1.0.

    🔴 Not a defect, and refusing it would refuse the documented way to
    publish: `check_release.py` requires `package.version` to equal the tag
    being released, so a manifest ahead of the index IS the release window.
    """
    integration = _integration(
        tmp_path,
        published="pypi",
        readme=INSTALL_OK,
        url="https://pypi.org/project/demo-neomundi/",
    )
    _served(
        monkeypatch,
        {
            "https://pypi.org/pypi/demo-neomundi/json": {
                "info": {"version": "0.9.0"},
                "releases": {"0.9.0": [{"yanked": False}]},
            },
            "https://pypi.org/pypi/demo-neomundi/0.9.0/json": {"info": {"description": "fine"}},
        },
    )
    problems, asked = cpc.check_served(integration)
    assert asked is True
    assert problems == []
    assert "pending: demo-neomundi 1.0.0" in capsys.readouterr().out


def test_a_manifest_that_went_backwards_is_refused(tmp_path, monkeypatch) -> None:
    """A version the index never had, while it serves a newer one."""
    integration = _integration(
        tmp_path,
        published="pypi",
        readme=INSTALL_OK,
        url="https://pypi.org/project/demo-neomundi/",
    )
    _served(
        monkeypatch,
        {
            "https://pypi.org/pypi/demo-neomundi/json": {
                "info": {"version": "2.0.0"},
                "releases": {"0.9.0": [{"yanked": False}], "2.0.0": [{"yanked": False}]},
            },
            "https://pypi.org/pypi/demo-neomundi/2.0.0/json": {"info": {"description": "fine"}},
        },
    )
    problems, asked = cpc.check_served(integration)
    assert asked is True
    assert any("has gone backwards" in p for p in problems)


def test_release_keys_order_this_librarys_versions() -> None:
    assert cpc._release_key("0.1.1") > cpc._release_key("0.1.0")
    assert cpc._release_key("2.2.0") > cpc._release_key("0.10.0")
    assert cpc._release_key("0.10.0") > cpc._release_key("0.9.0")


def test_a_served_page_that_denies_publication_is_refused(tmp_path, monkeypatch) -> None:
    integration = _integration(
        tmp_path,
        published="pypi",
        readme=INSTALL_OK,
        url="https://pypi.org/project/demo-neomundi/",
    )
    _served(
        monkeypatch,
        {
            "https://pypi.org/pypi/demo-neomundi/json": {
                "info": {"version": "1.0.0"},
                "releases": {"1.0.0": [{"yanked": False}]},
            },
            "https://pypi.org/pypi/demo-neomundi/1.0.0/json": {
                "info": {"description": "Not on PyPI yet, so it does not work."}
            },
        },
    )
    problems, asked = cpc.check_served(integration)
    assert asked is True
    assert any("IMMUTABLE" in p for p in problems)


def test_a_missing_project_is_refused(tmp_path, monkeypatch) -> None:
    integration = _integration(
        tmp_path,
        published="pypi",
        readme=INSTALL_OK,
        url="https://pypi.org/project/demo-neomundi/",
    )
    _served(monkeypatch, {"https://pypi.org/pypi/demo-neomundi/json": {}})
    problems, asked = cpc.check_served(integration)
    assert asked is True
    assert any("serves no project named" in p for p in problems)


def test_no_answer_is_not_a_verdict(tmp_path, monkeypatch) -> None:
    """🔴 A network failure must never read as "the project does not exist"."""
    integration = _integration(
        tmp_path,
        published="pypi",
        readme=INSTALL_OK,
        url="https://pypi.org/project/demo-neomundi/",
    )
    _served(monkeypatch, {})  # every lookup answers None
    problems, asked = cpc.check_served(integration)
    assert problems == []
    assert asked is False


def test_drift_alone_is_not_refused(tmp_path, monkeypatch) -> None:
    """A README improved after a release is ahead of the page, and that is correct."""
    integration = _integration(
        tmp_path,
        published="pypi",
        readme=INSTALL_OK,
        url="https://pypi.org/project/demo-neomundi/",
    )
    _served(
        monkeypatch,
        {
            "https://pypi.org/pypi/demo-neomundi/json": {
                "info": {"version": "1.0.0"},
                "releases": {"1.0.0": [{"yanked": False}]},
            },
            "https://pypi.org/pypi/demo-neomundi/1.0.0/json": {
                "info": {"description": "An older but true page. Install it and measure."}
            },
        },
    )
    assert cpc.check_served(integration) == ([], True)


def test_every_lookup_goes_through_urlopen_and_a_failure_is_none(monkeypatch) -> None:
    """🔴 One place to replace, and a refusal there is `None`, never a crash.

    The whole suite relies on `_fetch` being the single door to the network.
    This test holds that door: it records the call and refuses it, and
    `_fetch` must answer `None` rather than raise into the caller.
    """
    seen: list[str] = []

    def refuse(url, **_kwargs):
        seen.append(url)
        raise OSError("no network in this suite")

    monkeypatch.setattr(cpc.urllib.request, "urlopen", refuse)
    assert cpc._fetch("https://pypi.org/pypi/demo-neomundi/json") is None
    assert seen == ["https://pypi.org/pypi/demo-neomundi/json"]

#!/usr/bin/env python3
"""Refuse a published package whose own page says it is not published.

🔴 **Why this exists, and what it cost.** ``tools/check_conformance.py``
carries ``check_install_honesty()``: a package declared ``published_on: none``
may not offer a copyable ``pip install`` that would fail. **It was never
checked in the other direction**, and the other direction is the one that
happened:

| package | published | its page still said |
|---|---|---|
| ``langfuse-neomundi`` 0.1.0 | 2026-11-26 | *Not on PyPI yet -- pip install ... does not work* |
| ``mlflow-neomundi`` 0.1.0 | 2026-11-26 | *Not on PyPI yet, so pip install ... does not work* |
| ``openai-agents-neomundi`` 0.1.0 | 2026-11-26 | *Not on PyPI yet, so pip install ... does not work* |
| ``agent-framework-neomundi`` 0.1.0 | 2026-11-27 | *Not published on PyPI yet* |
| ``adk-neomundi`` 0.1.0 | 2026-11-28 | *Not published.* and *Install: you cannot, yet* |

⚠ **Five of ten public packages**, found on 2026-12-01 by reading pypi.org
rather than the repository -- the repository was already correct in all five
cases, and no test was red. 🔴 **A page that tells a reader the package is
uninstallable is the most expensive kind of stale documentation**: the reader
leaves, and nothing goes red.

Two checks, and they are deliberately not the same check.

**SOURCE** (``--source``, the default) is offline and blocking. It reads the
repository only, so it holds on every push and every pull request:

1. a package declared published must carry a **copyable** install command for
   its index, in a fenced block, in **both** READMEs -- ⚠ the French ``adk``
   page carried none at all until 2026-12-01, in any version;
2. no paragraph of either README may **assert** that the package is absent
   from the index that serves it;
3. ``package.pypi_url`` must be present and canonical when the index is PyPI.

🟢 **An assertion, not a mention.** A corrected page quotes the sentence it
replaced, and that quotation must stay legal -- otherwise the next author
deletes the history instead of the defect. Spans inside the quotation marks
this library uses are removed before a paragraph is read.

**DIST** (``--dist <integration directory>``) is the one that **prevents**
this defect rather than reporting it. It reads the long description out of
the distributions just built -- the wheel's ``METADATA`` and the sdist's
``PKG-INFO`` -- and refuses any that denies its own publication.

🔴 **Why the source check is not enough, measured on the five tags.** At
``langfuse-v0.1.0``, ``mlflow-v0.1.0``, ``openai-agents-v0.1.0``,
``agent-framework-v0.1.0`` and ``adk-v0.1.0``, the manifest said
``published_on: none`` *and* the README said *not on PyPI*: the tag was
**internally consistent**, and `--source` passes on all five. The statement
became false at the instant the upload succeeded, and PyPI froze it there.

🟢 **So the rule is about the artefact, not the manifest**: a distribution on
its way to the index may not assert that it is absent from that index.
``--dist`` therefore reads ``published_on`` not at all, which is what makes
it free of any ordering trap -- the manifest can keep flipping to ``pypi``
only after the upload is verified, exactly as it does today.

⚠ **What an author writes before a first publication**, then: anything that
does not become permanently false on upload. *Read it from the repository
until the first release lands* is fine. *Not on PyPI* is not.

**SERVED** (``--served``) asks the index what it actually serves. It refuses
only a **contradiction**, never a drift:

1. the project exists on the index;
2. the version the manifest declares is either served, or **ahead** of
   everything served -- a release in flight. ⚠ It may not be a version the
   index never had while serving a newer one: that is a manifest that went
   backwards. 🔴 ``check_release.py`` requires ``package.version`` to equal
   the tag being released, so a version ahead of the index is the normal
   state of a release window and is reported, never refused;
3. the description the index serves does not assert the package is
   unpublished.

⚠ **Drift is normal and is not refused.** A README improved after a release
is ahead of the published page until the next release; refusing that would
turn CI red for doing the right thing. Only a false statement is a defect.

🔴 **A network failure is not an answer.** No index reachable means
``skipped`` and exit 0 -- the rule ``tools/check_release.py`` already follows
for its own preflight.

Exit code 0 when every check holds, 1 otherwise, with every problem listed
rather than only the first.
"""

from __future__ import annotations

import argparse
import email
import glob
import json
import re
import sys
import tarfile
import tomllib
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import TYPE_CHECKING

sys.path.insert(0, str(Path(__file__).resolve().parent))

if TYPE_CHECKING:  # pragma: no cover - annotations only, `from __future__` defers them
    from registry import Integration

# 🔴 `registry` is imported LAZILY, in the two functions that need it, and
# never at module level. ⚠ Paid on the first CI run of this file: the `build`
# job of `ci.yml` installs `build` and `twine` and NOT
# `-r tools/requirements.txt`, so `import yaml` -- a transitive dependency of
# `registry` -- raised `ModuleNotFoundError` in all nine distribution jobs.
# 🟢 `--dist` must run on the standard library alone: it reads an artefact,
# and the artefact already carries everything it needs to be judged. That is
# why `check_wheel.py`, its neighbour in the same job, uses `tomllib` too.

#: The two pages a reader lands on. Both are shipped as the long description
#: of some package in the library, so both must hold.
READMES = ("README.md", "README_FR.md")

#: How each index is addressed, so nothing here is PyPI-only.
INDEXES = {
    "pypi": {
        "install": "pip install",
        "metadata": "https://pypi.org/pypi/{project}/json",
        "project_url": "https://pypi.org/project/{project}/",
        "url_field": "pypi_url",
    },
    "npm": {
        "install": "npm install",
        "metadata": "https://registry.npmjs.org/{project}",
        "project_url": "https://www.npmjs.com/package/{project}",
        "url_field": "npm_url",
    },
}

#: Assertions that a package is absent from the index serving it. Read against
#: a paragraph whose quotations have been removed, so a page may still quote
#: the sentence it corrected.
#:
#: ⚠ Every entry was taken from a real published page, not imagined: the table
#: in this module's docstring says which one.
_DENIALS = (
    re.compile(r"not\s+(?:yet\s+)?published\s+(?:on|to)\s+(?:pypi|npm)", re.I),
    re.compile(r"not\s+(?:yet\s+)?(?:on|in)\s+(?:pypi|npm)", re.I),
    re.compile(r"is\s*n[o’']t\s+(?:on|published\s+on)\s+(?:pypi|npm)", re.I),
    re.compile(r"install\s*:\s*you\s+cannot", re.I),
    re.compile(r"there\s+is\s+no\s+install\s+command", re.I),
    re.compile(r"pas\s+encore\s+publi\w*\s+sur\s+(?:pypi|npm)", re.I),
    re.compile(r"n[o’']est\s+pas\s+(?:encore\s+)?publi\w*", re.I),
    re.compile(r"n[o’']est\s+pas\s+(?:encore\s+)?sur\s+(?:pypi|npm)", re.I),
)

#: A denial is also stated by pairing the real install command with a refusal
#: of it. ``{install}`` and ``{package}`` are substituted per integration.
_DENIAL_WITH_COMMAND = (
    r"{install}\s+{package}[`'’\"]*[^.]{{0,60}}?"
    r"(?:does\s+not\s+work|do\s+not\s+work|ne\s+fonctionne\s+pas|fails|échoue|echoue)"
)

#: A quoted span is evidence of a past wording, never a claim about today.
_QUOTED = re.compile('«[^»]*»|“[^”]*”|"[^"\n]{0,400}"')


def _paragraphs(markdown: str) -> list[tuple[int, str]]:
    """Return ``(line number, collapsed text)`` for each paragraph.

    🔴 Paragraph-level, not line-level, because the defect this module exists
    to catch spanned a line break every single time::

        🟡 **Not published on PyPI yet.** `pip install agent-framework-neomundi`
        does not work today.

    A line-by-line scan reads *does not work today* with no subject, and
    *Not published on PyPI yet* with no command to refuse.
    """
    out: list[tuple[int, str]] = []
    start = 1
    buffer: list[str] = []
    for number, line in enumerate(markdown.splitlines(), start=1):
        if line.strip():
            if not buffer:
                start = number
            buffer.append(line.strip())
            continue
        if buffer:
            out.append((start, " ".join(buffer)))
            buffer = []
    if buffer:
        out.append((start, " ".join(buffer)))
    return out


def denials(text: str, *, install: str = "", package: str = "") -> list[str]:
    """Return every assertion in ``text`` that the package is unpublished.

    Quotations are removed first: a page is allowed -- encouraged -- to say
    what it used to say wrongly.
    """
    stripped = _QUOTED.sub(" ", text)
    found: list[str] = []
    for pattern in _DENIALS:
        match = pattern.search(stripped)
        if match:
            found.append(match.group(0))
    if install and package:
        paired = re.compile(
            _DENIAL_WITH_COMMAND.format(install=re.escape(install), package=re.escape(package)),
            re.I,
        )
        match = paired.search(stripped)
        if match:
            found.append(match.group(0))
    return found


def _fenced_blocks(markdown: str) -> list[str]:
    """Return the contents of every fenced code block.

    Only a fenced block is copyable, which is the whole point: prose about an
    install command is not an install command.
    """
    blocks: list[str] = []
    inside = False
    current: list[str] = []
    for line in markdown.splitlines():
        if line.lstrip().startswith("```"):
            if inside:
                blocks.append("\n".join(current))
                current = []
            inside = not inside
            continue
        if inside:
            current.append(line)
    return blocks


def check_source(integration: Integration) -> list[str]:
    """Offline: a published package's own pages must agree that it is published."""
    problems: list[str] = []
    index = INDEXES.get(integration.published_on)
    if index is None:  # `none`, or an index this module does not know
        return problems
    package = integration.package_name
    if not package:
        return problems  # the conformance skeleton reports it

    install = index["install"]
    copyable = re.compile(rf"{re.escape(install)}\s+(?:-[\w-]+\s+)*{re.escape(package)}(?![\w\-/])")

    for name in READMES:
        path = integration.path / name
        if not path.is_file():
            continue  # check_conformance.py reports a missing README
        text = path.read_text(encoding="utf-8")

        if not any(copyable.search(block) for block in _fenced_blocks(text)):
            problems.append(
                f"{name} carries no copyable `{install} {package}` in a fenced block, but "
                f"package.published_on is {integration.published_on!r}: a reader who lands "
                "on this page cannot install what the index already serves"
            )

        for number, paragraph in _paragraphs(text):
            for assertion in denials(paragraph, install=install, package=package):
                problems.append(
                    f"{name}:{number} asserts the package is not on "
                    f"{integration.published_on} ({assertion!r}) while the manifest declares "
                    f"published_on: {integration.published_on}"
                )

    url_field = index["url_field"]
    declared = (integration.data.get("package") or {}).get(url_field)
    expected = index["project_url"].format(project=package)
    if integration.published_on == "pypi":
        if not declared:
            problems.append(
                f"package.{url_field} is absent although published_on is 'pypi': "
                f"expected {expected}"
            )
        elif str(declared).rstrip("/") != expected.rstrip("/"):
            problems.append(
                f"package.{url_field} is {declared!r} but the project page is {expected}"
            )
    return problems


def _fetch(url: str) -> dict | None:
    """Return the parsed metadata, ``{}`` for a 404, or ``None`` for no answer.

    🔴 ``None`` is not ``{}``. A network failure must never read as *the
    project does not exist* -- the distinction ``check_release.py`` makes too.
    """
    try:
        with urllib.request.urlopen(url, timeout=20) as response:  # noqa: S310
            return json.load(response)
    except urllib.error.HTTPError as error:
        return {} if error.code == 404 else None
    except (OSError, ValueError):
        return None


def _release_key(version: str) -> tuple[int, ...]:
    """Order two versions of this library's own shape (``0.1.1``, ``2.2.0``).

    ⚠ Deliberately not PEP 440: ``tools/requirements.txt`` pins three
    packages and `packaging` is not one of them, and every version this
    library has ever published is a plain dotted release. A suffix nobody
    uses would be a dependency nobody needs.
    """
    parts: list[int] = []
    for chunk in version.split("."):
        digits = "".join(c for c in chunk if c.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


def _installable_versions(payload: dict) -> set[str]:
    """Versions the index will actually resolve: a file, and not all yanked."""
    versions: set[str] = set()
    for version, files in (payload.get("releases") or {}).items():
        if not isinstance(files, list) or not files:
            continue  # a version with no file cannot be installed
        if all(isinstance(f, dict) and f.get("yanked") for f in files):
            continue
        versions.add(version)
    return versions


def _version_description(package: str, version: str) -> str | None:
    payload = _fetch(f"https://pypi.org/pypi/{package}/{version}/json")
    if not payload:
        return None
    return str((payload.get("info") or {}).get("description") or "")


def check_served(integration: Integration) -> tuple[list[str], bool]:
    """Ask the index what it serves. Returns ``(problems, asked)``."""
    index = INDEXES.get(integration.published_on)
    package = integration.package_name
    if index is None or not package:
        return [], False
    if integration.published_on != "pypi":
        # npm answers a different shape, and nothing is published there yet:
        # no reader can be misled, and no parser is written on a guess.
        return [], False

    payload = _fetch(index["metadata"].format(project=package))
    if payload is None:
        return [], False
    if payload == {}:
        return [
            "the manifest declares published_on: pypi but pypi.org serves no project named "
            f"{package!r}: the generated catalogue renders an install command that 404s"
        ], True

    problems: list[str] = []
    declared = str((integration.data.get("package") or {}).get("version", "")).strip()
    served = _installable_versions(payload)
    if declared and declared not in served:
        newest = max(served, key=_release_key, default="")
        if newest and _release_key(declared) > _release_key(newest):
            # A release in flight. `check_release.py` requires exactly this
            # equality between manifest, pyproject and tag, so refusing it
            # would refuse the documented way to publish.
            print(
                f"      pending: {package} {declared} is declared and not yet served "
                f"(the index serves {newest}) -- a release window, not a defect"
            )
        else:
            problems.append(
                f"package.version declares {declared} but pypi.org serves "
                f"{', '.join(sorted(served, key=_release_key)) or 'nothing'} and none is "
                "older: a manifest that names a version the index never had, while a newer "
                "one is served, has gone backwards"
            )

    # The page a reader actually reads, for the version the manifest names;
    # failing that, for the version the index calls latest.
    for version in (declared, str((payload.get("info") or {}).get("version", ""))):
        if not version or version not in served:
            continue
        description = _version_description(package, version)
        if description is None:
            continue
        found = denials(description, install=index["install"], package=package)
        if found:
            problems.append(
                f"the page pypi.org serves for {package} {version} asserts the package is not "
                f"published ({found[0]!r}). 🔴 PyPI metadata is IMMUTABLE for a version: only "
                "a new PATCH release can correct it"
            )
        break
    return problems, True


def _long_description(blob: bytes) -> str:
    """Return the long description carried by a ``METADATA``/``PKG-INFO`` blob.

    Core metadata puts the long description in the message **body**, unless
    the builder chose the ``Description`` header instead -- both spellings are
    legal, and both are read here rather than assumed.
    """
    message = email.message_from_bytes(blob)
    body = message.get_payload(decode=True)
    text = body.decode("utf-8", errors="replace") if isinstance(body, bytes) else str(body or "")
    header = message.get("Description") or ""
    return f"{header}\n{text}"


def _dist_descriptions(directory: Path) -> list[tuple[str, str]]:
    """Return ``(distribution name, long description)`` for everything built.

    Both distributions are read, not just the wheel: PyPI renders the project
    page from whichever is uploaded, and ``twine`` uploads both.
    """
    found: list[tuple[str, str]] = []
    for wheel in sorted(glob.glob(str(directory / "dist" / "*.whl"))):
        with zipfile.ZipFile(wheel) as archive:
            for name in archive.namelist():
                if name.endswith(".dist-info/METADATA"):
                    found.append((Path(wheel).name, _long_description(archive.read(name))))
                    break
    for sdist in sorted(glob.glob(str(directory / "dist" / "*.tar.gz"))):
        with tarfile.open(sdist) as archive:
            for member in archive.getmembers():
                if member.name.count("/") == 1 and member.name.endswith("/PKG-INFO"):
                    handle = archive.extractfile(member)
                    if handle is not None:
                        found.append((Path(sdist).name, _long_description(handle.read())))
                    break
    return found


def _package_name(directory: Path) -> str | None:
    """The package name, read from ``pyproject.toml`` rather than the manifest.

    🟢 Deliberately not from ``INTEGRATION.yaml``: that would pull in
    ``registry`` and therefore ``pyyaml``, which the distribution job does not
    install. The name that matters here is the one the **builder** used, and
    ``pyproject.toml`` is where it lives.
    """
    config = directory / "pyproject.toml"
    if not config.is_file():
        return None
    try:
        data = tomllib.loads(config.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return None
    name = (data.get("project") or {}).get("name")
    return str(name) if name else None


def check_dist(directory: Path) -> list[str]:
    """A distribution on its way to the index may not deny being on it.

    🔴 The check that **prevents** the defect: it runs on the artefact, after
    the build and before any human is asked to approve an upload. It reads
    ``published_on`` not at all, so no ordering of manifest updates can
    disarm it.
    """
    problems: list[str] = []
    package = _package_name(directory)
    install = "pip install"

    descriptions = _dist_descriptions(directory)
    if not descriptions:
        return [f"no distribution found under {directory}/dist/: build before checking"]

    for name, description in descriptions:
        for assertion in denials(description, install=install, package=package or ""):
            problems.append(
                f"{name} carries a long description asserting the package is not on the index "
                f"({assertion!r}). 🔴 Uploading it makes that sentence false FOREVER: PyPI "
                "metadata is immutable for a version. Correct the README before tagging."
            )
    if not problems:
        print(f"ok    {directory.name} ({len(descriptions)} distribution(s) read)")
    else:
        print(f"FAIL  {directory.name}")
        for problem in problems:
            print(f"        - {problem}")
    return problems


def main() -> int:
    # ⚠ Not `description=__doc__`: argparse writes help to a console whose
    # encoding is cp1252 on Windows, and the emoji in the module docstring
    # raise UnicodeEncodeError there. The docstring stays the reference.
    parser = argparse.ArgumentParser(
        description="Refuse a published package whose own page says it is not published."
    )
    parser.add_argument(
        "--dist",
        metavar="DIRECTORY",
        help="read the long description out of the distributions built under DIRECTORY/dist/",
    )
    parser.add_argument(
        "--served",
        action="store_true",
        help="also ask the index what it serves (network; a failure is skipped, never a verdict)",
    )
    parser.add_argument(
        "--source",
        action="store_true",
        help="read the repository only (the default when no mode is given)",
    )
    args = parser.parse_args()

    if args.dist:
        problems = check_dist(Path(args.dist))
        if problems:
            print(
                "\nREFUSED: a distribution denies the index it is about to reach.",
                file=sys.stderr,
            )
            return 1
        print("\nok: no distribution denies its own publication")
        return 0

    source = args.source or not args.served

    from registry import RegistryError, load_all  # noqa: PLC0415 - see the note above

    try:
        active, archived = load_all()
    except RegistryError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 1

    failed = False
    asked = 0
    skipped: list[str] = []
    for integration in active + archived:
        problems: list[str] = []
        if source:
            problems += check_source(integration)
        if args.served:
            served_problems, was_asked = check_served(integration)
            problems += served_problems
            if was_asked:
                asked += 1
            elif integration.published_on == "pypi":
                skipped.append(integration.slug)

        label = f"{integration.slug} ({integration.published_on})"
        if problems:
            failed = True
            print(f"FAIL  {label}")
            for problem in problems:
                print(f"        - {problem}")
        else:
            print(f"ok    {label}")

    if skipped:
        # Not a failure and not a pass: name the questions that went unanswered.
        print(f"\nskipped (no answer from the index): {', '.join(skipped)}")

    if failed:
        print(
            "\nREFUSED: a published package contradicts the index that serves it.",
            file=sys.stderr,
        )
        return 1

    modes = " + ".join(
        [m for m in ("source" if source else "", "served" if args.served else "") if m]
    )
    tail = f" ({asked} asked of the index)" if args.served else ""
    print(f"\nok: {len(active)} active, {len(archived)} archived, {modes} consistent{tail}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Refuse an integration that does not keep its own promises.

Run by CI on every pull request. Three classes of check:

1. **Skeleton.** Required files exist and are not empty. A library of a
   hundred integrations stays navigable only if every one of them has the
   same shape, and that is enforced here rather than hoped for.

2. **Evidence.** This is the one that matters. An integration claiming
   ``e2`` must carry a proof under ``evidence/`` that this script can open
   and read, reporting at least one submitted observation. **The badge is
   therefore a fact, not a claim** -- which is the whole reason a developer
   should trust the catalogue.

3. **Honesty of the install line.** A package marked ``published_on: none``
   may not be documented with a ``pip install <name>`` that would fail.

Those three **block**: a claim the library cannot keep must not ship.

And one class that **reports without blocking**:

4. **The prose agrees with the manifest.** Wherever a README or
   ``LIMITATIONS.md`` states an evidence level or a maturity, it states the
   one the manifest declares. A verified E2 badge above a README that says
   "E1, no real measurement" is a library contradicting itself, and the
   reader cannot tell which half to believe. Read since 2026-12-08: the
   status-table rows, a heading that names a maturity (``## 10. Alpha
   maturity``), and the offline-suite row against ``evidence.offline_tests``.

   🔴 **It warns; it never fails the run.** The contradictions it exists to
   find all came from manifest-only commits, and were caught by a human
   reading the catalogue rather than by CI. Printing them at the top of
   every run finds them earlier than that, and costs nobody a red build.
   Documentation drift is a thing to fix, not a thing to block on.

Exit code 0 when every **blocking** check holds, 1 otherwise, with every
problem listed rather than only the first. Warnings never move it.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from registry import Integration, RegistryError, load_all  # noqa: E402

#: Every integration carries these, in this spelling. Uniformity is what
#: makes a hundred of them navigable.
#: Carried by every integration, whatever it is written in.
REQUIRED_FILES = (
    "INTEGRATION.yaml",
    "README.md",
    "README_FR.md",
    "LIMITATIONS.md",
    "VALUE.md",
    "CHANGELOG.md",
)

#: Per-runtime additions. 🔴 A `pyproject.toml` means nothing to an npm
#: package, and a Jupyter notebook means nothing for a node a developer
#: drops into a visual editor -- there, the runnable artefact is an
#: importable workflow, which `examples/` carries.
REQUIRED_FILES_BY_RUNTIME = {
    "python": ("pyproject.toml",),
    "node": ("package.json", "tsconfig.json"),
}

REQUIRED_DIRS = ("examples",)

REQUIRED_DIRS_BY_RUNTIME = {
    "python": ("tests", "notebooks"),
    "node": ("test", "evidence"),
}

#: Below this, a file is a placeholder rather than a document.
MIN_BYTES = 400

#: A live key prefix must never reach a public repository.
LIVE_KEY = re.compile(r"ct_live_[A-Za-z0-9]{8,}")

SCANNED_SUFFIXES = {".py", ".md", ".toml", ".yml", ".yaml", ".json", ".ipynb", ".txt"}


def _required_files(integration: Integration) -> tuple[str, ...]:
    return REQUIRED_FILES + REQUIRED_FILES_BY_RUNTIME.get(integration.runtime, ())


def _required_dirs(integration: Integration) -> tuple[str, ...]:
    return REQUIRED_DIRS + REQUIRED_DIRS_BY_RUNTIME.get(integration.runtime, ())


def _is_editor_node(integration: Integration) -> bool:
    """A node a developer drops into a visual editor (n8n), as opposed to a
    Node library imported from code (otel-node).

    🔴 Both are `runtime: node`, and the rules that follow -- an importable
    `.json` workflow, the host's `<slug>-nodes-*` naming -- belong to the
    editor, not to the runtime. Read from `entrypoint.kind`, which n8n
    already declares as `node`.
    """
    entrypoint = integration.data.get("entrypoint") or {}
    return integration.runtime == "node" and str(entrypoint.get("kind", "")).lower() == "node"


def check_skeleton(integration: Integration) -> list[str]:
    problems: list[str] = []
    for name in _required_files(integration):
        path = integration.path / name
        if not path.is_file():
            problems.append(f"missing {name}")
        elif name.endswith(".md") and path.stat().st_size < MIN_BYTES:
            problems.append(
                f"{name} is {path.stat().st_size} bytes, below {MIN_BYTES}: "
                "a placeholder is worse than an honest absence"
            )
    for name in _required_dirs(integration):
        directory = integration.path / name
        if not directory.is_dir() or not any(directory.iterdir()):
            problems.append(f"missing or empty {name}/")

    if "notebooks" in _required_dirs(integration):
        notebooks = list((integration.path / "notebooks").glob("*.ipynb"))
        if (integration.path / "notebooks").is_dir() and not notebooks:
            problems.append("notebooks/ contains no .ipynb: a reproducible notebook is required")

    # The runnable artefact of a visual-editor node is an importable
    # workflow, and it must really be one rather than a prose snippet.
    if _is_editor_node(integration):
        workflows = list((integration.path / "examples").glob("*.json"))
        if not workflows:
            problems.append(
                "examples/ contains no .json workflow: a node a developer drops into an "
                "editor is only reproducible if an importable workflow ships with it"
            )
        problems.extend(_workflow_problems(workflows))
    return problems


def _workflow_problems(workflows: list[Path]) -> list[str]:
    """Each shipped workflow must actually be importable.

    🔴 POURQUOI CE GARDE EXISTE, ET CE QU IL ATTRAPE

    Le controle d avant ne verifiait que la PRESENCE d un `.json`. Un
    workflow dont une connexion nomme un nœud absent passait donc le
    controle et echouait a l IMPORT, chez le developpeur -- le pire endroit
    pour decouvrir un defaut d emballage, parce qu il se lit comme un defaut
    du produit.

    Trois choses sont exigees, et aucune n est cosmetique :

      les clefs de structure      sans `nodes` ni `connections`, l editeur
                                  refuse le fichier
      des noms de nœuds UNIQUES   n8n adresse les connexions par NOM ; deux
                                  nœuds homonymes rendent la cible ambigue
      des connexions RESOLUES     une source ou une cible inconnue est une
                                  arete morte

    ⚠ Ce que ce garde ne verifie PAS : que le workflow produise un resultat
    utile, ni que les types de nœuds existent dans l instance de l auteur --
    cela depend de ce qu il a installe.
    """
    problems: list[str] = []
    for chemin in sorted(workflows):
        nom = f"examples/{chemin.name}"
        try:
            doc = json.loads(chemin.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as err:
            problems.append(f"{nom} is not readable JSON: {err}")
            continue
        if not isinstance(doc, dict):
            problems.append(f"{nom} is not a JSON object, so it is not a workflow")
            continue
        noeuds = doc.get("nodes")
        connexions = doc.get("connections")
        if not isinstance(noeuds, list) or not noeuds:
            problems.append(f"{nom} carries no nodes, so there is nothing to import")
            continue
        if not isinstance(connexions, dict):
            problems.append(f"{nom} carries no connections object")
            continue

        noms: list[str] = []
        for i, n in enumerate(noeuds):
            if not isinstance(n, dict) or not isinstance(n.get("name"), str):
                problems.append(f"{nom}: node #{i} has no name")
                continue
            noms.append(n["name"])
        doublons = sorted({x for x in noms if noms.count(x) > 1})
        if doublons:
            problems.append(
                f"{nom}: duplicate node names {doublons} -- n8n addresses "
                "connections by name, so a duplicate makes the target ambiguous"
            )
        connus = set(noms)
        for source, sorties in connexions.items():
            if source not in connus:
                problems.append(f"{nom}: connection from unknown node {source!r}")
            if not isinstance(sorties, dict):
                continue
            for branches in sorties.values():
                for branche in branches or ():
                    for arete in branche or ():
                        cible = (arete or {}).get("node")
                        if cible not in connus:
                            problems.append(
                                f"{nom}: connection from {source!r} points at "
                                f"unknown node {cible!r}"
                            )
    return problems


def check_package_name(integration: Integration) -> list[str]:
    """The package must be named ``<slug>-neomundi``.

    Not cosmetic: the release workflow builds the PyPI project URL from the
    slug, and a trusted publisher is registered per project name. A package
    named otherwise would publish under a name nobody registered.
    """
    expected = f"{integration.slug}-neomundi"
    actual = integration.package_name

    # 🔴 n8n MANDATES its own prefix: a community node is discovered only if
    # it is named `n8n-nodes-*` or `@scope/n8n-nodes-*`. `n8n-neomundi`
    # would satisfy this library's convention and be uninstallable as a
    # community node -- so the host's rule wins, and the accepted spelling
    # is pinned here rather than left to a per-integration exemption.
    # A Node LIBRARY has no such host rule and keeps `<slug>-neomundi`.
    if _is_editor_node(integration):
        accepted = (
            f"{integration.slug}-nodes-neomundi",
            f"@neomundi/{integration.slug}-nodes-neomundi",
        )
        if actual and actual not in accepted:
            return [
                f"package.name is {actual!r} but a node-runtime integration must be named "
                f"one of {accepted}: the host's discovery rules require its own prefix"
            ]
        return []

    if actual and actual != expected:
        return [
            f"package.name is {actual!r} but the convention is {expected!r}: "
            "the release workflow and the PyPI trusted publisher both derive "
            "from the slug"
        ]
    return []


def check_evidence(integration: Integration) -> list[str]:
    """The invariant: evidence is computed, never taken on trust."""
    problems: list[str] = []
    level = integration.evidence_level
    evidence = integration.data.get("evidence") or {}
    evidence_dir = integration.path / "evidence"

    if level in {"e0", "e1"}:
        # Nothing to verify beyond the test suite, which CI runs anyway.
        return problems

    if not evidence_dir.is_dir():
        return [f"claims evidence level {level} but has no evidence/ directory"]

    proof_rel = evidence.get("proof")
    if not proof_rel:
        return [f"claims {level} but evidence.proof names no file"]

    # A manifest written on Windows carries backslashes, which resolve to
    # nothing on a Linux runner -- so the proof looks missing and the whole
    # E2 claim fails for a reason that has nothing to do with the evidence.
    # Refused explicitly rather than normalised, so the author fixes the
    # manifest once instead of every reader guessing.
    if "\\" in str(proof_rel):
        return [
            f"evidence.proof uses a backslash: {proof_rel!r}. Paths in a manifest "
            "are POSIX; a Windows separator resolves to nothing on CI."
        ]

    proof_path = integration.path / str(proof_rel)
    if not proof_path.is_file():
        return [f"claims {level} but evidence.proof points at a missing file: {proof_rel}"]

    try:
        payload = json.loads(proof_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"evidence.proof is not readable JSON ({type(exc).__name__}): {proof_rel}"]

    records = payload.get("records")
    if not isinstance(records, list) or not records:
        problems.append(f"evidence.proof carries no records: {proof_rel}")
        return problems

    submitted = [r for r in records if isinstance(r, dict) and r.get("submitted")]
    if not submitted:
        problems.append(
            f"claims {level} but evidence.proof reports no submitted observation: {proof_rel}"
        )

    declared = evidence.get("real_observations")
    if isinstance(declared, int) and declared != len(submitted):
        problems.append(
            f"evidence.real_observations says {declared} but the proof contains "
            f"{len(submitted)} submitted observation(s)"
        )

    verified = evidence.get("observations_verified_persisted")
    if isinstance(verified, int):
        readback = payload.get("readback")
        persisted = (
            sum(1 for r in readback if isinstance(r, dict) and r.get("persisted"))
            if isinstance(readback, list)
            else 0
        )
        if verified != persisted:
            problems.append(
                f"evidence.observations_verified_persisted says {verified} but the proof "
                f"shows {persisted} re-read as persisted"
            )

    if level == "e3" and not evidence.get("independent_review"):
        problems.append(
            "claims e3 but names no independent_review: e3 means reproduced by a third "
            "party, and the reference must be citable"
        )

    # A proof must never carry content or key material.
    raw = proof_path.read_text(encoding="utf-8")
    if LIVE_KEY.search(raw):
        problems.append(f"evidence.proof contains something shaped like a live key: {proof_rel}")
    return problems


#: Lines where a document states the integration's evidence level, in either
#: language: the banner, the status-table row, and the LIMITATIONS heading.
#: Lines that merely mention a level ("Reaching E2 needs ...") are not
#: statements about this integration's level and are left alone.
_LEVEL_STATEMENT = re.compile(
    r"evidence level|niveau de preuve|^\|\s*(real execution|exécution réelle)\s*\|",
    re.IGNORECASE,
)
_LEVEL_TOKEN = re.compile(r"\bE([0-3])\b")
_MATURITY_ROW = re.compile(r"^\|\s*(maturity|maturité)\s*\|(?P<cell>[^|]*)\|", re.IGNORECASE)

#: A heading that states a maturity: ``## 10. Alpha maturity``. The table row
#: above was the only form read until 2026-12-08, and ``langchain`` had carried
#: that heading beside ``maturity: beta`` since the library's first commit.
_MATURITY_HEADING = re.compile(r"^#{1,6}\s.*\b(maturity|maturité)\b", re.IGNORECASE)

#: The status-table row that states the offline suite's size, in either
#: language: ``| Offline test suite | 62 tests, ...``. The first integer in the
#: cell is the count. Found the same day: three READMEs disagreed with their
#: own ``evidence.offline_tests`` (59 for 97, 62 for 70, 45 for 46).
_OFFLINE_ROW = re.compile(
    r"^\|\s*(offline test suite|offline tests|suite hors ligne|tests hors ligne)\s*\|"
    r"(?P<cell>[^|]*)\|",
    re.IGNORECASE,
)
_FIRST_INTEGER = re.compile(r"\d+")

#: Spellings accepted for each maturity, English and French.
_MATURITY_WORDS = {
    "experimental": ("experimental", "expérimental", "expérimentale"),
    "alpha": ("alpha",),
    "beta": ("beta", "bêta"),
    "stable": ("stable",),
    "deprecated": ("deprecated", "déprécié", "dépréciée", "obsolète"),
    "archived": ("archived", "archivé", "archivée"),
}


def check_prose_agrees(integration: Integration) -> list[str]:
    """Report where a README states a level or a maturity the manifest does not.

    Written after three integrations reached E2 through a manifest-only
    commit and kept telling readers, in two languages, that no real
    measurement had ever been taken.

    🔴 **Returns warnings, not problems.** Its findings are printed and do
    not affect the exit code -- see this module's docstring for why. Callers
    must keep them out of the blocking list.
    """
    problems: list[str] = []
    level = integration.evidence_level.upper()
    maturity = integration.maturity
    declared_tests = (integration.data.get("evidence") or {}).get("offline_tests")
    offline_tests = declared_tests if isinstance(declared_tests, int) else None

    # The manifest can contradict itself too, and the catalogue renders it:
    # "measurement_version verified: none (E1)" beside four real observations.
    compatibility = integration.data.get("compatibility") or {}
    served = str(compatibility.get("measurement_version_verified", ""))
    if any(f"E{token}" != level for token in _LEVEL_TOKEN.findall(served)):
        problems.append(
            f"compatibility.measurement_version_verified says {served!r} but the "
            f"manifest declares {level}"
        )

    for name in ("README.md", "README_FR.md", "LIMITATIONS.md"):
        path = integration.path / name
        if not path.is_file():
            continue  # the skeleton check reports it
        lines = path.read_text(encoding="utf-8").splitlines()
        for number, line in enumerate(lines, start=1):
            if _LEVEL_STATEMENT.search(line):
                tokens = _LEVEL_TOKEN.findall(line)
                # The level stated is the first one on the line: "E1, not E2"
                # states E1. A heading or banner naming no level is fine.
                if tokens and f"E{tokens[0]}" != level:
                    problems.append(
                        f"{name}:{number} states E{tokens[0]} but the manifest declares "
                        f"{level}: {line.strip()[:90]}"
                    )
            row = _MATURITY_ROW.match(line)
            if row:
                cell = row.group("cell").strip().strip("*").lower()
                accepted = _MATURITY_WORDS.get(maturity, (maturity,))
                if not any(word in cell for word in accepted):
                    problems.append(
                        f"{name}:{number} states maturity {row.group('cell').strip()!r} "
                        f"but the manifest declares {maturity!r}"
                    )
            if _MATURITY_HEADING.match(line):
                # A heading naming no maturity word ("## Maturity") states
                # nothing; one naming another maturity contradicts.
                heading = line.lower()
                accepted = _MATURITY_WORDS.get(maturity, (maturity,))
                stated = [
                    word
                    for words in _MATURITY_WORDS.values()
                    for word in words
                    if re.search(rf"\b{re.escape(word)}\b", heading)
                ]
                if stated and not any(word in accepted for word in stated):
                    problems.append(
                        f"{name}:{number} heading states maturity {stated[0]!r} "
                        f"but the manifest declares {maturity!r}: {line.strip()[:90]}"
                    )
            offline = _OFFLINE_ROW.match(line)
            if offline and offline_tests is not None:
                count = _FIRST_INTEGER.search(offline.group("cell"))
                if count and int(count.group()) != offline_tests:
                    problems.append(
                        f"{name}:{number} states {count.group()} offline tests but "
                        f"evidence.offline_tests declares {offline_tests}"
                    )
    return problems


def _fenced_blocks(markdown: str) -> list[str]:
    """Return the contents of every fenced code block.

    Only code blocks matter here: a reader copies those. Prose that says
    "`pip install x` does not work yet" is the honest disclosure we want to
    encourage, so flagging it would train people to disable this check.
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


def check_install_honesty(integration: Integration) -> list[str]:
    """An unpublished package may not offer a copyable install that fails."""
    problems: list[str] = []
    if integration.is_published:
        return problems
    package = integration.package_name
    if not package:
        return problems
    pattern = re.compile(rf"pip install\s+(?:-[\w-]+\s+)*{re.escape(package)}(?![\w\-/])")
    for name in ("README.md", "README_FR.md"):
        path = integration.path / name
        if not path.is_file():
            continue
        for block in _fenced_blocks(path.read_text(encoding="utf-8")):
            if pattern.search(block):
                problems.append(
                    f"{name} offers a copyable `pip install {package}` but "
                    f"package.published_on is {integration.published_on!r}: it would fail"
                )
                break
    return problems


def check_no_live_key(integration: Integration) -> list[str]:
    problems: list[str] = []
    for path in integration.path.rglob("*"):
        if not path.is_file() or path.suffix not in SCANNED_SUFFIXES:
            continue
        if "__pycache__" in path.parts or ".venv" in path.parts:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:  # pragma: no cover
            continue
        if LIVE_KEY.search(text):
            problems.append(f"live key prefix found in {path.relative_to(integration.path)}")
    return problems


def main() -> int:
    try:
        active, archived = load_all()
    except RegistryError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 1

    if not active and not archived:
        print("REFUSED: the library contains no integration", file=sys.stderr)
        return 1

    failed = False
    warned = 0
    for integration in active + archived:
        problems = list(integration.problems)
        problems += check_skeleton(integration)
        problems += check_package_name(integration)
        problems += check_evidence(integration)
        problems += check_install_honesty(integration)
        problems += check_no_live_key(integration)

        # Deliberately NOT in `problems`: documentation drift is reported,
        # never blocking. Adding it to the list above would make it a gate.
        prose = check_prose_agrees(integration)
        warned += len(prose)

        label = f"{integration.slug} ({integration.maturity}, {integration.evidence_level})"
        if problems:
            failed = True
            print(f"FAIL  {label}")
            for problem in problems:
                print(f"        - {problem}")
        elif prose:
            print(f"warn  {label}")
        else:
            print(f"ok    {label}")
        for warning in prose:
            print(f"        ! {warning}")

    if warned:
        # On stdout, not stderr: a warning is not an error, and a CI step
        # that greps stderr must not treat it as one.
        print(
            f"\nWARNING: {warned} place(s) where the documentation disagrees with "
            "its manifest. This does NOT fail the run -- fix them in their own "
            "commit, at the same time as whatever moved the manifest."
        )

    # ------------------------------------------------------------------
    # 5. Who hands a measurement result back to its host -- REPORTED, never blocking
    # ------------------------------------------------------------------
    #
    # 🔴 Pourquoi ce releve est imprime, et pourquoi il ne bloque PERSONNE.
    #
    # Mesure du 2026-12-02 : AUCUNE des dix integrations ne restituait le
    # signal du serveur a son hote. Le mot `decision` apparait dans plusieurs
    # d'entre elles et designe chaque fois la decision LOCALE de soumettre --
    # jamais `governance.decision`. Un hote apprenait donc QU'on avait mesure,
    # jamais CE QU'on avait mesure.
    #
    # Ne rien restituer est une situation LEGITIME : une integration qui pose
    # un span ou une metrique n'a pas forcement un endroit ou rendre un
    # verdict. Le refuser transformerait une capacite en migration de dix
    # manifestes. Le motif est celui de `PLAFOND_DE_LONGUEUR` dans `launch.py`,
    # audite le meme jour : l'absent n'est pas refuse, il est DECLARE.
    #
    # 🟢 Ce que ce bloc achete : la question « quelle integration peut
    # alimenter une politique cote hote ? » se lit en une ligne, au lieu de se
    # deviner en ouvrant dix paquets.
    porteuses = [i for i in active if i.surfaces_signal]
    muettes = [i for i in active if not i.surfaces_signal]
    print("\nsignal rendu a l'hote -- releve, non bloquant")
    if porteuses:
        for integration in porteuses:
            print(f"    rend    {integration.slug:18s} {', '.join(integration.signals_surfaced)}")
    else:
        print("    rend    (aucune)")
    if muettes:
        print(f"    muettes {len(muettes)}/{len(active)} : {', '.join(i.slug for i in muettes)}")
        print(
            "            -- declare, pas reproche : une integration peut "
            "n'avoir aucun endroit ou rendre un verdict."
        )

    if failed:
        print(
            "\nREFUSED: at least one integration does not keep its own promises.",
            file=sys.stderr,
        )
        return 1

    print(f"\nok: {len(active)} active, {len(archived)} archived, every claim verified")
    if warned:
        print(f"    {warned} documentation warning(s) above, non-blocking.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

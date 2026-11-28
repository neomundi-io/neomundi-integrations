#!/usr/bin/env python3
"""Refuse to publish anything that is not exactly the named, reviewed tag.

Reads RELEASE_SLUG and RELEASE_TAG from the environment, never as
arguments, so neither can be confused with a path.

Tag convention: ``<slug>-v<version>``, so the tag names both which
integration is being released and which version, and the two cannot drift
from the manifest.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tomllib
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import yaml  # noqa: E402

#: Les quatre revendications OIDC que `release.yml` presente a PyPI. Elles
#: sont lues ici pour que le message de prevol ne puisse pas deriver du
#: workflow : si l'une change la-bas, elle doit changer ici.
OIDC = {
    "owner": "neomundi-io",
    "repository": "neomundi-integrations",
    "workflow": "release.yml",
    "environment": "pypi",
}

#: Mis a `1` pour reconnaitre qu'une PREMIERE publication est voulue et que le
#: publisher en attente est enregistre cote PyPI.
AVEU_PREMIERE = "RELEASE_FIRST_PUBLICATION"


def fail(message: str) -> int:
    print(f"REFUSED: {message}", file=sys.stderr)
    return 1


def existe_sur_pypi(projet: str) -> bool | None:
    """Vrai, faux, ou None quand la question n'a pas pu etre posee.

    🔴 None n'est PAS faux. Une panne reseau ne doit pas bloquer une
    publication legitime, et elle ne doit pas non plus passer pour une reponse.
    """
    url = f"https://pypi.org/pypi/{projet}/json"
    try:
        with urllib.request.urlopen(url, timeout=15) as reponse:  # noqa: S310
            json.load(reponse)
        return True
    except urllib.error.HTTPError as erreur:
        if erreur.code == 404:
            return False
        return None
    except (OSError, ValueError):
        return None


def prevol_premiere_publication(projet: str) -> int:
    """🔴 Refuse une PREMIERE publication non reconnue comme telle.

    **Pourquoi ce prevol existe, et ce qu'il a coute.** Le 2026-11-28,
    `adk-neomundi` 0.1.0 a echoue A L'UPLOAD, **apres** une approbation
    humaine de l'environnement, sur::

        400 Non-user identities cannot create new projects. This was probably
        caused by successfully using a pending publisher but specifying the
        project name incorrectly.

    🟢 La cause n'etait ni le nom -- libre sur PyPI -- ni les metadonnees --
    `adk-neomundi`, exactement. C'etait l'absence d'un **publisher en attente**
    cote PyPI : une identite de confiance **ne peut pas creer un projet neuf**.

    ⚠ L'en-tete de `release.yml` le disait deja : *« to register once per
    package »*. 🔴 **Mais rien ne le verifiait**, donc la premiere publication
    d'un paquet neuf echouait toujours -- et elle echouait **au pire moment**,
    apres avoir fait cliquer un humain.

    🟢 Ce prevol tourne dans le job `build`, **avant** le job `publish` et donc
    **avant** l'approbation. Il transforme un 400 opaque en la liste des cinq
    valeurs a enregistrer, nom du projet compris.
    """
    etat = existe_sur_pypi(projet)
    if etat is True:
        print(f"ok: {projet} already exists on PyPI; its publisher is in place")
        return 0
    if etat is None:
        # 🔴 UNCHECKED, et surtout pas "absent".
        print(
            f"UNCHECKED: could not ask PyPI whether {projet} exists. "
            "Not treated as absent: a network failure is not an answer."
        )
        return 0
    aveu = os.environ.get(AVEU_PREMIERE, "").strip()
    if aveu == "1":
        print(
            f"ok: {projet} is NOT yet on PyPI, and {AVEU_PREMIERE}=1 "
            "acknowledges a first publication"
        )
        return 0
    if aveu:
        # 🔴 Un aveu mal orthographie ne doit PAS se taire. C'est exactement le
        # defaut que nous avons signale en amont chez Google ADK
        # (google/adk-python#8432) : une valeur non reconnue y est ecartee EN
        # SILENCE. Refuser est sans danger ; refuser sans dire pourquoi
        # laisserait chercher du cote de PyPI un probleme qui est dans la
        # commande.
        return fail(
            f"{AVEU_PREMIERE}={aveu!r} is not a recognised value; only the exact "
            'string "1" acknowledges a first publication. '
            f"{projet} is not on PyPI, so the release is refused rather than "
            "silently treated as unacknowledged."
        )

    lignes = [
        f"{projet} does not exist on PyPI yet, so this is its FIRST",
        "publication -- and a Trusted Publisher is a non-user identity, which",
        "cannot create a new project. PyPI will answer 400 at upload time,",
        "AFTER a human has approved the environment.",
        "",
        "Register a PENDING publisher on PyPI first, with EXACTLY these values:",
        "",
        f"    PyPI project name   {projet}",
    ]
    lignes += [f"    {cle:<20}{valeur}" for cle, valeur in OIDC.items()]
    lignes += [
        "",
        "    https://pypi.org/manage/account/publishing/",
        "",
        "Then re-run this release. Once the project exists, its publisher is",
        "permanent and this preflight passes on its own.",
        "",
        f"If the pending publisher IS already registered, set {AVEU_PREMIERE}=1",
        "to say so -- this preflight cannot see pending publishers, PyPI does",
        "not expose them.",
    ]
    return fail("\n".join(lignes))


def le_manifeste_ne_doit_pas_se_dire_deja_publie(manifest: dict, projet: str) -> int:
    """🔴 Refuse un instantané qui pretend etre deja publie alors qu'il ne l'est pas.

    **Ce que cela a deja coute.** Une session a ecrit `published_on: pypi` et une
    `pypi_url` dans le manifeste d'`adk-neomundi` **avant** la publication. La
    publication a ensuite echoue, et `main` a donc annonce `pip install
    adk-neomundi` pour un paquet qui repondait **404**. Corrige sur `main` par
    la PR #45 -- mais 🔴 **le tag `adk-v0.1.0` porte toujours l'affirmation
    fausse**, et c'est lui que `release.yml` extrait.

    ⚠ `check_conformance.py` ne peut pas attraper cela : il verifie la coherence
    **interne** du manifeste, et un manifeste peut etre parfaitement coherent
    tout en mentant sur PyPI.

    🟢 La regle que ce controle tient : **ces champs decrivent ce qui EST SERVI
    PAR PyPI, pas ce qui va l'etre.** Elle etait deja ecrite en commentaire dans
    le manifeste ; elle a desormais un mecanisme.

    ⚠ Ce controle interroge PyPI une seconde fois, apres le prevol. C'est
    delibere : les deux restent independamment testables, et le cout est une
    requete sur un JSON statique.
    """
    paquet = manifest.get("package") or {}
    annonce = str(paquet.get("published_on", "")).strip().lower()
    if annonce != "pypi":
        return 0

    etat = existe_sur_pypi(projet)
    if etat is not False:
        # True -> l'annonce est vraie. None -> on ne sait pas, et une question
        # sans reponse n'est pas une reponse.
        if etat is None:
            print(
                f"UNCHECKED: could not ask PyPI whether {projet} is really served. "
                "The manifest's claim is left standing rather than guessed at."
            )
        return 0

    lignes = [
        f"INTEGRATION.yaml declares published_on: pypi for {projet},",
        "but PyPI answers 404 -- the source about to be published asserts that",
        "it is ALREADY published, which is false.",
        "",
        "These fields describe what PyPI SERVES, never what it is about to",
        "serve. They are updated AFTER a publication, never before.",
        "",
        f"If this is a tag cut before that rule was enforced, re-create {os.environ.get('RELEASE_TAG', '<tag>')}",
        "on a commit whose manifest tells the truth.",
    ]
    return fail("\n".join(lignes))


def main() -> int:
    slug = os.environ.get("RELEASE_SLUG", "").strip()
    tag = os.environ.get("RELEASE_TAG", "").strip()
    if not slug or not tag:
        return fail("RELEASE_SLUG and RELEASE_TAG must both be set")

    directory = Path("integrations") / slug
    if not directory.is_dir():
        return fail(f"no such integration: {slug}")

    prefix = f"{slug}-v"
    if not tag.startswith(prefix):
        return fail(f"tag {tag!r} does not start with {prefix!r}")
    version = tag[len(prefix) :]

    config = tomllib.loads((directory / "pyproject.toml").read_text(encoding="utf-8"))
    project = config["project"]
    if project["version"] != version:
        return fail(
            f"tag {tag!r} implies version {version!r}, "
            f"but pyproject declares {project['version']!r}"
        )

    manifest = yaml.safe_load((directory / "INTEGRATION.yaml").read_text(encoding="utf-8")) or {}
    declared = str((manifest.get("package") or {}).get("version", ""))
    if declared != version:
        return fail(
            f"INTEGRATION.yaml declares version {declared!r}, not {version!r}: "
            "the manifest and the package must agree before publication"
        )

    # An explicit, removable block, so publication is never a side effect
    # of merging something.
    if "Private :: Do Not Upload" in project.get("classifiers", []):
        return fail(
            "publication is intentionally blocked by the 'Private :: Do Not Upload' "
            "classifier; remove it only in a separate, approved activation commit"
        )

    # 🔴 Le prevol passe AVANT la verification du tag : une premiere
    # publication non enregistree echouera de toute facon, et le dire tot coute
    # moins qu'un 400 apres une approbation humaine.
    souci = prevol_premiere_publication(project["name"])
    if souci:
        return souci

    # 🔴 Et l'inverse du prevol : le manifeste ne doit pas se dire deja publie
    # quand PyPI dit 404. Le prevol regarde ce qui MANQUE sur PyPI, celui-ci
    # regarde ce que la source PRETEND.
    souci = le_manifeste_ne_doit_pas_se_dire_deja_publie(manifest, project["name"])
    if souci:
        return souci

    head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    try:
        at_tag = subprocess.check_output(["git", "rev-list", "-n", "1", tag], text=True).strip()
    except subprocess.CalledProcessError:
        return fail(f"tag {tag!r} does not exist")
    if head != at_tag:
        return fail(f"HEAD {head[:12]} is not the commit tagged {tag!r} ({at_tag[:12]})")

    print(f"ok: {project['name']} {version} at {tag} ({head[:12]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

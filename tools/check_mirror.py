#!/usr/bin/env python3
"""Refuse a mirror that has drifted from its canonical repository.

An integration may declare, in its ``INTEGRATION.yaml``, that this directory
is a **mirror** of another repository which is the canonical source:

    mirror_of:
      depot: neomundi-io/n8n-nodes-neomundi
      translation: core/ -> src/core/
      fichiers_compares: [core/action.ts, ...]
      non_porte: [test/layout.test.ts]

This tool then checks two things, and both were defects measured on
2026-12-28 before it existed:

1. 🔴 **The declared version is the one the index actually serves.** The
   catalogue declared ``0.1.0`` while npm served ``0.1.1`` as ``latest``. A
   reader installed one version and read the entry for another. No existing
   control covered this: ``check_pypi_consistency.py`` checks whether the
   *prose* denies its own publication, which is a different question.

2. 🔴 **Every file named in ``fichiers_compares`` is byte-identical to its
   canonical counterpart**, after the single declared path translation. The
   eight core modules were identical when this was written; nothing watched
   them, so nothing would have said when they stopped being.

⚠ **What this tool deliberately does NOT do.** It does not compare the whole
tree. The layout difference between the two repositories is *deliberate* --
the canonical one carries ``core/`` at its root, the mirror carries
``src/core/`` -- so tests, ``tsconfig`` and ``package.json`` legitimately
differ in their paths and metadata. Comparing them wholesale would produce a
permanently red control, which is the fastest way to teach everyone to ignore
it. The author names what must match; the tool holds exactly that.

🔴 **A declared-but-unreachable canonical file is a FAILURE, not a skip.** A
control that goes quiet when the network answers badly would report green on
the day the mirror is most likely to be wrong.

    python tools/check_mirror.py                 # every integration
    python tools/check_mirror.py integrations/n8n
    python tools/check_mirror.py --offline       # skip the network, version only
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import registry  # noqa: E402

RAW = "https://raw.githubusercontent.com/{depot}/main/{chemin}"
NPM = "https://registry.npmjs.org/{paquet}"
PYPI = "https://pypi.org/pypi/{paquet}/json"
TIMEOUT = 30


#: Reprises sur la lecture du canonique. 🔴 Ce ne sont PAS des reprises de
#: complaisance : un injoignable reste un refus apres la derniere. Elles
#: existent parce que raw.githubusercontent.com a refuse DEUX fois en vingt
#: minutes le 2026-12-28, sur des fichiers differents a chaque fois, sans la
#: moindre derive -- et une barriere qui refuse souvent pour une raison
#: etrangere a ce qu'elle garde finit par etre ignoree quand elle a raison.
REPRISES = 3
ATTENTE_REPRISE = 2.0


def _lire(url: str) -> bytes:
    requete = urllib.request.Request(url, headers={"User-Agent": "neomundi-check-mirror"})
    derniere: Exception | None = None
    for essai in range(REPRISES):
        try:
            with urllib.request.urlopen(requete, timeout=TIMEOUT) as reponse:  # noqa: S310
                return reponse.read()
        except (urllib.error.URLError, OSError) as exc:
            derniere = exc
            if essai + 1 < REPRISES:
                time.sleep(ATTENTE_REPRISE * (essai + 1))
    raise derniere


def version_servie(integration: registry.Integration) -> tuple[str | None, str | None]:
    """The version the index serves as ``latest``, or a reason it is unknown."""
    paquet = integration.package_name
    if not paquet:
        return None, "no package name"
    if integration.published_on == "npm":
        try:
            corps = json.loads(_lire(NPM.format(paquet=paquet)))
        except (urllib.error.URLError, OSError, ValueError) as exc:
            return None, f"npm unreachable: {type(exc).__name__}"
        return (corps.get("dist-tags") or {}).get("latest"), None
    if integration.published_on == "pypi":
        try:
            corps = json.loads(_lire(PYPI.format(paquet=paquet)))
        except (urllib.error.URLError, OSError, ValueError) as exc:
            return None, f"pypi unreachable: {type(exc).__name__}"
        return (corps.get("info") or {}).get("version"), None
    return None, f"published_on is {integration.published_on!r}"


def traduire(chemin: str, translation: str) -> str:
    """Apply the declared path translation, left to right.

    The translation is written as ``a/ -> b/, c/ -> d/`` because a human has
    to read it in the manifest and recognise it as the layout difference it
    describes.
    """
    for regle in translation.split(","):
        if "->" not in regle:
            continue
        avant, apres = (part.strip() for part in regle.split("->", 1))
        if avant and chemin.startswith(avant):
            return apres + chemin[len(avant) :]
    return chemin


def controler(integration: registry.Integration, *, hors_ligne: bool) -> list[str]:
    miroir = integration.data.get("mirror_of")
    problemes: list[str] = []
    if not isinstance(miroir, dict):
        return problemes

    depot = miroir.get("depot")
    if not depot:
        return ["mirror_of declares no `depot`"]

    # --- 1. la version declaree est-elle celle que l index sert ? ----------
    declaree = (integration.data.get("package") or {}).get("version")
    if hors_ligne:
        problemes.append(f"⚠ --offline: served version of {integration.package_name} not checked")
    else:
        servie, motif = version_servie(integration)
        if servie is None:
            problemes.append(f"cannot read the served version ({motif})")
        elif str(servie) != str(declaree):
            problemes.append(
                f"the manifest declares version {declaree!r} but "
                f"{integration.published_on} serves {servie!r} as latest: a reader "
                f"installs one and reads the entry for the other"
            )

    if hors_ligne:
        return problemes

    # --- 2. chaque fichier nomme est-il identique a son canonique ? -------
    translation = str(miroir.get("translation") or "")
    fichiers = miroir.get("fichiers_compares") or []
    if not fichiers:
        problemes.append("mirror_of names no `fichiers_compares`: nothing is watched")
    for chemin in fichiers:
        local = integration.path / traduire(str(chemin), translation)
        if not local.is_file():
            problemes.append(f"{chemin}: declared compared, absent from the mirror ({local})")
            continue
        url = RAW.format(depot=depot, chemin=chemin)
        try:
            amont = _lire(url)
        except (urllib.error.URLError, OSError) as exc:
            # 🔴 Un canonique injoignable est un ECHEC. Se taire ici rendrait
            # le controle vert le jour ou il compte le plus.
            problemes.append(f"{chemin}: canonical unreachable ({type(exc).__name__}) at {url}")
            continue
        if amont.replace(b"\r\n", b"\n") != local.read_bytes().replace(b"\r\n", b"\n"):
            problemes.append(
                f"{chemin}: DIVERGED from {depot} (compared after the declared translation, "
                "and after normalising line endings)"
            )
    return problemes


def main() -> int:
    arguments = [a for a in sys.argv[1:] if a != "--offline"]
    hors_ligne = "--offline" in sys.argv[1:]

    active, _ = registry.load_all()
    if arguments:
        voulus = {Path(a).name for a in arguments}
        active = [i for i in active if i.slug in voulus or i.path.name in voulus]
        if not active:
            print(f"no integration matches {arguments}", file=sys.stderr)
            return 2

    refuse = False
    derives = False
    injoignables = False
    declares = 0
    for integration in sorted(active, key=lambda i: i.slug):
        if not isinstance(integration.data.get("mirror_of"), dict):
            continue
        declares += 1
        problemes = controler(integration, hors_ligne=hors_ligne)
        durs = [p for p in problemes if not p.startswith("⚠")]
        etat = "FAIL" if durs else "ok  "
        print(f"{etat}  {integration.slug} -> {integration.data['mirror_of']['depot']}")
        for probleme in problemes:
            print(f"        - {probleme}")
        refuse |= bool(durs)
        # 🔴 Un injoignable n'est PAS une derive. Les deux refusent -- on ne
        # peut pas prouver l'absence de derive sans lire le canonique --, mais
        # les confondre envoie chercher une derive qui n'existe pas, et apprend
        # a tenir le refus pour « juste du reseau ». Mesure le 2026-12-28 :
        # quatre fichiers en HTTPError ont ete annonces comme une derive.
        injoignables |= any("unreachable" in p for p in durs)
        derives |= any("unreachable" not in p for p in durs)

    if declares == 0:
        print("no integration declares `mirror_of`: nothing to compare")
        return 0
    if refuse:
        if derives and injoignables:
            cause = (
                "a mirror has drifted from its canonical repository, "
                "and another canonical file could not be read"
            )
        elif derives:
            cause = "a mirror has drifted from its canonical repository"
        else:
            cause = (
                "a canonical file could not be read, so NO drift is "
                "proven either way -- re-run; if it persists, the "
                "canonical repository or its path is wrong"
            )
        print(f"\nREFUSED: {cause}.")
        return 1
    print(f"\nok: {declares} mirror(s) match their canonical repository.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

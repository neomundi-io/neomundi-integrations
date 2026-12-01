#!/usr/bin/env python3
"""Le guide canonique ne peut pas devenir faux en silence.

`GETTING_STARTED.md` est la **source de verite unique** du parcours
developpeur, et il cite des versions EXACTES. Une version citee derive le jour
ou l index bouge -- et c est exactement le defaut que ce chantier paie en
boucle : une page qui etait vraie la semaine derniere.

## Ce que ce controle compare, et a quoi

| ce qui est cite dans le guide | l autorite |
|---|---|
| `neomundi` **2.2.0** | ce que **l index** sert |
| `litellm-neomundi` **0.1.1**, `litellm` **1.111.1** | l index, et le plancher du depot |
| `neomundi-evidence-verify` **0.4.2** | l index |
| les paquets presentes comme **publies** | l index : `404` = non publie |
| les paquets presentes comme **NON publies** | l index : present = la ligne est fausse |

## 🔴 Ses deux refus

1. **il ne corrige rien.** Un controle qui reecrit la page cache le fait qu elle
   avait derive. Il signale, nomme, et rend 1 ;
2. **il ne lit aucun decompte de telechargement**, et n en fait pas une adoption.

## ⚠ Ce qu il NE peut pas voir

🔴 **La justesse de la prose.** Il verifie des **chiffres** et des **presences**.
Qu une commande marche encore, seule son EXECUTION le dit -- c est le role de
`missions/h4-.../qualifier_chaine.py` dans le depot DevRel, pas celui-ci.

Usage ::

    python tools/check_getting_started.py            # rend 1 si une version a derive
    python tools/check_getting_started.py --hors-ligne  # saute l index
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

# 🔴 UN CONTROLE QUI S ECROULE SUR L ENCODAGE NE PROTEGE RIEN.
# Mesure du 2026-12-01 : lance sous Git Bash sur le poste du proprietaire, cet
# outil est mort en `UnicodeEncodeError: charmap can t encode 🟢` au
# moment d IMPRIMER son verdict -- apres avoir compare toutes les versions.
# ⚠ Et le `rc` observe etait 0, parce qu il venait du `tail` du tube.
# C est le controle qui doit etre vert le jour d une publication : son echec ne
# doit JAMAIS ressembler a un succes. Troisieme occurrence de cette classe de
# defaut le meme jour, sur trois garde-fous differents.
if hasattr(sys.stdout, "reconfigure"):  # pragma: no cover - depend du terminal
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
import urllib.error
import urllib.request

GUIDE = "GETTING_STARTED.md"

#: Les versions que le guide cite, et le paquet dont elles parlent.
#:
#: 🔴 La cle est le NOM DE DISTRIBUTION, parce que c est lui que l index
#: connait. Le guide peut changer sa mise en forme ; il ne peut pas changer le
#: nom du paquet sans que cela se voie.
VERSIONS_CITEES = {
    "neomundi": r"\|\s*`neomundi`\s*\|\s*\*\*([0-9.]+)\*\*",
    "litellm-neomundi": r"`litellm-neomundi`\s*·\s*`litellm`\s*\|\s*\*\*([0-9.]+)\*\*",
    "litellm": r"`litellm-neomundi`\s*·\s*`litellm`\s*\|\s*\*\*[0-9.]+\*\*\s*·\s*\*\*([0-9.]+)\*\*",
    "neomundi-evidence-verify": r"`neomundi-evidence-verify`\s*\|\s*\*\*([0-9.]+)\*\*",
}

#: Les paquets que le guide presente comme PUBLIES, dans son tableau du §1.
PUBLIES_ATTENDUS = (
    "langchain-neomundi",
    "litellm-neomundi",
    "otel-neomundi",
    "openai-agents-neomundi",
    "langfuse-neomundi",
    "agent-framework-neomundi",
    "mlflow-neomundi",
    "adk-neomundi",
)

#: Et celui qu il presente comme NON publie. 🔴 Si l index le sert, la ligne du
#: guide est fausse dans l autre sens -- un paquet disponible presente comme
#: absent, ce qui a deja coute deux jours a `adk` le 2026-11-30.
NON_PUBLIE_ATTENDU = "crewai-neomundi"


def servie(dist: str) -> str | None:
    """La version que l index sert, ou None si le paquet n y est pas."""
    req = urllib.request.Request(
        f"https://pypi.org/pypi/{dist}/json", headers={"User-Agent": "neomundi-doc-check"}
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return json.load(r)["info"]["version"]
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    except Exception as e:  # noqa: BLE001
        # 🔴 `from e` : une panne de lecture de l index n est pas une divergence
        # du guide, et la chaine d exception doit le dire. Un index illisible ne
        # permet de conclure RIEN -- c est la lecon du 403 de Cloudflare.
        raise SystemExit(
            f"REFUS : l index est illisible ({type(e).__name__}) -- ne rien conclure"
        ) from e


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hors-ligne", action="store_true", help="n interroge pas l index")
    a = ap.parse_args(argv)

    racine = pathlib.Path(__file__).resolve().parent.parent
    page = racine / GUIDE
    if not page.exists():
        print(f"REFUS : {GUIDE} est absent de {racine}", file=sys.stderr)
        return 2
    texte = page.read_text(encoding="utf-8")

    ecarts: list[str] = []

    # 1. les versions citees existent-elles dans la page ?
    citees: dict[str, str] = {}
    for dist, motif in VERSIONS_CITEES.items():
        m = re.search(motif, texte)
        if m is None:
            ecarts.append(f"{dist}: la page ne cite plus de version lisible par ce controle")
            continue
        citees[dist] = m.group(1)
        print(f"  {dist:28s} cite {m.group(1)}")

    if a.hors_ligne:
        print("\n(index non interroge : --hors-ligne)")
        return 1 if ecarts else 0

    # 2. la version citee est-elle celle que l index sert ?
    print()
    for dist, version in citees.items():
        reelle = servie(dist)
        etat = "ok" if reelle == version else "🔴 DERIVE"
        print(f"  {dist:28s} guide {version:10s} index {str(reelle):10s} {etat}")
        if reelle != version:
            ecarts.append(f"{dist}: le guide cite {version}, l index sert {reelle}")

    # 3. les presences et les absences annoncees
    print()
    for dist in PUBLIES_ATTENDUS:
        if servie(dist) is None:
            ecarts.append(f"{dist}: presente comme PUBLIE, absent de l index")
            print(f"  {dist:28s} 🔴 annonce publie, ABSENT de l index")
    if servie(NON_PUBLIE_ATTENDU) is not None:
        ecarts.append(f"{NON_PUBLIE_ATTENDU}: presente comme NON publie, et l index le SERT")
        print(f"  {NON_PUBLIE_ATTENDU:28s} 🔴 annonce NON publie, et l index le SERT")

    print("\n" + "=" * 68)
    if ecarts:
        print(f"  🔴 {len(ecarts)} DIVERGENCE(S) ENTRE LE GUIDE ET L INDEX")
        for e in ecarts:
            print(f"    - {e}")
        print("  🔴 Corriger la PAGE, et re-qualifier les commandes concernees.")
        print("  ⚠ Ce controle ne corrige rien : une page qui derive doit se voir.")
        return 1
    print("  🟢 le guide et l index concordent sur tout ce qui est verifiable ici")
    print("  ⚠ et cela ne dit RIEN de la justesse de sa prose : seule l execution le dit")
    return 0


if __name__ == "__main__":
    sys.exit(main())

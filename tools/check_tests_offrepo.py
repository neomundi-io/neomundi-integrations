#!/usr/bin/env python3
"""Quels tests lisent le DEPOT, et echoueraient donc contre une roue installee ?

🔴 **LE DEFAUT QUE CET OUTIL MESURE**

Apres la publication d'`adk-neomundi` 0.1.0, la suite a ete executee contre la
**roue telechargee** depuis PyPI, hors du depot. Resultat : **22 passed,
1 failed** --

    FileNotFoundError: ...\\venv\\Lib\\pyproject.toml

Un test lisait `SOURCE.parents[1] / "pyproject.toml"`, un fichier **du depot**.
🔴 **Donc la verification qui compte apres une publication -- installer la roue
et executer la suite contre elle -- etait impossible a mener EN ENTIER.**

## Comment cet outil decide, et pourquoi c'est STATIQUE

Il lit l'**AST** de chaque module de test et cherche un chemin construit a
partir du **paquet installe** puis remonte hors de lui :

| forme detectee | pourquoi elle echoue hors du depot |
|---|---|
| `Path(<pkg>.__file__).parent` + `.parents[N]` | remonte au-dessus de `site-packages` |
| `Path(__file__).resolve().parents[N]` avec `N >= 1` | remonte hors du dossier de tests |
| suivi d'un `read_text` / `read_bytes` / `exists` / `is_file` | 🔴 **c'est l'acces qui leve**, pas le calcul du chemin |

⚠ **Pourquoi ne pas simplement executer les huit suites ?** Parce qu'il faudrait
huit environnements et huit installations de cadres hotes, et que le resultat
serait le meme pour une question dont la reponse est **dans le code**. 🔴 **Mais
c'est un choix, et il a un prix** : une analyse statique peut se tromper dans
les deux sens, et la seule mesure **par execution** dont nous disposons est
celle d'`adk`.

🟢 **La methode est donc VALIDEE contre ce cas connu** : `--valider` verifie que
l'outil aurait signale le test d'`adk` **avant** sa correction, et qu'il ne le
signale **plus** apres. Sans cela, ce serait une opinion outillee.
"""

from __future__ import annotations

import argparse
import ast
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]

#: Les appels qui **touchent le disque**. Un chemin calcule mais jamais ouvert
#: ne fait echouer personne.
ACCES = ("read_text", "read_bytes", "open", "exists", "is_file", "is_dir", "iterdir", "glob")


class _Visiteur(ast.NodeVisitor):
    """Repere les remontees de chemin, et les acces qui les suivent."""

    def __init__(self) -> None:
        self.remontees: list[int] = []  # lignes ou un `parents[N]` apparait
        self.acces: list[int] = []  # lignes ou un acces disque apparait
        self.depuis_module: list[int] = []  # lignes ou un `__file__` est la base

    def visit_Subscript(self, noeud: ast.Subscript) -> None:  # noqa: N802
        valeur = noeud.value
        if isinstance(valeur, ast.Attribute) and valeur.attr == "parents":
            self.remontees.append(noeud.lineno)
        self.generic_visit(noeud)

    def visit_Attribute(self, noeud: ast.Attribute) -> None:  # noqa: N802
        if noeud.attr == "__file__":
            self.depuis_module.append(noeud.lineno)
        if noeud.attr in ACCES:
            self.acces.append(noeud.lineno)
        self.generic_visit(noeud)

    def visit_Name(self, noeud: ast.Name) -> None:  # noqa: N802
        if noeud.id == "__file__":
            self.depuis_module.append(noeud.lineno)
        self.generic_visit(noeud)


def analyser(chemin: Path) -> dict:
    """Ce que ce module de test fait du systeme de fichiers."""
    try:
        arbre = ast.parse(chemin.read_text(encoding="utf-8"))
    except (SyntaxError, OSError) as souci:
        return {"fichier": chemin, "lu": False, "detail": str(souci)[:80]}
    v = _Visiteur()
    v.visit(arbre)
    # 🔴 Le signal : une remontee ET un acces disque dans le meme module.
    # ⚠ Pas forcement sur la meme ligne -- le chemin est souvent une constante
    # de module, et l'acces a lieu dans un test.
    motif = bool(v.remontees) and bool(v.acces)

    # 🟢 Et le motif PROTEGE n'est pas le motif NU.
    #
    # 🔴 Defaut de cet outil, trouve en corrigeant les modules qu'il signalait :
    # il voyait le motif, **pas le garde-fou**. Les quatre modules restaient
    # signales apres correction, ce qui aurait rendu l'outil inutile a la
    # deuxieme passe.
    #
    # ⚠ La detection est GROSSIERE a dessein : un `skipif` dont la raison parle
    # du depot. Elle ne verifie pas que le garde soit JUSTE -- seule une
    # execution le ferait, et c'est dit en sortie.
    texte = chemin.read_text(encoding="utf-8")
    protege = "skipif" in texte and any(
        mot in texte for mot in ("DANS_LE_DEPOT", "DEPOT", "roue installee", "source tree")
    )
    return {
        "fichier": chemin,
        "lu": True,
        "remontees": sorted(set(v.remontees)),
        "acces": len(set(v.acces)),
        "base_module": bool(v.depuis_module),
        "protege": motif and protege,
        "suspect": motif and not protege,
    }


def par_integration() -> dict[str, list[dict]]:
    resultats: dict[str, list[dict]] = {}
    for dossier in sorted((RACINE / "integrations").glob("*/tests")):
        slug = dossier.parent.name
        resultats[slug] = [analyser(f) for f in sorted(dossier.rglob("test_*.py"))]
    return resultats


def valider() -> int:
    """🟢 La methode doit attraper le cas MESURE, et seulement lui.

    Le test d'`adk` lisait `SOURCE.parents[1] / "pyproject.toml"` ; il lit
    desormais `importlib.metadata`. L'outil ne doit donc **plus** signaler
    `adk`, et il **doit** signaler une forme equivalente.
    """
    avant = ast.parse(
        "from pathlib import Path\n"
        "import pkg\n"
        "SOURCE = Path(pkg.__file__).parent\n"
        "def test_x():\n"
        "    assert (SOURCE.parents[1] / 'pyproject.toml').read_text()\n"
    )
    v = _Visiteur()
    v.visit(avant)
    attrape_avant = bool(v.remontees) and bool(v.acces)

    apres = ast.parse(
        "from importlib.metadata import requires\ndef test_x():\n    assert requires('pkg')\n"
    )
    w = _Visiteur()
    w.visit(apres)
    attrape_apres = bool(w.remontees) and bool(w.acces)

    lignes = [
        f"  forme AVANT correction signalee : {attrape_avant}  (attendu True)",
        f"  forme APRES correction signalee : {attrape_apres}  (attendu False)",
    ]
    for texte_ligne in lignes:
        sys.stdout.write(texte_ligne + "\n")
    ok = attrape_avant and not attrape_apres
    sys.stdout.write("  METHODE VALIDEE\n" if ok else "  METHODE NON VALIDEE -- ne pas s'y fier\n")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument(
        "--valider",
        action="store_true",
        help="verifie la methode contre le cas adk, mesure par execution",
    )
    args = a.parse_args(argv)

    def dire(ligne: str = "") -> None:
        sys.stdout.write(ligne.encode("ascii", "replace").decode("ascii") + "\n")

    if args.valider:
        dire("=" * 74)
        dire("  VALIDATION DE LA METHODE contre le cas adk")
        dire("=" * 74)
        return valider()

    dire("=" * 74)
    dire("  TESTS QUI LISENT LE DEPOT -- analyse statique de l'AST")
    dire("=" * 74)
    resultats = par_integration()
    total_suspects = 0
    total_proteges = 0
    for slug, fichiers in resultats.items():
        suspects = [f for f in fichiers if f.get("suspect")]
        proteges = [f for f in fichiers if f.get("protege")]
        total_suspects += len(suspects)
        total_proteges += len(proteges)
        marque = "[!]" if suspects else "[ok]"
        dire(
            f"  {marque} {slug:18} {len(suspects)} nu(s), {len(proteges)} protege(s) "
            f"sur {len(fichiers)} module(s)"
        )
        for f in suspects:
            dire(
                f"        NU       {f['fichier'].name:30} parents[] lignes {f['remontees']}, "
                f"{f['acces']} acces"
            )
        for f in proteges:
            dire(f"        protege  {f['fichier'].name:30} desactive hors du depot")
    dire("")
    dire("=" * 74)
    dire(f"  {total_suspects} module(s) NU(S) -- ils echoueraient hors du depot.")
    dire(f"  {total_proteges} module(s) proteges -- ils se desactivent proprement.")
    dire("  ⚠ « protege » n'est pas « juste » : seule une execution le dirait.")
    dire("  🔴 ANALYSE STATIQUE : elle peut se tromper dans les deux sens.")
    dire("     La seule mesure PAR EXECUTION dont nous disposons est celle d'adk.")
    dire("     Lancer --valider pour verifier la methode contre ce cas.")
    dire("=" * 74)
    # 🟢 Signaler n'est pas echouer.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

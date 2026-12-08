#!/usr/bin/env python3
"""Les deux formes de prose que le controle ne lisait pas avant le 2026-12-08.

**Pourquoi cette suite existe.** ``check_prose_agrees`` ne lisait la maturite
que dans une ligne de tableau ``| Maturity | ... |``. ``langchain`` portait
``## 10. Alpha maturity`` a cote de ``maturity: beta`` depuis le premier
commit de la bibliotheque, et trois README annoncaient un compte de tests
hors ligne different de leur propre ``evidence.offline_tests`` (59 pour 97,
62 pour 70, 45 pour 46). Le controle etait vert sur les trois.

On teste ce que le controle **rend** -- la liste d'avertissements -- et
jamais son etat interne.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

ICI = Path(__file__).resolve().parent


def _charger():
    """Importer `check_conformance.py`, qui est un script et non un module installe."""
    spec = importlib.util.spec_from_file_location(
        "check_conformance_sous_test", ICI / "check_conformance.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


cc = _charger()


def _integration(tmp_path: Path, *, limitations: str = "", readme: str = "",
                 offline_tests: object = 70):
    from registry import Integration

    (tmp_path / "README.md").write_text(readme, encoding="utf-8")
    (tmp_path / "LIMITATIONS.md").write_text(limitations, encoding="utf-8")
    data = {"maturity": "beta", "evidence": {"level": "e2", "offline_tests": offline_tests}}
    return Integration(slug="demo", path=tmp_path, data=data)


def test_un_titre_qui_annonce_une_autre_maturite_est_signale(tmp_path):
    avertis = cc.check_prose_agrees(
        _integration(tmp_path, limitations="## 10. Alpha maturity\n\ntexte\n"))
    assert len(avertis) == 1
    assert "LIMITATIONS.md:1" in avertis[0] and "'alpha'" in avertis[0]


def test_un_titre_qui_annonce_la_bonne_maturite_ou_aucune_passe(tmp_path):
    texte = "## 10. Beta maturity\n\n## Maturity\n\n## 5. Attribute names are not stable\n"
    assert cc.check_prose_agrees(_integration(tmp_path, limitations=texte)) == []


def test_un_compte_de_tests_different_du_manifeste_est_signale(tmp_path):
    readme = "| Offline test suite | 62 tests, green on Python 3.12 |\n"
    avertis = cc.check_prose_agrees(_integration(tmp_path, readme=readme))
    assert avertis == [
        "README.md:1 states 62 offline tests but evidence.offline_tests declares 70"
    ]


def test_le_compte_francais_est_lu_aussi(tmp_path):
    readme = "| Suite hors ligne | **59 tests**, verts |\n"
    assert len(cc.check_prose_agrees(_integration(tmp_path, readme=readme))) == 1


def test_un_compte_egal_au_manifeste_passe(tmp_path):
    readme = "| Offline test suite | 70 tests, green on Python 3.11-3.13 |\n"
    assert cc.check_prose_agrees(_integration(tmp_path, readme=readme)) == []


def test_sans_compte_declare_rien_n_est_compare(tmp_path):
    """Un manifeste sans ``offline_tests`` entier ne peut pas contredire un README."""
    readme = "| Offline test suite | 62 tests |\n"
    for valeur in (None, "beaucoup"):
        assert cc.check_prose_agrees(
            _integration(tmp_path, readme=readme, offline_tests=valeur)) == []

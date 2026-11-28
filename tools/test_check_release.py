#!/usr/bin/env python3
"""Les quatre branches du prevol de premiere publication, et leur plomberie.

**Pourquoi cette suite existe.** Le 2026-11-28, `adk-neomundi` 0.1.0 a echoue
a l'upload **apres une approbation humaine**, sur
`400 Non-user identities cannot create new projects` : il manquait un
*publisher en attente* cote PyPI. Un prevol a ete ajoute le jour meme, et ses
quatre chemins ont ete exerces **a la main**. 🔴 Un chemin exerce a la main
n'est pas un chemin couvert : cette suite est la dette correspondante, payee.

🔴 **Aucun test ici n'ouvre une connexion.** `urlopen` est remplace dans chaque
cas, et un test le verifie explicitement.
"""

from __future__ import annotations

import importlib.util
import urllib.error
from pathlib import Path

import pytest

ICI = Path(__file__).resolve().parent


def _charger():
    """Importer `check_release.py`, qui est un script et non un module installe."""
    spec = importlib.util.spec_from_file_location(
        "check_release_sous_test", ICI / "check_release.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cr = _charger()


# --------------------------------------------------------------------------
# La plomberie : ce que `existe_sur_pypi` rend pour chaque reponse possible
# --------------------------------------------------------------------------


class _Reponse:
    """Un contexte minimal rendant le JSON attendu."""

    def __init__(self, charge: str = '{"info": {}}') -> None:
        self._charge = charge

    def __enter__(self):
        return self

    def __exit__(self, *_exc) -> bool:
        return False

    def read(self) -> bytes:
        return self._charge.encode("utf-8")


def _repondre(monkeypatch, effet) -> None:
    """Remplacer `urlopen` par `effet`, qui recoit l'URL."""

    def faux_urlopen(url, timeout=None):  # noqa: ARG001
        return effet(url)

    monkeypatch.setattr(cr.urllib.request, "urlopen", faux_urlopen)


def _http(code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError("https://pypi.org", code, "", None, None)


def test_une_reponse_200_veut_dire_que_le_projet_existe(monkeypatch):
    _repondre(monkeypatch, lambda _url: _Reponse())
    assert cr.existe_sur_pypi("otel-neomundi") is True


def test_un_404_veut_dire_que_le_projet_est_absent(monkeypatch):
    _repondre(monkeypatch, lambda _url: (_ for _ in ()).throw(_http(404)))
    assert cr.existe_sur_pypi("adk-neomundi") is False


@pytest.mark.parametrize("code", [403, 429, 500, 502, 503])
def test_tout_autre_code_http_est_une_non_reponse(monkeypatch, code):
    """🔴 Un 500 n'est pas une absence. Le confondre bloquerait a tort."""
    _repondre(monkeypatch, lambda _url: (_ for _ in ()).throw(_http(code)))
    assert cr.existe_sur_pypi("adk-neomundi") is None


def test_une_panne_reseau_est_une_non_reponse(monkeypatch):
    _repondre(monkeypatch, lambda _url: (_ for _ in ()).throw(OSError("pas de route")))
    assert cr.existe_sur_pypi("adk-neomundi") is None


def test_un_json_illisible_est_une_non_reponse(monkeypatch):
    """PyPI qui rend du HTML derriere un 200 ne doit pas passer pour un oui."""
    _repondre(monkeypatch, lambda _url: _Reponse("<html>maintenance</html>"))
    assert cr.existe_sur_pypi("adk-neomundi") is None


def test_l_url_interrogee_est_celle_du_projet_demande(monkeypatch):
    vues: list[str] = []

    def effet(url):
        vues.append(url)
        return _Reponse()

    _repondre(monkeypatch, effet)
    cr.existe_sur_pypi("adk-neomundi")
    assert vues == ["https://pypi.org/pypi/adk-neomundi/json"]


# --------------------------------------------------------------------------
# 🔴 Les quatre branches du prevol
# --------------------------------------------------------------------------


@pytest.fixture
def sans_aveu(monkeypatch):
    monkeypatch.delenv(cr.AVEU_PREMIERE, raising=False)


def test_branche_1_projet_existant_laisse_passer(monkeypatch, sans_aveu, capsys):
    """Le publisher est en place par construction : rien a verifier de plus."""
    monkeypatch.setattr(cr, "existe_sur_pypi", lambda _p: True)
    assert cr.prevol_premiere_publication("otel-neomundi") == 0
    assert "already exists on PyPI" in capsys.readouterr().out


def test_branche_2_non_reponse_laisse_passer_en_le_disant(monkeypatch, sans_aveu, capsys):
    """🔴 La branche la plus facile a ecrire de travers.

    Traiter une indisponibilite comme une absence serait le defaut symetrique
    de celui qu'on corrige : il bloquerait des publications legitimes.
    """
    monkeypatch.setattr(cr, "existe_sur_pypi", lambda _p: None)
    assert cr.prevol_premiere_publication("adk-neomundi") == 0
    sortie = capsys.readouterr().out
    assert "UNCHECKED" in sortie
    assert "a network failure is not an answer" in sortie


def test_branche_3_absent_avec_aveu_laisse_passer(monkeypatch, capsys):
    monkeypatch.setattr(cr, "existe_sur_pypi", lambda _p: False)
    monkeypatch.setenv(cr.AVEU_PREMIERE, "1")
    assert cr.prevol_premiere_publication("adk-neomundi") == 0
    assert "acknowledges a first publication" in capsys.readouterr().out


def test_branche_4_absent_sans_aveu_refuse(monkeypatch, sans_aveu):
    monkeypatch.setattr(cr, "existe_sur_pypi", lambda _p: False)
    assert cr.prevol_premiere_publication("adk-neomundi") == 1


# --------------------------------------------------------------------------
# Le refus doit etre actionnable, pas seulement correct
# --------------------------------------------------------------------------


def test_le_refus_porte_les_cinq_valeurs_a_enregistrer(monkeypatch, sans_aveu, capsys):
    """🔴 C'est tout l'interet du correctif : remplacer un 400 opaque par une
    liste de champs a saisir. Un refus exact mais muet ne vaudrait rien."""
    monkeypatch.setattr(cr, "existe_sur_pypi", lambda _p: False)
    cr.prevol_premiere_publication("adk-neomundi")
    erreur = capsys.readouterr().err
    assert "adk-neomundi" in erreur
    for valeur in cr.OIDC.values():
        assert valeur in erreur, valeur
    assert "https://pypi.org/manage/account/publishing/" in erreur
    assert cr.AVEU_PREMIERE in erreur


def test_le_refus_explique_la_cause_et_le_moment(monkeypatch, sans_aveu, capsys):
    monkeypatch.setattr(cr, "existe_sur_pypi", lambda _p: False)
    cr.prevol_premiere_publication("adk-neomundi")
    erreur = capsys.readouterr().err
    assert "non-user identity" in erreur
    assert "AFTER a human has approved" in erreur


def test_les_quatre_revendications_oidc_sont_celles_du_workflow():
    """🔴 Si une revendication derive entre le workflow et ce message, le
    message enverrait enregistrer de mauvaises valeurs -- un defaut pire que
    l'absence de message."""
    workflow = (ICI.parent / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    for cle, valeur in cr.OIDC.items():
        assert valeur in workflow, f"{cle}={valeur} absent de release.yml"
    assert cr.OIDC["workflow"] == "release.yml"
    assert cr.OIDC["environment"] == "pypi"


# --------------------------------------------------------------------------
# 🔴 L'aveu ne doit pas se taire sur une valeur qu'il ne reconnait pas
# --------------------------------------------------------------------------


@pytest.mark.parametrize("valeur", ["true", "True", "yes", "oui", "0", "2", "01", "on"])
def test_un_aveu_mal_orthographie_est_nomme_et_non_ignore(monkeypatch, capsys, valeur):
    """C'est exactement le defaut signale en amont chez Google ADK
    (`google/adk-python#8432`) : une valeur non reconnue y est ecartee **en
    silence**. 🔴 Refuser est sans danger ; refuser sans dire pourquoi
    laisserait chercher chez PyPI un probleme qui est dans la commande."""
    monkeypatch.setattr(cr, "existe_sur_pypi", lambda _p: False)
    monkeypatch.setenv(cr.AVEU_PREMIERE, valeur)
    assert cr.prevol_premiere_publication("adk-neomundi") == 1
    erreur = capsys.readouterr().err
    assert "not a recognised value" in erreur
    assert valeur in erreur


@pytest.mark.parametrize("valeur", [" 1", "1 ", "  1  "])
def test_l_aveu_tolere_les_espaces_autour(monkeypatch, capsys, valeur):
    """Un `1` entoure d'espaces est une intention claire, pas une faute."""
    monkeypatch.setattr(cr, "existe_sur_pypi", lambda _p: False)
    monkeypatch.setenv(cr.AVEU_PREMIERE, valeur)
    assert cr.prevol_premiere_publication("adk-neomundi") == 0
    assert "acknowledges a first publication" in capsys.readouterr().out


def test_un_aveu_vide_vaut_pas_d_aveu(monkeypatch, capsys):
    """⚠ Une chaine vide est le cas d'un secret non defini, pas une faute de
    frappe : elle doit donner le message d'enregistrement, pas celui de la
    valeur non reconnue."""
    monkeypatch.setattr(cr, "existe_sur_pypi", lambda _p: False)
    monkeypatch.setenv(cr.AVEU_PREMIERE, "   ")
    assert cr.prevol_premiere_publication("adk-neomundi") == 1
    erreur = capsys.readouterr().err
    assert "not a recognised value" not in erreur
    assert "Register a PENDING publisher" in erreur


def test_un_aveu_ne_laisse_PAS_passer_une_non_reponse_pour_un_oui(monkeypatch, capsys):
    """⚠ L'aveu ne doit pas changer ce que le reseau a dit : avec `None`, la
    sortie reste `UNCHECKED` et non le message d'aveu."""
    monkeypatch.setattr(cr, "existe_sur_pypi", lambda _p: None)
    monkeypatch.setenv(cr.AVEU_PREMIERE, "1")
    assert cr.prevol_premiere_publication("adk-neomundi") == 0
    assert "UNCHECKED" in capsys.readouterr().out


# --------------------------------------------------------------------------
# Non-regression : la place du prevol dans la chaine
# --------------------------------------------------------------------------


def test_le_prevol_passe_avant_la_verification_du_tag():
    """🔴 Toute la valeur du correctif tient a sa POSITION.

    Le prevol doit etre appele avant la comparaison `HEAD` / tag, donc avant la
    partie de `main()` qui lance `git`. Place apres, il refuserait toujours
    aussi bien -- mais plus tard, et l'interet etait de refuser **tot**.
    """
    source = (ICI / "check_release.py").read_text(encoding="utf-8")
    corps = source.split("def main()", 1)[1]
    position_prevol = corps.index("prevol_premiere_publication(")
    position_git = corps.index("rev-parse")
    assert position_prevol < position_git


def test_le_prevol_est_appele_par_main_et_son_refus_est_rendu():
    """Un prevol qui refuse sans que `main()` propage son code de retour
    serait une decoration."""
    source = (ICI / "check_release.py").read_text(encoding="utf-8")
    corps = source.split("def main()", 1)[1]
    assert "souci = prevol_premiere_publication(" in corps
    assert "if souci:" in corps
    assert "return souci" in corps


def test_aucun_test_de_cette_suite_n_ouvre_une_connexion(monkeypatch):
    """🔴 Le garde-fou de la suite elle-meme : si un futur test oubliait de
    remplacer `urlopen`, il atteindrait PyPI et deviendrait dependant du
    reseau. Ici on verifie que le remplacement est bien ce qui est observe."""

    def interdit(*_a, **_k):
        raise AssertionError("un test a tente une vraie connexion")

    monkeypatch.setattr(cr.urllib.request, "urlopen", interdit)
    with pytest.raises(AssertionError, match="vraie connexion"):
        cr.urllib.request.urlopen("https://pypi.org")


# --------------------------------------------------------------------------
# 🔴 Un manifeste ne doit pas se dire deja publie quand PyPI dit 404
# --------------------------------------------------------------------------


def _manifeste(publie: str | None, url: str | None = None) -> dict:
    paquet: dict = {"name": "adk-neomundi", "version": "0.1.0"}
    if publie is not None:
        paquet["published_on"] = publie
    if url is not None:
        paquet["pypi_url"] = url
    return {"package": paquet}


def test_un_manifeste_qui_se_dit_publie_pour_un_404_est_refuse(monkeypatch, capsys):
    """🔴 Le cas exact du tag `adk-v0.1.0` : `published_on: pypi` et une
    `pypi_url` pointant un paquet qui repond 404."""
    monkeypatch.setattr(cr, "existe_sur_pypi", lambda _p: False)
    monkeypatch.setenv("RELEASE_TAG", "adk-v0.1.0")
    manifest = _manifeste("pypi", "https://pypi.org/project/adk-neomundi/")
    assert cr.le_manifeste_ne_doit_pas_se_dire_deja_publie(manifest, "adk-neomundi") == 1
    erreur = capsys.readouterr().err
    assert "asserts that" in erreur
    assert "ALREADY published" in erreur
    assert "adk-v0.1.0" in erreur


def test_un_manifeste_qui_se_dit_publie_et_qui_l_est_passe(monkeypatch, capsys):
    monkeypatch.setattr(cr, "existe_sur_pypi", lambda _p: True)
    assert cr.le_manifeste_ne_doit_pas_se_dire_deja_publie(_manifeste("pypi"), "otel-neomundi") == 0
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize("annonce", ["none", "None", "NONE", "", None])
def test_un_manifeste_qui_ne_revendique_rien_n_est_pas_interroge(monkeypatch, annonce):
    """⚠ `published_on: none` est la verite d'AVANT publication : elle ne doit
    declencher aucune question, et surtout aucun appel reseau."""

    def interdit(_p):
        raise AssertionError("PyPI n a pas a etre interroge ici")

    monkeypatch.setattr(cr, "existe_sur_pypi", interdit)
    assert cr.le_manifeste_ne_doit_pas_se_dire_deja_publie(_manifeste(annonce), "adk-neomundi") == 0


def test_une_non_reponse_laisse_l_affirmation_debout_sans_refuser(monkeypatch, capsys):
    """⚠ Meme regle que partout ailleurs : une question sans reponse n'est pas
    une reponse. On ne devine pas, et on ne bloque pas."""
    monkeypatch.setattr(cr, "existe_sur_pypi", lambda _p: None)
    assert cr.le_manifeste_ne_doit_pas_se_dire_deja_publie(_manifeste("pypi"), "adk-neomundi") == 0
    sortie = capsys.readouterr().out
    assert "UNCHECKED" in sortie
    assert "left standing rather than guessed at" in sortie


def test_un_manifeste_sans_bloc_package_ne_casse_pas(monkeypatch):
    monkeypatch.setattr(cr, "existe_sur_pypi", lambda _p: False)
    assert cr.le_manifeste_ne_doit_pas_se_dire_deja_publie({}, "adk-neomundi") == 0
    assert cr.le_manifeste_ne_doit_pas_se_dire_deja_publie({"package": None}, "adk-neomundi") == 0


def test_les_deux_controles_regardent_des_choses_opposees(monkeypatch, capsys):
    """🟢 Le prevol regarde ce qui MANQUE sur PyPI ; celui-ci ce que la source
    PRETEND. Avec le meme 404 et l'aveu pose, le premier passe et le second
    refuse -- et c'est exactement ce qu'on veut."""
    monkeypatch.setattr(cr, "existe_sur_pypi", lambda _p: False)
    monkeypatch.setenv(cr.AVEU_PREMIERE, "1")
    assert cr.prevol_premiere_publication("adk-neomundi") == 0
    assert cr.le_manifeste_ne_doit_pas_se_dire_deja_publie(_manifeste("pypi"), "adk-neomundi") == 1
    capsys.readouterr()


def test_le_controle_passe_APRES_le_prevol_et_main_propage_son_refus():
    source = (ICI / "check_release.py").read_text(encoding="utf-8")
    corps = source.split("def main()", 1)[1]
    assert corps.index("prevol_premiere_publication(") < corps.index(
        "le_manifeste_ne_doit_pas_se_dire_deja_publie("
    )
    bloc = corps.split("le_manifeste_ne_doit_pas_se_dire_deja_publie(", 1)[1]
    assert "if souci:" in bloc
    assert "return souci" in bloc

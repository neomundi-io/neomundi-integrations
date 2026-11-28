"""Tests de la couche ADK. Deterministes, hors ligne, sans identifiant.

🔴 **Ce que ces tests gardent, c'est l'absence de duplication autant que le
comportement.** Un test verifie explicitement qu'aucun `Outcome` n'est construit
dans ce paquet : si une version future en recalculait un, ce serait une
regression, pas une fonctionnalite.

`google-adk` n'est **pas** importe ici : les deux rappels sont de simples
fonctions, et les appeler ne demande pas un agent. ⚠ Que la chaine complete
tourne derriere un vrai agent ADK est etabli separement, par execution.
"""

from __future__ import annotations

import threading
from importlib.metadata import metadata, requires
from pathlib import Path
from typing import Any

import pytest

import adk_neomundi
from adk_neomundi import Mailbox, callbacks

SOURCE = Path(adk_neomundi.__file__).parent


class FauxInteraction:
    """Note ce qu'on lui fait, et rien de plus."""

    def __init__(self) -> None:
        self.entrees = 0
        self.sorties = 0
        self.declares: list[Any] = []

    def __enter__(self) -> FauxInteraction:
        self.entrees += 1
        return self

    def __exit__(self, *exc: object) -> bool:
        self.sorties += 1
        return False

    def declare(self, *, token_count: Any = None, **_: Any) -> None:
        self.declares.append(token_count)


class FauxProcesseur:
    """Rend des interactions, et retient comment on les a demandees."""

    def __init__(self) -> None:
        self.demandes: list[dict[str, Any]] = []
        self.rendues: list[FauxInteraction] = []

    def interaction(self, **kwargs: Any) -> FauxInteraction:
        self.demandes.append(kwargs)
        interaction = FauxInteraction()
        self.rendues.append(interaction)
        return interaction


class FausseReponse:
    def __init__(self, total: Any) -> None:
        self.usage_metadata = type("U", (), {"total_token_count": total})()


# =============================================== le chemin, et ce qu'il demande


def test_l_interaction_est_demandee_en_mode_DIFFERE() -> None:
    """🔴 Sans `close_on_model_span=True`, l'ADK fermerait trop tot et le
    statut serait invariablement `not_submitted_no_genai_span`.
    """
    processeur = FauxProcesseur()
    avant, _apres, _boite = callbacks(processeur)
    avant(None, None)
    assert processeur.demandes == [{"close_on_model_span": True}]


def test_le_tour_complet_declare_puis_SORT_sans_decider() -> None:
    processeur = FauxProcesseur()
    avant, apres, boite = callbacks(processeur)
    avant(None, None)
    assert boite.pending
    apres(None, FausseReponse(64))
    interaction = processeur.rendues[0]
    assert interaction.entrees == 1
    assert interaction.declares == [64]
    assert interaction.sorties == 1, "le bloc doit etre quitte"
    assert not boite.pending


def test_le_decompte_vient_de_la_REPONSE_du_fournisseur() -> None:
    """🔴 Garantie 1 : jamais d'un span."""
    processeur = FauxProcesseur()
    avant, apres, _ = callbacks(processeur)
    avant(None, None)
    apres(None, FausseReponse(1234))
    assert processeur.rendues[0].declares == [1234]


@pytest.mark.parametrize("reponse", [None, object(), FausseReponse(None)])
def test_sans_decompte_publie_on_declare_None_et_le_refus_suit(reponse: Any) -> None:
    """🟢 `None` est le resultat honnete : le refus appartient au processeur."""
    processeur = FauxProcesseur()
    avant, apres, _ = callbacks(processeur)
    avant(None, None)
    apres(None, reponse)
    assert processeur.rendues[0].declares == [None]


def test_les_deux_rappels_rendent_None() -> None:
    """🔴 C'est ainsi qu'on dit a l'ADK de continuer sans rien changer."""
    processeur = FauxProcesseur()
    avant, apres, _ = callbacks(processeur)
    assert avant(None, None) is None
    assert apres(None, FausseReponse(1)) is None


def test_deux_tours_SEQUENTIELS_sont_chacun_mesures() -> None:
    processeur = FauxProcesseur()
    avant, apres, _ = callbacks(processeur)
    for total in (10, 20):
        avant(None, None)
        apres(None, FausseReponse(total))
    assert [i.declares for i in processeur.rendues] == [[10], [20]]


# ======================================================== la boite a une place


def test_la_boite_REFUSE_un_second_depot_et_le_COMPTE() -> None:
    """🔴 Ecraser fermerait la mauvaise interaction. Une mesure fausse est pire
    qu'une mesure absente, et le compteur rend le refus visible.
    """
    processeur = FauxProcesseur()
    avant, _apres, boite = callbacks(processeur)
    avant(None, None)
    avant(None, None)
    assert boite.refused == 1
    # 🟢 Et la seconde interaction est fermee TOUT DE SUITE, pas laissee
    # ouverte pour toujours : son propre statut decidera.
    assert processeur.rendues[1].sorties == 1
    # 🟢 La premiere est toujours celle qui est en attente.
    assert boite.pending
    assert processeur.rendues[0].sorties == 0


def test_apres_modele_sans_interaction_en_attente_ne_fait_rien() -> None:
    processeur = FauxProcesseur()
    _avant, apres, _ = callbacks(processeur)
    apres(None, FausseReponse(64))  # ne doit pas lever
    assert processeur.rendues == []


def test_la_boite_peut_etre_FOURNIE_pour_etre_inspectee() -> None:
    processeur = FauxProcesseur()
    mienne = Mailbox()
    avant, _apres, rendue = callbacks(processeur, mienne)
    assert rendue is mienne
    avant(None, None)
    assert mienne.pending


def test_la_boite_est_sure_sous_CONCURRENCE() -> None:
    """🔴 Un seul depot doit gagner, meme avec vingt fils."""
    boite = Mailbox()
    gagnes: list[bool] = []
    verrou = threading.Lock()

    def deposer() -> None:
        ok = boite.put(object())
        with verrou:
            gagnes.append(ok)

    fils = [threading.Thread(target=deposer) for _ in range(20)]
    for fil in fils:
        fil.start()
    for fil in fils:
        fil.join(timeout=10)
    assert gagnes.count(True) == 1, "un seul depot doit reussir"
    assert boite.refused == 19


def test_prendre_vide_la_boite() -> None:
    boite = Mailbox()
    marqueur = object()
    boite.put(marqueur)
    assert boite.take() is marqueur
    assert not boite.pending
    assert boite.take() is None


# ========================================================== rien ne s echappe


def test_un_processeur_HOSTILE_ne_casse_pas_l_agent() -> None:
    """🔴 Mesurer ne doit jamais devenir ne-plus-repondre."""

    class Hostile:
        def interaction(self, **_: Any) -> Any:
            raise RuntimeError("boom")

    avant, apres, _ = callbacks(Hostile())
    assert avant(None, None) is None
    assert apres(None, FausseReponse(1)) is None


def test_une_interaction_HOSTILE_ne_casse_pas_l_agent() -> None:
    class InteractionHostile:
        def __enter__(self) -> Any:
            return self

        def __exit__(self, *exc: object) -> bool:
            raise RuntimeError("boom a la sortie")

        def declare(self, **_: Any) -> None:
            raise RuntimeError("boom a la declaration")

    class Processeur:
        def interaction(self, **_: Any) -> Any:
            return InteractionHostile()

    avant, apres, _ = callbacks(Processeur())
    assert avant(None, None) is None
    assert apres(None, FausseReponse(1)) is None


# ================================ le controle de capacite, ajoute apres la CI


class ProcesseurDe010:
    """Ce que `otel-neomundi` 0.1.0 expose : pas de `close_on_model_span`."""

    def interaction(self, *, metadata: Any = None) -> Any:
        raise AssertionError("ne doit jamais etre appele")


class ProcesseurDe020:
    """Ce que 0.2.0 expose."""

    def interaction(self, *, metadata: Any = None, close_on_model_span: bool = False) -> Any:
        return FauxInteraction()


def test_un_processeur_SANS_fermeture_differee_est_REFUSE_au_cablage() -> None:
    """🔴 Sans elle, CHAQUE tour serait refuse `not_submitted_no_genai_span`.

    ⚠ Un refus uniforme ressemble a un silence : le dire au cablage coute une
    exception lisible, le taire coute une apres-midi de diagnostic.
    """
    with pytest.raises(RuntimeError, match="close_on_model_span"):
        callbacks(ProcesseurDe010())


def test_le_message_de_refus_NOMME_la_version_a_installer() -> None:
    try:
        callbacks(ProcesseurDe010())
    except RuntimeError as erreur:
        assert "otel-neomundi>=0.2.0" in str(erreur)
    else:  # pragma: no cover
        raise AssertionError("aurait du lever")


def test_un_processeur_de_0_2_0_passe() -> None:
    avant, apres, boite = callbacks(ProcesseurDe020())
    avant(None, None)
    assert boite.pending


def test_un_processeur_a_kwargs_est_ACCEPTE_et_c_est_dit() -> None:
    """⚠ Un `**kwargs` ne dit rien sur la capacite. On accepte plutot que de
    refuser un processeur peut-etre valide -- et le code le dit.
    """
    avant, _apres, _boite = callbacks(FauxProcesseur())
    assert avant(None, None) is None


def test_le_controle_leve_AU_CABLAGE_et_jamais_pendant_un_appel() -> None:
    """🔴 La distinction qui compte : mesurer ne doit pas casser repondre."""
    avant, apres, _ = callbacks(ProcesseurDe020())
    # Une fois cable, plus rien ne leve -- meme sur une reponse absurde.
    assert avant(None, None) is None
    assert apres(None, object()) is None


# ============================== 🔴 l absence de duplication, gardee par un test


#: Les noms dont la PRESENCE DANS LE CODE signalerait une duplication.
#: ⚠ Ils sont attendus dans la DOCUMENTATION, qui explique precisement ce que
#: ce paquet ne contient pas -- d'ou l'analyse par AST et non par recherche de
#: texte. Une premiere version de ce test echouait sur sa propre docstring.
NOMS_INTERDITS = frozenset(
    {
        "Outcome",
        "SpanProcessor",
        "on_end",
        "on_start",
        "_observed",
        "_decide",
    }
)


def _noms_du_code(fichier: Path) -> set[str]:
    """Les identifiants et attributs du code, SANS les docstrings ni commentaires."""
    import ast

    arbre = ast.parse(fichier.read_text(encoding="utf-8"))
    vus: set[str] = set()
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.Name):
            vus.add(noeud.id)
        elif isinstance(noeud, ast.Attribute):
            vus.add(noeud.attr)
        elif isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            vus.add(noeud.name)
        elif isinstance(noeud, ast.alias):
            vus.add((noeud.asname or noeud.name).split(".")[-1])
    return vus


def test_ce_paquet_ne_CONSTRUIT_aucun_Outcome() -> None:
    """🔴 LE test qui garde l'architecture, et il lit le CODE, pas les textes.

    Si une version future recalculait un `Outcome`, une parente ou un refus
    ici, ce serait une **regression** -- la duplication que ce paquet existe
    pour eviter.

    ⚠ L'analyse se fait par AST : les memes noms **doivent** apparaitre dans la
    documentation, qui explique ce que le paquet n'a pas. Chercher du texte
    aurait interdit d'expliquer -- et une premiere version de ce test echouait
    exactement comme cela.
    """
    for fichier in SOURCE.glob("*.py"):
        presents = _noms_du_code(fichier) & NOMS_INTERDITS
        assert not presents, f"{fichier.name} : {sorted(presents)} -- duplication"


def test_la_surface_publique_est_MINUSCULE() -> None:
    """⚠ Une surface qui grandit est le premier signe d'une duplication."""
    assert set(adk_neomundi.__all__) == {"__version__", "Mailbox", "callbacks"}


def test_le_paquet_declare_sa_dependance_a_otel_neomundi() -> None:
    """🔴 Sans elle, ce paquet n'a rien a faire : il n'en porte aucune copie.

    **Lu dans les METADONNEES DE LA DISTRIBUTION, pas dans le `pyproject.toml`
    du depot.** Deux raisons, et la seconde a ete payee.

    ⚠ *Lisible hors du depot* : ce test tournait contre un fichier source, donc
    il etait **inexecutable contre une roue telechargee** -- exactement la
    verification qui compte apres une publication.

    🔴 *Et surtout : la version precedente est passee a cote de son propre
    sujet.* Elle affirmait aussi `"Private :: Do Not Upload" in pyproject`,
    pour dire *« la publication est bloquee »*. Le classifier a ete **retire**
    le 2026-11-28, mais la chaine **survit dans le commentaire qui trace ce
    retrait** -- donc l'assertion continuait de passer **en citant la preuve de
    son propre contraire**. Juste dans l'intention, fausse dans la portee.
    """
    exigences = requires("adk-neomundi") or []
    assert any(
        exigence.startswith("otel-neomundi") and ">=0.2.0" in exigence for exigence in exigences
    ), exigences

    # 🔴 La verite INVERSE de celle d'avant, et c'est la bonne : la publication
    # est desormais voulue, donc le classifier bloquant doit etre ABSENT de ce
    # que la distribution declare.
    classifiers = metadata("adk-neomundi").get_all("Classifier") or []
    assert "Private :: Do Not Upload" not in classifiers, classifiers

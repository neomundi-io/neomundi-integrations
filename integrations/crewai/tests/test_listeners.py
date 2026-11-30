"""Tests de la couche CrewAI. Déterministes, hors ligne, sans identifiant.

🔴 **`crewai` n'est PAS importé ici.** Le bus et les classes d'événements sont
**injectés**, parce qu'une couche de mesure doit être éprouvable sans installer
l'hôte. ⚠ Que la chaîne complète tourne derrière un vrai `Crew` est établi
séparément, **par exécution**.

🔴 **Ce que ces tests gardent en priorité** : que la couche n'affirme **jamais**
le modèle servi, et qu'elle ne recopie **aucun** `Outcome`.
"""

from __future__ import annotations

import threading
from typing import Any

import pytest

import crewai_neomundi
from crewai_neomundi import Mailbox, listen


# ============================================================ les faux
class FauxSpan:
    def __init__(self, nom: str, attributs: dict) -> None:
        self.nom = nom
        self.attributs = dict(attributs)
        self.termine = 0

    def set_attribute(self, cle: str, valeur: Any) -> None:
        self.attributs[cle] = valeur

    def end(self) -> None:
        self.termine += 1


class FauxTraceur:
    def __init__(self) -> None:
        self.spans: list[FauxSpan] = []

    def start_span(self, nom: str, attributes: dict | None = None) -> FauxSpan:
        span = FauxSpan(nom, attributes or {})
        self.spans.append(span)
        return span


class FauxProvider:
    def __init__(self, tracers_enregistres: dict | None = None) -> None:
        self.traceur = FauxTraceur()
        self._tracers = tracers_enregistres or {}

    def get_tracer(self, nom: str) -> FauxTraceur:  # noqa: ARG002
        return self.traceur


class FausseInteraction:
    def __init__(self) -> None:
        self.entrees = 0
        self.sorties = 0
        self.declares: list[Any] = []

    def __enter__(self) -> FausseInteraction:
        self.entrees += 1
        return self

    def __exit__(self, *exc: object) -> bool:
        self.sorties += 1
        return False

    def declare(self, *, token_count: Any = None, **_: Any) -> None:
        self.declares.append(token_count)


class FauxProcesseur:
    def __init__(self) -> None:
        self.demandes: list[dict] = []
        self.rendues: list[FausseInteraction] = []

    def interaction(self, *, metadata: Any = None, close_on_model_span: bool = False):
        self.demandes.append({"metadata": metadata, "close_on_model_span": close_on_model_span})
        inter = FausseInteraction()
        self.rendues.append(inter)
        return inter


class Debut:
    def __init__(self, model: str = "openai/gpt-4o-mini") -> None:
        self.model = model


class Fin:
    def __init__(self, usage: Any = None, model: str = "openai/gpt-4o-mini") -> None:
        self.usage = usage
        self.model = model
        self.response = "une reponse en texte"


class FauxBus:
    """Un bus minimal : il enregistre, et il déclenche."""

    def __init__(self) -> None:
        self.abonnes: dict[Any, list] = {}

    def on(self, classe: Any):
        def decorer(f):
            self.abonnes.setdefault(classe, []).append(f)
            return f

        return decorer

    def emettre(self, evenement: Any) -> None:
        for f in self.abonnes.get(type(evenement), []):
            f(None, evenement)


def brancher(processeur=None, provider=None, boite=None):
    processeur = processeur or FauxProcesseur()
    provider = provider or FauxProvider()
    bus = FauxBus()
    retour = listen(
        processeur,
        tracer_provider=provider,
        event_bus=bus,
        events=(Debut, Fin),
        mailbox=boite,
    )
    return processeur, provider, bus, retour


# ================================================ le chemin, et ce qu'il porte


def test_un_tour_complet_declare_le_total_DU_FOURNISSEUR():
    """🔴 Garantie 1 : le décompte soumis vient de la réponse, jamais d'un span."""
    proc, _prov, bus, _boite = brancher()
    bus.emettre(Debut())
    bus.emettre(Fin(usage={"prompt_tokens": 17, "completion_tokens": 23, "total_tokens": 40}))
    assert proc.rendues[0].declares == [40]


def test_la_fermeture_differee_N_EST_PAS_demandee():
    """🔴 L'inverse exact de `adk-neomundi`, et pour une raison mesurée : le
    span est le NÔTRE et se termine dans le même bloc. Attendre un span de
    modèle qui n'arrive jamais bloquerait chaque interaction."""
    proc, _prov, bus, _boite = brancher()
    bus.emettre(Debut())
    assert proc.demandes == [{"metadata": None, "close_on_model_span": False}]


@pytest.mark.parametrize(
    "usage",
    [None, {}, {"prompt_tokens": 17}, {"total_tokens": None}],
)
def test_sans_total_publie_on_declare_None(usage):
    """🟢 `None` est le résultat honnête : le refus appartient au processeur."""
    proc, _prov, bus, _boite = brancher()
    bus.emettre(Debut())
    bus.emettre(Fin(usage=usage))
    assert proc.rendues[0].declares == [None]


def test_un_usage_en_OBJET_est_lu_comme_un_dictionnaire():
    """⚠ Les deux formes ont été observées selon le chemin d'appel."""

    class Usage:
        prompt_tokens = 17
        completion_tokens = 23
        total_tokens = 40

    proc, _prov, bus, _boite = brancher()
    bus.emettre(Debut())
    bus.emettre(Fin(usage=Usage()))
    assert proc.rendues[0].declares == [40]


# ============================================= le span, et ce qu'il n'affirme pas


def test_le_span_porte_l_operation_et_le_modele_DEMANDE():
    _proc, prov, bus, _boite = brancher()
    bus.emettre(Debut(model="openai/gpt-4o-mini"))
    span = prov.traceur.spans[0]
    assert span.attributs["gen_ai.operation.name"] == "chat"
    assert span.attributs["gen_ai.request.model"] == "openai/gpt-4o-mini"


def test_le_span_n_affirme_JAMAIS_le_modele_servi():
    """🔴 Le test le plus important de ce module.

    CrewAI ne publie pas le modèle servi : `event.model` est le **demandé**, et
    `event.response` est du texte. ⚠ Poser `gen_ai.response.model` à partir du
    demandé serait une mesure **fausse**, et la plus coûteuse de toutes : elle
    se lirait comme une attestation du fournisseur.
    """
    _proc, prov, bus, _boite = brancher()
    bus.emettre(Debut())
    bus.emettre(Fin(usage={"total_tokens": 40}))
    for span in prov.traceur.spans:
        assert "gen_ai.response.model" not in span.attributs
        assert "gen_ai.system" not in span.attributs


def test_le_span_porte_entree_et_sortie_mais_PAS_de_total():
    """⚠ La convention OTel ne définit **aucun** `gen_ai.usage.total_tokens` :
    en poser un inventerait un attribut."""
    _proc, prov, bus, _boite = brancher()
    bus.emettre(Debut())
    bus.emettre(Fin(usage={"prompt_tokens": 17, "completion_tokens": 23, "total_tokens": 40}))
    span = prov.traceur.spans[0]
    assert span.attributs["gen_ai.usage.input_tokens"] == 17
    assert span.attributs["gen_ai.usage.output_tokens"] == 23
    assert "gen_ai.usage.total_tokens" not in span.attributs


def test_le_span_est_TERMINE_exactement_une_fois():
    _proc, prov, bus, _boite = brancher()
    bus.emettre(Debut())
    bus.emettre(Fin(usage={"total_tokens": 40}))
    assert prov.traceur.spans[0].termine == 1


def test_l_operation_est_une_de_celles_que_otel_neomundi_MESURE():
    """🔴 `otel-neomundi` n'en mesure que trois. Une quatrième donnerait
    `not_submitted_unsupported_operation` sur tous les tours."""
    assert crewai_neomundi.listeners.OPERATION in {"chat", "text_completion", "generate_content"}


# ============================================ la boîte, et ce qu'elle refuse


def test_la_boite_REFUSE_un_second_depot_et_le_COMPTE():
    """🔴 Écraser fermerait la mauvaise interaction. Une mesure fausse est pire
    qu'une mesure absente."""
    proc, prov, bus, _boite = brancher()
    bus.emettre(Debut())
    bus.emettre(Debut())
    _, _, _, boite = proc, prov, bus, _boite
    assert boite.refused == 1
    # 🟢 La seconde interaction ET son span sont fermés TOUT DE SUITE.
    assert proc.rendues[1].sorties == 1
    assert prov.traceur.spans[1].termine == 1
    # 🟢 La première reste celle en attente.
    assert boite.pending
    assert proc.rendues[0].sorties == 0


def test_une_fin_sans_debut_ne_fait_rien():
    proc, _prov, bus, _boite = brancher()
    bus.emettre(Fin(usage={"total_tokens": 40}))  # ne doit pas lever
    assert proc.rendues == []


def test_la_boite_est_sure_sous_CONCURRENCE():
    boite = Mailbox()
    gagnes: list[bool] = []
    verrou = threading.Lock()

    def deposer() -> None:
        ok = boite.put(object(), object())
        with verrou:
            gagnes.append(ok)

    fils = [threading.Thread(target=deposer) for _ in range(20)]
    for f in fils:
        f.start()
    for f in fils:
        f.join(timeout=10)
    assert gagnes.count(True) == 1
    assert boite.refused == 19


def test_prendre_vide_la_boite():
    boite = Mailbox()
    a, b = object(), object()
    boite.put(a, b)
    assert boite.take() == (a, b)
    assert not boite.pending
    assert boite.take() == (None, None)


# =================================== la double instrumentation, refusee au cablage


def test_un_provider_ou_CREWAI_ECRIT_DEJA_est_refuse():
    """🔴 Deux spans de modèle dans une interaction donnent
    `not_submitted_ambiguous_spans` : le bon refus, mais une mesure perdue."""
    provider = FauxProvider(tracers_enregistres={"crewai.telemetry": object()})
    with pytest.raises(RuntimeError, match="already writes spans"):
        listen(FauxProcesseur(), tracer_provider=provider, event_bus=FauxBus(), events=(Debut, Fin))


def test_notre_propre_traceur_ne_declenche_PAS_le_refus():
    """⚠ Sinon un second câblage sur le même provider serait impossible."""
    provider = FauxProvider(tracers_enregistres={"crewai-neomundi": object()})
    listen(FauxProcesseur(), tracer_provider=provider, event_bus=FauxBus(), events=(Debut, Fin))


def test_un_processeur_sans_interaction_est_refuse_au_CABLAGE():
    class PasUnProcesseur:
        pass

    with pytest.raises(RuntimeError, match="does not look like"):
        listen(
            PasUnProcesseur(),
            tracer_provider=FauxProvider(),
            event_bus=FauxBus(),
            events=(Debut, Fin),
        )


# ======================================================== rien ne s'echappe


def test_un_processeur_HOSTILE_ne_casse_pas_l_agent():
    """🔴 Mesurer ne doit jamais devenir ne-plus-repondre."""

    class Hostile:
        def interaction(self, *, metadata=None, close_on_model_span=False):
            raise RuntimeError("boom")

    bus = FauxBus()
    listen(Hostile(), tracer_provider=FauxProvider(), event_bus=bus, events=(Debut, Fin))
    bus.emettre(Debut())
    bus.emettre(Fin(usage={"total_tokens": 40}))


def test_une_interaction_HOSTILE_ne_casse_pas_l_agent():
    class InteractionHostile:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            raise RuntimeError("boom a la sortie")

        def declare(self, **_):
            raise RuntimeError("boom a la declaration")

    class Processeur:
        def interaction(self, *, metadata=None, close_on_model_span=False):
            return InteractionHostile()

    bus = FauxBus()
    listen(Processeur(), tracer_provider=FauxProvider(), event_bus=bus, events=(Debut, Fin))
    bus.emettre(Debut())
    bus.emettre(Fin(usage={"total_tokens": 40}))


# ============================================ l'absence de duplication, gardee


def test_aucun_Outcome_ni_processeur_n_est_reconstruit_ici():
    """🔴 Lu dans l'AST, pas cherché dans le texte.

    ⚠ La leçon vient de `adk-neomundi` : le même test y avait d'abord échoué sur
    sa **propre documentation**, qui nomme ces termes pour dire précisément que
    le paquet ne les contient pas. **Juste dans l'intention, faux dans la
    portée.**
    """
    import ast
    from pathlib import Path

    source = Path(crewai_neomundi.listeners.__file__).read_text(encoding="utf-8")
    arbre = ast.parse(source)
    interdits = {"Outcome", "SpanProcessor", "on_end", "_observed", "_decide"}
    trouves = {
        n.id if isinstance(n, ast.Name) else n.attr
        for n in ast.walk(arbre)
        if isinstance(n, (ast.Name, ast.Attribute))
    } & interdits
    assert not trouves, f"ce paquet reconstruit ce qui existe deja : {trouves}"


def test_la_surface_publique_est_MINUSCULE():
    assert set(crewai_neomundi.__all__) == {"__version__", "Mailbox", "listen"}


def test_le_paquet_declare_sa_dependance_a_otel_neomundi():
    """🔴 Lu dans les MÉTADONNÉES de la distribution, pas dans `pyproject.toml`.

    ⚠ Leçon payée le 2026-11-28 sur `adk-neomundi` : un test qui lit le dépôt ne
    peut pas tourner contre une roue installée. 🔴 **Et le plancher est cherché
    sans supposer l'ordre des spécificateurs** : les métadonnées normalisent
    `a>=1,<2` en `a<2,>=1`, ce qui a coûté dix cellules de CI le 2026-11-29.
    """
    import re
    from importlib.metadata import requires

    for exigence in requires("crewai-neomundi") or []:
        brut = exigence.split(";")[0].replace(" ", "")
        nom = re.match(r"^([A-Za-z0-9._-]+)", brut)
        if nom is None or nom.group(1).lower() != "otel-neomundi":
            continue
        assert re.search(r">=0\.2\.", brut), brut
        return
    raise AssertionError("the distribution declares no `otel-neomundi>=` floor")


# ==========================================================================
# 🔴 Les alias de `usage` changent selon le fournisseur -- crewAIInc/crewAI#8197
# ==========================================================================


@pytest.mark.parametrize(
    ("nom", "charge", "attendu"),
    [
        # 🟢 OpenAI : un total explicite.
        ("openai", {"prompt_tokens": 17, "completion_tokens": 23, "total_tokens": 40}, 40),
        # 🟢 Gemini : AUCUN `total_tokens`. Une premiere version du connecteur
        # declarait None ici, donc chaque tour aurait ete refuse.
        ("gemini", {"prompt_token_count": 11, "candidates_token_count": 7}, 18),
        # 🟢 Anthropic : `input_tokens` / `output_tokens`.
        ("anthropic", {"input_tokens": 5, "output_tokens": 3}, 8),
        # 🟢 Bedrock : l'hote RESOUT desormais ces alias, et le connecteur
        # declare donc 5+3. ⚠ Ce cas attendait `None` jusqu'au 2026-11-30 :
        # les alias manquaient au normaliseur de l'hote, tout ressortait a
        # zero, et `0` se lisant comme « zero jeton mesure », le processeur
        # refusait honnetement.
        #
        # 🔴 Ce qui a change est l'HOTE, pas nous, et c'est mesure en A/B sur
        # le MEME poste avec le MEME code de connecteur -- seule la version de
        # `crewai` differe :
        #
        #     charge      1.15.45    1.15.46
        #     openai        40         40
        #     gemini        18         18
        #     anthropic      8          8
        #     bedrock      None         8      <-- la seule cellule qui bouge
        #     partielle    None       None
        #     vide         None       None
        #
        # 1.15.46 a ete deposee le 2026-11-30T10:31:07Z, 1.15.45 le
        # 2026-11-24 ; la CI de la bibliotheque etait VERTE le 2026-11-29 au
        # soir et a rougi dix minutes apres ce depot, sur les cinq
        # plateformes a la fois. Une derive amont, jamais une instabilite.
        #
        # 🟢 Et l'invariant du connecteur est INTACT : `partielle` rend
        # toujours `None`. Ce test garde « declarer un total seulement si la
        # charge le SOUTIENT » ; la charge Bedrock est desormais soutenue.
        #
        # ⚠ Et `crewAIInc/crewAI#8197` reste OUVERTE : elle porte aussi sur
        # les spans OTel et `flow usage_metrics`, que ce cas ne mesure PAS.
        # Ne pas lire cette ligne comme « #8197 est corrigee ».
        ("bedrock", {"inputTokens": 5, "outputTokens": 3}, 8),
        # 🔴 Charge PARTIELLE : le normaliseur reconstitue un total de 17. Le
        # declarer annoncerait un total que le fournisseur n'a pas publie.
        ("partielle", {"prompt_tokens": 17}, None),
        ("vide", {}, None),
    ],
)
def test_le_total_n_est_declare_que_si_la_charge_le_SOUTIENT(nom, charge, attendu):
    """🔴 Le test qui garde la correction la plus subtile du connecteur.

    ⚠ Deux defauts successifs, le second **contre moi-meme** : lire
    `total_tokens` seul cassait Gemini ; declarer tout ce que le normaliseur
    rend annoncait un total **reconstitue** sur une charge partielle.
    """
    proc, _prov, bus, _boite = brancher()
    bus.emettre(Debut())
    bus.emettre(Fin(usage=charge))
    assert proc.rendues[0].declares == [attendu], nom


def test_le_span_porte_entree_et_sortie_meme_quand_le_total_est_refuse():
    """🟢 Les deux se posent INDEPENDAMMENT : une entree sans sortie est
    informative sur un span, alors qu'un total incomplet serait faux."""
    _proc, prov, bus, _boite = brancher()
    bus.emettre(Debut())
    bus.emettre(Fin(usage={"prompt_tokens": 17}))
    span = prov.traceur.spans[0]
    assert span.attributs["gen_ai.usage.input_tokens"] == 17
    assert "gen_ai.usage.output_tokens" not in span.attributs


def test_un_usage_a_attributs_de_CLASSE_est_lu():
    """⚠ Son `__dict__` d'instance est VIDE -- c'est ce cas qui a motive
    l'extraction par balayage des noms connus."""

    class UsageDeClasse:
        prompt_tokens = 17
        completion_tokens = 23
        total_tokens = 40

    proc, _prov, bus, _boite = brancher()
    bus.emettre(Debut())
    bus.emettre(Fin(usage=UsageDeClasse()))
    assert proc.rendues[0].declares == [40]

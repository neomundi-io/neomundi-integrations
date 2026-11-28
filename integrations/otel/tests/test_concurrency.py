"""0.2.0 -- la concurrence, qui etait la limite nommee de la fermeture differee.

🔴 **Pourquoi ces tests existent.** `CHANGELOG.md` 0.2.0 declarait : *« la
concurrence -- un agent, un fil -- n'a pas ete eprouvee »*. C'est la precondition
posee a la publication du paquet. **Ceci l'eprouve, ou le contredit.**

**Ce qu'une mesure fausse coute ici**, et c'est ce qui rend la question grave :
en `submit=True`, deux interactions qui se melangent produisent **deux
observations facturees** portant le mauvais decompte. ⚠ **Une mesure fausse est
pire qu'une mesure absente**, et une mesure fausse *facturee* est pire encore.

Aucun socket, aucune cle reelle, rien de facture : `submit=False` partout.
"""

from __future__ import annotations

import asyncio
import threading
from typing import Any

import pytest
from conftest import Pipeline
from opentelemetry import trace as ot

from otel_neomundi import NOT_SUBMITTED_LOCAL_ONLY, NOT_SUBMITTED_NO_GENAI_SPAN

#: Assez de tours pour que l'entrelacement se produise reellement, assez peu
#: pour que la suite reste rapide. ⚠ Un test de concurrence a un seul tour ne
#: prouve rien : il peut passer par chance.
TOURS = 24


def _un_tour(pipeline: Pipeline, processeur: Any, indice: int) -> None:
    """Une interaction differee complete, avec son propre span de modele.

    🔴 Chaque fil a SON interaction et SON span : c'est le cas que la
    bibliotheque doit tenir. Le partage d'une seule interaction entre deux
    appels concurrents est un defaut de l'APPELANT, et il est teste a part.
    """
    tracer = pipeline.provider.get_tracer("faux_hote")
    interaction = processeur.interaction(close_on_model_span=True)
    with interaction:
        span = tracer.start_span(
            f"generate_content modele-{indice}",
            attributes={
                "gen_ai.operation.name": "generate_content",
                "gen_ai.provider.name": "faux",
                "gen_ai.request.model": f"modele-{indice}",
                "gen_ai.response.model": f"modele-{indice}",
            },
        )
        interaction.declare(token_count=100 + indice)
    span.end()


# ======================================================== fils concurrents


def test_des_interactions_differees_CONCURRENTES_ne_se_melangent_pas(
    pipeline: Pipeline,
) -> None:
    """🔴 LE test que la publication attendait.

    Chaque fil declare un decompte DIFFERENT et un modele DIFFERENT. Si les
    interactions se melangeaient, un decompte se retrouverait a cote du mauvais
    modele -- et rien dans la sortie ne le dirait.
    """
    processeur = pipeline.attach(submit=False)
    fils = [threading.Thread(target=_un_tour, args=(pipeline, processeur, i)) for i in range(TOURS)]
    for fil in fils:
        fil.start()
    for fil in fils:
        fil.join(timeout=30)
    assert all(not fil.is_alive() for fil in fils), "un fil ne s est pas termine"

    issues = processeur.outcomes
    assert len(issues) == TOURS, f"{len(issues)} Outcomes pour {TOURS} tours"
    assert all(o.status == NOT_SUBMITTED_LOCAL_ONLY for o in issues)

    # 🔴 L'appariement : chaque decompte doit etre a cote de SON modele.
    apparies = {(o.model_name, o.token_count) for o in issues}
    attendus = {(f"modele-{i}", 100 + i) for i in range(TOURS)}
    assert apparies == attendus, "un decompte a change de modele"


def test_aucune_interaction_n_est_decidee_DEUX_FOIS_sous_concurrence(
    pipeline: Pipeline,
) -> None:
    """🔴 En `submit=True`, un second Outcome serait une seconde facturation."""
    processeur = pipeline.attach(submit=False)
    fils = [threading.Thread(target=_un_tour, args=(pipeline, processeur, i)) for i in range(TOURS)]
    for fil in fils:
        fil.start()
    for fil in fils:
        fil.join(timeout=30)
    identifiants = [o.interaction_id for o in processeur.outcomes]
    assert len(identifiants) == len(set(identifiants)), "un Outcome en double"


def test_shutdown_PENDANT_la_concurrence_ne_double_aucun_Outcome(
    pipeline: Pipeline,
) -> None:
    """⚠ Le pire entrelacement : `shutdown` tombe au milieu des fils.

    🔴 `shutdown` et `on_end` peuvent viser la meme interaction. Chacune doit
    finir sur UN seul Outcome, et toutes doivent finir.
    """
    processeur = pipeline.attach(submit=False)
    fils = [threading.Thread(target=_un_tour, args=(pipeline, processeur, i)) for i in range(TOURS)]
    for fil in fils:
        fil.start()
    # On n'attend pas : on coupe au milieu, plusieurs fois.
    for _ in range(5):
        processeur.shutdown()
    for fil in fils:
        fil.join(timeout=30)
    processeur.shutdown()

    identifiants = [o.interaction_id for o in processeur.outcomes]
    assert len(identifiants) == len(set(identifiants)), "un Outcome en double"
    assert len(identifiants) == TOURS, f"{len(identifiants)} sur {TOURS}"
    # 🟢 Et chaque statut est explicite : mesure ou refus, jamais vide.
    for issue in processeur.outcomes:
        assert issue.status in (NOT_SUBMITTED_LOCAL_ONLY, NOT_SUBMITTED_NO_GENAI_SPAN)


def test_un_fil_qui_LEVE_n_empeche_pas_les_autres_d_etre_mesures(
    pipeline: Pipeline,
) -> None:
    """🔴 Une panne applicative dans un fil est refusee immediatement, et les
    autres fils continuent d'etre mesures normalement.
    """
    processeur = pipeline.attach(submit=False)

    def tour_qui_leve(indice: int) -> None:
        interaction = processeur.interaction(close_on_model_span=True)
        try:
            with interaction:
                interaction.declare(token_count=100 + indice)
                raise ValueError("panne applicative")
        except ValueError:
            pass

    fils = [
        threading.Thread(
            target=(tour_qui_leve if i % 2 else _un_tour),
            args=((i,) if i % 2 else (pipeline, processeur, i)),
        )
        for i in range(TOURS)
    ]
    for fil in fils:
        fil.start()
    for fil in fils:
        fil.join(timeout=30)
    processeur.shutdown()

    issues = processeur.outcomes
    assert len(issues) == TOURS
    mesurees = [o for o in issues if o.status == NOT_SUBMITTED_LOCAL_ONLY]
    refusees = [o for o in issues if o.status == "not_submitted_application_error"]
    assert len(mesurees) == TOURS // 2, "les fils sains doivent etre mesures"
    assert len(refusees) == TOURS // 2, "les fils en panne doivent etre refuses"


def test_le_contexte_OTel_ne_fuit_pas_entre_fils(pipeline: Pipeline) -> None:
    """⚠ Le bloc attache un contexte. Un contexte qui fuirait ferait d'un span
    d'un fil l'enfant d'une interaction d'un autre fil.
    """
    processeur = pipeline.attach(submit=False)
    vus: list[int] = []
    verrou = threading.Lock()

    def tour(indice: int) -> None:
        _un_tour(pipeline, processeur, indice)
        with verrou:
            vus.append(ot.get_current_span().get_span_context().span_id)

    fils = [threading.Thread(target=tour, args=(i,)) for i in range(TOURS)]
    for fil in fils:
        fil.start()
    for fil in fils:
        fil.join(timeout=30)
    # 🟢 Apres son tour, chaque fil est revenu au span invalide (aucun).
    assert set(vus) == {ot.INVALID_SPAN_ID}, "un contexte a survecu a son bloc"


# ============================================================ asyncio


def test_des_interactions_differees_CONCURRENTES_en_asyncio(
    pipeline: Pipeline,
) -> None:
    """Le chemin `async with`, qui a sa propre sortie et son propre detachement."""
    processeur = pipeline.attach(submit=False)
    tracer = pipeline.provider.get_tracer("faux_hote")

    async def un_tour(indice: int) -> None:
        interaction = processeur.interaction(close_on_model_span=True)
        async with interaction:
            span = tracer.start_span(
                f"generate_content modele-{indice}",
                attributes={
                    "gen_ai.operation.name": "generate_content",
                    "gen_ai.provider.name": "faux",
                    "gen_ai.response.model": f"modele-{indice}",
                },
            )
            interaction.declare(token_count=100 + indice)
            await asyncio.sleep(0)  # force l'entrelacement
        span.end()

    async def tout() -> None:
        await asyncio.gather(*(un_tour(i) for i in range(TOURS)))

    asyncio.run(tout())
    issues = processeur.outcomes
    assert len(issues) == TOURS
    apparies = {(o.model_name, o.token_count) for o in issues}
    assert apparies == {(f"modele-{i}", 100 + i) for i in range(TOURS)}


# ===================================== le defaut de l APPELANT, pas du paquet


def test_UNE_interaction_partagee_entre_deux_appels_est_un_defaut_DE_L_APPELANT(
    pipeline: Pipeline,
) -> None:
    """🔴 A dire explicitement, parce que c'est la limite qui reste.

    Le paquet tient des interactions **distinctes** sous concurrence. Il ne peut
    pas rattraper un appelant qui partage **une seule** interaction entre deux
    appels de modele : le second `declare` ecrase le premier, et c'est son
    choix, pas une defaillance de la bibliotheque.

    ⚠ C'est exactement pourquoi la couche ADK garde une boite a UNE place qui
    **refuse** plutot que d'ecraser -- cote appelant, la ou l'information est.
    """
    processeur = pipeline.attach(submit=False)
    tracer = pipeline.provider.get_tracer("faux_hote")
    interaction = processeur.interaction(close_on_model_span=True)
    with interaction:
        span = tracer.start_span(
            "generate_content m",
            attributes={
                "gen_ai.operation.name": "generate_content",
                "gen_ai.provider.name": "faux",
            },
        )
        interaction.declare(token_count=10)
        interaction.declare(token_count=20)  # <- le second ecrase le premier
    span.end()
    # 🟢 Un seul Outcome, et il porte la DERNIERE declaration. Rien n'est
    # invente ; simplement, l'appelant a declare deux fois.
    assert len(processeur.outcomes) == 1
    assert processeur.last_outcome.token_count == 20


@pytest.mark.parametrize("tours", [2, 8])
def test_la_mesure_est_stable_quel_que_soit_le_nombre_de_fils(
    pipeline: Pipeline, tours: int
) -> None:
    """⚠ Un test de concurrence qui ne passe qu'a un seul degre de parallelisme
    ne dit rien. Celui-ci varie le degre.
    """
    processeur = pipeline.attach(submit=False)
    fils = [threading.Thread(target=_un_tour, args=(pipeline, processeur, i)) for i in range(tours)]
    for fil in fils:
        fil.start()
    for fil in fils:
        fil.join(timeout=30)
    assert len(processeur.outcomes) == tours
    assert {o.token_count for o in processeur.outcomes} == {100 + i for i in range(tours)}

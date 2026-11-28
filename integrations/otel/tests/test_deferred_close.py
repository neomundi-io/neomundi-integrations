"""0.2.0 -- the deferred close, and what it must not weaken.

🔴 **Why this capability exists.** Some hosts end their model span *after* the
callback an application can hook. Google ADK does. A caller-side ``with`` block
therefore closes **too early**, no GenAI span has ended inside the interaction,
and the status is invariably ``not_submitted_no_genai_span`` -- measured on
``google-adk`` 2.15.1.

⚠ **These tests use the same real instrumentation as the rest of the suite**, and
they reproduce the ordering problem by hand: the ``with`` block is left *before*
the model span ends. That is what the hosts in question do; it is not a trick to
make the feature pass.

No socket, no real key, nothing billed.
"""

from __future__ import annotations

from typing import Any

import pytest
from conftest import (
    Pipeline,
    assert_no_secret,
    call,
    declared_total,
    openai_provider,
)
from opentelemetry import trace as ot

from otel_neomundi import (
    NOT_SUBMITTED_APPLICATION_ERROR,
    NOT_SUBMITTED_LOCAL_ONLY,
    NOT_SUBMITTED_NO_GENAI_SPAN,
    OUTCOMES,
)


def _tard(pipeline: Pipeline, processeur: Any, *, submit: bool = False) -> Any:
    """Un hote qui termine son span de modele APRES la sortie du bloc.

    🔴 C'est la reproduction du probleme, et elle est deliberement explicite :
    on ouvre un span parent a la main, on sort du bloc `with`, PUIS on termine
    le span. L'ordre est celui de l'ADK.
    """
    tracer = pipeline.provider.get_tracer("faux_hote")
    interaction = processeur.interaction(close_on_model_span=True)
    span = None
    with interaction:
        span = tracer.start_span(
            "generate_content faux-modele",
            attributes={
                "gen_ai.operation.name": "generate_content",
                "gen_ai.provider.name": "faux",
                "gen_ai.request.model": "faux-modele",
                "gen_ai.response.model": "faux-modele",
            },
        )
        interaction.declare(token_count=64)
    # 🔴 Hors du bloc : c'est ici que l'hote termine son span.
    assert interaction.outcome is None, "rien ne doit etre decide a la sortie"
    span.end()
    return interaction


# ============================================================ le chemin repare


def test_sans_l_option_le_defaut_se_reproduit(pipeline: Pipeline) -> None:
    """🔴 La preuve que le probleme est reel : meme sequence, option OFF."""
    processeur = pipeline.attach(submit=False)
    tracer = pipeline.provider.get_tracer("faux_hote")
    interaction = processeur.interaction()  # <- 0.1.0, par defaut
    with interaction:
        span = tracer.start_span(
            "generate_content faux-modele",
            attributes={
                "gen_ai.operation.name": "generate_content",
                "gen_ai.provider.name": "faux",
            },
        )
        interaction.declare(token_count=64)
    span.end()
    assert interaction.outcome is not None
    assert interaction.outcome.status == NOT_SUBMITTED_NO_GENAI_SPAN


def test_avec_l_option_l_interaction_est_MESUREE(pipeline: Pipeline) -> None:
    processeur = pipeline.attach(submit=False)
    interaction = _tard(pipeline, processeur)
    outcome = processeur.last_outcome
    assert outcome is not None
    assert outcome.status == NOT_SUBMITTED_LOCAL_ONLY
    assert outcome.interaction_id == interaction.interaction_id
    assert outcome.model_name == "faux-modele"
    assert outcome.latency_ms is not None
    assert outcome.trace_id and outcome.span_id


def test_le_decompte_reste_DECLARE_PAR_L_APPELANT(pipeline: Pipeline) -> None:
    """🔴 Garantie 1. L'option change QUAND on decide, jamais CE QU'ON LIT."""
    processeur = pipeline.attach(submit=False)
    _tard(pipeline, processeur)
    outcome = processeur.last_outcome
    assert outcome.token_count == 64
    assert outcome.token_source == "caller_declared"


def test_sans_declaration_le_refus_est_le_meme(pipeline: Pipeline) -> None:
    """Les refus sont inchanges : l'option n'en assouplit aucun."""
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
        # 🔴 rien n'est declare
    span.end()
    assert processeur.last_outcome.status == "not_submitted_no_token_count"


# ======================================================== ce qui ne doit PAS ceder


def test_une_exception_de_l_application_n_est_JAMAIS_differee(pipeline: Pipeline) -> None:
    """🔴 Garantie 3, dans son cas le plus dangereux.

    Attendre un span de modele qui n'arrivera peut-etre jamais rendrait le
    refus silencieux. Un echec applicatif se refuse TOUT DE SUITE.
    """
    processeur = pipeline.attach(submit=False)
    interaction = processeur.interaction(close_on_model_span=True)
    with pytest.raises(ValueError, match="panne applicative"):
        with interaction:
            interaction.declare(token_count=64)
            raise ValueError("panne applicative")
    assert interaction.outcome is not None, "le refus doit etre immediat"
    assert interaction.outcome.status == NOT_SUBMITTED_APPLICATION_ERROR


def test_un_span_de_modele_qui_n_arrive_JAMAIS_finit_sur_un_statut(pipeline: Pipeline) -> None:
    """🔴 Garantie 3. `shutdown` ne laisse aucune interaction sans Outcome.

    🟢 Et aucun statut n'est invente : `not_submitted_no_genai_span` dit
    exactement ce qui s'est passe, et il existait deja en 0.1.0.
    """
    processeur = pipeline.attach(submit=False)
    interaction = processeur.interaction(close_on_model_span=True)
    with interaction:
        interaction.declare(token_count=64)
    assert interaction.outcome is None, "rien n'est decide a la sortie"
    processeur.shutdown()
    assert interaction.outcome is not None
    assert interaction.outcome.status == NOT_SUBMITTED_NO_GENAI_SPAN
    assert interaction.outcome.status in OUTCOMES


def test_shutdown_est_idempotent_et_ne_produit_pas_deux_Outcomes(pipeline: Pipeline) -> None:
    """🔴 Un second Outcome serait une seconde observation, donc une mesure
    inventee -- et en mode `submit=True`, une facturation en double.
    """
    processeur = pipeline.attach(submit=False)
    interaction = processeur.interaction(close_on_model_span=True)
    with interaction:
        interaction.declare(token_count=64)
    processeur.shutdown()
    processeur.shutdown()
    processeur.shutdown()
    assert len(processeur.outcomes) == 1


def test_le_span_de_modele_puis_shutdown_ne_decide_QU_UNE_FOIS(pipeline: Pipeline) -> None:
    processeur = pipeline.attach(submit=False)
    _tard(pipeline, processeur)
    processeur.shutdown()
    assert len(processeur.outcomes) == 1
    assert processeur.last_outcome.status == NOT_SUBMITTED_LOCAL_ONLY


def test_un_span_d_OUTIL_ne_ferme_PAS_l_interaction(pipeline: Pipeline) -> None:
    """⚠ Le span d'outil termine avant le span de modele dans un agent reel.

    Fermer sur lui produirait un Outcome sans le span de modele -- exactement le
    faux positif que le refus existe pour empecher.
    """
    processeur = pipeline.attach(submit=False)
    tracer = pipeline.provider.get_tracer("faux_hote")
    interaction = processeur.interaction(close_on_model_span=True)
    with interaction:
        outil = tracer.start_span(
            "execute_tool x",
            attributes={
                "gen_ai.operation.name": "execute_tool",
                "gen_ai.tool.name": "x",
            },
        )
        interaction.declare(token_count=64)
    outil.end()
    assert interaction.outcome is None, "un span d'outil ne decide rien"
    processeur.shutdown()
    # 🟢 Et le statut dit la verite : l'operation observee n'est pas mesurable.
    assert processeur.last_outcome.status == "not_submitted_unsupported_operation"


def test_deux_interactions_differees_SEQUENTIELLES_sont_chacune_mesurees(
    pipeline: Pipeline,
) -> None:
    """Le cas reel d'un agent : un tour d'outil puis un tour de reponse."""
    processeur = pipeline.attach(submit=False)
    _tard(pipeline, processeur)
    _tard(pipeline, processeur)
    statuts = [o.status for o in processeur.outcomes]
    assert statuts == [NOT_SUBMITTED_LOCAL_ONLY, NOT_SUBMITTED_LOCAL_ONLY]


def test_rien_ne_fuit_dans_l_outcome_differe(pipeline: Pipeline) -> None:
    processeur = pipeline.attach(submit=False)
    _tard(pipeline, processeur)
    assert_no_secret(processeur.last_outcome)


# ================================================ et le chemin ordinaire tient


def test_le_defaut_est_inchange_sur_un_vrai_appel_instrumente(pipeline: Pipeline) -> None:
    """🔴 Retrocompatibilite : sans l'option, 0.1.0 a l'identique."""
    processeur = pipeline.attach(submit=False)
    with processeur.interaction() as interaction:
        reponse = call(openai_provider())
        interaction.declare(token_count=declared_total(reponse))
    assert interaction.outcome is not None
    assert interaction.outcome.status == NOT_SUBMITTED_LOCAL_ONLY


def test_l_option_marche_aussi_sur_un_vrai_appel_instrumente(pipeline: Pipeline) -> None:
    """🟢 Ici le span de l'instrumentation finit DANS le bloc -- donc la
    fermeture differee se declenche immediatement, et le resultat est le meme.
    """
    processeur = pipeline.attach(submit=False)
    interaction = processeur.interaction(close_on_model_span=True)
    with interaction:
        reponse = call(openai_provider())
        interaction.declare(token_count=declared_total(reponse))
    outcome = processeur.last_outcome
    assert outcome is not None
    assert outcome.status == NOT_SUBMITTED_LOCAL_ONLY
    assert outcome.token_source == "caller_declared"


def test_le_contexte_est_detache_meme_en_differe(pipeline: Pipeline) -> None:
    """⚠ Le bloc attache un contexte OTel. S'il n'etait pas detache a la
    sortie, tout span suivant de l'application deviendrait son enfant.
    """
    processeur = pipeline.attach(submit=False)
    avant = ot.get_current_span().get_span_context().span_id
    interaction = processeur.interaction(close_on_model_span=True)
    with interaction:
        interaction.declare(token_count=64)
    assert ot.get_current_span().get_span_context().span_id == avant
    processeur.shutdown()

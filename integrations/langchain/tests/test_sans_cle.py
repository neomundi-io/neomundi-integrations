"""Le parcours SANS CLE, et la ligne entre une capture et une mesure.

Criteres d'acceptation, ecrits avant le code :

- `NeoMundiCallbackHandler(submit=False)` **se construit**, sans client, sans
  `api_key`, sans `base_url` ;
- un appel reel produit un `Outcome` **complet** : latence observee, decompte
  declare, modele, et `prepared` -- ce qui AURAIT ete soumis ;
- 🔴 **aucun socket, aucun credit, aucun score local.** `submitted` est `False`,
  `request_id` est `None`, `measurement_version` est `None` ;
- 🔴 `prepared` porte des **longueurs**, jamais le texte du prompt ni de la
  reponse ;
- `summary()` rend une phrase lisible qui dit *ready to measure*, **jamais**
  *measured*, et nomme ce que l'activation ajoute ;
- 🔴 **retrocompatibilite** : les trois formes existantes gardent exactement
  leur comportement, et `submit=True` sans identifiants leve toujours -- avec
  un message qui nomme desormais la sortie.

🔴 Le defaut mesure que ces epreuves ferment, sur `langchain-neomundi` 0.2.1
installe depuis PyPI dans un environnement vierge le 2026-12-03 : les trois
formes sans cle levaient `ValueError`, alors que le README publie promettait
*« Wire it up for free first »*.
"""

from __future__ import annotations

from collections.abc import Mapping

import pytest
from conftest import run_chat
from langchain_core.messages import AIMessage
from langchain_core.messages.ai import UsageMetadata
from langchain_core.outputs import ChatGeneration, LLMResult

from langchain_neomundi import (
    NOT_SUBMITTED_LOCAL_ONLY,
    NOT_SUBMITTED_NO_TOKEN_COUNT,
    NeoMundiCallbackHandler,
)
from langchain_neomundi.local import LocalTrace, prepared_payload

PROMPT = "quelle est la capitale de la France"
REPONSE = "Paris."


def resultat(token_count: int | None = 14) -> LLMResult:
    kwargs = {"content": REPONSE}
    if token_count is not None:
        kwargs["usage_metadata"] = UsageMetadata(
            input_tokens=11, output_tokens=3, total_tokens=token_count
        )
    return LLMResult(
        generations=[[ChatGeneration(message=AIMessage(**kwargs))]],
        llm_output={"model_name": "gpt-4o-mini-2024-07-18"},
    )


# --------------------------------------------------- il se construit sans cle


def test_submit_False_se_construit_sans_client_ni_identifiants():
    """🔴 Le defaut central : ceci levait."""
    h = NeoMundiCallbackHandler(submit=False)
    assert h.outcomes == []
    assert h.submitted_count == 0


def test_client_None_explicite_se_construit_aussi():
    assert NeoMundiCallbackHandler(client=None, submit=False) is not None


@pytest.mark.parametrize("kwargs", [{}, {"submit": True}])
def test_sans_cle_et_avec_soumission_leve_TOUJOURS(kwargs):
    """La retrocompatibilite de l'erreur, et son message nomme la sortie."""
    with pytest.raises(ValueError) as capture:
        NeoMundiCallbackHandler(**kwargs)
    message = str(capture.value)
    assert "submit=False" in message, "le message doit nommer la sortie"
    assert "without a key" in message


def test_un_client_ET_des_identifiants_restent_exclusifs(client):
    with pytest.raises(ValueError, match="not both"):
        NeoMundiCallbackHandler(client=client, api_key="ct_test_x", base_url="https://x.invalid")


def test_un_seul_des_deux_identifiants_leve():
    with pytest.raises(ValueError, match="never assumes a host"):
        NeoMundiCallbackHandler(api_key="ct_test_0000000000000000000000000000")


# ------------------------------------- un appel reel, et ce qu il rend vraiment


def test_un_appel_rend_un_enregistrement_complet_sans_rien_envoyer():
    h = NeoMundiCallbackHandler(submit=False)

    run_chat(h, model="gpt-4o-mini", result=resultat(), prompt=PROMPT)

    (o,) = h.outcomes
    assert o.status == NOT_SUBMITTED_LOCAL_ONLY
    assert o.submitted is False
    assert o.request_id is None, "aucun serveur n a emis d identifiant"
    assert o.measurement_version is None, "aucune mesure n a eu lieu"
    assert o.token_count == 14
    # 🟢 Le modele SERVI, depuis integrations#81 fusionnee : `llm_output`
    # nomme `gpt-4o-mini-2024-07-18` alors que l appel demandait
    # `gpt-4o-mini`. ⚠ Le chemin sans cle doit enregistrer le MEME modele que
    # le chemin soumis -- sinon la charge preparee ne decrit pas ce qui serait
    # mesure.
    assert o.model_name == "gpt-4o-mini-2024-07-18"
    assert o.model_source == "served"
    assert o.latency_ms is not None and o.latency_ms >= 0
    assert "prepared" in o.reason and "nothing left" in o.reason


def test_prepared_dit_ce_qui_AURAIT_ete_soumis():
    h = NeoMundiCallbackHandler(submit=False)
    run_chat(h, model="gpt-4o-mini", result=resultat(), prompt=PROMPT)
    (o,) = h.outcomes
    assert isinstance(o.prepared, Mapping)
    assert o.prepared["token_count"] == 14
    assert o.prepared["model_name"] == "gpt-4o-mini-2024-07-18"  # servi, cf. #81
    assert o.prepared["latency_ms"] is not None


def test_prepared_porte_des_LONGUEURS_jamais_le_texte():
    """🔴 La regle du SDK, appliquee ici pour la meme raison."""
    h = NeoMundiCallbackHandler(submit=False)
    run_chat(h, model="gpt-4o-mini", result=resultat(), prompt=PROMPT)
    (o,) = h.outcomes
    brut = repr(dict(o.prepared))
    assert PROMPT not in brut, "le prompt ne doit JAMAIS apparaitre"
    assert REPONSE not in brut, "la reponse ne doit JAMAIS apparaitre"
    assert o.prepared["prompt_length"] == len(PROMPT)
    assert o.prepared["response_length"] == len(REPONSE)


def test_prepared_est_en_LECTURE_SEULE():
    h = NeoMundiCallbackHandler(submit=False)
    run_chat(h, model="gpt-4o-mini", result=resultat(), prompt=PROMPT)
    (o,) = h.outcomes
    with pytest.raises(TypeError):
        o.prepared["token_count"] = 999  # type: ignore[index]


def test_sans_decompte_le_refus_reste_un_refus():
    """🔴 Rien n est invente, meme en local."""
    h = NeoMundiCallbackHandler(submit=False)
    run_chat(h, model="gpt-4o-mini", result=resultat(token_count=None), prompt=PROMPT)
    (o,) = h.outcomes
    assert o.status == NOT_SUBMITTED_NO_TOKEN_COUNT
    assert o.token_count is None
    assert o.prepared is None, "rien n a ete prepare, donc rien n est restitue"


# ----------------------------------------------- la premiere valeur, lisible


def test_summary_sans_appel_dit_quoi_faire():
    s = NeoMundiCallbackHandler(submit=False).summary()
    assert "no LLM call seen yet" in s
    assert "Attach the handler" in s


def test_summary_dit_READY_TO_MEASURE_et_jamais_MEASURED():
    """🔴 Le mot compte : une capture locale n est pas une mesure NeoMundi."""
    h = NeoMundiCallbackHandler(submit=False)
    run_chat(h, model="gpt-4o-mini", result=resultat(), prompt=PROMPT)
    s = h.summary()
    assert "ready to measure" in s
    assert "measured" not in s.replace("ready to measure", "")
    assert "Local only" in s and "nothing left this process" in s
    assert "gpt-4o-mini-2024-07-18" in s and "14 tokens" in s


def test_summary_nomme_ce_que_l_activation_AJOUTE_et_pas_un_envoi():
    """🔴 L API n est pas un service de transmission."""
    h = NeoMundiCallbackHandler(submit=False)
    run_chat(h, model="gpt-4o-mini", result=resultat(), prompt=PROMPT)
    s = h.summary()
    assert "What activation adds" in s
    assert "the measurement itself" in s
    assert "signed audit" in s and "request_id" in s
    assert "Not a delivery service" in s


def test_summary_explique_un_refus_sans_le_maquiller():
    h = NeoMundiCallbackHandler(submit=False)
    run_chat(h, model="gpt-4o-mini", result=resultat(token_count=None), prompt=PROMPT)
    s = h.summary()
    assert "cannot be measured" in s
    assert "none is invented" in s


# ------------------------------------------------- la doublure, pour elle-meme


def test_la_doublure_n_avale_pas_l_exception_de_l_hote():
    t = LocalTrace()
    with pytest.raises(RuntimeError):
        with t:
            raise RuntimeError("l hote doit la voir")


def test_la_doublure_ne_rend_jamais_une_latence_negative():
    t = LocalTrace()
    assert t.latency_ms is None, "pas encore entree, donc rien d observe"
    with t:
        pass
    assert t.latency_ms >= 0


def test_la_doublure_n_invente_rien():
    t = LocalTrace(model_name="m")
    with t:
        pass
    r = t.close()
    assert r.submitted is False and r.request_id is None and r.result is None
    assert r.token_count is None, "aucun decompte declare, aucun decompte rendu"


@pytest.mark.parametrize(
    ("contexte", "attendu"),
    [(None, None), ([], 0), (["a", "b"], 2), (("a",), 1), ("pas une liste", None)],
)
def test_le_contexte_rag_est_compte_jamais_devine(contexte, attendu):
    p = prepared_payload(
        token_count=1,
        latency_ms=1.0,
        model_name="m",
        prompt=None,
        response=None,
        mode=None,
        source_type=None,
        rag_context=contexte,
        metadata=None,
    )
    assert p["rag_context_count"] == attendu


def test_les_metadonnees_sont_rendues_par_CLE_jamais_par_valeur():
    p = prepared_payload(
        token_count=1,
        latency_ms=1.0,
        model_name="m",
        prompt=None,
        response=None,
        mode=None,
        source_type=None,
        rag_context=None,
        metadata={"tenant": "secret-a-ne-pas-fuir", "env": "prod"},
    )
    assert p["metadata_keys"] == ("env", "tenant")
    assert "secret-a-ne-pas-fuir" not in repr(dict(p))


def test_missing_submission_receipt_is_unknown(monkeypatch):
    monkeypatch.setattr(LocalTrace, "close", lambda self: object())
    h = NeoMundiCallbackHandler(submit=False)
    run_chat(h, model="gpt-4o-mini", result=resultat(), prompt=PROMPT)
    assert h.outcomes[-1].submitted is None
    assert h.outcomes[-1].status == "submission_unknown"
    assert "nothing left" not in h.summary()

"""0.2.0 -- the model-to-tool join, and the four refusals it never guesses past.

🔴 **Read-only.** `join` touches no client and no socket: it reads spans the
application already has. Nothing here can submit, so nothing here can bill.

The spans are plain fakes on purpose: the question is whether the **reading** is
right, which does not need an instrumentation to answer. That the join works on
a real host is established separately, by execution against `google-adk` 2.15.1.
"""

from __future__ import annotations

from typing import Any

import pytest

from otel_neomundi import correlate as c
from otel_neomundi import join

TRACE = "a" * 32
AUTRE_TRACE = "b" * 32
RESULTAT = '{"formattedAddress": "1600 Amphitheatre Pkwy", "_source": "FABRIQUE"}'


class FauxContexte:
    def __init__(self, trace_id: str, span_id: str) -> None:
        self.trace_id = trace_id
        self.span_id = span_id


class FauxSpan:
    def __init__(self, attributes: dict[str, Any], *, trace_id: str = TRACE,
                 span_id: str = "0" * 16) -> None:
        self.attributes = attributes
        self.context = FauxContexte(trace_id, span_id)


def span_modele(span_id: str = "1" * 16, trace_id: str = TRACE) -> FauxSpan:
    return FauxSpan({"gen_ai.operation.name": "generate_content",
                     "gen_ai.provider.name": "faux"},
                    trace_id=trace_id, span_id=span_id)


def span_outil(porteur: str = "gen_ai.tool.call.result", valeur: str = RESULTAT,
               *, nom: str = "valider_adresse", trace_id: str = TRACE,
               span_id: str = "2" * 16) -> FauxSpan:
    attributs: dict[str, Any] = {"gen_ai.operation.name": "execute_tool",
                                 "gen_ai.tool.name": nom}
    if porteur:
        attributs[porteur] = valeur
    return FauxSpan(attributs, trace_id=trace_id, span_id=span_id)


# ================================================================ le chemin

def test_le_modele_et_l_outil_sont_JOINTS() -> None:
    verdict = join([span_modele(), span_outil()], trace_id=TRACE)
    assert verdict.joined
    assert verdict.refusal is None
    assert verdict.carrier == "gen_ai.tool.call.result"
    assert verdict.tool_name == "valider_adresse"
    assert verdict.result == RESULTAT
    assert verdict.trace_id == TRACE


@pytest.mark.parametrize("porteur", list(c.RESULT_CARRIERS))
def test_chaque_porteur_DECLARE_fonctionne(porteur: str) -> None:
    """🟢 La portabilite : un hote nouveau est une ENTREE, pas une branche."""
    verdict = join([span_modele(), span_outil(porteur)], trace_id=TRACE)
    assert verdict.joined
    assert verdict.carrier == porteur


def test_la_trace_peut_etre_DEDUITE_du_span_de_modele() -> None:
    verdict = join([span_modele("abc"), span_outil()], model_span_id="abc")
    assert verdict.joined
    assert verdict.trace_id == TRACE


# ============================================================== les refus

def test_sans_ancre_le_refus_est_NO_ANCHOR() -> None:
    assert join([span_outil()]).refusal == c.NO_ANCHOR


def test_un_span_de_modele_INTROUVABLE_est_NO_ANCHOR() -> None:
    assert join([span_outil()], model_span_id="inconnu").refusal == c.NO_ANCHOR


def test_sans_span_d_outil_le_refus_le_dit() -> None:
    verdict = join([span_modele()], trace_id=TRACE)
    assert verdict.refusal == c.NO_TOOL_SPAN
    assert not verdict.joined


@pytest.mark.parametrize("vide", ["", "{}", "[]", "null", "N/A", "none",
                                  "<not specified>", "   ", "  {}  "])
def test_un_porteur_VIDE_n_est_pas_un_resultat(vide: str) -> None:
    """🔴 Google ADK ecrit exactement `{}` quand la capture est coupee.

    ⚠ Un `if attribut:` naif rapporterait une jointure reussie qui ne porte
    rien -- le pire des resultats, parce qu'il a l'air bon.
    """
    verdict = join([span_modele(), span_outil(valeur=vide)], trace_id=TRACE)
    assert not verdict.joined
    assert verdict.refusal == c.RESULT_NOT_CAPTURED


def test_un_span_d_outil_SANS_porteur_declare_est_refuse() -> None:
    verdict = join([span_modele(), span_outil(porteur="")], trace_id=TRACE)
    assert verdict.refusal == c.RESULT_NOT_CAPTURED


def test_un_attribut_qui_RESSEMBLE_a_un_resultat_ne_compte_pas() -> None:
    """⚠ Le jeu de porteurs est ferme. On ne devine pas un nom plausible."""
    faux = FauxSpan({"gen_ai.operation.name": "execute_tool",
                     "mon.outil.sortie": RESULTAT}, span_id="3" * 16)
    assert join([span_modele(), faux], trace_id=TRACE).refusal == c.RESULT_NOT_CAPTURED


def test_DEUX_resultats_d_outil_sont_AMBIGUS_et_non_tranches() -> None:
    """🔴 Lequel le modele a consomme n'est pas lisible du span. On refuse."""
    verdict = join([span_modele(), span_outil(span_id="2" * 16),
                    span_outil(nom="autre", span_id="4" * 16)], trace_id=TRACE)
    assert not verdict.joined
    assert verdict.refusal == c.AMBIGUOUS_TOOL_SPANS


def test_un_outil_d_une_AUTRE_trace_est_ignore() -> None:
    verdict = join([span_modele(), span_outil(trace_id=AUTRE_TRACE)],
                   trace_id=TRACE)
    assert verdict.refusal == c.NO_TOOL_SPAN


def test_les_refus_forment_un_jeu_FERME() -> None:
    assert len(c.REFUSALS) == 4
    for refus in (c.NO_ANCHOR, c.NO_TOOL_SPAN, c.RESULT_NOT_CAPTURED,
                  c.AMBIGUOUS_TOOL_SPANS):
        assert refus in c.REFUSALS


# ================================================= rien ne s echappe, regle 2

@pytest.mark.parametrize("entree", [None, [], (), iter([])])
def test_une_entree_vide_ne_leve_pas(entree: Any) -> None:
    assert join(entree, trace_id=TRACE).refusal in c.REFUSALS


def test_un_span_HOSTILE_ne_leve_pas() -> None:
    """🔴 Regle 2 : rien ne remonte dans l'hote, meme sur un span cabosse."""
    class Hostile:
        @property
        def attributes(self) -> dict[str, Any]:
            raise RuntimeError("boom")

    verdict = join([Hostile()], trace_id=TRACE)
    assert not verdict.joined
    assert verdict.refusal in c.REFUSALS


def test_un_span_sans_contexte_ne_leve_pas() -> None:
    nu = FauxSpan({"gen_ai.operation.name": "execute_tool"})
    nu.context = None
    assert join([nu], trace_id=TRACE).refusal in c.REFUSALS


def test_un_trace_id_ENTIER_est_accepte() -> None:
    """Un `ReadableSpan` du SDK porte des entiers, pas des chaines."""
    modele = FauxSpan({"gen_ai.operation.name": "generate_content"})
    modele.context = FauxContexte(0xAB, 0x01)
    outil = FauxSpan({"gen_ai.operation.name": "execute_tool",
                      "gen_ai.tool.call.result": RESULTAT})
    outil.context = FauxContexte(0xAB, 0x02)
    verdict = join([modele, outil], trace_id=format(0xAB, "032x"))
    assert verdict.joined


def test_un_resultat_NON_TEXTUEL_est_lu_quand_meme() -> None:
    verdict = join([span_modele(), span_outil(valeur={"ok": True})],  # type: ignore[arg-type]
                   trace_id=TRACE)
    assert verdict.joined
    assert "ok" in (verdict.result or "")

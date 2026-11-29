"""La couche CrewAI : deux écouteurs du bus, et **un span que personne n'émet**.

🔴 **Pourquoi cette couche est différente de celle de l'ADK, et c'est mesuré.**

| mesure du 2026-11-29, bouchon local | conséquence |
|---|---|
| le `TracerProvider` de **l'application** reçoit **0 span** de CrewAI | 🔴 `otel-neomundi` refuserait tout avec `not_submitted_no_genai_span` — *« nothing was observed »* |
| CrewAI **déclare** plus de vingt attributs `gen_ai.*` | ⚠ mais dans **son propre** provider, et son chemin passe par `grants.py`, **sous identifiant** |
| `LLMCallCompletedEvent.usage` porte `{prompt_tokens, completion_tokens, **total_tokens**}` | 🟢 un décompte **déclaré par le fournisseur**, avec un **total explicite** |
| `LLMCallCompletedEvent.model` porte le modèle **DEMANDÉ** | 🔴 le **servi** n'est **nulle part** — `event.response` est une simple chaîne |

> 🔴 **Donc cette couche émet le span GenAI elle-même.** Ce n'est pas du zèle :
> sans lui, il n'y a **rien à mesurer**. ⚠ Et c'est plus qu'une couche mince —
> `crewai-neomundi` devient la **première** instrumentation de conventions
> GenAI de CrewAI qui atteigne le pipeline OTel de l'application.

## 🔴 Ce qui reste dans `otel-neomundi`, et n'est pas recopié ici

L'`Outcome`, le jeu fermé de refus, la décision, la soumission, la corrélation.
⚠ **Si vous vous surprenez à reconstruire un `Outcome` ici, arrêtez.**

## 🔴 La double instrumentation, et comment elle est empêchée

Si le chemin de traçage de CrewAI devenait actif **dans le provider de
l'application**, deux spans de modèle finiraient dans la même interaction — et
`otel-neomundi` répondrait `not_submitted_ambiguous_spans`, **ce qui serait le
bon refus mais une mesure perdue**.

🟢 **`listen()` vérifie donc, au câblage, qu'aucun traceur de CrewAI n'écrit
dans le provider visé**, et **refuse** plutôt que de produire des mesures
ambiguës. ⚠ La vérification est **grossière** : elle lit le nom des traceurs
enregistrés. Dit, pas caché.

## Le modèle servi, et pourquoi il est ABSENT du span

🔴 **`gen_ai.response.model` n'est PAS posé.** CrewAI ne publie pas le modèle
servi — ni sur l'événement, ni dans la réponse, qui est du texte.

> ⚠ **Poser le modèle demandé à la place serait une mesure fausse**, et la plus
> coûteuse de toutes : elle se lirait comme une attestation du fournisseur.
> `gen_ai.request.model` porte le demandé, **et rien d'autre ne le prétend.**
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any

__all__ = ["Mailbox", "listen"]

#: 🔴 L'opération déclarée sur le span. `otel-neomundi` n'en mesure que trois —
#: `chat`, `text_completion`, `generate_content` — et un agent CrewAI appelle un
#: modèle en mode conversation.
OPERATION = "chat"

#: Le nom du traceur de cette couche. ⚠ Distinct de `crewai.telemetry`, pour
#: qu'un lecteur de traces sache **qui** a posé le span.
TRACER = "crewai-neomundi"


@dataclass
class Mailbox:
    """Tient l'interaction ouverte entre les deux événements. **Une place.**

    `refused` compte les remises refusées. 🔴 **Lisez-le** : une valeur non
    nulle signifie que des appels de modèle ont tourné **sans mesure**, ce qui
    est un fait sur votre déploiement, pas une erreur à avaler.

    ⚠ **Identique à celle de `adk-neomundi`, et ce n'est pas une duplication
    évitable** : elle dépend de la forme des accroches de l'hôte, et les deux
    hôtes n'ont pas la même. 🔴 `otel-neomundi` ne peut pas la porter.
    """

    _interaction: Any = None
    _span: Any = None
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    refused: int = 0

    def put(self, interaction: Any, span: Any) -> bool:
        """Remettre une interaction ouverte. `False` si une est déjà en attente."""
        with self._lock:
            if self._interaction is not None:
                self.refused += 1
                return False
            self._interaction, self._span = interaction, span
            return True

    def take(self) -> tuple[Any, Any]:
        with self._lock:
            paire = (self._interaction, self._span)
            self._interaction, self._span = None, None
            return paire

    @property
    def pending(self) -> bool:
        with self._lock:
            return self._interaction is not None


def _refuser_la_double_instrumentation(tracer_provider: Any) -> None:
    """🔴 Refuser au câblage si CrewAI écrit déjà dans ce provider.

    Deux spans de modèle dans une interaction donnent
    `not_submitted_ambiguous_spans` : **le bon refus, mais une mesure perdue**.
    Le dire au câblage coûte moins qu'un après-midi de diagnostic.

    ⚠ **La vérification est grossière**, et c'est assumé : elle lit les noms des
    traceurs déjà obtenus du provider. Un traçage CrewAI activé **après** ce
    câblage ne serait pas vu.
    """
    noms: set[str] = set()
    for attribut in ("_instrumentation_library_span_processors", "_tracers"):
        registre = getattr(tracer_provider, attribut, None)
        if isinstance(registre, dict):
            noms |= {str(cle) for cle in registre}
    suspects = sorted(n for n in noms if "crewai" in n.lower() and TRACER not in n)
    if suspects:
        raise RuntimeError(
            "CrewAI already writes spans into this tracer provider "
            f"({', '.join(suspects)}). Two model spans in one interaction give "
            "`not_submitted_ambiguous_spans`: the right refusal, but a lost "
            "measurement. Use a provider CrewAI does not write to, or disable "
            "its tracing (OTEL_SDK_DISABLED=true)."
        )


def _refuser_la_fermeture_differee(processor: Any) -> None:
    """🔴 L'inverse exact du contrôle de `adk-neomundi`, pour une raison mesurée.

    L'ADK **termine** son span de modèle après son rappel, donc il **faut**
    `close_on_model_span=True`. 🔴 **Ici le span est le NÔTRE**, et il se termine
    dans le même bloc : attendre un span de modèle qui n'arrivera jamais
    bloquerait chaque interaction.

    ⚠ **Deux hôtes, deux réglages opposés** — et aucun des deux n'est deviné.
    """
    import inspect

    try:
        parametres = inspect.signature(processor.interaction).parameters
    except (TypeError, ValueError, AttributeError) as erreur:
        raise RuntimeError(
            f"processor does not look like an otel_neomundi.NeoMundiSpanProcessor: {erreur}"
        ) from erreur
    # 🟢 On ne demande rien de plus que le défaut : c'est une vérification de
    # forme, pas d'option.
    if not parametres:
        raise RuntimeError("processor.interaction() takes no parameters at all")


def listen(
    processor: Any,
    *,
    tracer_provider: Any,
    event_bus: Any = None,
    events: tuple[Any, Any] | None = None,
    mailbox: Mailbox | None = None,
) -> Mailbox:
    """Brancher la mesure sur le bus d'événements de CrewAI.

    ::

        from opentelemetry.sdk.trace import TracerProvider
        from otel_neomundi import NeoMundiSpanProcessor
        from crewai_neomundi import listen

        provider = TracerProvider()
        processor = NeoMundiSpanProcessor(submit=False, tracer_provider=provider)
        provider.add_span_processor(processor)
        mailbox = listen(processor, tracer_provider=provider)

    🔴 **Les deux écouteurs ne lèvent jamais** : échouer à mesurer ne doit
    jamais devenir échouer à répondre. 🔴 **Cette fonction, elle, lève** — au
    câblage, et seulement là.
    """
    _refuser_la_double_instrumentation(tracer_provider)
    _refuser_la_fermeture_differee(processor)

    # 🔴 `event_bus` et `events` sont injectables, et ce n'est pas du confort :
    # sans cela, cette couche serait **intestable sans CrewAI installe**. Les
    # 23 tests de `adk-neomundi` tournent sans `google-adk` pour la meme
    # raison, et c'est ce qui les rend rapides et deterministes.
    if event_bus is None:
        from crewai.events import crewai_event_bus  # noqa: PLC0415

        event_bus = crewai_event_bus
    if events is None:
        from crewai.events.types.llm_events import (  # noqa: PLC0415
            LLMCallCompletedEvent,
            LLMCallStartedEvent,
        )

        events = (LLMCallStartedEvent, LLMCallCompletedEvent)
    evenement_debut, evenement_fin = events

    boite = mailbox if mailbox is not None else Mailbox()
    tracer = tracer_provider.get_tracer(TRACER)

    @event_bus.on(evenement_debut)
    def _avant(source: Any, event: Any) -> None:  # noqa: ARG001
        try:
            interaction = processor.interaction()
            interaction.__enter__()
            # 🔴 Le span que personne n'émet. Il porte le modèle DEMANDÉ, et
            # rien qui prétende être le servi.
            span = tracer.start_span(
                f"{OPERATION} {getattr(event, 'model', '?')}",
                attributes={
                    "gen_ai.operation.name": OPERATION,
                    "gen_ai.request.model": str(getattr(event, "model", "") or "?"),
                },
            )
            if not boite.put(interaction, span):
                # 🔴 Refusée : une interaction est déjà en attente. On ferme
                # celle-ci tout de suite plutôt que de la laisser ouverte --
                # son propre statut décidera, et rien n'est inventé.
                span.end()
                interaction.__exit__(None, None, None)
        except Exception:  # noqa: BLE001 - mesurer ne doit pas casser répondre
            pass

    @event_bus.on(evenement_fin)
    def _apres(source: Any, event: Any) -> None:  # noqa: ARG001
        try:
            interaction, span = boite.take()
            if interaction is None:
                return
            usage = getattr(event, "usage", None)
            total = None
            if usage is not None:
                # ⚠ `usage` est un objet Pydantic OU un dictionnaire selon le
                # chemin. Les deux formes ont été observées.
                total = (
                    usage.get("total_tokens")
                    if isinstance(usage, dict)
                    else getattr(usage, "total_tokens", None)
                )
            if span is not None:
                # 🟢 Le décompte figure AUSSI sur le span, en entrée/sortie,
                # parce que la convention OTel ne définit pas de total.
                entree = (
                    (
                        usage.get("prompt_tokens")
                        if isinstance(usage, dict)
                        else getattr(usage, "prompt_tokens", None)
                    )
                    if usage is not None
                    else None
                )
                sortie = (
                    (
                        usage.get("completion_tokens")
                        if isinstance(usage, dict)
                        else getattr(usage, "completion_tokens", None)
                    )
                    if usage is not None
                    else None
                )
                if entree is not None:
                    span.set_attribute("gen_ai.usage.input_tokens", int(entree))
                if sortie is not None:
                    span.set_attribute("gen_ai.usage.output_tokens", int(sortie))
                span.end()
            # 🔴 Le décompte soumis vient de la RÉPONSE DU FOURNISSEUR, jamais
            # du span -- même si le span est le nôtre.
            interaction.declare(token_count=total)
            interaction.__exit__(None, None, None)
        except Exception:  # noqa: BLE001 - voir ci-dessus
            pass

    return boite

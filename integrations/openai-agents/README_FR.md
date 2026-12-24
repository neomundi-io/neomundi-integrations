<div align="center">

[![English](https://img.shields.io/badge/EN-English-6b7280?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-2563eb?style=flat-square)](README_FR.md)

# OpenAI Agents SDK × NeoMundi

> 🟢 **Vous arrivez ? Commencez par [Getting Started — From Integration to Verifiable Evidence](https://github.com/neomundi-io/neomundi-integrations/blob/main/GETTING_STARTED.md).** C'est la **source de vérité unique** de tout le parcours : versions exactes, commandes exécutables, sorties mesurées, erreurs courantes — et 🔴 **quelles étapes restent bloquées, et pourquoi**.

**Mesurer chaque appel de modèle que fait la boucle de votre agent, y compris celui qui décide d'un outil et celui qui lit son résultat. Un processeur de traces à côté de ceux que vous avez déjà, la latence que le SDK a enregistrée, et uniquement des comptes de jetons publiés par le fournisseur.**

**[Démarrage](#démarrage)** · **[Ce qu'il refuse de faire](#refus)** · **[Notebook](notebooks/quickstart.ipynb)** · **[Limites](LIMITATIONS.md)** · **[Coût](#ce-que-ça-coûte)**

</div>

---

> **Niveau de preuve : E2.** Quatre appels de modèle d'une vraie exécution
> d'`Agent`, par le vrai `Runner` sur `OpenAIResponsesModel` contre le
> `/v1/responses` d'un Ollama local, ont été mesurés sur le compte de
> vérification du service le 2026-11-26 et relus depuis l'API comme
> persistés : 4/4, `measurement_version` 3.5.0 servie. Une
> exécution avec outil a produit deux appels de modèle, mesurés tous les
> deux. Preuve : [`evidence/e2_qualification_20261126T140137Z.json`](evidence/e2_qualification_20261126T140137Z.json). Voir
> [LIMITATIONS.md §9](LIMITATIONS.md#9-evidence-level-e2-on-the-responses-route).

## Ce que c'est

`NeoMundiTraceProcessor` est un `TracingProcessor` de l'Agents SDK. Vous
l'installez une fois et il **s'ajoute** aux processeurs déjà enregistrés.
Pour chaque appel de modèle sur l'API Responses (la classe de modèle par
défaut du SDK), il prend trois choses. Le compte de jetons vient de
l'objet `Response` du fournisseur. La latence est `ended_at - started_at`
du span, telle que le SDK l'a enregistrée. L'agent et les outils viennent
de la boucle. Il soumet ensuite à `POST /v1/govern` via le SDK `neomundi`,
sur un thread dédié : l'agent ne l'attend jamais.

Une exécution qui utilise des outils fait un appel de modèle par étape, et
chacun est mesuré séparément. Les exécutions d'outils, les étapes d'agent,
les tours et le total de l'exécution sont signalés par leur nom et **pas**
mesurés : ce ne sont pas des appels de modèle, ou ce sont des sommes
d'appels déjà mesurés.

## Ce que ce n'est pas

- **Pas un moyen de mesurer les agents Chat Completions ou LiteLLM.** Leurs spans portent un dictionnaire d'usage reconstruit par le SDK. Il est rempli de zéros quand le fournisseur se tait, et sur la route LiteLLM nous l'avons mesuré portant une estimation locale (21/7/28) là où le fournisseur n'a rien publié. Ces spans sont refusés ([LIMITATIONS §1](LIMITATIONS.md#1-chat-completions-and-litellm-spans-are-refused--by-design)).
- **Pas un lecteur de traces exportées.** `export()` abandonne la `Response` du fournisseur. La mesure n'est possible qu'en processus, depuis un processeur.
- **Pas une mesure des outils.** L'exécution d'un outil n'a ni modèle ni compte de jetons : elle est nommée sur le résultat, jamais facturée.
- **Pas un traceur, un évaluateur ni un vérificateur de vérité.** Chaque soumission est une mesure facturée. NeoMundi vérifie l'intégrité et l'authenticité, pas la véracité d'une réponse.

## Installation

```bash
pip install openai-agents-neomundi
```

Python ≥ 3.11. Dépend de `openai-agents>=0.26.0,<0.27` (épinglé à la
version mineure dont la surface de traçage a été vérifiée) et de
`neomundi>=2.1.0,<3.0`.


🔴 **`pip install` ne livre ni `examples/`, ni `notebooks/`, ni `evidence/`.** Mesuré le 2026-12-01 sur les huit roues publiées : chacune livre son paquet et ses métadonnées, et **aucune** ne porte ces répertoires. Ils vivent dans le dépôt — [`integrations/openai-agents/`](https://github.com/neomundi-io/neomundi-integrations/tree/main/integrations/openai-agents) — donc tout chemin que cette page énonce par rapport à eux est un chemin du dépôt, pas un fichier que votre installation contient.
## Démarrage

⚠ **Un schéma de câblage, pas un programme exécutable.** Son `await` est au niveau du module : collé dans un fichier `.py`, il lève `SyntaxError: 'await' outside function` avant toute autre chose — placez-le dans un `async def` et appelez-le par `asyncio.run(...)`. Il suppose aussi votre propre `agent` et votre `Runner`. **Le bloc qui tourne tel qu'il est publié est juste en dessous**, et l'exemple plus complet est [`examples/01_offline_agent.py`](https://github.com/neomundi-io/neomundi-integrations/blob/main/integrations/openai-agents/examples/01_offline_agent.py) — 🔴 **dans le dépôt, pas dans la roue.**

```python
from openai_agents_neomundi import NeoMundiTraceProcessor

processor = NeoMundiTraceProcessor(
    api_key=..., base_url="https://api.neomundi.io"
).install()  # add_trace_processor -- JAMAIS set_trace_processors

result = await Runner.run(agent, "Quel temps fait-il à Paris ?")

processor.flush()  # les soumissions tournent hors du thread de l'agent
for outcome in processor.outcomes:
    print(outcome.span_type, outcome.status, outcome.token_count, outcome.request_id)
```

### Exécutable tel qu'il est publié — sans clé, sans fournisseur, sans réseau

🟢 **Ne demande rien d'autre que `pip install openai-agents-neomundi`.** Le modèle est le vrai `OpenAIResponsesModel` de l'hôte ; seul son transport HTTP est bouchonné, donc les spans que le processeur lit sont ceux que le SDK Agents écrit vraiment.

🔴 **Les trois refus sont l'argument.** Un span de tour et un span de tâche sont des sommes d'appels déjà mesurés un par un, et un span d'agent n'est pas un appel de modèle — chacun est refusé **par son nom** plutôt que compté deux fois.

⚠ **Sur la route Chat Completions le décompte est refusé**, en `not_submitted_unverified_token_count` : le span de cette route ne se relie pas à la charge du fournisseur. C'est pourquoi ce bloc emploie la route Responses, celle par défaut du SDK.

```python
import asyncio

import httpx
from agents import Agent, OpenAIResponsesModel, Runner
from openai import AsyncOpenAI

from openai_agents_neomundi import NeoMundiTraceProcessor


def stub_provider() -> AsyncOpenAI:
    """No provider is called: the transport answers with a canned Responses reply."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "id": "resp_quickstart",
                "object": "response",
                "created_at": 1764300000,
                "model": "stub-model",
                "status": "completed",
                "output": [
                    {
                        "type": "message",
                        "id": "msg_1",
                        "role": "assistant",
                        "status": "completed",
                        "content": [{"type": "output_text", "text": "Paris.", "annotations": []}],
                    }
                ],
                "parallel_tool_calls": True,
                "tool_choice": "auto",
                "tools": [],
                # The counts a PROVIDER would have declared.
                "usage": {
                    "input_tokens": 11,
                    "input_tokens_details": {"cached_tokens": 0},
                    "output_tokens": 3,
                    "output_tokens_details": {"reasoning_tokens": 0},
                    "total_tokens": 14,
                },
            },
        )

    return AsyncOpenAI(
        api_key="not-a-real-key",
        base_url="https://provider.example.invalid/v1",
        max_retries=0,
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )


processor = NeoMundiTraceProcessor(submit=False).install()  # no key: nothing is sent

agent = Agent(
    name="quickstart-agent",
    instructions="Answer in one word.",
    model=OpenAIResponsesModel(model="stub-model", openai_client=stub_provider()),
)
result = asyncio.run(Runner.run(agent, "Capital of France?"))
processor.flush()  # submissions run off the agent's thread

print("final_output :", result.final_output)
for outcome in processor.outcomes:
    line = f"{outcome.span_type:<18} {outcome.status}"
    if outcome.token_count is not None:
        line += f" tokens={outcome.token_count} ({outcome.token_source})"
    print(line)
```

Il imprime exactement ceci :

```
final_output : Paris.
ResponseSpanData   not_submitted_local_only tokens=14 (provider_response_usage_total)
TurnSpanData       not_submitted_aggregate_span
AgentSpanData      not_submitted_not_a_model_call
TaskSpanData       not_submitted_aggregate_span
```

### D'où vient une vraie clé

**Demandez-en une sur <https://neomundi.io/contact-us/>** — vérifié joignable,
et c'est la seule voie que cette page affirme. ⚠ Ce n'est **pas** une
affirmation qu'aucune autre voie n'existe : c'est celle vers laquelle nous
pouvons vous orienter aujourd'hui.

🟢 **Vous n'en avez pas besoin pour évaluer ce paquet.** La suite de tests hors
ligne ne demande aucun identifiant, et la preuve versionnée dans `evidence/` se
contrôle sans compte.


🔴 **N'utilisez pas `set_trace_processors([processor])`.** Cette fonction
*remplace* la liste. Elle retire en silence l'exportateur du SDK vers le
tableau de bord OpenAI, et tout processeur que votre application avait
enregistré.

D'abord gratuitement : `NeoMundiTraceProcessor(submit=False)` ne demande
aucune clé, n'ouvre aucun socket, et indique lesquels de vos appels
seraient mesurés. Exécutables, hors ligne :
[`examples/01_offline_agent.py`](examples/01_offline_agent.py) et le
[notebook](notebooks/quickstart.ipynb).

Deux lignes, sans clé, et vous le voyez se produire : [`examples/03_the_count_you_see.py`](examples/03_the_count_you_see.py)
fait tourner un agent dont le fournisseur ne publie aucun usage — le run annonce
**0 jeton**, et le processeur le refuse, car un dictionnaire rempli de zéros
n'est pas un décompte.

## Refus

Chaque span se termine par un `Outcome` au statut explicite. Rien n'est
soumis, et rien n'est facturé, quand :

| Statut | Pourquoi |
|---|---|
| `not_submitted_unverified_token_count` | un span de génération Chat Completions / LiteLLM ; le fournisseur n'a publié aucun usage ou un usage partiel ; ou `AnyLLMModel` est chargé, et il reconstruit les objets `Response` |
| `not_submitted_no_provider_response` | l'exécution n'enregistre pas les données sensibles (`trace_include_sensitive_data=False`) : le span ne porte aucun objet du fournisseur |
| `not_submitted_aggregate_span` | un span de tour ou de tâche : une somme d'appels déjà mesurés |
| `not_submitted_not_a_model_call` | une exécution d'outil, une étape d'agent, un transfert ou un garde-fou, nommé sur le résultat |
| `not_submitted_unsupported_span` | parole, transcription, ou type de span inconnu |
| `not_submitted_application_error` | l'appel de modèle a échoué, ou la réponse n'est pas complète |
| `not_submitted_no_latency` | le span n'a pas de début et de fin exploitables |
| `skipped_sampling` / `not_submitted_local_only` | exclu par `sample_rate` / `submit=False` |
| `not_submitted_queue_full` / `not_submitted_processor_closed` | abandonné plutôt que de bloquer l'agent / après `shutdown()` |
| `not_submitted_transport_error` | l'API était injoignable, et votre exécution n'a pas été affectée |

Aucune exception de ce paquet n'atteint votre agent. Les résultats ne
portent ni prompt, ni réponse, ni entrée ou sortie d'outil, ni clé. Ils ne
portent que des longueurs, des noms et des identifiants.
[`examples/02_refusals.py`](examples/02_refusals.py) montre chaque refus
sur une exécution réelle.

## Ce que ça coûte

🔴 **Chaque observation soumise est décomptée selon les conditions de votre offre.**
**Chaque appel de modèle soumis compte séparément.** Si l’agent appelle
le modèle avant et après un outil, soumettre les deux appels produit deux
observations. `sample_rate` (par défaut `1.0`) est déterministe sur
l'identifiant du span. **Coupe-circuit :** `processor.sample_rate = 0.0`,
immédiat. Installer un second processeur retire le premier : relancer une
cellule de notebook ne facture pas deux fois.

## État réel

| | |
|---|---|
| Suite hors ligne | 46 tests, verts sous Python 3.12 / Linux en local ; la CI exécute 3.11–3.13 sous Linux, macOS, Windows |
| Exécution réelle | **E2** : 4 observations soumises à `https://api.neomundi.io`, 4/4 relues comme persistées (2026-11-26, Python 3.12, `neomundi` 2.1.0). Voir [`evidence/`](evidence/) |
| Maturité | bêta |

Lisez [LIMITATIONS.md](LIMITATIONS.md) avant de tirer une conclusion d'un score.

## Licence

Apache-2.0. Voir [LICENSE](../../LICENSE).

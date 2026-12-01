<div align="center">

[![English](https://img.shields.io/badge/EN-English-6b7280?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-2563eb?style=flat-square)](README_FR.md)

# Microsoft Agent Framework × NeoMundi

> 🟢 **Vous arrivez ? Commencez par [Getting Started — From Integration to Verifiable Evidence](https://github.com/neomundi-io/neomundi-integrations/blob/main/GETTING_STARTED.md).** C'est la **source de vérité unique** de tout le parcours : versions exactes, commandes exécutables, sorties mesurées, erreurs courantes — et 🔴 **quelles étapes restent bloquées, et pourquoi**.

**Une mesure comportementale signée de chaque appel au modèle que fait votre agent, depuis un seul middleware.**

**[Démarrage](#démarrage)** · **[Ce qu'il refuse de faire](#refus)** · **[Notebook](notebooks/quickstart.ipynb)** · **[Limites](LIMITATIONS.md)** · **[Coût](#ce-que-ça-coûte)**

</div>

---

> **Niveau de preuve E2.** Deux mesures réelles le 2026-11-27, par un
> vrai client Agent Framework contre la route compatible OpenAI d'un
> fournisseur, **toutes deux relues depuis l'API NeoMundi comme
> persistées** en `measurement_version 3.5.0`. Plus 21 tests hors ligne
> sur le vrai pipeline de middleware. Voir
> [LIMITATIONS §10](LIMITATIONS.md#10-evidence-level-e2--and-what-it-does-not-cover).

## Ce que c'est

[Microsoft Agent Framework](https://learn.microsoft.com/fr-fr/agent-framework/overview/)
succède à Semantic Kernel et AutoGen. Il expose une couche
`ChatMiddleware` qui **encadre** chaque appel au modèle.

Ce paquet y place une mesure NeoMundi. Attachez-le une fois à un client
de conversation et chaque appel qu'il fait est mesuré — avec le décompte
de jetons du fournisseur et la latence que l'appel a réellement prise.

```
votre agent  ──▶  ChatMiddleware  ──▶  le fournisseur
                        │
                        └──▶  NeoMundi : 5 signaux, avec provenance
```

## Installation

```bash
pip install agent-framework-neomundi
```

Python 3.11 ou plus récent. Deux dépendances : `agent-framework-core` et
`neomundi`.

⚠ **Le démarrage rapide ci-dessous utilise le connecteur OpenAI**, qui
n'est pas l'une de ces deux dépendances. Installez-le avec l'extra
`examples` :

```bash
pip install "agent-framework-neomundi[examples]"
```

Sans lui, `from agent_framework.openai import …` lève
`ModuleNotFoundError` en nommant `agent-framework-openai`.

🟢 **Pas le méta-paquet.** `pip install agent-framework` en tire une
trentaine — Copilot Studio, Foundry, Bedrock, Redis, un bac à sable WASM.
Ce middleware n'en a besoin d'aucun : il dépend de `agent-framework-core`
seul.


🔴 **`pip install` ne livre ni `examples/`, ni `notebooks/`, ni `evidence/`.** Mesuré le 2026-12-01 sur les huit roues publiées : chacune livre son paquet et ses métadonnées, et **aucune** ne porte ces répertoires. Ils vivent dans le dépôt — [`integrations/agent-framework/`](https://github.com/neomundi-io/neomundi-integrations/tree/main/integrations/agent-framework) — donc tout chemin que cette page énonce par rapport à eux est un chemin du dépôt, pas un fichier que votre installation contient.
## Démarrage

⚠ **Un schéma de câblage, pas un programme exécutable.** Son `await` est au niveau du module : collé dans un fichier `.py`, il lève `SyntaxError: 'await' outside function` avant toute autre chose — placez-le dans un `async def` et appelez-le par `asyncio.run(...)`. Il exige aussi une vraie clé et un fournisseur. **Le bloc qui tourne tel qu'il est publié est juste en dessous**, et l'exemple plus complet est [`examples/01_measured_call.py`](https://github.com/neomundi-io/neomundi-integrations/blob/main/integrations/agent-framework/examples/01_measured_call.py), 🔴 **dans le dépôt, pas dans la roue**, et il demande l'extra `examples` (`agent-framework-openai`, `httpx`).

```python
from agent_framework.openai import OpenAIChatCompletionClient
from agent_framework_neomundi import NeoMundiChatMiddleware
from neomundi import NeoMundiClient

mesure = NeoMundiChatMiddleware(
    client=NeoMundiClient(api_key=..., base_url="https://api.neomundi.io"),
)

chat = OpenAIChatCompletionClient(model="gpt-4o-mini", middleware=[mesure])

reponse = await chat.get_response("Quelle est la capitale de la France ?")

issue = mesure.last_outcome
print(issue.status)  # submitted, ou le refus nommé
print(issue.request_id)  # votre clé de corrélation
print(issue.token_count)  # le nombre du fournisseur, jamais le nôtre
```

### Exécutable tel qu'il est publié — sans clé, sans fournisseur, sans réseau

🟢 **Ne demande rien d'autre que `pip install agent-framework-neomundi`.** Le client de conversation est un `BaseChatClient` de l'API publique de l'hôte : aucun paquet de fournisseur, aucun identifiant.

⚠ **Lisez `token_source`.** Il dit `framework_sum`, et non un total de fournisseur : Agent Framework rend un décompte d'entrée et un de sortie, et la somme est celle du cadre, pas un total qu'un fournisseur aurait déclaré.

```python
import asyncio

from agent_framework import (
    BaseChatClient,
    ChatMiddlewareLayer,
    ChatResponse,
    Message,
    UsageDetails,
)

from agent_framework_neomundi import NeoMundiChatMiddleware


class StubChatClient(ChatMiddlewareLayer, BaseChatClient):
    """A chat client that answers from memory. No provider, no key, no network."""

    async def _inner_get_response(self, *, messages, stream, options, **kwargs):
        return ChatResponse(
            messages=Message("assistant", ["Paris."]),
            model="stub-model",
            finish_reason="stop",
            # The counts a PROVIDER would have declared.
            usage_details=UsageDetails(input_token_count=11, output_token_count=3),
        )


async def main() -> None:
    measure = NeoMundiChatMiddleware(submit=False)  # no key: nothing is sent
    chat = StubChatClient(middleware=[measure])

    await chat.get_response("What is the capital of France?")

    outcome = measure.last_outcome
    print("status      :", outcome.status)
    print("token_count :", outcome.token_count, outcome.token_source)
    print("reason      :", outcome.reason)


asyncio.run(main())
```

Il imprime exactement ceci :

```
status      : not_submitted_local_only
token_count : 14 framework_sum
reason      : submit=False or no client: nothing left the process
```

### D'où vient une vraie clé

**Demandez-en une sur <https://neomundi.io/contact-us/>** — vérifié joignable,
et c'est la seule voie que cette page affirme. ⚠ Ce n'est **pas** une
affirmation qu'aucune autre voie n'existe : c'est celle vers laquelle nous
pouvons vous orienter aujourd'hui.

🟢 **Vous n'en avez pas besoin pour évaluer ce paquet.** La suite de tests hors
ligne ne demande aucun identifiant, et la preuve versionnée dans `evidence/` se
contrôle sans compte.


Rien d'autre ne change dans votre application. La réponse arrive à votre
code exactement comme avant, et avant toute mesure.

## Refus

🔴 **Les refus sont la partie qui mérite d'être lue.** Un produit de
mesure qui comble un trou en silence vaut moins qu'un produit qui dit
qu'il ne peut pas mesurer.

| Statut | Quand |
|---|---|
| `not_submitted_no_token_count` | le fournisseur n'en a publié aucun, donc le framework a laissé `usage_details` absent. **Nous n'en inventons pas.** |
| `not_submitted_invalid_token_count` | `usage_details` était là mais sans entier positif exploitable |
| `not_submitted_streaming` | un appel en flux : l'usage n'existe qu'une fois le flux consommé, et ce middleware reprend la main avant |
| `not_submitted_local_only` | `submit=False`, ou aucun client — rien n'a quitté le processus |
| `not_submitted_no_result` | `call_next()` n'a rien rendu d'exploitable |
| `not_submitted_application_error` | **votre** appel a échoué. Consigné, puis relancé — l'avaler vous cacherait une panne |
| `not_submitted_transport_error` | l'API de mesure était injoignable ou a refusé |
| `not_submitted_internal_error` | nous avons échoué. Rapporté, jamais levé dans votre application |

Exécutez-les : `python examples/02_refusals.py` fait quatre appels réels
et affiche le nombre facturé — zéro.

## Trois choses mesurées, pas supposées

🟢 **Agent Framework n'invente pas de décompte.** Le fournisseur publie
`11/7/18` → `usage_details` le porte. Le fournisseur ne publie rien →
`usage_details` vaut `None`. Les deux cas, en flux et hors flux, sur
1.26.0.

🔴 **Mais nous ne pouvons pas le vérifier appel par appel.** La charge
brute du fournisseur n'est pas atteignable à ce point d'accroche : le
contrôle que fait `litellm-neomundi` est donc impossible ici. Le décompte
est celui du framework, d'un framework mesuré comme n'en fabriquant pas —
c'est plus faible, et
[LIMITATIONS §1](LIMITATIONS.md#1--the-token-count-is-the-frameworks-and-it-is-not-verified-per-call)
le dit en entier.

🔴 **Une exception de middleware atteint l'hôte.** Le framework n'isole
pas les pannes de middleware : cette intégration attrape donc tout
elle-même. Quatre modes de défaillance distincts sont testés.

## Ce que ça coûte

Chaque observation soumise est une mesure **facturée**. Il n'existe
aucune route de traçage seul.

🟢 Les refus ne coûtent rien : aucune connexion n'est ouverte vers l'API
de mesure. Il n'y a pas d'échantillonnage en 0.1.0 — choisissez donc ce
à quoi vous l'attachez.

## Ce que ce n'est pas

- **Ni Copilot Studio ni Microsoft Foundry.** Des connecteurs vers les
  deux existent dans le framework ; qu'un appel qui passe par eux fasse
  apparaître l'usage à cette couche est **non testé**.
  [LIMITATIONS §7](LIMITATIONS.md#7--this-does-not-cover-copilot-studio-or-microsoft-foundry).
- **Pas une mesure des exécutions d'agent ni des appels d'outils.**
  Seulement les invocations de conversation. Une exécution d'agent avec
  trois appels au modèle rend trois issues, et aucun agrégat.
- **Pas vérifié sur tous les connecteurs.** Un seul a été sondé : OpenAI
  Chat Completions.
  [LIMITATIONS §2](LIMITATIONS.md#2--only-one-connector-was-measured).
- **Pas un vérificateur de vérité.** NeoMundi vérifie l'intégrité et
  l'authenticité, pas l'exactitude d'une réponse.

## Pour aller plus loin

[Limites](LIMITATIONS.md) · [Valeur et ROI](VALUE.md) ·
[Notebook](notebooks/quickstart.ipynb) · [Exemples](examples/) ·
[Journal des modifications](CHANGELOG.md) ·
[Bibliothèque d'intégrations](../../README_FR.md)

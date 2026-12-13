<div align="center">

[![English](https://img.shields.io/badge/EN-English-6b7280?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-2563eb?style=flat-square)](README_FR.md)

# LiteLLM × NeoMundi

> 🟢 **Vous arrivez ? Commencez par [Getting Started — From Integration to Verifiable Evidence](https://github.com/neomundi-io/neomundi-integrations/blob/main/GETTING_STARTED.md).** C'est la **source de vérité unique** de tout le parcours : versions exactes, commandes exécutables, sorties mesurées, erreurs courantes — et 🔴 **quelles étapes restent bloquées, et pourquoi**.

**Mesurer chaque complétion qui passe par LiteLLM — dans votre application ou dans le Proxy — avec un seul logger, et jamais un décompte de jetons que le fournisseur n'a pas publié.**

**[Démarrage](#démarrage)** · **[Ce qu'il refuse](#refus)** · **[Notebook](notebooks/quickstart.ipynb)** · **[Limites](LIMITATIONS.md)** · **[Coût](#ce-que-ça-coûte)**

</div>

---

> **Niveau de preuve : E2.** Quatre complétions réelles, par la route
> compatible OpenAI de LiteLLM vers un modèle Ollama local, ont été
> mesurées sur le compte de vérification du service le 2026-11-26 et
> relues depuis l'API comme persistées : 4/4, `measurement_version` 3.5.0
> servie, 0,12 CHF. Deux autres phases ont été refusées sur des appels
> réels et n'ont rien facturé : la route native `ollama/` de LiteLLM, dont
> le compte ne peut pas être prouvé comme celui du fournisseur, et un
> embedding. Preuve : [`evidence/e2_qualification_20261126T094917Z.json`](evidence/e2_qualification_20261126T094917Z.json). Voir
> [LIMITATIONS.md §9](LIMITATIONS.md#9-evidence-level-e2-on-one-route).

## Ce que c'est

`NeoMundiLogger` est un `CustomLogger` LiteLLM. Attaché une fois, il soumet
chaque complétion que LiteLLM rapporte à `POST /v1/govern`, avec la latence
que LiteLLM a observée autour de l'appel et le décompte de jetons **publié
par le fournisseur**. Il pilote le SDK `neomundi` et n'en réimplémente rien.

Ce qu'il ajoute à un logger ordinaire : quand le fournisseur ne publie
rien, LiteLLM remplit l'usage avec `0` ou avec l'estimation de son propre
tokenizer, indiscernables d'un vrai décompte. Ce logger vérifie chaque
décompte dans la charge brute du fournisseur et **refuse** ce qu'il n'y
retrouve pas.

## Ce que ce n'est pas

- **Pas un évaluateur.** Il transporte des mesures ; il ne les interprète pas.
- **Pas un traceur.** Il n'existe pas de route de traçage seul : chaque soumission est une observation facturée.
- **Pas un vérificateur de vérité.** NeoMundi vérifie l'intégrité et l'authenticité, pas l'exactitude d'une réponse.
- **Pas un compteur de coût.** Le `response_cost` de LiteLLM vient d'une grille tarifaire ; il est rapporté, et non envoyé sauf demande explicite.

## Installation

```bash
pip install litellm-neomundi
```

Python ≥ 3.11. Dépend de `litellm>=1.111.0,<2.0` et `neomundi>=2.1.0,<3.0`.


🔴 **`pip install` ne livre ni `examples/`, ni `notebooks/`, ni `evidence/`.** Mesuré le 2026-12-01 sur les huit roues publiées : chacune livre son paquet et ses métadonnées, et **aucune** ne porte ces répertoires. Ils vivent dans le dépôt — [`integrations/litellm/`](https://github.com/neomundi-io/neomundi-integrations/tree/main/integrations/litellm) — donc tout chemin que cette page énonce par rapport à eux est un chemin du dépôt, pas un fichier que votre installation contient.
## Démarrage

⚠ **Un schéma de câblage, pas un programme exécutable.** Il suppose une vraie clé et un fournisseur joignable par LiteLLM. **Le bloc qui tourne sur une installation nue est juste en dessous.**

```python
logger = NeoMundiLogger(api_key=..., base_url="https://api.neomundi.io")
litellm.callbacks = [logger]
answer = litellm.completion(model="ollama_chat/llama3.2", messages=messages)
```

### Exécutable tel qu'il est publié — sans clé, sans fournisseur, sans réseau

🟢 **Ne demande rien d'autre que `pip install litellm-neomundi`.**
`mock_response` est une fonctionnalité de LiteLLM lui-même : il construit la
réponse, donc aucun fournisseur n'est appelé et rien ne quitte le processus.

```python
import time

import litellm

from litellm_neomundi import NeoMundiLogger

logger = NeoMundiLogger(submit=False)  # sans cle : rien ne quitte le processus
litellm.callbacks = [logger]

reply = litellm.completion(
    model="gpt-4o-mini",
    messages=[{"role": "user", "content": "hi"}],
    mock_response="Hello.",
)

# LiteLLM rend ses rappels sur un fil de travail ; le logger n a pas de flush().
for _ in range(500):
    if logger.last_outcome is not None:
        break
    time.sleep(0.01)

print("LiteLLM annonce  :", reply.usage.total_tokens, "jetons")
print("statut NeoMundi  :", logger.last_outcome.status)
print("pourquoi         :", logger.last_outcome.reason)
```

Il imprime exactement ceci — 🔴 **et le refus est l'argument** : LiteLLM vous
montre un nombre qu'aucun fournisseur n'a déclaré.

```
LiteLLM annonce  : 30 jetons
statut NeoMundi  : not_submitted_unverified_token_count
pourquoi         : the provider's raw payload is not JSON
```

### D'où vient une vraie clé

**Demandez-en une sur <https://neomundi.io/contact-us/>** — vérifié joignable,
et c'est la seule voie que cette page affirme. ⚠ Ce n'est **pas** une
affirmation qu'aucune autre voie n'existe : c'est celle vers laquelle nous
pouvons vous orienter aujourd'hui.

🟢 **Vous n'en avez pas besoin pour évaluer ce paquet.** La suite de tests hors
ligne ne demande aucun identifiant, et la preuve versionnée dans `evidence/` se
contrôle sans compte.


Gratuit d'abord : `NeoMundiLogger(submit=False)` ne demande aucune clé,
n'ouvre aucune socket et exécute toutes les vérifications — vous voyez
combien de vos complétions seraient mesurées avant de dépenser quoi que ce
soit.

Deux lignes, sans clé, et vous le voyez se produire : [`examples/03_the_count_you_see.py`](examples/03_the_count_you_see.py)
montre LiteLLM annoncer un nombre de jetons qu'**aucun fournisseur n'a publié**,
et le logger le refuser.

Dans le **Proxy LiteLLM**, placez une instance dans un module et
référencez-la sous `litellm_settings.callbacks` dans `config.yaml`. Lisez
d'abord [LIMITATIONS §2](LIMITATIONS.md#2-async-streams-are-never-measured) :
les flux asynchrones sont refusés.

### Quel modèle la mesure nomme

`Outcome.model_name` est le modèle dont le **fournisseur dit qu'il a servi
l'appel** quand LiteLLM porte ce nom — mesuré dans tous les modes, simple et
en flux, synchrone et asynchrone. `Outcome.model_source` dit lequel c'est :
`"served"`, ou `"asked"` quand le fournisseur n'en nomme aucun et que le
modèle demandé est conservé. 🔴 **Jamais une supposition.**

Cela compte derrière une passerelle, un alias ou un repli, où le modèle qui
répond n'est pas celui demandé. La mesure ne porte **qu'un** nom : le servi
remplace le demandé, il ne s'y ajoute pas —
[LIMITATIONS §8](LIMITATIONS.md#8-model_name-is-the-model-that-served-the-call-when-litellm-carries-it).

### OVHcloud AI Endpoints

Pas de paquet séparé : OVHcloud AI Endpoints est l'un des fournisseurs
derrière LiteLLM, et ce logger s'y attache sans changement. LiteLLM 1.112.2
embarque une route native `ovhcloud/` dont l'URL de base par défaut est
`https://oai.endpoints.kepler.ai.cloud.ovh.net/v1` ; OVHcloud documente le
service comme compatible OpenAI, donc la route `openai/` pointée sur cette
URL fonctionne aussi.

```python
import litellm
from litellm_neomundi import NeoMundiLogger

logger = NeoMundiLogger(submit=False)  # gratuit d'abord : ni clé, ni socket vers NeoMundi
litellm.callbacks = [logger]

# Appels simples : la route native de LiteLLM. Lit OVHCLOUD_API_KEY dans l'environnement.
answer = litellm.completion(model="ovhcloud/Meta-Llama-3_3-70B-Instruct", messages=messages)

# Flux : la route compatible OpenAI, en demandant le bloc d'usage.
stream = litellm.completion(
    model="openai/Meta-Llama-3_3-70B-Instruct",
    api_base="https://oai.endpoints.kepler.ai.cloud.ovh.net/v1",
    api_key=ovh_key,
    messages=messages,
    stream=True,
    stream_options={"include_usage": True},
)
```

Ce que la suite prouve, hors ligne seulement
([`tests/test_ovhcloud_recipe.py`](tests/test_ovhcloud_recipe.py)) :

| Réponse au format OVHcloud | Résultat |
|---|---|
| `usage` publié, route native | `submitted`, avec le `request_id` NeoMundi |
| `usage` publié, route `openai/`, simple ou en flux avec `include_usage` | mesuré |
| pas de `usage`, `usage` avec `prompt_tokens` seul, ou tout à zéro | `not_submitted_unverified_token_count`, rien n'est envoyé |

🔴 **C'est du E1 : la forme de la réponse, pas OVHcloud.** Aucun appel à
OVHcloud n'a été fait. Qu'OVHcloud publie `usage` pour chaque modèle, et en
flux, n'est pas établi — lisez
[LIMITATIONS §11](LIMITATIONS.md#11-ovhcloud-ai-endpoints-e1-only-and-the-native-route-refuses-streams)
avant de vous y fier. Le `request_id` est l'endroit où ce paquet s'arrête :
c'est la clé de l'observation dans l'API NeoMundi. En produire un Evidence
Pack n'est pas possible pour un développeur aujourd'hui —
[GETTING_STARTED §7](../../GETTING_STARTED.md#7-verify-evidence-packs-independently--no-key-no-account).

## Refus

| Situation | Statut | Envoyé à NeoMundi |
|---|---|---|
| Le fournisseur n'a publié aucun décompte (LiteLLM dit `0` ou estime) | `not_submitted_unverified_token_count` | rien |
| Flux asynchrone : la charge du fournisseur est hors de portée du logger | `not_submitted_unverified_token_count` | rien |
| LiteLLM n'a fourni aucun début/fin exploitable | `not_submitted_no_latency` | rien |
| LiteLLM a répondu depuis son cache | `not_submitted_cache_hit` | rien |
| Votre appel LLM a échoué | `not_submitted_application_error` | rien ; votre exception est intacte |
| Embedding, image ou autre appel non conversationnel | `not_submitted_unsupported_call` | rien |
| `sample_rate` a exclu l'appel | `skipped_sampling` | rien |
| `submit=False` | `not_submitted_local_only` | rien |
| L'API NeoMundi a échoué ou est injoignable | `not_submitted_transport_error` | tenté ; votre appel est intact |

Aucune exception de ce logger n'atteint votre application — testé sous huit
pannes d'API distinctes et des entrées malformées.

## Ce que ça coûte

🔴 **Chaque observation soumise est une mesure facturée** (0,030 CHF en
TIER_03). `sample_rate` vaut `1.0` par défaut, et une passerelle voit tous
les appels de toutes les applications derrière elle. Baissez-le avant la
mise en service ; la décision est déterministe en `litellm_call_id`.

**Coupe-circuit :** `logger.sample_rate = 0.0` — immédiat. Ne comptez pas
sur `litellm.callbacks = []` : LiteLLM garde le logger enregistré après
cela ([LIMITATIONS §4](LIMITATIONS.md#4-replacing-or-removing-the-logger-is-not-what-it-looks-like)).

## État, honnêtement

| | |
|---|---|
| Suite hors ligne | 70 tests, verts sur Python 3.12 / Linux en local ; la CI couvre 3.11–3.13 sur Linux, macOS, Windows |
| Exécution réelle | **E2** : 4 observations soumises à `https://api.neomundi.io`, 4/4 relues comme persistées (2026-11-26, Python 3.12, `neomundi` 2.1.0). Voir [`evidence/`](evidence/) |
| Maturité | bêta |

Lisez [LIMITATIONS.md](LIMITATIONS.md) avant de tirer une conclusion d'un score.

## Le voir mesure

Une demonstration en ligne du sujet de cette integration, la provenance des
decomptes de jetons a travers LiteLLM, se trouve sur
[neomundi.io/demo-12](https://neomundi.io/demo-12). La page renvoie vers ses
sources et porte sa propre section sur ce qu'elle n'etablit pas.

## Licence

Apache-2.0. Voir [LICENSE](../../LICENSE).

<div align="center">

[![English](https://img.shields.io/badge/EN-English-6b7280?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-2563eb?style=flat-square)](README_FR.md)

# MLflow × NeoMundi

> 🟢 **Vous arrivez ? Commencez par [Getting Started — From Integration to Verifiable Evidence](https://github.com/neomundi-io/neomundi-integrations/blob/main/GETTING_STARTED.md).** C'est la **source de vérité unique** de tout le parcours : versions exactes, commandes exécutables, sorties mesurées, erreurs courantes — et 🔴 **quelles étapes restent bloquées, et pourquoi**.

**Mesurer les appels de modèle que MLflow trace déjà, et retrouver chaque mesure sur la trace MLflow. Une fonction à côté de vos propres processeurs de spans, la latence que MLflow a enregistrée, et uniquement des comptes de jetons publiés par le fournisseur.**

**[Démarrage](#démarrage)** · **[Ce qu'il refuse de faire](#refus)** · **[Notebook](notebooks/quickstart.ipynb)** · **[Limites](LIMITATIONS.md)** · **[Coût](#ce-que-ça-coûte)**

</div>

---

> **Niveau de preuve : E2.** Quatre appels de modèle réels, tracés par le
> vrai `mlflow.openai.autolog()` contre le `/v1` compatible OpenAI d'un
> Ollama local, ont été mesurés sur le compte de vérification du service
> le 2026-11-26 et relus depuis l'API comme persistés : 4/4,
> `measurement_version` 3.5.0 servie, 0,12 CHF. Deux autres phases ont été
> refusées sur des spans réels et n'ont rien facturé : un flux sans usage,
> et un span portant un compte d'origine inconnue. Preuve :
> [`evidence/e2_qualification_20261126T165539Z.json`](evidence/e2_qualification_20261126T165539Z.json). Voir [LIMITATIONS.md §8](LIMITATIONS.md#8-evidence-level-e2-one-writer-one-provider).

## Ce que c'est

`NeoMundiMlflowProcessor` enregistre **une fonction** auprès du point
d'extension public de MLflow, `mlflow.tracing.configure(span_processors=[...])`.
Elle est **ajoutée après** vos processeurs, et MLflow l'appelle pour
chaque span qu'il termine. Pour chaque appel de modèle écrit par
l'autolog `openai` de MLflow, elle prend trois choses :

- le compte de jetons, le `total_tokens` du fournisseur lui-même, que
  MLflow recopie dans `mlflow.chat.tokenUsage` ;
- la latence, le `end_time_ns - start_time_ns` que MLflow a enregistré
  sur le span ;
- le modèle servi.

Elle soumet ensuite à `POST /v1/govern` de NeoMundi via le SDK `neomundi`,
sur un thread de travail, pour que votre appel n'attende jamais. Puis elle
écrit le `request_id` et la `measurement_version` NeoMundi **sur la trace
MLflow**, sous forme d'étiquettes. Vous ouvrez la trace dans l'interface
MLflow et vous y trouvez l'observation qui l'a mesurée.

Tous les autres spans reçoivent aussi un résultat, avec un statut nommé.
Les spans agent, chaîne, workflow et tâche sont des agrégats. Outils,
retrievers et embeddings ne sont pas des appels de modèle. Un compte écrit
par une autre instrumentation n'est pas vérifié.

## Ce que ce n'est pas

- **Pas une mesure de tous les autologs MLflow.** MLflow range sous un même attribut les comptes de jetons de nombreux auteurs, et certains ne viennent pas du fournisseur. Nous avons mesuré trois cas où le fournisseur ne publiait **rien** : le traceur de l'Agents SDK écrit `0/0/0`, le logger MLflow de LiteLLM écrit sa propre estimation (`14/7/21`), et LangChain recopie ce que le modèle de chat a calculé. Seul l'autolog `openai` recopie l'usage du fournisseur tel quel et le laisse absent quand il n'y en a pas ([LIMITATIONS §1](LIMITATIONS.md#1-only-the-openai-autolog-is-measured--by-design)).
- **Pas un processeur OpenTelemetry.** Un processeur ajouté au tracer provider de MLflow est perdu sans un mot au prochain `mlflow.set_experiment()`. Ce paquet utilise donc le point d'extension public de MLflow lui-même ([§2](LIMITATIONS.md#2-staying-attached-what-removes-the-hook)).
- **Pas un lecteur de l'agrégat de trace.** Le total de trace de MLflow additionne des appels déjà mesurés un par un.
- **Pas un traceur, un évaluateur ni un vérificateur de vérité.** Chaque soumission est une mesure facturée. NeoMundi vérifie l'intégrité et l'authenticité, pas la véracité d'une réponse.

## Installation

```bash
pip install mlflow-neomundi
```

Python ≥ 3.11. Dépend de `mlflow-tracing>=3.18.0,<3.19`, le paquet léger
qu'un `mlflow` complet inclut déjà, et de `neomundi>=2.1.0,<3.0`. MLflow
a besoin d'un stockage pour tracer : avec `mlflow-tracing` seul et sans
URI de suivi, il n'enregistre aucun span ([§5](LIMITATIONS.md#5-mlflow-must-be-able-to-trace)).


🔴 **`pip install` ne livre ni `examples/`, ni `notebooks/`, ni `evidence/`.** Mesuré le 2026-12-01 sur les huit roues publiées : chacune livre son paquet et ses métadonnées, et **aucune** ne porte ces répertoires. Ils vivent dans le dépôt — [`integrations/mlflow/`](https://github.com/neomundi-io/neomundi-integrations/tree/main/integrations/mlflow) — donc tout chemin que cette page énonce par rapport à eux est un chemin du dépôt, pas un fichier que votre installation contient.
## Démarrage

⚠ **Un schéma de câblage, pas un programme exécutable, et il exige deux choses que cette page ne disait pas.** Mesuré sur un `pip install mlflow-neomundi` nu : `mlflow.openai.autolog()` lève `ModuleNotFoundError: No module named 'openai'` — **`openai` n'est pas une dépendance de ce paquet** — et l'URI de suivi qu'il pose désigne un **serveur MLflow que vous devez faire tourner**. Il suppose aussi votre propre `client`. **Le bloc qui tourne tel qu'il est publié est juste en dessous**, et l'exemple plus complet est [`examples/01_offline_autolog.py`](https://github.com/neomundi-io/neomundi-integrations/blob/main/integrations/mlflow/examples/01_offline_autolog.py), 🔴 **dans le dépôt, pas dans la roue**, et il demande l'extra `examples`.

```python
import os

import mlflow
from mlflow_neomundi import NeoMundiMlflowProcessor

mlflow.set_tracking_uri(
    "http://localhost:5000"
)  # d'abord : une nouvelle URI réinitialise les hooks MLflow
mlflow.openai.autolog()

processor = NeoMundiMlflowProcessor(
    api_key=os.environ["NEOMUNDI_API_KEY"],
    base_url="https://api.neomundi.io",
).install()

reply = client.chat.completions.create(model="gpt-4o-mini", messages=[...])
processor.flush()  # les soumissions se font hors du chemin de l'appel

for o in processor.outcomes:
    print(o.span_type, o.status, o.token_count, o.latency_ms, o.request_id)
print(processor.installed)  # MLflow l'appelle-t-il encore ?
```

### Exécutable tel qu'il est publié — sans clé, sans fournisseur, sans réseau

🔴 **Celui-ci exige une installation de plus, et la page n'en disait rien.** Mesuré sur un `pip install mlflow-neomundi` nu : `sqlalchemy` est absent, donc aucun magasin sqlite ne peut s'ouvrir, et `mlflow-tracing` seul n'enregistre **aucun span** ([§5](LIMITATIONS_FR.md#5-mlflow-doit-pouvoir-tracer)). `openai` n'est pas une dépendance non plus. L'extra de l'intégration installe exactement ce que ce bloc demande :

```sh
pip install "mlflow-neomundi[examples]"
```

🟢 **Il tourne alors sans clé et sans fournisseur** — vérifié dans un environnement virtuel NEUF, avec cette commande et rien d'autre.

```python
import os
import tempfile

# MLflow reads these when it is imported, so they come first.
os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
os.environ["DO_NOT_TRACK"] = "true"
_store = tempfile.mkdtemp().replace("\\", "/")
os.environ["MLFLOW_TRACKING_URI"] = f"sqlite:///{_store}/mlflow.db"

import httpx  # noqa: E402
import mlflow  # noqa: E402
from openai import OpenAI  # noqa: E402

from mlflow_neomundi import NeoMundiMlflowProcessor  # noqa: E402


def stub_provider() -> OpenAI:
    """No provider is called: the transport answers with a canned reply."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-quickstart",
                "object": "chat.completion",
                "created": 1764300000,
                "model": "stub-model",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "Paris."},
                        "finish_reason": "stop",
                    }
                ],
                # The counts a PROVIDER would have declared.
                "usage": {"prompt_tokens": 11, "completion_tokens": 3, "total_tokens": 14},
            },
        )

    return OpenAI(
        api_key="not-a-real-key",
        base_url="https://provider.example.invalid/v1",
        max_retries=0,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


mlflow.set_experiment("mlflow-neomundi-quickstart")
mlflow.openai.autolog()
client = stub_provider()

# Install AFTER the tracking URI is set: a new URI resets MLflow's hooks.
processor = NeoMundiMlflowProcessor(submit=False).install()  # no key: nothing is sent

reply = client.chat.completions.create(
    model="stub-model", messages=[{"role": "user", "content": "Capital of France?"}]
)
processor.flush()  # submissions run on a worker thread, off your call's path

print("answer :", reply.choices[0].message.content)
for outcome in processor.outcomes:
    line = f"{outcome.span_type:<11} {outcome.status}"
    if outcome.token_count is not None:
        line += f" tokens={outcome.token_count} writer={outcome.writer}"
    print(line)
```

Il imprime exactement ceci :

```
answer : Paris.
CHAT_MODEL  not_submitted_local_only tokens=14 writer=openai
```

### D'où vient une vraie clé

**Demandez-en une sur <https://neomundi.io/contact-us/>** — vérifié joignable,
et c'est la seule voie que cette page affirme. ⚠ Ce n'est **pas** une
affirmation qu'aucune autre voie n'existe : c'est celle vers laquelle nous
pouvons vous orienter aujourd'hui.

🟢 **Vous n'en avez pas besoin pour évaluer ce paquet.** La suite de tests hors
ligne ne demande aucun identifiant, et la preuve versionnée dans `evidence/` se
contrôle sans compte.


Gratuit d'abord : `NeoMundiMlflowProcessor(submit=False).install()` ne
demande aucune clé, n'ouvre aucune socket, et fait toutes les
vérifications. Il montre, sur votre propre trafic, quels appels seraient
mesurés, lesquels seraient refusés, et pourquoi.

## Refus

Chaque statut est une constante exportée par le paquet. Aucun refus ne
soumet quoi que ce soit.

| Statut | Quand |
|---|---|
| `not_submitted_unverified_token_count` | le span a été écrit par autre chose que l'autolog `openai` de MLflow : traceur de l'Agents SDK, LangChain, logger de LiteLLM, span écrit à la main |
| `not_submitted_no_token_count` | le fournisseur n'a publié aucun usage : l'attribut est absent et reste absent |
| `not_submitted_invalid_token_count` | usage sans `total_tokens` entier positif (partiel, nul, zéro) ; jamais reconstruit |
| `not_submitted_aggregate_span` | `AGENT`, `CHAIN`, `WORKFLOW`, `TASK` : ils contiennent des appels déjà mesurés |
| `not_submitted_not_a_model_call` | `TOOL`, `RETRIEVER`, `RERANKER`, `EMBEDDING`, `GUARDRAIL`, `PARSER`, `MEMORY`, `EVALUATOR` |
| `not_submitted_unsupported_span` | `UNKNOWN`, ou un type de span que cette version ne connaît pas |
| `not_submitted_application_error` | l'appel de modèle a échoué (statut de span `ERROR`) |
| `not_submitted_no_latency` | pas de début et de fin utilisables |
| `skipped_sampling` | exclu par `sample_rate` |
| `not_submitted_local_only` | `submit=False` |
| `not_submitted_transport_error` | l'API NeoMundi était injoignable ou a refusé ; votre appel n'est pas touché |
| `not_submitted_queue_full`, `not_submitted_processor_closed`, `not_submitted_internal_error` | le processeur a protégé votre application |

Les résultats ne contiennent jamais le prompt, la réponse ni une clé. Ils
ne portent que des comptes, des noms et des identifiants.
[`examples/02_refusals.py`](examples/02_refusals.py) montre chaque refus
sur un vrai span MLflow.

## Ce que ça coûte

🔴 **Chaque observation soumise est une mesure facturée** (0,030 CHF en
TIER_03). Une observation par appel de modèle mesuré. Les spans agrégats
ne sont jamais facturés, donc un run d'agent sous `mlflow.openai.autolog()`
n'est pas compté deux fois. `sample_rate` (par défaut `1.0`) est
déterministe dans l'identifiant de span. **Coupe-circuit :**
`processor.sample_rate = 0.0`, immédiat. Installer un second processeur
retire le premier, donc relancer une cellule de notebook ne facture pas
deux fois.

## État réel

| | |
|---|---|
| Suite de tests hors ligne | 75 tests, verts sous Python 3.12 / Linux en local ; la CI couvre 3.11–3.13 sous Linux, macOS, Windows |
| Exécution réelle | **E2** : 4 observations soumises à `https://api.neomundi.io`, 4/4 relues comme persistées (2026-11-26, Python 3.12, `neomundi` 2.1.0). Voir [`evidence/`](evidence/) |
| Maturité | bêta |

Lisez [LIMITATIONS.md](LIMITATIONS.md) avant de tirer une conclusion d'un score.

## Licence

Apache-2.0. Voir [LICENSE](../../LICENSE).

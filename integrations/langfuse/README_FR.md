<div align="center">

[![English](https://img.shields.io/badge/EN-English-6b7280?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-2563eb?style=flat-square)](README_FR.md)

# Langfuse × NeoMundi

> 🟢 **Vous arrivez ? Commencez par [Getting Started — From Integration to Verifiable Evidence](https://github.com/neomundi-io/neomundi-integrations/blob/main/GETTING_STARTED.md).** C'est la **source de vérité unique** de tout le parcours : versions exactes, commandes exécutables, sorties mesurées, erreurs courantes — et 🔴 **quelles étapes restent bloquées, et pourquoi**.

**La mesure comportementale signée de NeoMundi, en scores sur la trace Langfuse que vous avez déjà ouverte.**

**[Démarrage](#démarrage)** · **[Ce qu'elle refuse](#refus)** · **[Notebook](notebooks/quickstart.ipynb)** · **[Limites](LIMITATIONS.md)** · **[Coût](#ce-que-cela-coûte)**

</div>

---

> **Niveau de preuve E2.** Deux mesures réelles le 2026-11-26, relues
> depuis l'API NeoMundi comme persistées, **et les six scores relus depuis
> le serveur Langfuse** sur les deux traces. Auparavant : aucune mesure
> réelle n'a été prise et aucun score n'a été relu depuis un serveur
> Langfuse. Voir [LIMITATIONS.md §6](LIMITATIONS.md#6-evidence-level-e2--and-what-it-does-not-cover).

## Ce que c'est

Un **pont**, pas un second observateur. Langfuse garde la trace ; NeoMundi
mesure l'interaction ; `NeoMundiLangfuseBridge` écrit les signaux de la
mesure sur cette trace sous forme de scores Langfuse, avec le `request_id`
NeoMundi dans les métadonnées de chaque score, pour passer de la trace à
l'enregistrement signé.

Il s'appuie sur les types de résultat du SDK `neomundi` et sur
`create_score` de Langfuse. Il ne réimplémente ni l'un ni l'autre, ne
mesure rien, et ne contacte jamais l'API NeoMundi.

## Ce que ce n'est pas

- **Pas un évaluateur.** Il transporte des mesures ; il ne les interprète pas.
- **Pas un traceur.** Langfuse trace. Ceci ajoute seulement des scores à ses traces.
- **Pas un vérificateur de vérité.** NeoMundi vérifie l'intégrité et l'authenticité, pas l'exactitude d'une réponse.

## Installation

```bash
pip install langfuse-neomundi
```

Python ≥ 3.11. Dépend de `langfuse>=5.2.0,<6.0` et `neomundi>=2.1.0,<3.0`.


🔴 **`pip install` ne livre ni `examples/`, ni `notebooks/`, ni `evidence/`.** Mesuré le 2026-12-01 sur les huit roues publiées : chacune livre son paquet et ses métadonnées, et **aucune** ne porte ces répertoires. Ils vivent dans le dépôt — [`integrations/langfuse/`](https://github.com/neomundi-io/neomundi-integrations/tree/main/integrations/langfuse) — donc tout chemin que cette page énonce par rapport à eux est un chemin du dépôt, pas un fichier que votre installation contient.
## Démarrage

⚠ **Un schéma de câblage, pas un programme exécutable.** Mesuré sur un `pip install langfuse-neomundi` nu : le premier bloc lève `NameError` sur `NeoMundiLangfuseBridge`, qu'il n'importe pas, et le bloc complet plus bas refuse sans vraie clé — le SDK contrôle le *format* de la clé localement, et c'est délibéré. **Le bloc qui tourne tel qu'il est publié est juste en dessous**, et l'exemple plus complet est [`examples/01_offline_bridge.py`](https://github.com/neomundi-io/neomundi-integrations/blob/main/integrations/langfuse/examples/01_offline_bridge.py) — 🔴 **dans le dépôt, pas dans la roue.**

```python
bridge = NeoMundiLangfuseBridge(langfuse)  # votre client Langfuse existant
outcome = bridge.write(trace.close())  # un TraceRecord ou GovernResult neomundi
print(outcome.status, outcome.signals_written)
```

### Exécutable tel qu'il est publié — sans clé, sans fournisseur, sans réseau

🟢 **Ne demande rien d'autre que `pip install langfuse-neomundi`.** `dry_run=True` planifie les scores et n'en écrit aucun : aucune requête n'atteint Langfuse, et aucun appel NeoMundi n'est émis.

🔴 **Ce qu'il imprime est le refus, et c'est la démonstration.** Un score est planifié — le statut de la mesure elle-même — et **cinq signaux sont retenus, chacun avec sa raison**. Un pont qui inventerait un `stability_score` depuis un relevé qui n'en porte aucun serait pire qu'un pont qui n'écrit rien.

```python
from langfuse import Langfuse
from neomundi import TraceRecord

from langfuse_neomundi import NeoMundiLangfuseBridge

# A real Langfuse client, pointed at nowhere: dry_run writes nothing, so no
# request is ever made. Replace the keys and the host with yours to write.
langfuse = Langfuse(
    public_key="pk-lf-not-a-real-key",
    secret_key="sk-lf-not-a-real-key",
    host="https://example.invalid",
)

# The record a NeoMundi layer hands you after a measured call. Here it is built
# by hand so the block needs no key and no NeoMundi call.
record = TraceRecord(
    client_trace_id="quickstart-0001",
    outcome="not_submitted_local_only",
    token_count=14,
    model_name="stub-model",
    latency_ms=12.5,
    submitted=False,
)

bridge = NeoMundiLangfuseBridge(langfuse, dry_run=True)  # nothing is written
written = bridge.write(record, trace_id="0" * 32)

print("status          :", written.status)
print("written         :", ", ".join(written.signals_written) or "(none)")
print("planned         :", ", ".join(f"{s.name}={s.value}" for s in written.scores) or "(none)")
print("withheld, and why:")
for name, why in written.signals_withheld.items():
    print(f"  {name:<28} {why}")
```

Il imprime exactement ceci :

```
status          : dry_run
written         : (none)
planned         : neomundi.measurement=not_submitted
withheld, and why:
  stability_score              not submitted: nothing was measured
  coherence_score              not submitted: nothing was measured
  factual_hallucination_score  not submitted: nothing was measured
  semantic_instability_score   not submitted: nothing was measured
  semantic_risk                not submitted: nothing was measured
```

### D'où vient une vraie clé

**Demandez-en une sur <https://neomundi.io/contact-us/>** — vérifié joignable,
et c'est la seule voie que cette page affirme. ⚠ Ce n'est **pas** une
affirmation qu'aucune autre voie n'existe : c'est celle vers laquelle nous
pouvons vous orienter aujourd'hui.

🟢 **Vous n'en avez pas besoin pour évaluer ce paquet.** La suite de tests hors
ligne ne demande aucun identifiant, et la preuve versionnée dans `evidence/` se
contrôle sans compte.


En contexte, dans une observation Langfuse :

```python
from langfuse import get_client
from neomundi import NeoMundiClient
from langfuse_neomundi import NeoMundiLangfuseBridge

langfuse = get_client()
neomundi = NeoMundiClient(api_key=..., base_url="https://api.neomundi.io")
bridge = NeoMundiLangfuseBridge(langfuse)

with langfuse.start_as_current_observation(name="answer"):
    with neomundi.trace(model_name="my-model") as trace:
        answer = call_my_llm(question)
        trace.record(prompt=question, response=answer, token_count=usage.total_tokens)
    bridge.write(trace.close())  # s'attache à la trace active
```

Ce qui arrive sur la trace (noms exacts, mesurés hors ligne) :

| Score | Type | Écrit quand |
|---|---|---|
| `neomundi.stability_score` | NUMERIC | le serveur l'a déclaré mesuré |
| `neomundi.coherence_score` | NUMERIC | idem |
| `neomundi.factual_hallucination_score` | NUMERIC | idem |
| `neomundi.semantic_instability_score` | NUMERIC | idem |
| `neomundi.semantic_risk` | NUMERIC | idem |
| `neomundi.measurement` | CATEGORICAL | toujours : `complete`, `partial`, `not_attempted`, `unknown`, `not_submitted`, `submitted_no_result` |

Les métadonnées de chaque score portent `request_id`, `measurement_version`
et la provenance de l'évaluateur. Le résumé liste ce qui a été retenu, et pourquoi.

**Avec `langchain-neomundi` :** passer `bridge.as_outcome_callback()` comme
`on_outcome` du handler. Seul le résumé est alors écrit — voir
[LIMITATIONS.md §3](LIMITATIONS.md#3-through-langchain-neomundi-only-the-summary-is-written).

## Refus

| Situation | Statut | Ce qui arrive dans Langfuse |
|---|---|---|
| Un signal non déclaré mesuré (même avec une valeur de convention) | `queued` | aucun score pour lui ; listé dans le résumé |
| Pas de `trace_id` et pas de trace Langfuse active | `not_written_no_trace` | rien |
| La mesure n'a pas été soumise | `queued` | le résumé seul, `not_submitted` |
| L'entrée n'est pas une mesure NeoMundi | `not_written_unsupported_input` | rien |
| `dry_run=True` | `dry_run` | rien ; les scores sont rendus sur l'issue |
| Le pont ou le client Langfuse lève une exception | `not_written_internal_error` | rien ; le type d'exception, jamais son message |

🔴 **`queued` signifie remis à Langfuse, pas livré.** Langfuse abandonne
les scores sur une erreur d'API sans lever d'exception. Voir
[LIMITATIONS.md §1](LIMITATIONS.md#1-queued-is-not-a-delivery-receipt).

### Est-ce arrivé ? `confirm()` (non publié)

`bridge.confirm(outcome)` relit les scores depuis Langfuse **par les
identifiants que le pont a choisis** et change `queued` en l'une de cinq
réponses. L'appel est bloquant — il vide le client puis interroge à intervalles,
car Langfuse ingère de façon asynchrone — donc hors du chemin critique. Lecture
seule, ne contacte jamais NeoMundi, ne lève jamais d'exception.

| `confirm().status` | signifie |
|---|---|
| `persisted` | chaque identifiant relu, avec le nom et la valeur prévus |
| `not_persisted` | la lecture a fonctionné ; à l'échéance ces identifiants manquaient (`missing`) — abandonnés, ou pas encore ingérés |
| `divergent` | un identifiant est revenu avec une autre valeur : quelque chose l'a écrasé (Langfuse fait un upsert sur l'identifiant) |
| `not_confirmed_read_failed` | toutes les lectures ont échoué ; l'état du serveur est inconnu (`error_type` seul) |
| `not_confirmable` | l'issue n'a jamais été remise à Langfuse (`dry_run`, un refus) ; aucune connexion ouverte |

Prouvé hors ligne (19 tests) et sur un **Langfuse 4.91.0 auto-hébergé, lancé
localement sans aucun compte** — `qualify_local.py`,
`evidence/local_confirm_20261202T042433Z.json`. Pas encore sur Langfuse Cloud.

## Ce que cela coûte

Le pont **ne facture rien** : il ne contacte jamais NeoMundi. La mesure
qu'il transporte a été facturée à sa soumission — 0,030 CHF par
observation — donc le contrôle du coût est là où vous mesurez
(`sample_rate` de `langchain-neomundi`, ou votre propre appel à
`client.trace()`).

`dry_run=True` calcule chaque score et ne remet rien à Langfuse : on peut
brancher le pont et lire ce qu'il écrirait avant de l'activer.

## État réel, sans enjolivure

| | |
|---|---|
| Suite hors ligne | 56 tests, plus 2 tests de composition exécutés quand `langchain-neomundi` est installé |
| Exécution réelle | **E2** — 2 observations, 2 relues comme persistées, 6/6 scores relus depuis Langfuse, 0,06 CHF (2026-11-26) |
| Maturité | beta |

Lire [LIMITATIONS.md](LIMITATIONS.md) avant de conclure quoi que ce soit d'un score.

## Exécuter les tests

```bash
cd integrations/langfuse
python -m pip install -e ".[dev]"
pytest -q
```

Hors ligne, sans clé, sans coût. Les quatre tests de panne Langfuse
prennent quelques secondes chacun, parce que Langfuse réessaie vraiment.

## Licence

Apache-2.0. Voir [LICENSE](../../LICENSE).

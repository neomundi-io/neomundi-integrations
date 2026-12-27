<div align="center">

[![English](https://img.shields.io/badge/EN-English-6b7280?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-2563eb?style=flat-square)](README_FR.md)

# LlamaIndex × NeoMundi

**Une instrumentation sur le répartiteur de LlamaIndex, et chaque appel LLM de votre chaîne RAG devient une mesure signée et vérifiable — avec ses nœuds récupérés.**

**[Démarrage](#démarrage)** · **[Ce qu'il refuse](#refus)** · **[Carnet](notebooks/quickstart.ipynb)** · **[Limites](LIMITATIONS.md)** · **[Coût](#ce-que-cela-coûte)**

</div>

> **Niveau de preuve E2 · maturité expérimentale.** 55 tests hors ligne, et
> trois vrais appels de modèle dans un moteur de requête LlamaIndex, mesurés
> et relus comme enregistrés le 2026-12-11 (mesure 3.8.0).

---

## Ce que c'est

`llamaindex-neomundi` s'attache au répartiteur d'instrumentation de
LlamaIndex — l'endroit que LlamaIndex documente pour l'observabilité tierce —
et pilote `client.trace()` du SDK `neomundi` autour de chaque appel LLM :
conversation, complétion, et flux après leur dernier fragment, que l'appel
vienne de vous, d'un moteur de requête, de conversation ou d'un agent. Les
nœuds rendus par votre récupérateur accompagnent l'appel comme contexte RAG.
Rien du SDK n'est réimplémenté.

## Ce que ce n'est pas

- **Pas un évaluateur.** Il transporte des mesures ; il ne les interprète pas.
- **Pas un traceur.** Il n'existe aucune route de traçage seul : refermer une mesure est une observation facturée.
- **Pas un juge de vérité.** NeoMundi vérifie l'intégrité et l'authenticité, pas l'exactitude d'une réponse.

## Installation

```bash
pip install llamaindex-neomundi
```

Pour travailler depuis les sources, utilisez cette autre commande.

```bash
pip install "git+https://github.com/neomundi-io/neomundi-integrations.git#subdirectory=integrations/llamaindex"
```

Dépendances : `llama-index-core` (0.12 à 0.14) et `neomundi` 2.2 ou plus —
jamais le méta-paquet `llama-index`, qui tirerait un fournisseur.

## Démarrage

```python
neomundi = NeoMundiInstrumentation(api_key=..., base_url="https://api.neomundi.io").instrument()
answer = index.as_query_engine().query(question)
print(neomundi.last_outcome.request_id)  # votre clé de corrélation
```

### D'abord sans clé

`NeoMundiInstrumentation()` sans client capture et **prépare** ; aucune socket
ne s'ouvre. L'exemple fait tourner un vrai moteur de requête sur
`llama-index-core` seul :

```bash
python examples/00_five_minutes_no_key.py
```

Sortie (le nombre de millisecondes varie) :

```
NeoMundi: 2 LLM call(s) seen. Local only -- nothing left this process.
  ready to measure    stand-in, 50 tokens, 0 ms
  cannot be measured  no token count was reported, and none is invented
prepared payload: {'token_count': 50, 'latency_ms': ..., 'model_name': 'stand-in', 'prompt_length': 267, 'response_length': 31, 'mode': 'OBS', 'source_type': 'llm', 'rag_context_count': 2, 'metadata_keys': ()}
```

Le premier appel passe par un LLM de substitution qui *déclare* un bloc
d'usage, de la forme de celui d'un fournisseur compatible OpenAI ; le second
par le `MockLLM` de LlamaIndex, qui n'en rend aucun, et il est refusé. **Rien
dans cette sortie n'est une mesure.**

## Refus

| situation | issue | soumis |
|---|---|---|
| la réponse ne rend aucun décompte de tokens | `not_submitted_no_token_count` | non — rien n'est estimé |
| votre appel LLM a levé, ou son flux s'est rompu | `not_submitted_application_error` | non |
| l'API NeoMundi est injoignable, refuse, ou répond n'importe quoi | `not_submitted_transport_error` | tenté ; votre requête est intacte |
| `sample_rate` a exclu l'exécution | `skipped_sampling` | aucune socket ouverte |
| pas de client, ou `submit=False` | `not_submitted_local_only` | non |
| un défaut de ce paquet | `not_submitted_internal_error` | non ; consigné, jamais levé |

Un `chat()` que LlamaIndex fait passer par le `complete()` du même LLM est
**une** interaction : l'appel intérieur, le plus proche du fournisseur, est
mesuré, une fois.

## Ce que cela coûte

🔴 **Chaque observation soumise est une mesure facturée.** `sample_rate`
(par défaut `1.0`) est la commande : la décision est déterministe dans le span
racine de l'appel, donc tous les appels LLM d'une requête sont pris ou exclus
ensemble. `uninstrument()` coupe tout. Branchez-le d'abord gratuitement, sans
client.

## État honnête

| | |
|---|---|
| Suite hors ligne | 55 tests, verts sur Python 3.11–3.13 en CI ; lancés à la main sur `llama-index-core` 0.12.0 et 0.14.26 |
| Exécution réelle | E2 : 3 vrais appels (modèle Ollama local via `OpenAILike`), 3/3 relus comme enregistrés |
| Maturité | expérimentale |

Lire [LIMITATIONS.md](LIMITATIONS.md) avant de conclure quoi que ce soit d'un score.

## Licence

Apache-2.0. Voir [LICENSE](../../LICENSE).

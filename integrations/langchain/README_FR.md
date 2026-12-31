<div align="center">

[![English](https://img.shields.io/badge/EN-English-2563eb?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-2563eb?style=flat-square)](README_FR.md)

# LangChain × NeoMundi

> 🟢 **Vous arrivez ? Commencez par [Getting Started — From Integration to Verifiable Evidence](https://github.com/neomundi-io/neomundi-integrations/blob/main/GETTING_STARTED.md).** C'est la **source de vérité unique** de tout le parcours : versions exactes, commandes exécutables, sorties mesurées, erreurs courantes — et 🔴 **quelles étapes restent bloquées, et pourquoi**.

**Mesurer ce que votre application LangChain fait réellement à l'exécution.**

Un seul gestionnaire de rappels. Cinq signaux mesurés par interaction. Des preuves vérifiables.

**[Démarrage](#démarrage)** · **[Ce qu'il refuse de faire](#les-quatre-refus)** · **[Notebook](notebooks/quickstart.ipynb)** · **[Limites](LIMITATIONS.md)** · **[Coût](#ce-que-cela-coûte)**

[SDK NeoMundi](https://github.com/neomundi-io/neomundi-python-sdk) · [Architecture produit](https://github.com/neomundi-io/.github/blob/main/docs/PRODUCT_ARCHITECTURE.fr.md) · [Créer un compte](https://controltower.neomundi.io/welcome)

</div>

---

## Ce que c'est

`langchain-neomundi` relie l'[API de mesure NeoMundi](https://github.com/neomundi-io/neomundi-python-sdk) à une application LangChain par un gestionnaire de rappels standard. Chaque interaction LLM de votre chaîne devient une observation mesurée : cinq signaux, chacun avec sa provenance et un état explicite `mesuré` / `non mesuré`.

C'est une enveloppe mince autour de `client.trace()`, la brique du SDK. Le SDK mesure la latence, fait respecter le contrat de requête et soumet l'observation. **Rien n'est réimplémenté ici** — c'est pourquoi ce paquet reste assez petit pour être audité d'une seule traite.

```
votre chaîne ──▶ rappel LangChain ──▶ client.trace() ──▶ POST /v1/govern
                  (ce paquet)          (SDK neomundi)     (API de mesure)
```

## Ce que ce n'est pas

- **Pas un évaluateur.** Il transporte les mesures, il ne les interprète pas. Aucun seuil, aucun verdict, pas de `is_safe()`. Cette frontière est héritée du SDK, à dessein.
- **Pas un traceur.** Il n'existe aucune route de traçage seul sur l'API NeoMundi. Refermer une mesure **est** une observation facturée. Voir [ce que cela coûte](#ce-que-cela-coûte).
- **Pas un vérificateur de vérité.** NeoMundi vérifie l'intégrité et l'authenticité d'un enregistrement. Il **ne** vérifie **pas** que la réponse du modèle était vraie.

## Installation

```bash
pip install langchain-neomundi
```

Python 3.11 ou plus récent — ce plancher vient de LangChain 1.x, pas de NeoMundi. Deux dépendances : `langchain-core` et `neomundi`.


🔴 **`pip install` ne livre ni `examples/`, ni `notebooks/`, ni `evidence/`.** Mesuré le 2026-12-01 sur les huit roues publiées : chacune livre son paquet et ses métadonnées, et **aucune** ne porte ces répertoires. Ils vivent dans le dépôt — [`integrations/langchain/`](https://github.com/neomundi-io/neomundi-integrations/tree/main/integrations/langchain) — donc tout chemin que cette page énonce par rapport à eux est un chemin du dépôt, pas un fichier que votre installation contient.
## Démarrage

```python
from langchain_neomundi import NeoMundiCallbackHandler

handler = NeoMundiCallbackHandler(
    api_key="ct_live_...",  # votre clé NeoMundi
    base_url="https://api.neomundi.io",  # obligatoire : aucun hôte n'est supposé
)

# `chain` est VOTRE propre runnable LangChain — ce paquet mesure ce que vous
# executez deja, et ne construit rien. ⚠ Ce bloc est donc un FRAGMENT : il
# suppose votre chaine et votre cle. Pour un bloc qui tourne sur une
# installation nue, sans ni l une ni l autre, voir juste en dessous.
reponse = chain.invoke(
    {"question": "Qu'a changé notre politique de remboursement ?"},
    config={"callbacks": [handler]},
)

resultat = handler.last_outcome
print(resultat.status)  # 'submitted'
print(resultat.request_id)  # l'identifiant serveur — votre seule clé de corrélation
print(resultat.latency_ms)  # mesurée, pas déclarée
```

Branchez-le d'abord gratuitement. `submit=False` mesure la latence localement et
n'ouvre aucune socket — vérifié en remplaçant `socket.socket.connect` par une
levée d'exception : rien ne se connecte.

⚠ **Il faut malgré tout un `api_key` et un `base_url`, et cela surprend.** Le
SDK ne suppose jamais d'hôte, et il vérifie le *format* de la clé localement
pour qu'une clé invalide ne brûle pas un appel. Les deux refus sont
délibérés. Passez donc un bouchon au préfixe valide — il n'est jamais envoyé :

**Exécutable tel qu'il est publié — sans clé, sans fournisseur, sans réseau.**
`langchain-core` fournit des faux modèles de conversation, donc ce bloc entier
tourne sur une installation nue :

```python
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from langchain_neomundi import NeoMundiCallbackHandler

handler = NeoMundiCallbackHandler(
    api_key="ct_test_0000000000000000000000000000",  # jamais envoyée : submit=False
    base_url="https://api.neomundi.io",
    submit=False,
)

chain = FakeMessagesListChatModel(
    responses=[
        AIMessage(
            content="Les remboursements prennent 14 jours au lieu de 30.",
            usage_metadata={"input_tokens": 12, "output_tokens": 9, "total_tokens": 21},
        )
    ]
)
chain.invoke(
    "Qu'est-ce qui a changé dans notre politique de remboursement ?",
    config={"callbacks": [handler]},
)

outcome = handler.last_outcome
print(outcome.status)  # not_submitted_local_only
print(outcome.token_count)  # 21
print(outcome.reason)  # submit=False: nothing left the process
```

🟢 **Ces trois valeurs sont mesurées, pas illustratives** — le bloc a été
extrait de ce fichier puis exécuté, avec `socket.socket.connect` remplacé par
une levée. **Rien ne s'est connecté.**

⚠ **Remplacez le faux par votre vrai modèle et le décompte de jetons vient du
fournisseur.** Un faux qui ne publie **aucun** usage rend
`not_submitted_no_token_count` plutôt qu'une estimation — c'est le refus du
tableau ci-dessous, et il se voit en retirant `usage_metadata`.

### D'où vient une vraie clé

**Demandez-en une sur <https://neomundi.io/contact-us/>** — vérifié joignable,
et c'est la seule voie que cette page affirme. ⚠ Ce n'est **pas** une
affirmation qu'aucune autre voie n'existe : c'est celle vers laquelle nous
pouvons vous orienter aujourd'hui.

🟢 **Vous n'en avez pas besoin pour évaluer ce paquet.** Le bloc ci-dessus
mesure localement, la suite de tests hors ligne ne demande aucun identifiant, et
la preuve publiée se contrôle sans compte.

```python
handler = NeoMundiCallbackHandler(client, submit=False)
```

### Chaînes RAG

Les documents récupérés sont repris automatiquement depuis `on_retriever_end` et attachés à la mesure comme `rag_context`, pour que les signaux d'ancrage aient de quoi travailler. Aucun câblage supplémentaire :

```python
chain = {"context": retriever | format_docs, "question": RunnablePassthrough()} | prompt | model
chain.invoke(question, config={"callbacks": [handler]})
```

## LangGraph par les rappels propres à LangChain — aucun adaptateur

**Qualifié E2 le 2026-12-31.** LangGraph n'exige aucun paquet `langgraph-neomundi` ni
aucun code propre à LangGraph : un gestionnaire passé dans
`config={"callbacks": [...]}` à `graph.invoke()` est délivré par LangGraph aux modèles
de chat **à l'intérieur des nœuds**.

```python
from langchain_neomundi import NeoMundiCallbackHandler

handler = NeoMundiCallbackHandler(api_key=..., base_url="https://api.neomundi.io")
graph = builder.compile()  # VOTRE graphe, inchangé
graph.invoke(state, config={"callbacks": [handler]})

for outcome in handler.outcomes:  # un par appel de modèle, dans l'ordre du graphe
    print(outcome.status, outcome.token_count, outcome.request_id)
```

Exécutable, sans clé et sans fournisseur : [`examples/03_langgraph_recipe.py`](examples/03_langgraph_recipe.py).

### Ce qui a été mesuré, et sur quoi

| | |
|---|---|
| LangGraph | **1.3.6** (MIT) |
| langchain-core | **1.9.8** |
| fournisseur | Ollama **0.40.25**, local, `llama3.2:3b` |
| observations | **3** soumises, **3/3** relues comme persistées, `measurement_version` 3.8.0 |
| coût | **0,09 CHF** |
| protocole, figé d'abord | [`docs/EXPERIMENT_PROTOCOL.md`](docs/EXPERIMENT_PROTOCOL.md) |
| preuve | [`evidence/langgraph_e2_qualification_20261231T105756Z.json`](evidence/langgraph_e2_qualification_20261231T105756Z.json) |
| la décision et ses mesures | [`docs/ARCHITECTURE_DECISION.md`](docs/ARCHITECTURE_DECISION.md) |

Un graphe réel de quatre étapes — trois nœuds qui appellent le modèle, un qui calcule —
a tourné une fois. Trois appels de modèle ont produit trois observations ; l'étape
déterministe n'en a produit **aucune**.

### Requalifié sur OVH — 2026-12-31

La section ci-dessus a d'abord été prouvée sur un poste de développement. Elle a
ensuite été **requalifiée depuis la VM d'inférence OVH enregistrée**, contre un
second protocole figé au préalable
([`docs/EXPERIMENT_PROTOCOL_OVH_20261231.md`](docs/EXPERIMENT_PROTOCOL_OVH_20261231.md)).
Les deux preuves sont conservées : une requalification ne retire pas le tir
qu'elle répète.

| | tir d'origine | requalification OVH |
|---|---|---|
| piloté depuis | un poste de développement | **la VM d'inférence OVH enregistrée** |
| modèle | `llama3.2:3b`, Ollama local | **`ministral-3b-2512`**, hébergé, point de terminaison compatible OpenAI |
| observations | 3 soumises, 3/3 persistées | **3 soumises, 3/3 persistées** |
| décomptes de jetons | 38 / 37 / 36 | **15 / 17 / 18**, `model_source` `served` |
| étape déterministe | 42, aucune observation | **42, aucune observation** |
| `measurement_version` | 3.8.0 | **3.8.0** |
| coût NeoMundi | 0,09 CHF | **0,09 CHF** |
| preuve | [`langgraph_e2_qualification_20261231T105756Z.json`](evidence/langgraph_e2_qualification_20261231T105756Z.json) | [`langgraph_ovh_e2_qualification_20261231T141735Z.json`](evidence/langgraph_ovh_e2_qualification_20261231T141735Z.json) |

🔴 **L'hypothèse éprouvée était H5 : que le connecteur n'ait pas à changer.** Il
n'a pas changé. `src/langchain_neomundi/` est identique à l'octet entre les deux
tirs ; seule la sonde a reçu un sélecteur de fournisseur déclaré. Une
compatibilité qui exigerait de modifier le paquet pour atteindre un second
service de modèle serait une affirmation plus faible que celle publiée ici.

⚠ **Trois écarts, déclarés avant le tir et non expliqués après** : le modèle
diffère (`llama3.2:3b` n'est pas offert par ce point de terminaison, donc les
deux tirs ne sont **pas** une comparaison de modèle à modèle), le modèle est
hébergé et non local, et Python est en 3.12.3. Le protocole nomme les trois.

### Ce que NeoMundi apporte à un agent LangGraph, et ce qu'il n'apporte pas

LangGraph garde le graphe : l'état, les arêtes, les points de reprise, les reprises sur
erreur, l'intervention humaine, et la pile de traçage que vous exécutez déjà (LangSmith,
Langfuse, OpenTelemetry). NeoMundi ajoute **la mesure comportementale signée et
vérifiable indépendamment de chaque appel de modèle à l'intérieur de ce graphe**, avec un
état mesuré / non mesuré explicite et un `request_id` qui rend le relevé relisable depuis
l'API.

🔴 **Cinq choses qu'il n'établit pas, et qu'il est facile de confondre :**

| ce n'est pas la même chose | ce qui est réellement établi |
|---|---|
| un appel de modèle a été observé | l'interaction a été mesurée, rien de plus |
| un outil s'est exécuté | **rien** — l'exécution d'un outil ne porte aucune observation |
| la mission a réussi | jamais mesuré ici ; un relevé signé n'est pas une réussite |
| le relevé est intact | l'intégrité, qui ne dit rien du contenu de la réponse |
| la réponse était exacte | non mesuré par un relevé signé |

### Quatre choses à savoir avant de le brancher

- **Il mesure des appels de modèle, pas des nœuds.** Un nœud qui appelle directement le
  SDK d'un fournisseur, en contournant `langchain-core`, n'émet aucun rappel et n'est
  **pas mesuré, silencieusement**. Passez par un modèle de chat LangChain.
- **La forme du graphe n'est pas portée dans l'observation.** Le nom du nœud,
  l'étiquette `graph:step:N` et l'identifiant de fil du point de reprise sont tous
  visibles du rappel et **absents** du relevé soumis. Corrélez sur `request_id`.
- 🔴 **Posez UN gestionnaire, à UN seul niveau.** La *même* instance posée à la fois à la
  compilation et à l'invocation est dédoublonnée par langchain-core et n'est facturée
  qu'une fois. **Deux instances distinctes, une à chaque niveau, soumettent chacune —
  deux mesures facturées pour une seule interaction.**
  `examples/03_langgraph_recipe.py` démontre les deux.
- **Relire une observation est une lecture, pas une mesure.** `GET /v1/govern/{request_id}`
  confirme la persistance sans créer une seconde observation ni débiter à nouveau ; le run E2
  ci-dessus a emprunté exactement cette route pour ses 3/3. `scripts/readback.py
  <preuve.json>` le fait pour un fichier de preuve entier.
- **Chaque refus survit au graphe.** Aucun décompte de jetons déclaré, votre modèle lève,
  l'API est injoignable, l'échantillonnage a exclu le run : le graphe répond dans tous
  les cas et rien n'est inventé. Voir [Les quatre refus](#les-quatre-refus).

## Les quatre refus

C'est la partie qui mérite d'être lue. Une couche d'instrumentation qui devine, ou qui échoue en silence, produit des mesures fabriquées — ce qui est pire que de ne rien mesurer. Donc :

| Situation | Ce qui se passe | Statut |
|---|---|---|
| Le fournisseur ne publie aucun compte de jetons | **Rien n'est soumis.** Aucune estimation : l'API ne compte rien sur cette route, et un compte inventé serait une mesure fabriquée. | `not_submitted_no_token_count` |
| Votre propre appel LLM a échoué | **Rien n'est soumis.** Il n'y a pas d'interaction complète à mesurer. | `not_submitted_application_error` |
| L'API de mesure est tombée, en 401, 402 ou 429 | **Votre chaîne n'est pas affectée** et rend sa réponse. L'échec est rapporté, jamais levé. | `not_submitted_transport_error` |
| L'échantillonnage a écarté l'exécution | Aucune socket, rien de facturé. | `skipped_sampling` |

Chaque décision produit un `Outcome`. Rien n'est silencieux :

```python
handler = NeoMundiCallbackHandler(..., on_outcome=mon_collecteur)

for resultat in handler.outcomes:
    print(resultat.status, resultat.submitted, resultat.request_id)
```

**Aucune exception de ce gestionnaire, du SDK ou du réseau n'atteint jamais votre chaîne.** C'est éprouvé sur une vraie chaîne LCEL sous six pannes d'API distinctes — voir `tests/test_never_raises.py`.

## Ce que cela coûte

🔴 **Chaque observation soumise est décomptée selon les conditions de votre offre.** Clore une mesure envoie `POST /v1/govern`. Il n’existe aucune route de traçage seul.

Avec la valeur par défaut `sample_rate=1.0`, 10 000 appels admissibles peuvent produire 10 000 observations.

Pour mesurer environ un appel sur vingt, choisissez le taux à la création du gestionnaire.

```python
# Mesurer un appel sur vingt.
handler = NeoMundiCallbackHandler(..., sample_rate=0.05)
```

La décision est **déterministe selon l'identifiant d'exécution** : un échantillon est reproductible, et non un tirage que l'on ne peut pas rejouer. `sample_rate=0.0` n'ouvre aucune socket, ce qui en fait un véritable coupe-circuit.

`handler.submitted_count` indique combien d’observations ont été soumises.

## État réel, sans enjolivure

| | |
|---|---|
| Suite hors ligne | **131 tests**, verts sur Python 3.11–3.13. Aucun réseau, aucune clé, aucun coût. 21 d'entre eux pilotent un vrai graphe LangGraph, et 10 le sélecteur de fournisseur de la sonde E2. |
| Exécution réelle | **6 observations** soumises à `https://api.neomundi.io` et **6/6 relues comme persistées**, depuis une vraie chaîne LangChain pilotant un vrai LLM local. Voir [`evidence/`](evidence/). |
| Version de mesure | La production sert **3.5.0**, que `neomundi` 2.2.0 a vérifiée sur preuve réelle le 2026-11-26. Chaque `Outcome` enregistre la version qui l'a servi ; c'est le **SDK** qui avertit quand cette version n'est pas l'une de celles qu'il a vérifiées, et ce gestionnaire n'ajoute pas de second avertissement. Voir [LIMITATIONS.md](LIMITATIONS.md) §1. |
| Maturité | **Bêta.** La surface de rappels est stable ; le paquet est neuf. |

Lire [LIMITATIONS.md](LIMITATIONS.md) avant de tirer une conclusion d'un score. C'est court, et ce n'est pas de la communication.

Comment cela a été construit, ce qui a cassé en route et ce que cela a coûté : [MISSION_REPORT.md](MISSION_REPORT.md). Pourquoi cela vaut la dépense : [VALUE.md](VALUE.md).

## Référence

### `NeoMundiCallbackHandler`

| Paramètre | Défaut | Sens |
|---|---|---|
| `client` | — | Un `neomundi.NeoMundiClient` existant. Exclusif avec les deux suivants. |
| `api_key`, `base_url` | — | Construire un client ici. Les deux sont requis : le SDK ne suppose jamais d'hôte. |
| `sample_rate` | `1.0` | Fraction des exécutions soumises. Déterministe selon l'identifiant. |
| `submit` | `True` | `False` mesure localement et n'ouvre aucune socket. |
| `mode` | `"OBS"` | Mode de mesure transmis à l'API. |
| `metadata` | `None` | Fusionné dans les métadonnées de l'observation. |
| `capture_prompt` / `capture_response` | `True` | `False` garde le contenu dans votre processus. |
| `on_outcome` | `None` | Appelé avec chaque `Outcome`. Ses propres exceptions sont interceptées. |
| `max_outcomes` | `256` | Borne de l'historique conservé. |
| `raise_errors` | `False` | `True` relève au lieu de rapporter. Pour le débogage seulement. |

### `Outcome`

`run_id`, `status`, `submitted`, `request_id`, `latency_ms`, `token_count`, `model_name`, `model_source`, `measurement_version`, `reason`, `error_type`.

`request_id` est la **seule** clé de corrélation fiable contre l'API. `run_id` est celui de LangChain ; le serveur ne le conserve pas comme identité. `error_type` porte le nom de classe de l'exception et jamais son message, qui pourrait contenir un prompt.

`model_name` est le modèle que le fournisseur dit avoir **servi** l'appel quand le résultat de LangChain le porte (`model_source == "served"`), et celui que vous avez **demandé** sinon (`"asked"`). Voir [LIMITATIONS.md](LIMITATIONS.md) §4.

## Exécuter les tests

```bash
cd integrations/langchain
pip install -e ".[dev]"
pytest
```

Les exemples pilotent un modèle Ollama local, **facultatif** et qui n'est pas
une dépendance du paquet — le gestionnaire est agnostique du fournisseur.
Pour les exécuter :

```bash
pip install -e ".[dev,examples]"
```

Hors ligne par conception : chaque test passe par `httpx.MockTransport`, et l'URL de base est `https://example.invalid` (RFC 2606), pour qu'un transport simulé oublié échoue sur le DNS plutôt que d'atteindre un serveur.

Pour reproduire la preuve d'exécution réelle — **cela dépense de l'argent** :

```bash
python scripts/real_execution_proof.py --dry-run     # gratuit
python scripts/real_execution_proof.py --max-billed 10
```

## Licence

Apache-2.0. Voir [LICENSE](../../LICENSE).

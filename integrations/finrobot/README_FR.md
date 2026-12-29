<div align="center">

[![English](https://img.shields.io/badge/EN-English-6b7280?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-2563eb?style=flat-square)](README_FR.md)

# FinRobot × NeoMundi

> 🟢 **Première visite ? Commencez par [Getting Started — De l'intégration à la preuve vérifiable](https://github.com/neomundi-io/neomundi-integrations/blob/main/GETTING_STARTED.md).**

**Mesurer chaque appel de modèle qu'effectue un workflow financier FinRobot V2 — le décompte de jetons du fournisseur lui-même, la latence de cet appel, et l'invite que FinRobot a réellement composée — en enveloppant un seul objet qu'il construit déjà.**

**[Démarrage](#démarrage)** · **[Ce qu'il refuse de faire](#ce-quil-refuse-de-faire)** · **[Pourquoi un paquet et non une réutilisation](#pourquoi-un-paquet-et-non-une-réutilisation)** · **[Limites](LIMITATIONS.md)** · **[Coût](#ce-que-cela-coûte)**

</div>

---

> **Niveau de preuve : E2 — mesuré contre la production.** Trois appels de
> modèle réels effectués par le `run_qa` amont authentique contre un
> Ollama local le 2026-12-29, chaque observation relue depuis l'API comme
> persistée, `measurement_version 3.8.0` servie, 0,09 CHF. Deux phases
> supplémentaires ont été refusées sur des exécutions réelles sans rien
> facturer, sur **pydantic-ai 1.107.12** ([pourquoi c'est écrit, et pourquoi ça a été écrit faux quelques heures](LIMITATIONS.md#10-the-hosts-version-was-not-recorded-and-a-downgrade-went-unnoticed)). Voir
> [LIMITATIONS §11](LIMITATIONS.md#11-evidence-level-e2--and-what-e2-does-not-say)
> pour ce que E2 **ne dit pas**.

## Ce que c'est

FinRobot V2 construit chaque workflow de la même façon :

```python
agent: Agent[None, str] = Agent(settings.create_model(), instructions=_QA_SYSTEM_PROMPT)
llm_result = await agent.run(prompt)
return llm_result.output  # <- une str. L'usage est perdu ici.
```

`settings.create_model()` est la couture unique par laquelle passe chaque
workflow V2, et le **dernier** endroit où le `usage` du fournisseur est
encore accessible. `measured_settings` enveloppe cette seule méthode ;
FinRobot n'est ni corrigé, ni dupliqué, ni même importé par ce paquet.

## Ce que ce n'est pas

- **Pas une vérification comptable.** Il mesure l'interaction, pas si un chiffre narré est le bon chiffre ([LIMITATIONS §1](LIMITATIONS.md#1-it-does-not-check-that-a-narrated-figure-is-the-right-figure)).
- **Pas un remplacement des contrôles natifs de FinRobot.** V2 embarque déjà le calcul déterministe, la recherche BM25, six opérateurs d'audit narratif et des transcriptions JSONL. Tout cela demeure.
- **Pas une instrumentation.** Il n'installe ni traceur ni exportateur ; l'instrumentation propre de pydantic-ai reste intacte.
- **Ni traceur, ni évaluateur, ni vérificateur de vérité.** Chaque soumission est une mesure facturée ; NeoMundi vérifie l'intégrité et l'authenticité, pas si une réponse était vraie.

## Installation

⚠ **Non publié.** Le paquet est construit et éprouvé depuis ce dépôt ; il
n'existe aucun `pip install finrobot-neomundi` qui fonctionnerait
aujourd'hui, donc cette page n'en imprime aucun que vous pourriez copier.

Depuis un clone : `pip install -e integrations/finrobot`.

Python ≥ 3.11. Dépend de `pydantic-ai>=1.70.0,<3` et
`neomundi>=2.1.0,<3.0`.

🔴 **`finrobot` n'est délibérément PAS une dépendance.** Le nom sur PyPI
désigne V0, le paquet pédagogique AutoGen ; V2 Desktop ne publie aucune
roue ([LIMITATIONS §3](LIMITATIONS.md#3-finrobot-is-not-a-dependency-and-cannot-be)).
Pour exécuter quoi que ce soit contre l'hôte réel il faut un clone, plus
`aiosqlite` et `tzdata`.

## Démarrage

⚠ **Un schéma de câblage.** Il suppose un clone FinRobot V2, une couche de
données et une vraie clé. **Le bloc qui tourne sur une installation nue
est juste en dessous.**

```python
from finrobot_neomundi import FinRobotRecorder, measured_settings
from finrobot.engine.analysis.qa import run_qa

recorder = FinRobotRecorder(api_key=..., base_url="https://api.neomundi.io", run_id="fin-001")

with recorder.step("qa:FIN-001"):
    answer = await run_qa(data_layer, measured_settings(settings, recorder), "FINCO", question)

print(recorder.last_outcome.status, recorder.last_outcome.request_id)
```

### Exécutable sans clé, sans fournisseur, sans réseau, sans FinRobot

🟢 **Ne demande que les dépendances du paquet.** Le fournisseur est un
corps de réponse OpenAI scripté via `httpx.MockTransport`.

```bash
python examples/01_five_minutes_no_key.py
```

Il imprime un appel mesuré et un refus, et ne facture rien.

## Ce que vous obtenez par appel

Une `Outcome` par requête de modèle, jamais silencieuse :

| champ | ce que c'est |
|---|---|
| `status` | l'un des neuf, listés dans `finrobot_neomundi.OUTCOMES` |
| `token_count` | `input_tokens + output_tokens` **tels que publiés par le fournisseur** |
| `token_source` | `pydantic_ai_request_usage` — jamais un tokeniseur local |
| `latency_ms` | l'appel de FinRobot au fournisseur, pas la mesure |
| `model_requested` / `model_served` | ce qui a été demandé, et ce que le fournisseur déclare avoir servi |
| `step` / `sequence` / `run_id` | votre clé de corrélation : `(run_id, sequence) -> request_id` |
| `request_id` | posé sous `submitted` et nulle part ailleurs |
| `measurement_version` | et si le SDK la liste comme vérifiée |

## Ce qu'il refuse de faire

- Le fournisseur n'a publié aucun décompte exploitable — **rien n'est soumis et rien n'est estimé**. Une moitié à zéro est lue comme *absente*, jamais comme un zéro mesuré.
- Le modèle enveloppé fabrique ses propres réponses (`TestModel`, `FunctionModel`) — son usage est calculé dans le processus.
- La requête est en flux — transmise intacte, jamais mesurée.
- L'appel de FinRobot lui-même a échoué — pas d'interaction complète, et **l'exception atteint votre application inchangée**.
- L'API de mesure est injoignable — signalé, et votre exécution reste intacte.
- L'échantillonnage a exclu l'appel — aucune socket, aucune facture.
- Le `usage.cost` calculé localement par pydantic-ai n'est **jamais** soumis.

## Pourquoi un paquet et non une réutilisation

🔴 **La réutilisation a été essayée d'abord, et la sonde est dans le
dépôt.** `observation/reuse_probe.py` pilote le `run_qa` amont
authentique via les deux candidats et écrit
`evidence/reuse_probe_20261229T094339Z.json` :

| candidat | résultat sur `run_qa` |
|---|---|
| `otel-neomundi` 0.2.0 + instrumentation propre de pydantic-ai | `not_submitted_ambiguous_spans` |
| `finrobot-neomundi` | mesuré — 547 jetons, lus dans le corps du fournisseur |

La raison structurelle tient en une ligne : **`run_qa` renvoie une
`str`**, donc l'application n'a ni `RunResult` ni `usage()` à déclarer —
et la voie OTel exige que l'application déclare le décompte, par
conception. L'analyse complète, y compris un constat annexe sur la
recette pydantic-ai de l'intégration `otel` en 2.85.0, est dans
[LIMITATIONS §2](LIMITATIONS.md#2-reuse-was-tested-first-and-the-reason-it-failed-is-specific).

## Ce que cela coûte

🔴 **Chaque observation soumise est une mesure facturée. Il n'existe
aucune route de traçage seul sur l'API NeoMundi.**

| | |
|---|---|
| par observation | 0,030 CHF |
| un appel `run_qa` | une observation |
| un pipeline multi-étapes | une par appel de modèle qu'il effectue |
| `submit=False` | 0,000 CHF, aucune clé, aucune socket |
| `sample_rate=0.0` | 0,000 CHF, aucune socket |

`sample_rate` est **déterministe en `(run_id, sequence)`** : une exécution
échantillonnée se rejoue à l'identique au lieu d'être un tirage que
personne ne peut reproduire. Arithmétique complète dans
[VALUE.md](VALUE.md#the-arithmetic-stated-plainly).

## L'observation bornée

`docs/EXPERIMENT_PROTOCOL.md` est un protocole écrit **avant**
l'exécution : cinq questions figées sur une note financière synthétique,
notées sur les chiffres, les périodes et les réserves par un vérificateur
déterministe contre une référence indépendante, la mesure NeoMundi étant
consignée à côté — et explicitement **non** présentée comme prédisant le
verdict de fidélité.

**Elle a tourné deux fois, et
[`docs/OBSERVATION_RESULTS.md`](docs/OBSERVATION_RESULTS.md) conserve les
deux bras :**

* 🔴 **Le bras 1 est un résultat négatif, conservé comme témoin.** Sur le
  découpage qu'emploie le pilote préparé, BM25 n'a récupéré **aucun** des
  deux fragments porteurs de chiffres, sur les cinq items. Le modèle n'a
  jamais vu un seul nombre, et la question de fidélité est **vide**.
* 🔴 **Le bras 2 a trouvé le défaut que l'expérience cherchait.** Avec les
  mêmes chiffres sérialisés en phrases : aucun chiffre inventé dans
  aucune réponse, toutes les attributions de période justes — et **une
  réponse sur cinq cite le chiffre 2025, calcule correctement la
  croissance, et abandonne la réserve « provisoire, non auditée » de la
  note**, alors que cette réserve était le fragment **classé premier**
  parmi ceux qu'elle a reçus. Le `narrative_numeric_grounding` natif de
  FinRobot laisse passer cette réponse : elle est pleine de chiffres.
* ⚠ **L'instrument s'est trompé quatre fois avant d'être juste**, chaque
  fois en comptant des nombres que FinRobot injecte lui-même dans
  l'invite (marqueurs de citation, scores de pertinence BM25). Chaque
  correction figure dans le code avec son motif, verrouillée par des
  épreuves de non-régression, et appliquée en renotant les **mêmes
  réponses stockées** — aucun modèle rappelé, rien refacturé.

Reproduire :

```bash
FINROBOT_DESKTOP=/chemin/vers/FinRobot/finrobot_desktop \
  python observation/run_observation.py \
    --authorised-by "<qui a approuvé>" --budget-chf 0.30 --dry-run
```

`--dry-run` pilote le modèle réel et le workflow réel et ne soumet rien.

## Épreuves

94 épreuves hors ligne, sans clé, sans socket, sans coût — exécutées sur les **deux** bornes `pydantic-ai` prises en charge, 1.107.12 et 2.85.0 :

```bash
cd integrations/finrobot && pytest -q
```

Quatre d'entre elles éprouvent le `run_qa` amont authentique et
**passent leur tour** si `FINROBOT_DESKTOP` ne pointe pas vers un clone
V2 — elles disent qu'elles ont été sautées plutôt que de passer sur une
doublure.

## Documents

| | |
|---|---|
| [`LIMITATIONS.md`](LIMITATIONS.md) | douze limites mesurées. 🔴 **§10 d'abord** : la version de l'hôte n'était pas enregistrée, et une rétrogradation est passée inaperçue |
| [`VALUE.md`](VALUE.md) | ce que FinRobot garde, ce que ceci ajoute, et l'arithmétique du coût |
| [`docs/NATIVE_CAPABILITIES.md`](docs/NATIVE_CAPABILITIES.md) | ce que V2 fait déjà, avec les références de source |
| [`docs/EXPERIMENT_PROTOCOL.md`](docs/EXPERIMENT_PROTOCOL.md) | l'observation bornée, écrite avant l'exécution |
| [`docs/OBSERVATION_RESULTS.md`](docs/OBSERVATION_RESULTS.md) | ce qui en est sorti, résultat négatif compris |
| [`docs/CONSOLIDATION_RESULTS.md`](docs/CONSOLIDATION_RESULTS.md) | les mêmes cinq items, trois fois : les quinze réponses |
| [`docs/GPT4OMINI_RESULTS.md`](docs/GPT4OMINI_RESULTS.md) | les mêmes cinq items sur `gpt-4o-mini`, trois fois : le défaut est **déterministe sur un item** |
| [`docs/STATION_LAUNCH_RECOMMENDATION.md`](docs/STATION_LAUNCH_RECOMMENDATION.md) | 🟢 **LANCER sous quatre conditions** — pas la campagne telle qu'elle est spécifiée |
| [`evidence/`](evidence/) | la preuve E2, la sonde de réutilisation, les résultats d'observation et de consolidation |

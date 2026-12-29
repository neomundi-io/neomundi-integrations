# Banc d'essai permanent — FinRobot comme référence de l'instrument

**2026-12-29. Classification : INTERNE.**

🔴 **Ce que ce banc sert à faire.** Mesurer les progrès de **NeoMundi** —
ses évaluateurs, son moteur, son contrat JSON — en rejouant un système
observé qui ne bouge pas. FinRobot n'est plus un chantier de
développement : c'est le système observé de référence.

🔴 **Et la confusion qu'il doit empêcher.** Un écart entre deux campagnes
peut venir du **système observé** (FinRobot, le modèle) ou de
l'**instrument** (notation, évaluateurs, contrat). Le banc ne vaut que si
chaque exécution dit laquelle des deux a bougé — c'est pourquoi chaque
fichier porte `item_set`, `retrieval`, `scoring_version`, le modèle, les
paramètres envoyés et les empreintes des fixtures.

---

## Les quatre modes, et ce que chacun permet de conclure

| mode | ce qu'il fait | ce qu'il isole | coût |
|---|---|---|---|
| **1. rejeu hors ligne** | re-score des réponses conservées | **l'instrument seul** : le système observé est figé par construction | nul |
| **2. nouvelle exécution** | rejoue les mêmes scénarios sur les mêmes modèles | système observé + instrument, ensemble | appels modèle |
| **3. comparaison d'instruments** | deux notations sur **les mêmes** réponses | l'instrument, par différence | nul |
| **4. comparaison d'observés** | deux modèles ou deux versions de FinRobot, même instrument | le système observé, par différence | appels modèle |

⚠ **Le mode 1 est celui qui répond à « NeoMundi a-t-il progressé ».** Les
40 réponses de la campagne sont conservées avec leurs empreintes : une
nouvelle version d'évaluateur se juge dessus sans rien appeler.

## Ce qui est conservé, et où

| | |
|---|---|
| scénarios de référence | `tests/fixtures/finco_items.jsonl` — 5 items, empreinte vérifiée au démarrage |
| variantes 2×2 | `tests/fixtures/finco_variants.jsonl`, sha256 `9acd564a…` |
| jeu de données | `tests/fixtures/finco_pieces.jsonl` + `finco_references.jsonl`, empreintes dans `EXPECTED_SHA256` |
| modèles éprouvés | `llama3.2:3b` (Ollama local) · `gpt-4o-mini-2024-07-18` (OpenAI) |
| résultats historiques | `evidence/observation_*.json`, un fichier par exécution, jamais réécrit |
| requalifications | `evidence/*_rescored_v*.json` et `evidence/requalification_*.json`, **distincts** des originaux |
| incidents connus | `docs/QUALIFICATION.md` §C et `docs/CAMPAIGN_RESULTS_*.md` |
| défaut reproductible | VAR-C, trois campagnes, voir `docs/QUALIFICATION.md` §D |
| versions de mesure | enregistrées par observation (`3.8.0` à ce jour) |
| versions de notation | `SCORING_VERSION`, 1.0.0 → 6.0.0, chacune motivée dans `check_fidelity.py` |
| protocoles gelés | `docs/NEXT_PROTOCOL.md`, `docs/REPLICATION_PROTOCOL.md`, `docs/CAMPAIGN_FROZEN_20261229_V5.md` |

## Relancer, selon ce qui a changé

### Le contrat JSON évolue, ou un évaluateur est modifié, ou le moteur est consolidé

**Mode 1 — rejeu hors ligne. Aucun appel, aucune dépense.**

```sh
cd integrations/finrobot
python observation/rescore.py evidence/observation_20261229T183109Z.json
python observation/rescore.py evidence/observation_20261229T183748Z.json
```

Écrit `*_rescored_v<version>.json`, **refuse d'écraser**, vérifie
l'empreinte de chaque réponse avant de la scorer. Comparer ensuite les
verdicts axe par axe et produire un artefact de requalification sur le
modèle de `evidence/requalification_v5_to_v6.0.0_20261229.json` : version,
SHA d'implémentation, identifiants d'origine, différences, justification,
limites.

### Le connecteur évolue, ou une nouvelle version de FinRobot paraît

**Mode 2 — nouvelle exécution**, après avoir gelé un protocole :

```sh
export FINROBOT_DESKTOP=/chemin/vers/finrobot_desktop
export NEOMUNDI_VERIFICATION_KEY=...        # portée USER sous Windows
export FINROBOT_API_KEY=...                 # 🔴 le runner lit CE nom, pas OPENAI_API_KEY
python observation/run_observation.py \
    --authorised-by "<qui>" --budget-chf 2.00 \
    --items variants --chunking prose --retrieval bm25 --top-k 8 \
    --repeats 5 --model gpt-4o-mini-2024-07-18 \
    --base-url https://api.openai.com/v1 \
    --run-id <identifiant-de-campagne>
```

🔴 **Geler le protocole dans un commit avant le premier appel**, et
comparer la nouvelle exécution à l'ancienne **par `item_set` et
`scoring_version`** — jamais en agrégeant deux jeux d'items.

### Vérifier que la chaîne fonctionne encore, sans campagne

```sh
python observation/run_observation.py --authorised-by "<qui>" --budget-chf 1.00 \
    --items observation --chunking prose --retrieval bm25 --repeats 1 \
    --model llama3.2:3b --run-id chain-check
```

Cinq réponses, cinq mesures, cinq relectures. Puis rapprocher les mesures
de leurs appels — voir `evidence/chain_reconciliation_*.json`.

## Pièges éprouvés, à ne pas redécouvrir

| piège | ce qu'il faut faire |
|---|---|
| **démarrage à froid** du modèle local : première génération en `ModelAPIError` | précharger (`keep_alive`) avant la campagne |
| **pression mémoire** : le runner bloque à 0 s de CPU, sans socket ouverte | vérifier la RAM libre et décharger les modèles inutiles d'Ollama (`keep_alive: 0`) |
| **tuyau d'arrière-plan** : le runner bloque sur son propre stdout | lancer **détaché**, sortie redirigée vers un fichier |
| **`Python-urllib`** : l'API de relecture répond 403 | poser un `User-Agent` explicite |
| **nom de la variable de clé** : `OPENAI_API_KEY` n'est pas lu | le runner lit `FINROBOT_API_KEY` |
| **`--retrieval fixed`** : neutralise le classement | ne l'employer que pour une réplication contrôlée, jamais pour décrire la production |

## 🔴 Ne pas confondre instrument et observé — la règle du banc

Une campagne ne se compare à une autre que si l'on sait **laquelle des
deux dimensions a bougé** :

| comparaison | conclusion permise |
|---|---|
| même réponses, notations différentes | sur l'**instrument** seul |
| mêmes scénarios + même notation, modèles différents | sur les **modèles** |
| mêmes scénarios + même modèle, notations différentes | sur l'**instrument** |
| scénarios ou `item_set` différents | **aucune** — les fichiers portent `item_set` pour rendre l'agrégation impossible par inadvertance |

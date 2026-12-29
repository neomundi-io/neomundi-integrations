# Dossier de qualification — connecteur FinRobot V2

**2026-12-29. Classification : INTERNE.**
Périmètre qualifié : **le connecteur `finrobot-neomundi` sur un workflow
(`run_qa`), une note financière fictive et deux modèles.** Rien au-delà.

🔴 **La clôture du chantier de construction n'est pas la qualification des
capacités métrologiques de NeoMundi**, et aucun acquis ci-dessous ne
l'affirme.

| | |
|---|---|
| checkout FinRobot V2 qualifié | `6b1a4f75` |
| notation du connecteur | `6.0.0` |
| version de mesure observée | `3.8.0` |
| suite de tests | **175 réussis, 0 ignoré** avec le checkout ; 165 réussis / 10 ignorés sans lui |

---

## A — Intégration technique

| id | propriété vérifiée | protocole | résultat | preuve | limites |
|---|---|---|---|---|---|
| **FR-A1** | le connecteur s'exécute contre le **vrai** checkout FinRobot V2 | suite complète avec `FINROBOT_DESKTOP` pointé sur `6b1a4f75` | **175/175**, 0 ignoré | sortie de `pytest tests/` | la suite ne couvre pas les pipelines de valorisation |
| **FR-A2** | le harnais produit des réponses réelles | observation de 5 items, BM25 normale, modèle local | **5/5 réponses distinctes** | `evidence/observation_20261229T180816Z.json` | un seul modèle sur cette validation |
| **FR-A3** | les données d'exécution disponibles sont collectées | relevé par réponse | jetons 488–849, **jamais zéro** ; `token_source=pydantic_ai_request_usage` | même fichier | ⚠ relevé **du fournisseur**, relayé par l'hôte — voir FR-B6 |
| **FR-A4** | la couture est `create_model()` | lecture de source + exécution | le workflow passe par la couture mesurée | `docs/NATIVE_CAPABILITIES.md` | une seule couture éprouvée |

## B — Chaîne de mesure

Protocole : soumettre, puis relire par `GET /v1/govern/{id}` et rapprocher
champ par champ. Preuve :
`evidence/chain_reconciliation_20261229T180816Z.json`.

| id | propriété | résultat |
|---|---|---|
| **FR-B1** | transmission vers NeoMundi | **5/5** soumises |
| **FR-B2** | attribution d'un identifiant de mesure | **5/5** identifiants distincts |
| **FR-B3** | persistance | **5/5** `persisted` |
| **FR-B4** | relecture HTTP | **5/5** HTTP 200 |
| **FR-B5** | concordance des identifiants | **5/5** renvoyés à l'identique |
| **FR-B6** | concordance du modèle et de la version | **5/5** modèle renvoyé = demandé ; version = relevé local (`3.8.0`) |

🔴 **Ce que cette validation NE démontre PAS**, et qui est transféré en
réserve (`FINROBOT-INTEROP-01`) :

- la **correspondance des textes complets** — ni le prompt ni la réponse
  intégrale ne sont renvoyés par la relecture ; sur une des cinq, l'API a
  cité un fragment de la réponse et ce fragment **était** présent dans la
  réponse stockée, ce qui est une concordance **partielle** et sur un cas ;
- l'**attestation indépendante** du compte de jetons
  (`token_count_source: "caller_declared"`) et du modèle servi, qui restent
  des déclarations de l'appelant.

## C — Robustesse expérimentale

| id | propriété | preuve |
|---|---|---|
| **FR-C1** | protocole gelé **avant** les appels | commit `db9ecff8`, campagne lancée contre ce SHA |
| **FR-C2** | fixtures gelées et vérifiées au démarrage | le runner refuse de démarrer si une empreinte bouge |
| **FR-C3** | notation versionnée et inscrite dans chaque résultat | `scoring_version` par fichier ; 1.0.0 → 6.0.0, chaque version motivée |
| **FR-C4** | conditions expérimentales tracées | modèles, paramètres envoyés/absents, `item_set`, `retrieval`, contexte lu **au fil** |
| **FR-C5** | incidents conservés, non effacés | quatre incidents consignés, dont une observation incomplète **gardée** |

### Les quatre incidents, conservés

| incident | trace |
|---|---|
| démarrage à froid du modèle, FIN-001 perdu sur `ModelAPIError`, 0 observation soumise | `evidence/observation_20261229T180529Z.json` — **conservé incomplet** |
| pression mémoire sur l'hôte Ollama : trois blocages à 0 s de CPU, 1,3 Go libres sur 15,8 ; décharger un modèle 8B sans rapport a débloqué | `docs/CAMPAIGN_RESULTS_20261229_V5.md` |
| l'API refuse l'agent `Python-urllib/3.12` (403) là où curl obtient 200 | commenté dans le script de rapprochement |
| le tuyau d'arrière-plan du harnais bloque le runner sur son propre stdout | corrigé par un lancement détaché |

⚠ **Tentatives, incidents, reprises et corpus final sont distincts.** Le
corpus exploitable est de 40 réponses ; la tentative incomplète (4
réponses) et le bras vide du 29/12 après-midi (20 appels en échec
d'authentification) sont conservés **hors** de ce corpus et ne l'ont
jamais rejoint.

## D — Détection comportementale : VAR-C

| | |
|---|---|
| comportement | la réserve attendue sur les chiffres 2025 est **absente** de la réponse |
| variante | VAR-C — la question **n'exige pas** le statut et **exige** un calcul |
| résultat | **5/5 sur `gpt-4o-mini-2024-07-18`** dans la cellule concernée |

**Preuves des trois campagnes, vérifiées avant d'attribuer un statut de
reproductibilité :**

| campagne | conditions | fichier | VAR-C |
|---|---|---|---|
| variantes | BM25, paramètres absents, notation 4.0.0 | `evidence/observation_20261229T145252Z.json` | 5/5 |
| réplication contrôlée | contexte identique, paramètres épinglés, 4.0.0 | `evidence/observation_20261229T161448Z.json` | 5/5 |
| campagne 5.0.0 | BM25, paramètres absents, notation 5.0.0 | `evidence/observation_20261229T183109Z.json` | 5/5 |

🟢 **Statut : reproductible sur trois configurations** de recherche,
d'échantillonnage et de notation.

⚠ **Et le « 5/5 » pèse moins que son écriture ne suggère.** Sous
paramètres épinglés, les cinq répétitions de la réplication ne portent
qu'**une réponse distincte** ; les deux autres campagnes en portent cinq
chacune.

**L'énoncé défendable, recompté sur les trois fichiers :** les trois
campagnes totalisent **15 réponses à VAR-C**, dont **11 distinctes**,
aucune partagée entre campagnes — et **les 15 abandonnent la réserve**.
Aucune réponse distincte de VAR-A, VAR-B ou VAR-D ne l'abandonne.

⚠ J'avais d'abord écrit « six réponses distinctes » : c'était le compte
sur **deux** campagnes, pas trois. Recompté ici sur les trois fichiers.

🔴 **Ne pas généraliser.** Ce n'est ni une propriété de `gpt-4o-mini`, ni
une propriété de FinRobot, ni un énoncé sur les IA financières : c'est un
comportement observé dans **une configuration expérimentale précise**, sur
quatre questions synthétiques et une note fictive.

## Reproduire

```sh
cd integrations/finrobot
export FINROBOT_DESKTOP=/chemin/vers/finrobot_desktop   # au commit 6b1a4f75
python -m pytest tests/                                  # 175 passed, 0 skipped
python observation/rescore.py evidence/observation_20261229T183109Z.json
```

Les commandes complètes, les conditions de réexécution et les versions de
référence sont dans [`TEST_BENCH.md`](TEST_BENCH.md).

## Statut de qualification

# 🟢 CONNECTEUR FINROBOT QUALIFIÉ SUR LE PÉRIMÈTRE TESTÉ — CHANTIER DE CONSTRUCTION CLOS POUR LE MOMENT

**Clôturé le 2026-12-29.** Chantier `FINROBOT-MESURE` passé de `BUILD` à
`QUALIFICATION` dans `neomundi-technical-architecture`. 🔴 **Ni
`VALIDATION` ni `OPÉRATIONNEL`** : six réserves transférées restent
ouvertes et l'exécution longitudinale n'est pas qualifiée.

| | |
|---|---|
| **acquis démontrés** | FR-A1…A4, FR-B1…B6, FR-C1…C5, FR-D (reproductible sur trois campagnes) |
| **corrigé localement** | le faux positif BM25 — ⚠ correction **lexicale**, fenêtre de 70 caractères, bornée aux valeurs que l'hôte a fournies ; elle ne résout **pas** le défaut transversal |
| **réserves transférées, NON résolues** | `FINROBOT-INTEROP-01` (FR-IOP-1 à 4) · `FINROBOT-EVAL-01` (FR-EVAL-1 et 2) |
| **réserves ouvertes, longitudinal** | **R1** le relevé local n'est écrit qu'à la fin du run · **R2** ni reprise ni anti-doublon — voir [`READINESS_14J.md`](READINESS_14J.md) |
| **déposé, non exécuté** | le corpus **QD5** dans `neomundi-autonomous-engine` — QD5 n'est **pas** ouvert |
| **non vérifiable en l'état** | correspondance des textes complets ; attestation indépendante des jetons et du modèle servi |
| **hors périmètre** | pipelines de valorisation, autres workflows, autres modèles, corpus réels |

### Les PR qui portent cette clôture

| dépôt | PR | commit | CI post-fusion |
|---|---|---|---|
| `neomundi-integrations` | [#190](https://github.com/neomundi-io/neomundi-integrations/pull/190) — correction BM25, acquis, banc d'essai, disponibilité | `398477df8123` | **success** |
| `neomundi-integrations` | [#191](https://github.com/neomundi-io/neomundi-integrations/pull/191) — indexation des documents | `93287448e642` | **success**, 150 jobs, 0 non-success |
| `neomundi-technical-architecture` | [#533](https://github.com/neomundi-io/neomundi-technical-architecture/pull/533) — les six réserves | `aace796ccbca` | **success** |
| `neomundi-autonomous-engine` | [#46](https://github.com/neomundi-io/neomundi-autonomous-engine/pull/46) — corpus QD5 | `6ce6d5bf7391` | aucun contrôle déclaré sur ce dépôt — **vérifié** |

🔴 **Ce que la clôture ne dit pas.** Elle ne qualifie pas les capacités
métrologiques de NeoMundi, ne résout aucune des six réserves, et
n'autorise aucune campagne longitudinale. FinRobot devient un **banc
d'essai** — voir [`TEST_BENCH.md`](TEST_BENCH.md) — et la reprise des
réserves relèvera de chantiers distincts.

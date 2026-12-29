# Disponibilité pour une campagne longitudinale de 14 jours

**2026-12-29. Classification : INTERNE. Aucune campagne lancée, aucun
calendrier posé, aucun déclenchement programmé.**

## Statut

# 🟠 READY WITH RESERVATIONS

Le dispositif exécute des campagnes **bornées** et sa chaîne est prouvée
de bout en bout. Il **n'a pas** les mécanismes qu'une campagne
**longitudinale** suppose : persistance incrémentale, reprise et
anti-doublon. Deux réserves sont bloquantes pour un run continu de 14
jours et ne le sont pas pour 14 runs bornés quotidiens.

---

## Ce qui est vérifié, et comment

| condition | état | comment établi |
|---|---|---|
| connecteur | 🟢 | 175 tests, 0 ignoré, avec le checkout `6b1a4f75` |
| harnais d'observation | 🟢 | exécution réelle le 2026-12-29 : 5 items puis 2 × 20 réponses |
| modèles disponibles | 🟢 | `llama3.2:3b` présent dans Ollama ; `gpt-4o-mini-2024-07-18` joignable |
| dépendances | 🟢 | `pydantic-ai` 1.107.12, relevé dans chaque fichier de résultat |
| accès NeoMundi | 🟢 | clé en portée USER, authentifiée (404 sur un UUID aléatoire, pas 401) |
| accès fournisseur | 🟢 | clé du coffre DPAPI, vérifiée par un appel réel |
| journalisation | 🟢 | une ligne par réponse, horodatée, avec identifiant de mesure |
| persistance des observations | 🟢 **côté serveur** | 40/40 relues comme persistées |
| séparation par campagne | 🟢 | `run_id`, `item_set` et `retrieval` inscrits dans chaque fichier |
| conservation des versions et paramètres | 🟢 | notation, version de mesure, paramètres envoyés **et** absents |
| réponses produites vs réutilisées | 🟢 | `dry_run`, `provider_calls` et `token_source` par réponse |
| échec technique vs comportement observé | 🟢 | `host_failure` nomme l'exception ; une réponse absente n'est jamais remplacée |
| changement de modèle ou d'infrastructure en cours de route | 🟢 | `models_served` attesté **par réponse**, comparable au modèle demandé |

## 🔴 Les deux réserves bloquantes pour un run continu

### R1 — le relevé local n'est écrit qu'à la **fin** du run

`run_observation.py` accumule les réponses en mémoire et n'écrit son
fichier de preuve qu'une fois la boucle terminée. Une interruption au
treizième jour laisse **zéro fichier local** pour ce run.

⚠ **Nuance mesurée, et elle compte** : les observations NeoMundi sont
soumises **au fil de l'eau** et persistées côté serveur avec leur
`request_id`. Une interruption ne perd donc pas les **mesures** — elle
perd le relevé local qui les relie aux questions, aux contextes et aux
réponses brutes. C'est ce relevé qui porte la valeur scientifique.

**Ce qu'il faudrait** : une écriture incrémentale par réponse, ou un
journal d'avancement relu au démarrage.

### R2 — ni reprise, ni anti-doublon

Recherche sur `resume`, `checkpoint`, `idempot`, `dedup` dans le
runner : **zéro occurrence**. Relancer après interruption **refait tout**
depuis le début, et soumet donc à nouveau les observations déjà faites.
Rien n'empêche deux exécutions du même `run_id` de produire deux séries.

**Ce qu'il faudrait** : une clé d'unité stable `(run_id, item_id,
repeat)`, vérifiée avant appel.

🟢 **Contournement disponible sans développement** : découper les 14 jours
en **14 exécutions bornées**, chacune avec son `run_id` daté. Chaque
exécution est alors autonome, son fichier est écrit à sa fin, et une
journée perdue ne coûte que cette journée. C'est la voie réaliste tant que
R1 et R2 ne sont pas traitées — et elle change la nature du dispositif :
14 campagnes bornées comparables, pas un run continu.

## ⚠ Les réserves non bloquantes, mais à surveiller

| | |
|---|---|
| **mémoire de l'hôte** | 3,2 Go libres sur 15,8 au moment de l'écriture, 1,3 Go pendant la campagne. Le runner a calé **trois fois** à 0 s de CPU sous cette pression. Un run quotidien doit vérifier la RAM libre et décharger les modèles inutiles avant de démarrer |
| **runners d'intégration continue** | contention sévère observée le 2026-12-29 : un job de 5 minutes est resté 30 minutes sans progresser, et plusieurs exécutions post-fusion sont restées en file. Sans incidence sur les mesures, mais une campagne pilotée par CI en souffrirait |
| **lancement par tuyau** | le runner bloque sur son propre stdout quand il est lancé derrière un tuyau non drainé. Toute automatisation doit le lancer **détaché**, sortie vers fichier |
| **démarrage à froid** | la première génération après inactivité a échoué une fois en `ModelAPIError`. Précharger avant chaque journée |

## Ce qui reste à faire avant un lancement

1. traiter **R1** (écriture incrémentale) et **R2** (reprise et
   anti-doublon), **ou** acter le découpage en 14 exécutions bornées ;
2. décider du protocole scientifique : nombre d'observations, fréquence,
   modèles définitifs — **hors périmètre de cette mission** ;
3. fixer la conduite en cas de changement de modèle servi en cours de
   campagne (le dispositif le **détecte** ; il ne dit pas quoi en faire) ;
4. vérifier la RAM de l'hôte au moment du lancement, et pas seulement
   aujourd'hui.

🔴 **Non vérifié, donc non déclaré** : la disponibilité de runners dédiés
pour un déclenchement quotidien, et le comportement du dispositif sur 14
jours consécutifs — qui n'a jamais été éprouvé au-delà d'une journée.

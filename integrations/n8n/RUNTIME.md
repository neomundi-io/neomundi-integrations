# Runtime — la mesure continue, activable par `runtime=True`

**Pour qui.** Un auteur de workflow n8n qui veut gouverner une génération
**pendant** qu'elle se produit, au lieu de la juger après.

---

## 1. En une minute

Dans le nœud **NeoMundi**, opération **Observe Stream** :

| réglage | valeur |
|---|---|
| **Continuous Measurement (Runtime)** | `On` |
| **Run Generation** | `On` — ⚠ facture votre fournisseur **et** NeoMundi |
| **Stop Reading When** | votre condition, ou `Never` |

En appel direct, c'est un champ du corps de `POST /v1/govern/stream` :

```json
{
  "prompt": "…",
  "model": "gpt-4o-mini",
  "provider_api_key": "sk-…",
  "runtime": true
}
```

Le flux porte alors des événements **`governance_signal`** pendant la
génération, et le `done` porte un bloc **`runtime`** qui dit ce qui a été
réellement appliqué.

---

## 2. Les trois états, et pourquoi il y en a trois

| `runtime` | ce qui se passe |
|---|---|
| **omis** (`Server Default`) | la plateforme et votre compte décident, **exactement comme aujourd'hui**. Un workflow existant n'est pas affecté. |
| **`false`** (`Off`) | aucun signal pour cette exécution, **quelle que soit** la configuration. Vous pouvez toujours vous retirer. |
| **`true`** (`On`) | actif **si** la plateforme et votre compte l'autorisent. Sinon la demande est **refusée — et déclarée**. |

🔴 **Un refus n'est jamais silencieux.** Si `runtime: true` ne peut pas être
honoré, `done.runtime.resolved_from` vaut `requete_refusee_par_plafond`. Une
option ignorée en silence est pire que pas d'option : vous croiriez mesurer en
continu sans rien mesurer.

---

## 3. Le contrat des signaux

### 🔴 Deux conventions de nommage, dans le MÊME élément de workflow

C'est le piège qui coûte le plus de temps, alors il vient en premier :

| ce que vous lisez | convention | exemple |
|---|---|---|
| `$json.signals[…].signal.*` et `$json.stoppedOn.signal.*` | **camelCase** — le nœud les **normalise** | `signalContract`, `requestId`, `emittedAt`, `measurement.stabilityScore` |
| `$json.done.*` | **snake_case** — le `done` est passé **tel quel**, non filtré | `request_id`, `signal_contract`, `measurement.status` |

Ce n'est pas une incohérence : le `done` n'est pas filtré **à dessein**, pour
qu'un champ ajouté côté serveur vous parvienne sans attendre une version du
connecteur. Les signaux, eux, sont normalisés pour être typés.

⚠ Un appel **direct** à l'API ne voit que la forme du fil, donc **snake_case
partout**. La colonne « sur le fil » ci-dessous est celle-là.

### Les champs

| sur le fil | dans le nœud | ce qu'il sert |
|---|---|---|
| `signal_contract` | `signalContract` | **`neomundi.govern.signal/1.0`** — la forme de l'événement. Versionné à part de `measurement_version`, qui décrit la **sémantique des nombres**. Un consommateur lit les deux. |
| `request_id` | `requestId` | le **même** identifiant que le `done`, donc que l'observation persistée |
| `sequence` | `sequence` | monotone à partir de 1 — détectez une **perte** d'événement sans horloge |
| `emitted_at` | `emittedAt` | l'instant de l'émission |
| `at_token` / `at_token_unit` | `atToken` / `atTokenUnit` | où dans la génération, en `fragments` |
| `measurement_version` | `measurementVersion` | la sémantique des nombres transportés |
| `measurement` | `measurement` | statut, stabilité, `valueKind`, signaux requis manquants |
| `change_causes` | `changeCauses` | **pourquoi** ce signal a été émis — domaine fermé |
| — | `receivedAfterMs` | ⚠ ajouté par le **consommateur** : quand *vous* avez vu le signal. Ce n'est **pas** la latence d'émission du serveur ; l'écart avec `emittedAt` est le transport. |

🔴 **Un signal est un CHANGEMENT, pas une cadence.** Il n'est pas émis à
intervalle fixe : il est émis quand quelque chose a changé depuis la fenêtre
précédente. C'est voulu — une cadence répète, et sept à neuf fenêtres sur douze
ne disaient rien de neuf.

⚠ **Les valeurs intra-génération sont PROVISOIRES** et le disent deux fois :
`measurement.value_kind` et `governance.decision_is_provisional`. Elles ne sont
**pas** comparables à l'agrégat du `done`.

---

## 4. Le bloc `done.runtime`

Il existe pour une raison précise : **sans lui, « aucun signal » est ambigu.**

| champ | |
|---|---|
| `enabled` | le canal a-t-il été actif |
| `resolved_from` | `plafond` · `requete_active` · `requete_desactive` · `requete_refusee_par_plafond` |
| `requested` | ce que vous avez demandé (`null` si omis) |
| `platform_and_account_allow` | le plafond était-il ouvert — pour savoir **où chercher** |
| `windows_considered` / `signals_emitted` / `windows_suppressed` | le compte réel |
| `silence_means` | **une phrase** qui dit pourquoi il n'y a eu aucun signal |

```json
"runtime": {
  "enabled": true,
  "resolved_from": "requete_active",
  "signals_emitted": 0,
  "silence_means": "le canal est ACTIF et aucune fenetre n a porte de changement -- le silence est un resultat, pas une panne"
}
```

### 🔴 Et si `done.runtime` est **absent** ?

Alors l'instance que vous appelez est **antérieure à cette fonctionnalité**.

C'est **mesuré** : le modèle de requête du serveur **ignore** les champs qu'il
ne connaît pas (`extra` non déclaré → défaut Pydantic « ignore »). Une instance
ancienne qui reçoit `runtime: true` ne renvoie donc **pas** d'erreur `422` —
elle **ne fait rien**, en silence.

| ce que vous observez | ce que cela veut dire |
|---|---|
| `done.runtime` **présent**, `enabled: true` | le canal tourne |
| `done.runtime` **présent**, `enabled: false` | lisez `resolved_from` : vous l'avez coupé, ou le plafond a refusé |
| `done.runtime` **absent** | 🔴 l'instance ne connaît pas l'option — **mettez le serveur à jour**, le réglage du nœud n'y changera rien |

🟢 **Conséquence rassurante** : activer le réglage ne peut **pas** casser un
workflow pointé sur une instance ancienne. Il sera inerte, et l'absence du bloc
vous le dira.

---

## 5. Un scénario de gouvernance en exécution

```
Manual Trigger
  → NeoMundi (Observe Stream, Runtime = On, Stop Reading When = Decision)
      → IF   {{ $json.stoppedEarly }}
            TRUE  → votre action d'arrêt / d'alerte
            FALSE → la suite normale du workflow
```

Ce que cela démontre : un consommateur externe reçoit un signal **avant la fin**
de la génération, et **décide** — ici en abandonnant la lecture. Le nœud rend
`stoppedEarly` et `stoppedOn`, c'est-à-dire **ce que votre workflow a fait**,
jamais ce que NeoMundi aurait décidé à votre place.

🔴 **`done` vaut `null` quand le flux ne va pas au bout**, et c'est un fait à
porter : un arrêt précoce signifie qu'**aucune observation n'a été persistée**
pour ce tour. Ne comparez pas les moyennes d'un bras qui s'arrête à celles d'un
bras complet — ce sont deux populations différentes.

⚠ **Une bifurcation DANS LE GRAPHE avant la fin de la génération reste
impossible** : un nœud n8n rend ses éléments à la fin. Ce qui est possible est
une bifurcation dans le **chemin d'exécution du consommateur**, et les deux ne
se confondent pas.

---

## 6. Les limites instrumentales connues

🔴 **Aucune capacité prédictive n'est démontrée.** Un signal dit qu'une
**situation a changé**. Il ne dit **pas** qu'une dégradation va suivre. Détecter
n'est pas prédire.

🔴 **Aucune efficacité d'intervention n'est démontrée.** Une campagne de
**1 260 tours payés** a établi l'inverse d'un bénéfice facile : *une politique
qui détruit la mesure ne peut pas être évaluée sur la mesure qu'elle détruit*.
Et sur 284 tours appariés où le bras conditionné ne s'est jamais arrêté, les
deux bras — **la même configuration** — divergeaient de **10,6 %** sur la
décision par pur ré-échantillonnage. Tout écart plus petit que ce plancher de
bruit ne mesure rien.

🔴 **Un canal de mesure peut mourir sans retour.** `RUNTIME-EXT-30`, **ouvert** :
un canal de cohérence dégradé ne se rétablit **jamais** — ni au repos, ni dix
heures plus tard, ni sur une requête neuve. Une instance atteinte signale alors
100 % de son trafic sur un instrument sain, **jusqu'à son redémarrage**.

🟢 **Et le contrat de mesure tient sous cette panne** : aucun nombre n'est
fabriqué. L'agrégat est **retenu** (`null`, jamais `0`), `decision_basis` vaut
`incomplete_measurement`, `measurement.status` vaut `partial`, et la couverture
tombe. Les trois axes concordent. Un `null` est un **sens**, pas une valeur
manquante.

⚠ **Les mesures indisponibles se lisent, elles ne se devinent pas** :
`measured_signals`, `unmeasured_signals`, `measurement.missing_required` et
`evaluators.*.reason` nomment chaque absence et sa cause.

---

## 7. Ce qui est mesuré, et comment le rejouer

La chaîne a été éprouvée **de bout en bout par une vraie socket** —
`test/e2e/runtime_chain.mjs`, 7 cas, tous verts :

| ce qui est établi | la mesure |
|---|---|
| un signal arrive **avant la fin** | 3 signaux, le premier à **7 ms** sur **102 ms** de lecture, **264 fragments** vus |
| le contrat est versionné et joignable | `neomundi.govern.signal/1.0`, `sequence` **1..3**, `requestId` = `done.request_id` |
| `runtime=false` rend le canal inerte **sans masquer le plafond** | 0 signal, `platform_and_account_allow` reste `true` |
| **rétrocompatibilité** : ne rien envoyer = comportement d'avant | `resolved_from: "plafond"`, 0 signal, et le **vocabulaire du flux est identique** — 8 événements, aucun en trop, aucun manquant |
| un refus n'est jamais silencieux | `resolved_from: "requete_refusee_par_plafond"`, `requested: true`, `enabled: false` |
| un consommateur **décide avant la fin** | arrêt à **15 ms** après 20 fragments, `ending: "stream_stopped_by_workflow"`, `done: null` |

```sh
# dans govern-v3 — un vrai serveur, doubles aux bords reseau uniquement
python scripts/l10_serveur_de_chaine_reelle.py --port 8099 --plafond ouvert
python scripts/l10_serveur_de_chaine_reelle.py --port 8100 --plafond ferme
# ici
npm run build && node test/e2e/runtime_chain.mjs
```

⚠ **Le fournisseur de génération et les trois évaluateurs sont des doubles** —
sinon l'épreuve serait payante. Tout le reste est réel : la route, la
résolution du tri-état, l'assemblage du `done`, le cadrage SSE, la socket, et
`consumeStream` tel qu'il est **publié**.

🔴 **Ce que cela n'établit pas** : une **propagation** n'est ni une capacité
prédictive, ni une efficacité d'intervention, ni une qualification d'endurance.
Voir §6.

---

## Voir aussi

- [`LIMITATIONS.md`](LIMITATIONS.md) — les limites du connecteur, point par point
- [`examples/04_runtime_gouvernance_en_execution.json`](examples/04_runtime_gouvernance_en_execution.json) — le scénario ci-dessus, importable
- [`examples/03_intra_generation_two_arms.json`](examples/03_intra_generation_two_arms.json) — deux bras, pour comparer

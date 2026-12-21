# Runtime — la mesure continue, activable par `runtime=True`

**[Résultats n8n, preuves et préparation d’un pilote](https://github.com/neomundi-io/neomundi-use-cases/blob/main/evidence/n8n/README_FR.md)** — contrôle de réservations et runtime, avec leurs périmètres et limites.

**Pour qui.** Un auteur de workflow n8n qui veut gouverner une génération
**pendant** qu'elle se produit, au lieu de la juger après.

---

## 0. Quick Start — et le prérequis qui décide de tout

🔴 **Vérifiez d'abord que l'instance que vous appelez sert la fonctionnalité.**
Sans ça, tout le reste est inerte — sans erreur, ce qui est pire qu'une erreur.

```
1. Nœud NeoMundi · Observe Stream
2. Continuous Measurement (Runtime) = On
3. Run Generation = Off          ← aucun appel, aucune facture
4. Exécutez, puis regardez la sortie :

   done.runtime PRÉSENT  → l'instance sert la mesure continue. Continuez.
   done.runtime ABSENT   → l'instance est ANTÉRIEURE à la fonctionnalité.
                            Aucun réglage du nœud n'y changera rien :
                            le serveur doit être mis à jour.
```

| prérequis de disponibilité réelle | comment le vérifier |
|---|---|
| l'instance connaît l'option | `done.runtime` est **présent** dans la sortie |
| la plateforme et votre compte l'autorisent | `done.runtime.resolved_from` ≠ `requete_refusee_par_plafond` |
| le canal a tourné | `done.runtime.enabled` vaut `true` |
| des signaux sont arrivés | `signalCount` > 0 — et s'il vaut `0`, lisez `done.runtime.silence_means` |

⚠ **Étape 3 à `Off` volontairement.** Une exécution réelle peut entraîner des frais chez le fournisseur du modèle et utilise une observation NeoMundi. L’[essai de l’API en libre-service](https://controltower.neomundi.io/welcome) inclut 500 observations. Configurez d’abord le workflow à blanc.

---

## 1. En une minute

Dans le nœud **NeoMundi**, opération **Observe Stream** :

| réglage | valeur |
|---|---|
| **Continuous Measurement (Runtime)** | `On` |
| **Run Generation** | `On` — peut entraîner des frais fournisseur et utilise une observation NeoMundi |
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
| **`true`** (`On`) | **actif pour tout compte** dès que la plateforme est allumée — elle l'est en production depuis le 2026-12-12. Refusé — **et déclaré** — seulement si la plateforme est éteinte ou si votre compte s'est retiré. |
| **`false`** (`Off`) | aucun signal pour cette exécution, **quelle que soit** la configuration. Vous pouvez toujours vous retirer. |
| **omis** (`Server Default`) | **inerte**, sauf si votre compte a demandé le signal par défaut. Un workflow existant n'est pas affecté : il ne reçoit rien de plus qu'avant. |

🔴 **La plateforme est un vrai interrupteur.** Éteinte, elle coupe le canal pour
**tout le monde**, quels que soient la requête et le compte
(`resolved_from: plateforme_eteinte`, ou `requete_refusee_par_plafond` si vous
aviez demandé `true`).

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

🔴 **Tant que rien n'est mesuré, il n'y a pas de nombre.** Le premier signal
d'un flux porte en général `measurement.status: "not_attempted"` et
`measurement.stability_score: null`. Ne branchez **jamais** un seuil sans
tester `null` d'abord. Jusqu'au 2026-12-12, ce premier signal publiait `1.0` —
une stabilité parfaite là où rien n'était mesuré (`RUNTIME-SIGNAL-VALEUR-01`,
corrigé).

---

## 4. Le bloc `done.runtime`

Il existe pour une raison précise : **sans lui, « aucun signal » est ambigu.**

| champ | |
|---|---|
| `enabled` | le canal a-t-il été actif |
| `resolved_from` | d'où vient l'état — six valeurs, tableau ci-dessous |
| `requested` | ce que vous avez demandé (`null` si omis) |
| `platform_and_account_allow` | plateforme allumée **et** compte non retiré — pour savoir **où chercher** |
| `windows_considered` / `signals_emitted` / `windows_suppressed` | le compte réel |
| `silence_means` | **une phrase** qui dit pourquoi il n'y a eu aucun signal |

| `resolved_from` | `enabled` | ce que cela veut dire |
|---|---|---|
| `requete_active` | `true` | vous avez envoyé `runtime: true`, et c'est honoré |
| `compte` | `true` | champ omis, et votre compte demande le signal par défaut |
| `requete_desactive` | `false` | vous avez envoyé `runtime: false` |
| `non_demande` | `false` | champ omis — `silence_means` vous dit d'envoyer `runtime: true` |
| `requete_refusee_par_plafond` | `false` | `runtime: true` demandé, mais plateforme éteinte ou compte retiré |
| `plateforme_eteinte` | `false` | champ omis et plateforme éteinte |

⚠ **`plafond` n'existe plus.** C'était la valeur d'avant le 2026-12-12 pour un
champ omis ; elle est remplacée par `compte` et `non_demande`. Un `Switch` qui
la testait ne la verra plus jamais.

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
| `done.runtime` **présent**, `enabled: false` | lisez `resolved_from` : vous l'avez coupé, vous ne l'avez pas demandé, ou la plateforme / votre compte a refusé |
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

## 5 bis. La trace de votre décision — et le `Switch` à trois branches

Le nœud rend un bloc **`decision`**, toujours présent. Il dit ce que **votre
workflow** a fait, jamais ce que NeoMundi aurait fait.

| champ | |
|---|---|
| `decisionContract` | **`neomundi.consumer.decision/1.0`** — versionné à part du contrat du signal : les deux axes évoluent séparément |
| `policy` | la condition que vous avez déclarée, verbatim |
| `outcome` | **`no_policy`** · **`declared_not_satisfied`** · **`satisfied`** |
| `action` | `kept_reading` ou `stopped_reading` |
| `satisfiedBy` | `sequence`, `requestId`, `receivedAfterMs`, `atToken`, `changed` — ou `null` |
| `signalsConsidered` | combien de signaux ont été confrontés à votre politique |
| `neomundiApplied` | **toujours `false`** |
| `effectMeasured` | **toujours `null`** |

### 🔴 Pourquoi trois issues et pas un booléen

`stoppedEarly` est un booléen, et son `false` recouvrait **deux situations
opposées** :

- vous n'avez déclaré **aucune** politique — le `false` ne dit rien du flux ;
- vous avez déclaré une politique et **rien** ne l'a satisfaite — le `false` dit
  alors quelque chose de fort : rien dans cette génération n'a atteint votre
  seuil.

`outcome` les sépare. C'est la même correction que `silence_means` côté serveur,
appliquée côté consommateur. Et c'est **le** champ sur lequel brancher un
`Switch` :

```
NeoMundi (Runtime=On, Stop=Stability)
  → Switch  {{ $json.decision.outcome }}
       "satisfied"               → votre action de gouvernance
       "declared_not_satisfied"  → la suite normale, seuil jamais atteint
       "no_policy"               → observation pure, rien n'était armé
```

### 🔴 Et ce que la trace refuse de dire

`neomundiApplied: false` et `effectMeasured: null` ne sont pas des valeurs par
défaut : ils rendent **structurelle** une séparation qui, sinon, ne serait que
documentée.

| axe | qui le porte | état |
|---|---|---|
| **production du signal** | le serveur | 🟢 démontré |
| **décision du consommateur** | votre workflow, tracée ici | 🟢 démontré |
| **efficacité de l'intervention** | personne | 🔴 **non mesurée** |

Recevoir correctement un signal et agir dessus **ne dit rien** de l'effet de
cette action. Mesurer un effet demande un bras de comparaison et un plancher de
bruit déclaré — voir §6.

🟢 **`satisfiedBy.sequence` et `satisfiedBy.requestId` existent pour ça** : ils
rejoignent la décision à l'observation persistée, ce qui rendra une future
qualification d'efficacité possible. Sans eux, il n'y aurait rien à joindre.

---

## 5 ter. Consigner ce que vous avez FAIT — et le faire contrôler

Le bloc `decision` dit ce que vous avez **décidé**. Il ne dit rien de ce que
vous avez **fait ensuite** : l'action survient après la fermeture du flux, dans
votre graphe. L'opération **Record Consumer Action** la consigne.

🟢 **Elle n'ouvre aucune socket et ne facture rien.** Elle confronte votre
déclaration à la décision qui la précède.

### 🔴 La règle qui compte

> **Une action déclarée n'est pas une action exécutée.**

Un statut `Executed` n'est retenu **que** si vous fournissez un
**identifiant d'observation NeoMundi** qui l'atteste. Sinon il est **dégradé en
`attempted`**, et l'enregistrement dit pourquoi.

Pourquoi cette exigence : un `request_id` est persisté par le serveur et
**relisible** dans son registre. C'est une preuve indépendante de votre
déclaration. Trois autres voies ont été écartées, et elles sont nommées pour
qu'on ne les reprenne pas :

| voie écartée | pourquoi |
|---|---|
| `metadata` de la requête | accepté par l'API, documenté « forwarded for tracing », et **jamais lu** côté serveur : un lien y serait perdu en silence |
| `measurement_context_id` | c'est la **portée d'isolation** de `delta_g` et `esi_q` — le détourner changerait ce qui est mesuré |
| votre parole seule | c'est précisément ce que l'attestation existe pour ne pas accepter |

### Les cinq états, et le domaine fermé

| état | |
|---|---|
| `requested` | déclarée, rien n'a encore été tenté |
| `attempted` | lancée, résultat non confirmé |
| `executed` | confirmée — **exige** une attestation |
| `refused` | déclinée par sa cible, y compris par un humain |
| `failed` | tentée, en erreur |

`actionStatus` est remonté au premier niveau de la sortie, comme
`decision.outcome` : un `Switch` route dessus sans descendre dans la trace.

### Le scénario de réorientation, éprouvé

```
NeoMundi (Observe Stream, Runtime = On, Stop = Any Signal)
  → IF  {{ $json.decision.outcome === "satisfied" }}
       TRUE  → NeoMundi (Observe Stream)      ← la RÉORIENTATION : une
       │        sur votre modèle de secours      seconde génération, mesurée
       │      → NeoMundi (Record Consumer Action)
       │            What the Workflow Did  = "reroute to fallback"
       │            Action Status          = Executed
       │            Attested by Observation ID = {{ $json.requestId }}
       FALSE → la suite normale
```

🟢 C'est ce qui distingue une **réorientation** d'une simple interruption : le
premier flux s'arrête *et* un second traitement s'exécute, dont l'observation
porte son propre `request_id`.

### 🔴 Préparer la mesure des conséquences, sans l'affirmer

Le bloc `observation` ne stocke que des **identifiants** et des **instants** —
jamais des valeurs comparées :

| champ | |
|---|---|
| `beforeRequestId` / `afterRequestId` | l'état **avant** et **après**, par leurs identifiants d'observation |
| `windowMs` | la fenêtre d'observation que vous déclarez |
| `arm` | `control` · `experimental` · `unassigned` — **déclaré, jamais inféré** : un bras choisi après coup n'est pas un bras |
| `comparability` | ce qui rend l'avant et l'après comparables, une condition par ligne |
| `sufficientForComparison` | y a-t-il de quoi comparer **plus tard** |
| `whatIsMissing` | et sinon, **ce qui manque**, nommé |

⚠ **`effectMeasured` vaut toujours `null`.** Avoir de quoi comparer n'est pas
avoir comparé. Une variation mesurée ne serait pas davantage une relation
causale, et le plancher de bruit de **10,6 %** observé sur 284 tours appariés
est une **donnée expérimentale**, pas un seuil universel.

---

## 6. Les limites instrumentales connues

🔴 **Aucune capacité prédictive n'est démontrée.** Un signal dit qu'une
**situation a changé**. Il ne dit **pas** qu'une dégradation va suivre. Détecter
n'est pas prédire.

🔴 **Le signal n'est pas une alerte précoce d'invention — c'est mesuré.**
Pilote préenregistré en production, 160 flux, 2026-12-12
(`RUNTIME-QUALIF-PROD-P01`) :

| ce qui a été mesuré | résultat |
|---|---|
| la stabilité à mi-flux annonce-t-elle la stabilité finale ? | **non démontré** — ρ 0,20, IC 95 % [−0,09 ; 0,51] |
| sujets **inventés** | signalés **19 fois sur 20** par la mesure **finale** ; le signal intra-génération les voit **stables** (0,84) : le juge factuel ne tourne qu'à la clôture |
| contradiction, bascule de sujet | le dernier signal rejoint la finale à quelques millièmes près |
| réponses sans dérive | **2,45** changements annoncés par flux — le signal est bavard |
| promesse produit | `true` → signaux **80/80** ; omis → **0/80** ; latence ajoutée **nulle** |

Conséquence pour votre workflow : pour **arrêter une invention**, lisez la
décision du `done`, pas un signal intermédiaire.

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
| **rétrocompatibilité** : ne rien envoyer = comportement d'avant | `resolved_from: "plafond"` à l'époque (`non_demande` aujourd'hui), 0 signal, et le **vocabulaire du flux est identique** — 8 événements, aucun en trop, aucun manquant |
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

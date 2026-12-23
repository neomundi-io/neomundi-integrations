# n8n-nodes-neomundi

**[Résultats n8n, preuves et préparation d’un pilote](https://github.com/neomundi-io/neomundi-use-cases/blob/main/evidence/n8n/README_FR.md)** — contrôle de réservations et runtime, avec leurs périmètres et limites.

[English](README.md) · [Catalogue](../../CATALOG_FR.md) · [Limites](LIMITATIONS.md) · [Valeur](VALUE.md) · [**Démo entreprise**](DEMO_FR.md)

Un nœud communautaire qui mesure un appel de modèle que votre workflow n8n
a **déjà** fait — et qui **refuse tout décompte estimé par n8n au lieu
d'être lu chez le fournisseur**.

> **Niveau de preuve : E2 — mesuré contre la production.** Quatre
> observations réelles soumises par le transport propre de ce connecteur,
> quatre relues comme persistées, `measurement_version 3.5.0`, 0,12 CHF, le
> 2026-12-01. Vérifié contre n8n **2.50.5**. Au-delà : un workflow exécuté
> de bout en bout dans un n8n vierge, et une sonde qui lit la **source
> livrée** de n8n plutôt que sa documentation. Voir
> [LIMITATIONS.md](LIMITATIONS.md) pour ce que E2 **ne dit pas** — en
> particulier, la saisie d’une clé réelle dans l’éditeur n8n reste à vérifier.

---

## 1. La seule chose dont ce nœud parle

Le traceur LLM de n8n écrit les décomptes d'un appel de modèle sous **l'un
de deux noms de champ différents**, et cette différence est toute la
question de la mesure :

| n8n écrit | ce que sont les nombres | ce nœud |
| --- | --- | --- |
| `tokenUsage` | les décomptes **rendus par le fournisseur** | 🟢 mesure |
| `tokenUsageEstimate` | l'estimation **locale** de n8n | 🔴 refuse, par le nom |

Ce n'est pas notre interprétation. C'est lu dans la source livrée de n8n
2.50.5, où le discriminant est littéralement :

```js
const isUsageReported = tokenUsage.completionTokens > 0;
if (isUsageReported) { response.tokenUsage = tokenUsage; }
else                 { response.tokenUsageEstimate = tokenUsageEstimate; }
```

Le refus est donc **un nom de champ, pas un jugement** — et les deux champs
sont mutuellement exclusifs. `node probe.mjs <dossier-avec-n8n>` remesure
tout cela ; c'est gratuit et n'ouvre aucune socket.

🔴 **Pourquoi cela compte.** Un décompte estimé soumis comme mesure est une
mesure fabriquée. C'est pire qu'une mesure absente, parce que cela
ressemble à un résultat.

## 2. Installation sur votre propre instance n8n

La première publication sur npm reste à faire. L’archive locale s’installe
sur une instance n8n auto-hébergée. La validation pour n8n Cloud reste à obtenir.

Depuis la racine du dépôt, préparez l’archive avec Node.js 24 et npm.

```bash
cd integrations/n8n
npm install --ignore-scripts --no-audit --no-fund
npm run build
npm test
npm run test:package
npm pack --ignore-scripts
```

Si vous disposez déjà de l’archive, commencez ici. Dans le dossier des nœuds
communautaires de l’utilisateur n8n, généralement `~/.n8n/nodes`, indiquez
le chemin absolu de votre fichier. Redémarrez ensuite n8n.

```bash
npm install --legacy-peer-deps --ignore-scripts /chemin/vers/n8n-nodes-neomundi-0.1.0.tgz
```

L’instance n8n fournit le module `n8n-workflow`. Consultez aussi le
[guide d’installation manuelle de n8n](https://docs.n8n.io/integrations/community-nodes/installation/manual-install/).

**Vérifiez votre workflow.** HTTP Request peut transmettre le décompte du
fournisseur dans `usage`. Quand AI Agent rend seulement `output` et masque
le décompte de son modèle, le résultat est `not_submitted_no_token_count`.
Rien n’est envoyé. Une mesure ordinaire ne produit pas de contrat signé.

Pour un essai local, ajoutez NeoMundi après un nœud Edit Fields en mode JSON.
Saisissez `{"usage":{"prompt_tokens":10,"completion_tokens":7,"total_tokens":17}}`.
Choisissez **Measure Model Interaction**, réglez **Latency (Ms)** sur `125`
et laissez **Submit** désactivé. Vous devez obtenir `not_submitted_local_only`
et `tokenCount: 17`. Ces valeurs sont simulées. Passez à la réponse réelle
du fournisseur et à une durée mesurée avant tout envoi.

Pour envoyer une mesure, créez un identifiant **NeoMundi API** avec votre
clé NeoMundi et vérifiez l’adresse de destination. L’adresse de production
est `https://api.neomundi.io`. Laissez **Provider API Key** vide pour une
mesure. Le test de connexion utilise votre clé NeoMundi pour lire
`GET /v1/govern/esi-config` sans consommer d’observation. **Submit**
transmet les données choisies à NeoMundi et consomme des crédits.

## 3. L'utiliser

```
Start Timer (Code)  ->  Appel du modèle  ->  NeoMundi
```

| Champ | Valeur |
| --- | --- |
| Token Count Source | `Automatic` — lit l'usage du fournisseur sur l'item |
| Latency (Ms) | `{{ Date.now() - $('Start Timer').first().json.startedAt }}` |
| Submit | **off** pour commencer |

🟢 **Commencer avec Submit à off.** Aucun identifiant, aucune socket, aucune
facturation — et le nœud dit quand même, appel par appel, si l'interaction
*pouvait* être mesurée. « Quelle part de mon workflow est mesurable ? »
devient une question gratuite.

Un workflow prêt à l'emploi :
[`examples/01_http_request_provider_usage.json`](examples/01_http_request_provider_usage.json).

## 4. Les refus, par leur nom

| statut | ce qui s'est passé |
| --- | --- |
| `not_submitted_unverified_token_count` | n8n a écrit `tokenUsageEstimate` : le fournisseur n'a rien publié |
| `not_submitted_no_token_count` | aucun bloc d'usage sur l'item |
| `not_submitted_invalid_token_count` | un bloc d'usage qui n'est pas un entier positif utilisable |
| `not_submitted_no_latency` | aucune latence câblée ; elle n'est jamais estimée ici |
| `not_submitted_local_only` | mesurable, et Submit était à off |
| `not_submitted_transport_error` | l'API de mesure est injoignable ; votre workflow n'est pas touché |

🔴 **Un refus omet le décompte au lieu de rendre zéro.** Zéro est la valeur
la plus favorable, et une mesure jamais prise ne doit pas pouvoir se lire
comme une mesure de zéro.

## 5. 🔴 La limite de couverture à connaître avant de câbler

**Si votre appel de modèle vit dans un nœud AI Agent avec un sous-nœud Chat
Model, il n'y a aucun décompte à lire pour ce nœud.**

n8n [#26302](https://github.com/n8n-io/n8n/issues/26302) — **fermé en
« not planned » le 2026-03-19** — établit que le `tokenUsage` du sous-nœud
n'est jamais remonté vers la sortie de l'Agent.

C'est donc une propriété structurelle et durable de n8n, pas un défaut en
attente de correction, et pas une erreur de votre câblage. Le nœud le dit
dans son refus.

**Ce qui marche aujourd'hui :** un workflow dont l'appel passe par un nœud
**HTTP Request** ou **OpenAI**, où le bloc `usage` du fournisseur arrive sur
l'item. C'est la topologie mesurée de bout en bout le 2026-12-01.

## 6. Coût

| | |
| --- | --- |
| Un refus | **0,00** — aucune socket |
| Submit à off | **0,00** — aucun identifiant requis |
| Une observation soumise | **0,030 CHF** |

Il n'existe aucune route « trace seule » : une observation soumise **est**
une mesure facturée.

## 7. État

| | |
| --- | --- |
| Niveau de preuve | **E2** — 4 observations soumises contre la production, 4 relues comme persistées, `measurement_version 3.5.0`, 0,12 CHF (2026-12-01) |
| Maturité | experimental |
| Cible vérifiée | `n8n` 2.50.5 (bornes 2.19.0 → <3.0) |
| Node | ≥ 20.19 |
| Tests hors ligne | 137 (mesuré le 2026-12-08) |
| Dépendances d'exécution | **zéro**, par les règles de vérification de n8n |
| Licence | **MIT** — ce dossier seulement ; le dépôt est Apache-2.0 (voir [NOTICE](NOTICE)) |
| Scanner officiel n8n | 🟢 **passe** `@n8n/scan-community-package` |
| Publié | 🔴 **DIFFÉRÉ** — autorisé, outillé, non lancé (voir §2) |
| Statut « vérifié » n8n | 🔴 **non accordé** — soumission et approbation sont distinctes de la publication |
| Contrats RGC sur ces 4 observations | 🔴 **0** — l'émission est gelée en amont (`EVPACK-040`) |

🔴 **La dernière ligne est celle à relire.** Ces quatre observations sont
persistées et relisibles **avec une clé**. Aucune ne porte de contrat RGC
signé : **aucun tiers ne peut donc les vérifier sans clé.** Ce n'est pas un
défaut de ce connecteur — le chemin de mesure n'émet aucun contrat
aujourd'hui — mais aucune revendication de vérifiabilité indépendante ne
peut être bâtie sur ces quatre-là.

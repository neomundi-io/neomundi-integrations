# NeoMundi pour n8n

Votre fournisseur a-t-il indiqué combien de jetons le modèle a utilisés ? Vérifiez-le sur un appel déjà effectué dans votre workflow. Essayez sans clé, puis choisissez les appels à transmettre à NeoMundi pour les mesurer.

**[Guide d’installation actuel](https://github.com/neomundi-io/n8n-nodes-neomundi/blob/main/README_FR.md#installer-sur-n8n-auto-hébergé)** · [n8n-nodes-neomundi sur npm](https://www.npmjs.com/package/n8n-nodes-neomundi)

Ce dossier conserve la version historique **0.1.1** et ses tests sur n8n 2.50.5 auto-hébergé. Les nouvelles versions proviennent du dépôt dédié indiqué ci-dessus. NeoMundi est un nœud communautaire vérifié sur n8n Cloud.

**NeoMundi Agentic Metrology.** La version 0.2.0 de [Campaign 001](https://station.neomundi.org/agentic-mission-001.html) rassemble les étapes et les reçus dans un manifeste et compare plusieurs passes de la même mission. La [version 0.2.2 du connecteur sur npm](https://www.npmjs.com/package/n8n-nodes-neomundi/v/0.2.2) précise le motif du refus lorsque le fournisseur déclare zéro jeton de sortie. Même si le total est positif, le nœud ne peut pas valider le décompte. [Essayez le workflow sans clé API](https://github.com/neomundi-io/n8n-nodes-neomundi/blob/main/README_FR.md#neomundi-agentic-metrology) et repérez l’étape `classify` qui passe de 151 à 152 jetons fictifs. Les intégrateurs peuvent ensuite proposer un suivi premium des appels réels avec une clé NeoMundi et des mesures facturées en crédits.

## 1. Installer le nœud sur votre instance n8n

1. Avec un compte propriétaire ou administrateur, ouvrez **Settings → Community nodes → Install**.
2. Saisissez `n8n-nodes-neomundi`, lisez l’avertissement sur le code communautaire puis choisissez **Install**.
3. Ouvrez un workflow et recherchez **NeoMundi** dans la liste des nœuds.

Si vous administrez n8n en ligne de commande, exécutez la commande suivante dans le dossier des nœuds communautaires du compte qui lance n8n (généralement `~/.n8n/nodes`). Redémarrez ensuite n8n. L’instance fournit le module `n8n-workflow`.

```sh
npm install --legacy-peer-deps --ignore-scripts n8n-nodes-neomundi
```

[Installation dans l’éditeur](https://docs.n8n.io/integrations/community-nodes/installation/gui-install/) · [Installation manuelle](https://docs.n8n.io/integrations/community-nodes/installation/manual-install/)

## 2. Essayer sans clé API

### Importer un exemple de 5 jetons fictifs

Ouvrez [l’exemple sur GitHub](https://github.com/neomundi-io/n8n-nodes-neomundi/blob/main/examples/00_local_token_usage.json) et cliquez sur **Download raw file**. Dans l’éditeur n8n, choisissez **⋯ → Import from File**, sélectionnez le fichier JSON puis cliquez sur **Execute workflow**. Ouvrez **NeoMundi** pour voir les 2 jetons d’entrée et les 3 jetons de sortie. **Submit** reste désactivé. L’exemple fonctionne hors ligne, sans appeler de modèle ni l’API NeoMundi.

### Construire un exemple de 17 jetons fictifs à la main

Créez un workflow avec **Manual Trigger → Edit Fields (Set) → NeoMundi**.
Dans **Edit Fields**, choisissez **JSON Output** et collez cet exemple.

```json
{"usage":{"prompt_tokens":10,"completion_tokens":7,"total_tokens":17}}
```

Dans **NeoMundi**, choisissez **Measure Model Interaction**. Laissez **Token Count Source** sur **Automatic**, réglez **Latency (Ms)** sur `125` et gardez **Submit** désactivé. Lancez le workflow.

| Entrée | Résultat attendu |
| --- | --- |
| Exemple ci-dessus | `not_submitted_local_only` et `tokenCount: 17` |
| AI Agent renvoie seulement `output` et masque le décompte du modèle | `not_submitted_no_token_count` |
| n8n fournit uniquement `tokenUsageEstimate` | `not_submitted_unverified_token_count` |

Dans ces trois cas, le nœud reste en local. Il n’envoie rien et ne consomme aucun crédit NeoMundi. Les valeurs de l’exemple sont simulées. Pour un appel réel, utilisez **HTTP Request** pour conserver le bloc `usage` fourni par le modèle et indiquez la durée mesurée. Le texte seul renvoyé par AI Agent ne permet pas de retrouver le décompte.

### Envoyer une mesure

Créez un identifiant **NeoMundi API** avec votre [clé NeoMundi](https://controltower.neomundi.io/welcome). Vérifiez la destination avant de l’enregistrer. L’adresse de production est `https://api.neomundi.io`. Laissez **Provider API Key** vide pour cette opération. Le test de l’identifiant lit `GET /v1/govern/esi-config` sans consommer d’observation.

Activez **Submit** uniquement pour les données réelles que vous souhaitez transmettre. Une mesure envoyée consomme des crédits. Cette opération ne crée pas de contrat signé.

[Guide anglais](README.md) · [Exemples](examples/) · [Limites](LIMITATIONS.md) · [Démo entreprise](DEMO_FR.md) · [Guide du pilote](https://github.com/neomundi-io/neomundi-use-cases/blob/main/evidence/n8n/README_FR.md)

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

| Réglage du flux | Effet sur la consommation |
| --- | --- |
| Refus | Aucun envoi |
| Submit désactivé | Aucun envoi, aucun identifiant requis |
| Observation soumise | Une mesure décomptée selon les conditions de votre compte NeoMundi |
| `Observe Governed Generation`, Run Generation désactivé | Aucun appel réseau, aucune clé fournisseur requise |
| `Observe Governed Generation`, Run Generation activé | Le fournisseur facture la génération séparément de la mesure NeoMundi |
| Arrêt anticipé selon votre condition | Le fournisseur peut facturer le texte déjà produit. Aucune observation n’est enregistrée pour relecture. |

L’API ne propose pas de traçage seul. Vérifiez les conditions de votre compte avant d’activer l’envoi.

## 7. État

| | |
| --- | --- |
| Niveau de preuve | **E2** — 20 observations soumises contre la production, 20 relues comme persistées, `measurement_version 3.8.0` (2026-12-28, 11 exécutions réelles dans n8n 2.50.20 avec le nœud **publié** 0.1.1). 20/20 vérifiées **sans clé** par un tiers. Toujours **E2**, pas E3 : personne à l'extérieur ne l'a reproduit. Les 4 observations du 2026-12-01 restent sous `evidence/` comme historique. |
| Maturité | experimental |
| Cible vérifiée | `n8n` 2.50.20 (bornes 2.19.0 → <3.0) |
| Node | ≥ 20.19 |
| Tests hors ligne | 142 (mesuré le 2026-12-28, après portage de `node_measurement_380.test.ts` depuis le dépôt canonique) |
| Dépendances d'exécution | **zéro**, par les règles de vérification de n8n |
| Licence | **MIT** — ce dossier seulement ; le dépôt est Apache-2.0 (voir [NOTICE](NOTICE)) |
| Scanner officiel n8n | 🟢 **passe** `@n8n/scan-community-package` |
| Version historique | [npm 0.1.0](https://www.npmjs.com/package/n8n-nodes-neomundi/v/0.1.0) |
| n8n Cloud | NeoMundi est un nœud communautaire vérifié sur n8n Cloud. |
| Contrats signés pour les quatre observations historiques | Aucun. Leur relecture nécessite une clé API. |
| Contrats signés pour les vingt observations du 2026-12-28 | 🟢 **20 sur 20**, vérifiées **sans aucune clé** sur `GET /v1/rgc/verify/{request_id}`. ⚠ Le contrat doit avoir été **émis** d'abord, et l'émettre demande une clé. |

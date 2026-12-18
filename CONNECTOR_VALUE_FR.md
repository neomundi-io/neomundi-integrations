# Qu’apporte NeoMundi à chaque connecteur ?

[English](CONNECTOR_VALUE.md) · [Catalogue technique](CATALOG_FR.md)

Le gain dépend de l’endroit où la mesure arrive. Dans un workflow, elle peut déclencher une revue. Dans une trace, elle permet de retrouver la mesure associée à un appel. Dans un dossier de validation, elle permet de retrouver l’observation qui étaye un contrôle.

## Les 13 connecteurs

Les preuves d’exécution ci-dessous attestent le fonctionnement documenté du connecteur. La colonne « Essai comparatif » décrit le test à mener ou le résultat publié. Les essais n8n et LlamaIndex sont reproductibles.

| Outil seul | Ce que NeoMundi ajoute | Essai comparatif | Preuve disponible |
| --- | --- | --- | --- |
| **CrewAI** orchestre les tâches et les agents. | Le connecteur exporte un span GenAI dans la chaîne OpenTelemetry de l’application et demande une mesure de l’appel lié à la tâche. | Faire rejouer un équipage et vérifier si chaque appel peut être relié à sa tâche et à une mesure exportée. | [Exécution du connecteur](integrations/crewai/evidence/e2_qualification_20261211T172149Z.json) |
| **Dify** exécute des blocs LLM et des branches visuelles. | Les variables de mesure d’un bloc LLM alimentent une branche de revue dans le workflow. | Rejouer les mêmes réponses avec la règle Dify existante, puis avec la branche de revue. Compter les nouveaux défauts détectés et les fausses alertes. | [Exécution du connecteur](integrations/dify/evidence/e2_qualification_20261211T123917Z.json) |
| **Google ADK** trace les tours d’agent et leurs outils. | La trace relie l’identifiant de mesure au tour du modèle et au résultat d’outil consommé. | Chercher si une réponse contraire au résultat d’un outil peut être retrouvée et examinée à partir de la mesure et de la trace. | [Exécution du connecteur](integrations/adk/evidence/e2_qualification_20261130T113205Z.json) |
| **LangChain** enchaîne les appels d’une chaîne ou d’un agent. | Un callback commun ajoute des mesures comportementales aux appels instrumentés. | Rejouer deux versions d’un prompt et comparer les régressions repérées par les contrôles existants puis par les signaux ajoutés. | [Exécution du connecteur](integrations/langchain/evidence/real_execution_20261125T234924Z.json) |
| **LangFlow** assemble et exécute un flux visuel. | L’identifiant, l’état de mesure et le score de stabilité reviennent au flux avec la réponse. | Rejouer le même flux avec et sans branche de revue fondée sur le signal et comparer les destinations prises pour des cas étiquetés. | [Exécution du connecteur](integrations/langflow/evidence/e2_qualification_20261211T135744Z.json) |
| **Langfuse** montre les traces, coûts, latences et scores configurés. | Les signaux effectivement mesurés apparaissent sur la trace, avec le lien vers la mesure NeoMundi. | Introduire un défaut de réponse à latence et coût comparables. Mesurer ce qu’un opérateur repère avec ses scores existants puis avec les signaux ajoutés. | [Relecture Langfuse](integrations/langfuse/evidence/langfuse_readback_20261126.json) |
| **LiteLLM** route les requêtes vers plusieurs fournisseurs. | Une instrumentation unique au niveau de la passerelle recueille les mesures des appels éligibles, avec l’usage fourni par le modèle. | Rejouer un corpus sur deux routes. Comparer couverture de mesure, signaux disponibles et motifs d’absence par fournisseur. | [Exécution du connecteur](integrations/litellm/evidence/e2_qualification_20261126T094917Z.json) |
| **LlamaIndex** recherche des passages et synthétise une réponse. | La mesure d’un appel reçoit les passages récupérés comme contexte. | Sur huit réponses fictives, le contrôle des citations détecte 1 erreur sur 5. Avec NeoMundi, il en détecte 5, sans fausse alerte sur trois réponses correctes aux deux passages. | [Comparatif REST reproductible](comparisons/llamaindex-support/README.md) · [Exécution du connecteur](integrations/llamaindex/evidence/e2_qualification_20261211T170128Z.json) |
| **Microsoft Agent Framework** orchestre les appels et outils de l’agent. | Le middleware mesure les appels éligibles et consigne les cas où l’usage du fournisseur manque. | Rejouer des appels avec et sans données d’usage fournisseur. Vérifier quels appels produisent une mesure relisible et si les autres ont un motif explicite. | [Exécution du connecteur](integrations/agent-framework/evidence/e2_qualification_20261127T140858Z.json) |
| **MLflow** compare les exécutions et leurs traces. | L’identifiant et la version de mesure figurent sur la trace de l’exécution comparée. | Comparer deux exécutions d’un même jeu d’évaluation. Vérifier si un examinateur peut retrouver la mesure de chaque appel signalé et sa version. | [Exécution du connecteur](integrations/mlflow/evidence/e2_qualification_20261126T165539Z.json) |
| **n8n** compare le reçu de réservation au registre. | La mesure du texte adressé au client ajoute une alerte de revue lorsque le score dépasse le seuil fixé. | Sur dix cas fictifs, le contrôle du reçu détecte 3 anomalies sur 7. Le même flux avec NeoMundi en détecte 7, avec une fausse alerte, aux deux passages. | [Comparatif REST reproductible](https://github.com/neomundi-io/neomundi-use-cases/blob/main/evidence/n8n-neomundi-reservations/README_FR.md) · [Preuve du nœud dédié](integrations/n8n/evidence/e2_qualification_20261201T203138Z.json) |
| **OpenAI Agents SDK** trace les appels du modèle et l’enchaînement des outils. | La mesure est rattachée à l’agent et aux outils demandés, y compris au tour qui reprend après un résultat d’outil. | Introduire une erreur avant ou après un outil. Vérifier si la mesure et la trace situent le tour à examiner. | [Exécution du connecteur](integrations/openai-agents/evidence/e2_qualification_20261126T140137Z.json) |
| **OpenTelemetry** exporte les spans et leur durée. | L’identifiant de mesure relie un span GenAI à son observation NeoMundi. | Partir d’un span exporté et vérifier la jointure vers la mesure, y compris le cas d’un span sans mesure disponible. | [Exécution du connecteur](integrations/otel/evidence/e2_qualification_20261126T210719Z.json) |

Le comparatif de réservation n8n utilise un nœud HTTP et l’API REST. Le nœud dédié dispose de sa propre preuve d’exécution.

## Les 4 compatibilités par réutilisation

Ces recettes ont une preuve hors ligne. La dernière colonne indique ce qu’il reste à observer sur le service.

| Outil | Ce que NeoMundi apporte | Recette et vérification sur le service |
| --- | --- | --- |
| **OVHcloud AI Endpoints** via LiteLLM | Mesurer depuis la même passerelle les appels OVHcloud et ceux des autres fournisseurs instrumentés. | [Recette](CATALOG_FR.md#ovhcloud-ai-endpoints-litellm). Rejouer avec un appel OVHcloud réel et vérifier la couverture par route et mode de réponse. |
| **Fiddler** via OpenTelemetry | Faire voyager l’identifiant de mesure dans la trace destinée à Fiddler. | [Recette](integrations/otel/examples/03_fiddler_recipe.py). Vérifier que le compte reçoit et affiche le span et que l’identifiant permet de retrouver la mesure. |
| **ValidMind** via OpenTelemetry et le SDK ValidMind | Rattacher les références de la mesure au dossier de validation du modèle correspondant. | [Recette](integrations/otel/examples/04_validmind_recipe.py). Vérifier la réception des références et leur relecture depuis le dossier du modèle. |
| **Credo AI** via OpenTelemetry et le SDK Credo AI | Associer les références de mesure et l’empreinte du dossier à un contrôle ou à un modèle. | [Recette](integrations/otel/examples/05_credoai_recipe.py). Vérifier le rattachement au bon objet, le type de preuve et la relecture depuis l’interface. |

## Datadog

**Aucun gain de détection par rapport à Datadog n’est établi dans les résultats reproductibles liés à cette page.** Le point d’intégration documenté passe par OpenTelemetry. Le processeur NeoMundi peut inscrire l’identifiant de mesure dans le span GenAI que l’exporteur transmet à son outil de traces. La preuve open source couvre le processeur et le rattachement de la mesure. La relecture depuis un compte Datadog et le gain éventuel sur les détections restent à documenter. [Documentation OpenTelemetry](integrations/otel/README.md) · [Preuve d’exécution](integrations/otel/evidence/e2_qualification_20261126T210719Z.json)

Pour mesurer le gain, rejouer les mêmes interactions étiquetées avec les évaluateurs et seuils Datadog déjà configurés, puis avec la mesure NeoMundi activée. Relever les défauts supplémentaires détectés, les fausses alertes, la couverture et le surcoût.

## Protocole commun

Figer le corpus, les réponses, les versions et la configuration habituelle de l’outil. Exécuter le même scénario avec et sans l’intégration. Pour une alerte, publier les vrais positifs, les fausses alertes et les cas sans mesure. Pour une trace ou un dossier, publier le taux de rattachement et de relecture, ainsi que les erreurs ou les références manquantes. Conserver les commandes, les résultats des deux variantes et les limites observées.

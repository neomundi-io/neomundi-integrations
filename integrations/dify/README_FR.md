# NeoMundi pour Dify

**Mesurer les appels LLM de vos workflows Dify.** Placez l'outil *Measure an LLM
call* après un nœud LLM, branchez le texte et le bloc `usage` de ce nœud : chaque
exécution rend une mesure NeoMundi signée, ou la raison nommée pour laquelle rien
n'a été envoyé.

- **Auteur :** NeoMundi · **Contact :** contact@neomundi.org
- **Sources :** <https://github.com/neomundi-io/neomundi-integrations/tree/main/integrations/dify>

## Installation

1. Installer **NeoMundi** depuis la Dify Marketplace.
2. *Facultatif :* dans **Outils → NeoMundi → Autoriser**, coller votre clé d'API.
   Sans clé, l'outil fonctionne en **mode local gratuit** : il prépare la mesure
   et n'envoie rien. Pour obtenir une clé : <https://neomundi.io/contact-us/>.

## Brancher

| Champ de l'outil | À brancher depuis le nœud LLM | Requis |
|---|---|---|
| Model answer | `text` | oui |
| Prompt | le prompt envoyé | non |
| Total tokens | `usage.total_tokens` | oui, pour soumettre |
| Latency (seconds) | `usage.latency` | oui, pour soumettre |
| Run id | `sys.workflow_run_id` | pour l'échantillonnage |

## Ce que ça coûte

Chaque mesure soumise est décomptée selon les conditions de votre offre.
Sans clé, avec
*Submit* éteint, hors échantillon, ou quand un décompte manque, rien n'est envoyé
ni facturé. Le décompte n'est **jamais estimé** par le plugin — mais Dify peut,
lui, transmettre une estimation : voir [LIMITATIONS.md](LIMITATIONS.md), point 2.

## Confidentialité

Voir [PRIVACY.md](PRIVACY.md).

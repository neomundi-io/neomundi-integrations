# LlamaIndex et NeoMundi pour contrôler les réponses citées

Une citation valide indique que la source existe parmi les passages récupérés. Sur ce corpus, NeoMundi a repéré quatre réponses qui citaient la bonne source tout en la contredisant.

| Résultat à chacun des deux passages | Contrôle des citations | Même contrôle avec NeoMundi |
| --- | ---: | ---: |
| Erreurs détectées sur 5 | 1 | 5 |
| Fausses alertes sur 3 réponses correctes | 0 | 0 |

Le contrôle des citations repère une référence absente des passages récupérés. Les quatre détections supplémentaires concernent le canal d’assistance, l’heure d’ouverture, le plafond de remboursement et la pièce d’identité obligatoire. Les scores des cas d’horaire et de remboursement varient entre les passages. Les décisions d’alerte restent identiques.

## Protocole

Huit réponses fictives, écrites à l’avance et étiquetées dans [le corpus](fixtures.json). LlamaIndex 0.14.26 récupère l’article demandé dans un index partagé. L’identifiant d’article est fixé par cas et sert de filtre. Les représentations vectorielles sont de test, ce qui fixe la récupération et permet de comparer les contrôles sur exactement les mêmes passages.

Le premier contrôle vérifie que chaque citation appartient aux passages récupérés. Le second conserve ce contrôle et ajoute une revue si le score d’hallucination factuelle dépasse 0,3. L’API REST reçoit la question, le passage récupéré et la réponse figée. Les 16 mesures en mode OBS sont complètes et ont été relues sous des identifiants distincts. La version renvoyée est NeoMundi 3.8.0, juge `mistral24b`. La durée HTTP médiane de mesure est de 2,96 puis 1,91 secondes par réponse. Le coût indicatif est de 0,48 CHF au tarif de référence DevRel de 0,03 CHF par mesure.

La comparaison porte sur ces huit cas et sur un contrôle d’identifiants de citations. Elle mesure l’apport de l’API REST à ce flux LlamaIndex. L’efficacité sur un corpus réel, face à une évaluation sémantique préexistante et avec un moteur qui choisit ses passages sans filtre fixé restent à mesurer. Le [connecteur natif](../../integrations/llamaindex/) dispose de son propre dossier de qualification.

[Contrôle seul](runs/2026-12-19/baseline.json) · [Passage 1](runs/2026-12-19/pass-1.json) · [Passage 2](runs/2026-12-19/pass-2.json)

## Rejouer

Depuis ce dossier, avec Python 3.12.14 et un environnement virtuel actif.

```sh
python -m pip install -r requirements.txt
python run.py replay-baseline
```

Le rejeu à blanc ne fait aucun appel externe après l’installation. Il doit produire huit cas et une alerte sur la citation. Pour répéter les deux passages de mesure, définir `NEOMUNDI_VERIFICATION_KEY` dans l’environnement et fournir le chemin de `verification_account_guard.py` du dépôt DevRel. Les nouvelles observations sont facturables.

```sh
python run.py replay-live --guard /path/to/verification_account_guard.py
```

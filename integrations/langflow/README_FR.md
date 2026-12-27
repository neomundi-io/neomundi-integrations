# NeoMundi pour LangFlow

**Mesurez les appels de modèle de vos flux LangFlow.** Le composant *NeoMundi
Measured Model Call* appelle le modèle que vous branchez, chronomètre l'appel,
lit le décompte de jetons rendu par le fournisseur, et rend la réponse du modèle
avec une mesure NeoMundi signée — ou la raison nommée pour laquelle rien n'a été
envoyé.

| | |
|---|---|
| Maturité | expérimentale |
| Exécution réelle | E2 — trois vrais appels de modèle mesurés et relus comme persistés (mesure 3.8.0) |
| LangFlow | `lfx` 1.14 (la bibliothèque de composants de LangFlow), Python 3.10+ |
| Réseau | `api.neomundi.io` seulement, et seulement avec une clé |

## Ce qu'il fait

Le composant appelle **une fois** le modèle branché, avec votre entrée et un
message système facultatif, et :

- **chronomètre lui-même l'appel** — LangFlow ne met pas de latence sur les
  messages qu'un flux peut lire ;
- **lit le décompte du fournisseur** avec la fonction de LangFlow
  `extract_usage_from_message` — un décompte n'est jamais estimé ;
- soumet une observation à `POST https://api.neomundi.io/v1/govern`.

La réponse continue son chemin sans changement. Un échec de la mesure ne casse
jamais le flux : il revient comme un statut nommé.

## Installation

Dans l’environnement Python de LangFlow, installez le composant depuis PyPI.

```bash
pip install langflow-neomundi
```

Pour travailler depuis les sources, utilisez cette autre commande.

```bash
pip install "git+https://github.com/neomundi-io/neomundi-integrations#subdirectory=integrations/langflow"
git clone https://github.com/neomundi-io/neomundi-integrations
export LANGFLOW_COMPONENTS_PATH="$PWD/neomundi-integrations/integrations/langflow/langflow_components"
langflow run
```

Sans clé, il tourne en **mode local gratuit** : il appelle le modèle, rend la
charge qui *serait* envoyée, et n'envoie rien. Pour une clé :
<https://neomundi.io/contact-us/> — l'accès est accordé par l'équipe NeoMundi.

## Ce qu'il rend

- **Model Response** — la réponse du modèle.
- **Measurement** — `status`, `submitted`, `request_id`, `decision`,
  `stability_score`, `token_count`, `latency_ms`, et un résumé d'une ligne.

Chaque mesure soumise est décomptée selon les conditions de votre offre.
Sans clé,
envoi coupé, hors échantillon ou refus : rien n'est envoyé ni facturé.

Voir [LIMITATIONS.md](LIMITATIONS.md).

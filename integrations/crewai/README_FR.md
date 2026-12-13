# `crewai-neomundi`

> 🟢 **Vous arrivez ? Commencez par [Getting Started — From Integration to Verifiable Evidence](https://github.com/neomundi-io/neomundi-integrations/blob/main/GETTING_STARTED.md).** C'est la **source de vérité unique** de tout le parcours : versions exactes, commandes exécutables, sorties mesurées, erreurs courantes — et 🔴 **quelles étapes restent bloquées, et pourquoi**.

> **Niveau de preuve E2 · maturité experimental**
> 32 tests hors ligne, et trois vrais appels de modèle (un modèle Ollama local
> via `crewai.LLM`) mesurés et relus comme enregistrés le 2026-12-11.

Mesurer les appels de modèle d'un équipage **CrewAI** avec NeoMundi, via
OpenTelemetry.

## Installer

Installez-le depuis ce dépôt, jusqu'à ce que sa première version arrive sur l'index :

```sh
pip install 'git+https://github.com/neomundi-io/neomundi-integrations.git#subdirectory=integrations/crewai'
```

`otel-neomundi` et `crewai` viennent de PyPI, comme dépendances.

```python
from opentelemetry.sdk.trace import TracerProvider
from otel_neomundi import NeoMundiSpanProcessor
from crewai_neomundi import listen

provider = TracerProvider()
processor = NeoMundiSpanProcessor(submit=False, tracer_provider=provider)
provider.add_span_processor(processor)
mailbox = listen(processor, tracer_provider=provider)
```

### D'où vient une vraie clé

**Demandez-en une sur <https://neomundi.io/contact-us/>** — vérifié joignable,
et c'est la seule voie que cette page affirme. ⚠ Ce n'est **pas** une
affirmation qu'aucune autre voie n'existe : c'est celle vers laquelle nous
pouvons vous orienter aujourd'hui.

🟢 **Vous n'en avez pas besoin pour évaluer ce paquet.** La suite de tests hors
ligne ne demande aucun identifiant, et la preuve versionnée dans `evidence/` se
contrôle sans compte.


`submit=False` ne demande **aucune clé** et **n'ouvre aucun socket**.

---

## 🔴 Pourquoi cette couche émet le span elle-même

**Mesuré le 2026-11-29**, un vrai équipage contre un bouchon local :

| | |
|---|---|
| spans reçus par le `TracerProvider` de **l'application** | 🔴 **0** |
| attributs `gen_ai.*` reçus | 🔴 **0** |

CrewAI porte OpenTelemetry en dépendance dure et déclare **plus de vingt**
attributs `gen_ai.*` — mais il construit **son propre** provider et n'appelle
jamais `set_tracer_provider`. Son chemin de traçage est en outre **sous
identifiant**.

> Sans span GenAI, `otel-neomundi` refuse toute interaction avec
> `not_submitted_no_genai_span`. **Donc ce paquet émet le span.**

## 🔴 Ce qu'il ne dira jamais : le modèle servi

CrewAI publie le modèle **demandé**. `event.response` est du texte. **Le servi
n'est nulle part.**

`gen_ai.request.model` porte le demandé, et **`gen_ai.response.model` est
délibérément absent**. Y poser le demandé se lirait comme une attestation du
fournisseur — la mesure fausse la plus coûteuse. Un test le garde.

## Ce qui reste dans `otel-neomundi`

L'`Outcome`, le jeu fermé de refus, la décision, la soumission, la corrélation.
**Rien n'en est recopié ici.**

## Lire avant de conclure

[`LIMITATIONS.md`](LIMITATIONS.md).

<div align="center">

[![English](https://img.shields.io/badge/EN-English-6b7280?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-2563eb?style=flat-square)](README_FR.md)

# OpenTelemetry × NeoMundi

> 🟢 **Vous arrivez ? Commencez par [Getting Started — From Integration to Verifiable Evidence](https://github.com/neomundi-io/neomundi-integrations/blob/main/GETTING_STARTED.md).** C'est la **source de vérité unique** de tout le parcours : versions exactes, commandes exécutables, sorties mesurées, erreurs courantes — et 🔴 **quelles étapes restent bloquées, et pourquoi**.

**Mesurer les appels de modèle que votre application trace déjà — un span processor à côté de vos exporteurs, la latence que votre trace a déjà observée, et le `request_id` NeoMundi réécrit dans la même trace.**

**[Démarrage](#démarrage)** · **[Ce qu'il refuse](#refus)** · **[Notebook](notebooks/quickstart.ipynb)** · **[Limites](LIMITATIONS.md)** · **[Coût](#ce-que-ça-coûte)**

</div>

---

> **Niveau de preuve : E2 — mesuré contre la production.** Quatre
> observations réelles le 2026-11-26, chacune relue depuis l'API comme
> persistée, sous `measurement_version 3.5.0`. Deux phases supplémentaires
> ont été refusées sur des spans réels, sans rien facturer. Le texte
> précédent disait E1 ; c'était vrai jusqu'à la qualification. Aucune mesure
> réelle
> n'a été prise avec ce paquet : la fenêtre qui l'a construit n'avait pas
> de clé de vérification du compte de service NeoMundi. La suite pilote le
> vrai client `openai`, la vraie instrumentation contrib openai-v2 et le
> vrai SDK OpenTelemetry à travers des transports simulés. Voir
> [LIMITATIONS.md §9](LIMITATIONS.md#9-evidence-level-e2--and-what-e2-does-not-say).

## Ce que c'est

`NeoMundiSpanProcessor` est un `SpanProcessor` OpenTelemetry. Vous
l'ajoutez au tracer provider que votre application utilise déjà. Autour
d'un appel de modèle à mesurer, vous ouvrez une interaction et déclarez le
nombre de tokens que votre fournisseur a renvoyé ; le processor retrouve le
span GenAI produit par votre instrumentation à l'intérieur, en prend la
latence, le modèle et l'identité de trace, et soumet à `POST /v1/govern`
via le SDK `neomundi`. Le `request_id` est ensuite posé sur un span
`neomundi.interaction` de la **même trace**, que votre exporteur envoie à
votre backend.

## Ce que ce n'est pas

- **Pas un moyen de mesurer des spans seuls.** Le `gen_ai.usage.*` d'un span est écrit par une instrumentation, et nous en avons mesuré une qui remplace le décompte du fournisseur par une estimation sans que le span change d'aspect. Le décompte d'un span n'est **jamais** soumis ([LIMITATIONS §1](LIMITATIONS.md#1-a-spans-token-count-is-never-measured--and-that-is-the-design)).
- **Pas sans retouche.** Un bloc `with` par appel mesuré, pour déclarer le décompte.
- **Pas une instrumentation.** Il lit le span GenAI de l'instrumentation que vous utilisez ; il n'en installe aucune.
- **Ni traceur, ni évaluateur, ni vérificateur de vérité.** Chaque soumission est une mesure facturée ; NeoMundi vérifie l'intégrité et l'authenticité, pas la véracité d'une réponse.

## Installation

```bash
pip install otel-neomundi
```

Python ≥ 3.11. Dépend de `opentelemetry-sdk>=1.45.2,<2.0` et
`neomundi>=2.1.0,<3.0`. Avec l'instrumentation contrib openai-v2, figez
`opentelemetry-util-genai>=1.1b0,<1.2` — la dernière version casse son
import ([LIMITATIONS §6](LIMITATIONS.md#6-the-latest-contrib-instrumentation-does-not-import-as-pip-installs-it)).


🔴 **`pip install` ne livre ni `examples/`, ni `notebooks/`, ni `evidence/`.** Mesuré le 2026-12-01 sur les huit roues publiées : chacune livre son paquet et ses métadonnées, et **aucune** ne porte ces répertoires. Ils vivent dans le dépôt — [`integrations/otel/`](https://github.com/neomundi-io/neomundi-integrations/tree/main/integrations/otel) — donc tout chemin que cette page énonce par rapport à eux est un chemin du dépôt, pas un fichier que votre installation contient.
## Démarrage

⚠ **Un schéma de câblage, pas un programme exécutable.** Il suppose votre propre `tracer_provider`, votre propre `client` de fournisseur, et une vraie clé. **Le bloc qui tourne sur une installation nue est juste en dessous.**

```python
processor = NeoMundiSpanProcessor(
    api_key=..., base_url="https://api.neomundi.io", tracer_provider=tracer_provider
)
tracer_provider.add_span_processor(processor)  # à côté de vos exporteurs

with processor.interaction() as interaction:
    reply = client.chat.completions.create(model=..., messages=...)
    # Le décompte renvoyé par le FOURNISSEUR -- ou None s'il n'en a renvoyé aucun.
    interaction.declare(token_count=reply.usage.total_tokens if reply.usage else None)

print(interaction.outcome.status, interaction.outcome.request_id)
```

### Exécutable tel qu'il est publié — sans clé, sans fournisseur, sans réseau

🟢 **Ne demande rien d'autre que `pip install otel-neomundi`.** Le span GenAI
est écrit à la main ici, donc le bloc n'a pas besoin d'une instrumentation non
plus ; le span GenAI de n'importe quelle instrumentation fonctionne pareil.

```python
from opentelemetry.sdk.trace import TracerProvider

from otel_neomundi import NeoMundiSpanProcessor

tracer_provider = TracerProvider()
processor = NeoMundiSpanProcessor(submit=False, tracer_provider=tracer_provider)
tracer_provider.add_span_processor(processor)

with processor.interaction() as interaction:
    # Votre appel de modele vient ici. Ce span GenAI ecrit a la main en tient lieu.
    with tracer_provider.get_tracer("quickstart").start_as_current_span(
        "chat",
        attributes={"gen_ai.operation.name": "chat", "gen_ai.provider.name": "example"},
    ):
        pass
    # Le decompte renvoye par le FOURNISSEUR -- ou None s il n en a renvoye aucun.
    interaction.declare(token_count=14)

outcome = interaction.outcome
print(outcome.status)
print(outcome.token_count, outcome.token_source)
print(outcome.reason)
```

Il imprime exactement ceci :

```
not_submitted_local_only
14 caller_declared
submit=False: nothing left the process
```

### D'où vient une vraie clé

**Demandez-en une sur <https://neomundi.io/contact-us/>** — vérifié joignable,
et c'est la seule voie que cette page affirme. ⚠ Ce n'est **pas** une
affirmation qu'aucune autre voie n'existe : c'est celle vers laquelle nous
pouvons vous orienter aujourd'hui.

🟢 **Vous n'en avez pas besoin pour évaluer ce paquet.** La suite de tests hors
ligne ne demande aucun identifiant, et la preuve versionnée dans `evidence/` se
contrôle sans compte.


Gratuit d'abord : `NeoMundiSpanProcessor(submit=False, tracer_provider=...)`
ne demande aucune clé, n'ouvre aucune socket, et dit lesquels de vos
appels seraient mesurés. Exécutable hors ligne :
[`examples/01_offline_interaction.py`](examples/01_offline_interaction.py)
et le [notebook](notebooks/quickstart.ipynb).

## Refus

Chaque interaction se termine par un `Outcome` au statut explicite. Rien
n'est soumis, et rien n'est facturé, quand :

| Statut | Pourquoi |
|---|---|
| `not_submitted_no_token_count` | rien de déclaré — **même si le span porte `gen_ai.usage.*`** |
| `not_submitted_invalid_token_count` | le décompte déclaré n'est pas un entier positif |
| `not_submitted_no_genai_span` | aucun span GenAI dans l'interaction, ou processor sur un autre provider |
| `not_submitted_ambiguous_spans` | plusieurs spans GenAI : l'appel visé n'est pas deviné |
| `not_submitted_unsupported_operation` | ni chat, ni complétion, ni generate content, ou pas de nom d'opération |
| `not_submitted_application_error` | votre bloc a levé (relevé tel quel), ou le span est en `ERROR` |
| `not_submitted_no_latency` | le span n'a pas de début et de fin exploitables |
| `skipped_sampling` / `not_submitted_local_only` | exclu par `sample_rate` / `submit=False` |
| `not_submitted_transport_error` | API injoignable — votre appel n'a pas été affecté |

Aucune exception de ce paquet n'atteint votre application. Les outcomes ne
portent ni prompt, ni réponse, ni clé — seulement des longueurs et des
identifiants. [`examples/02_refusals.py`](examples/02_refusals.py) montre
chaque refus sur un vrai span.

## Recettes : Fiddler, ValidMind, Credo AI, Pydantic AI et Semantic Kernel — E1 hors ligne, aucun nouveau paquet

🔴 **E1 hors ligne, et rien de plus.** Chaque recette exécute les vraies
bibliothèques clientes contre des **bouchons HTTP sur 127.0.0.1** — ou, pour
Pydantic AI, contre un modèle qui est lui-même une fonction locale, sans
aucun réseau. Ce qui est établi, c'est ce que le client **émet** ; ce que
Fiddler, ValidMind ou Credo AI **acceptent, affichent ou indexent** ne l'est
pas — il faudrait un compte chez chacun, que cette bibliothèque n'a pas.
L'E2 de l'intégration (plus bas) ne dit rien des trois. Pydantic AI n'a pas
besoin de cette réserve : il n'y a aucune plateforme en face pour accepter,
afficher ou indexer quoi que ce soit — c'est le cadre d'agent qui fait
l'appel mesuré, pas une destination de la mesure.

### Fiddler, par son ingestion OTLP

Fiddler ingère OpenTelemetry en OTLP/HTTP : ce paquet n'a besoin de rien de
nouveau. Ajoutez l'exportateur Fiddler à côté du backend que vous utilisez
déjà, et `neomundi.request_id` arrive sur le span `neomundi.interaction` dans
**les deux**, dans la même trace que le span GenAI.

Un écart, et c'est à l'application de le combler : Fiddler documente
`fiddler.span.type` (`chain | tool | llm | agent`) comme requis **sur chaque
span**, et ni l'instrumentation ni ce paquet ne le posent. Un `SpanProcessor`
de dix lignes dans l'application le fait —
[`examples/03_fiddler_recipe.py`](examples/03_fiddler_recipe.py) exécute les
deux configurations et imprime huit contrôles :

| | configuration A, telle que publiée | B, plus `FiddlerSpanType` |
|---|---|---|
| F1–F7 (mesuré, `/v1/traces`, en-têtes, `application.id`, `request_id` dans les deux backends, une seule trace) | 7/7 PASS | 7/7 PASS |
| F8 `fiddler.span.type` valide sur chaque span | **FAIL** | PASS |

```sh
pip install -e ".[examples]"          # inclut l'exportateur OTLP/HTTP
python examples/03_fiddler_recipe.py  # sortie 0 = A échoue F8 seul, B passe tout
```

Couvert en CI par `tests/test_recipes.py`.

### ValidMind, par son SDK officiel

L'`Outcome` porte déjà les trois références dont un dossier de validation de
modèle a besoin : `request_id`, `trace_id` et `measurement_version`. Le SDK
officiel `validmind` les joint avec un test personnalisé, et le modèle est
choisi par `vm.init(model=...)`, que le SDK transmet dans l'en-tête
`X-MODEL-CUID` :

```python
@vm.test("neomundi.ProvenanceRecord")
def provenance_record(request_id, trace_id, measurement_version, status):
    """Attach a NeoMundi measurement to the model's validation record."""
    row = dict(
        request_id=request_id,
        trace_id=trace_id,
        measurement_version=measurement_version,
        status=status,
    )
    return [row], status == "submitted"


vm.tests.run_test(
    "neomundi.ProvenanceRecord",
    params={
        "request_id": outcome.request_id,
        "trace_id": outcome.trace_id,
        "measurement_version": outcome.measurement_version,
        "status": outcome.status,
    },
).log()
```

[`examples/04_validmind_recipe.py`](examples/04_validmind_recipe.py) mesure une
interaction hors ligne, la joint à deux modèles fictifs et imprime ce que le
bouchon a reçu : **8 critères sur 8 tenus** avec `validmind` 2.15.0.

```sh
pip install -e ".[examples]" validmind==2.15.0
python examples/04_validmind_recipe.py   # sortie 0 = 8/8
```

⚠ `validmind` n'est **pas** dans les extras de ce paquet — il est lourd et rien
ici n'en dépend — donc **la CI saute le test de cette recette** ; elle se rejoue
à la main avec la commande ci-dessus. ⚠ Le SDK envoie aussi la **liste des
paquets pip installés** avec chaque résultat. Voir
[LIMITATIONS §10](LIMITATIONS.md#10-fiddler-and-validmind-recipes-e1-offline-only).

### Credo AI, par son SDK officiel

Les mêmes `request_id`, `trace_id` et `measurement_version` — plus un sha256
du dossier complet persisté — deviennent une preuve textuelle rattachée à une
exigence de contrôle Credo AI **existante** sur un cas d'usage, via le SDK
officiel `pycredoai`. Le dossier complet est aussi rattaché comme preuve
fichier `.json` sur le même contrôle, et la même référence est vérifiée
séparément sur un **modèle** :

```python
from credoai import CredoAI
from credoai.models import ControlEvidenceCreate, TextData

client = CredoAI(api_key=credo_key, tenant=tenant)
text = (
    f"NeoMundi evidence -- request_id={record['request_id']}; "
    f"trace_id={record['audit']['trace_id']}; "
    f"measurement_version={record['audit']['measurement_version']}; "
    f"record_sha256={sha256(record_bytes)}"
)
client.use_case_evidence.create_use_case_control_evidence(
    use_case_id,
    control_id,
    ControlEvidenceCreate(control_requirement_id=control_requirement_id, data=TextData(value=text)),
)
```

[`examples/05_credoai_recipe.py`](examples/05_credoai_recipe.py) exécute ceci
contre un bouchon local et imprime **13 critères sur 13 tenus** avec
`pycredoai` 1.5.1, couvrant : la preuve de contrôle du cas d'usage, le dossier
complet comme preuve fichier, une preuve de question de questionnaire, un
champ personnalisé du cas d'usage, les deux mêmes sur un modèle, un champ
`metadata=` libre jeté silencieusement par le SDK, un fichier non nommé
refusé côté client, et une relecture réussie.

```sh
pip install -e ".[examples]" pycredoai==1.5.1
python examples/05_credoai_recipe.py   # sortie 0 = 13/13
```

⚠ `pycredoai` n'est **pas** dans les extras de ce paquet — c'est un SDK de
niche et rien ici n'en dépend — donc **la CI saute le test de cette recette** ;
elle se rejoue à la main avec la commande ci-dessus. Voir
[LIMITATIONS §11](LIMITATIONS.md#11-credo-ai-recipe-e1-offline-only).

### Pydantic AI, par sa propre instrumentation — aucun adaptateur

L'instrumentation propre à Pydantic AI suit exactement les conventions
sémantiques OpenTelemetry pour l'IA générative : `gen_ai.operation.name`
vaut `"chat"`, la même valeur que ce paquet reconnaît déjà pour toute autre
instrumentation. Il suffit de poser
`agent.instrument = InstrumentationSettings(tracer_provider=...)`, d'ajouter
`NeoMundiSpanProcessor` au même fournisseur, et il lit un span Pydantic AI
sans aucun code d'adaptation — la seule recette d'ici qui n'en a besoin
d'aucun.

[`examples/06_pydantic_ai_recipe.py`](examples/06_pydantic_ai_recipe.py)
exécute deux configurations et imprime la différence qu'une seule ligne
fait :

| | configuration A, une estimation déclarée comme un compte | B, le compte du fournisseur |
|---|---|---|
| Modèle | estimation hors ligne (façon `TestModel`) | rapporte ce qu'une vraie réponse fournisseur porterait |
| `interaction.declare(token_count=...)` | `None` — rien à déclarer honnêtement | `input_tokens + output_tokens` du fournisseur |
| Résultat | `not_submitted_no_token_count` — refusé | `submitted`, avec un `request_id` |

```sh
pip install -e ".[examples]"             # pydantic-ai est déjà dans cet extra
python examples/06_pydantic_ai_recipe.py # sortie 0 = A refuse honnêtement, B mesure
```

### Microsoft Semantic Kernel, par sa propre instrumentation — aucun adaptateur

L'instrumentation propre à Semantic Kernel
(`SEMANTICKERNEL_EXPERIMENTAL_GENAI_ENABLE_OTEL_DIAGNOSTICS=true`) suit les
mêmes conventions : `gen_ai.operation.name` vaut `"chat"`, `gen_ai.system`
et `gen_ai.usage.*` viennent du `CompletionUsage` propre au connecteur,
jamais estimés. Un détail de câblage compte ici et nulle part ailleurs dans
ce fichier : le traceur de Semantic Kernel se lie au fournisseur
OpenTelemetry global **au moment de l'import** — `trace.set_tracer_provider(...)`
doit donc s'exécuter avant le premier import de son module de diagnostic ;
le poser après, même une ligne plus tard, laisse chaque span partir
silencieusement vers le fournisseur muet par défaut. La recette l'a mesuré
directement avant de le corriger — voir sa documentation.

[`examples/07_semantic_kernel_recipe.py`](examples/07_semantic_kernel_recipe.py)
exécute deux configurations :

| | configuration A, compte jamais renseigné | B, le compte du fournisseur |
|---|---|---|
| Connecteur | oublie `metadata["usage"]` | le pose à un `CompletionUsage` réaliste |
| `interaction.declare(token_count=...)` | `None` — rien à déclarer honnêtement | `input_tokens + output_tokens` du fournisseur |
| Résultat | `not_submitted_no_token_count` — refusé | `submitted`, avec un `request_id` |

```sh
pip install -e ".[examples]"                # semantic-kernel est déjà dans cet extra
python examples/07_semantic_kernel_recipe.py # sortie 0 = A refuse honnêtement, B mesure
```

## Ce que ça coûte

🔴 **Chaque observation soumise est une mesure facturée** (0,030 CHF en
TIER_03). Un span seul n'est jamais facturé ; seule une interaction avec un
décompte déclaré l'est. `sample_rate` (par défaut `1.0`) est déterministe
dans l'identifiant de trace. **Coupe-circuit :** `processor.sample_rate =
0.0`, immédiat.

## État, honnêtement

| | |
|---|---|
| Suite hors ligne | 109 tests, verts en Python 3.12 / Linux en local (les tests des recettes ValidMind et Credo AI sont sautés sans leur SDK, CI comprise) ; la CI couvre 3.11–3.13 sur Linux, macOS, Windows |
| Exécution réelle | **E2** — 4 observations soumises contre la production, 4 relues comme persistées, `measurement_version 3.5.0`, 0,12 CHF (2026-11-26) |
| Maturité | beta |

Lire [LIMITATIONS.md](LIMITATIONS.md) avant de tirer une conclusion d'un score.

## Licence

Apache-2.0. Voir [LICENSE](../../LICENSE).

# Fiddler × NeoMundi

[English](README.md) · [Catalogue](../../CATALOG_FR.md) · [Limites](LIMITATIONS.md) · [Ce que cela ajoute](VALUE.md) · [Capacités natives](docs/NATIVE_CAPABILITIES.md) · [Étude de faisabilité](docs/FEASIBILITY.md) · [Décision d'architecture](docs/ARCHITECTURE_DECISION.md)

**Fiddler conserve déjà les traces de vos agents. Ce connecteur les relit et mesure ce qu'elles contiennent.**
Il appelle deux points d'entrée REST de Fiddler et rien d'autre : `POST /v3/spans/query`
pour lire les portées que votre application a déjà produites, et `POST /v3/scores/bulk`
pour réécrire le résultat NeoMundi sur cette même portée. Il n'installe rien dans votre
application, n'ajoute aucune instrumentation, ne réémet aucune portée et ne se place jamais
dans un chemin de requête.

---

## État

| | |
| --- | --- |
| Maturité | experimental |
| Niveau de preuve | **E1** — suite hors ligne verte, aucun tenant Fiddler réel atteint |
| Tests hors ligne | 129 tests, sans clé, sans socket, sans coût |
| Hôte vérifié | API REST Fiddler **v3** — `POST /v3/spans/query` et `POST /v3/scores/bulk`, selon les documents OpenAPI servis par Fiddler, lus le 2026-12-28 |
| SDK NeoMundi | `neomundi` 2.3.0 |
| Exécution réelle | 🔴 **aucune** — voir le blocage ci-dessous : c'est une barrière d'accès, pas une difficulté technique |
| `measurement_version` servie | aucune ; la suite hors ligne rejoue une réponse capturée sous 3.3.1 |
| Reproduction en environnement vierge | 🟢 2026-12-28 — clone neuf superficiel de cette branche, `venv` neuf, `pip install -e integrations/fiddler` (`neomundi` 2.3.1, `httpx` 0.29.0) : les trois exemples sortent en 0, **129/129 épreuves passent**, et `examples/01_five_minutes_no_key.py` affiche le bloc ci-dessous **caractère pour caractère** |

🔴 **Le blocage, énoncé en premier parce qu'il change ce que vaut ce paquet aujourd'hui.**
Fiddler ne publie **aucune inscription en libre-service**. Sur `fiddler.ai/pricing` (lu le
2026-12-28), les trois offres — Free, Developer à 0,002 $ par trace, Enterprise — portent
toutes l'appel à l'action *« Request demo »* ou *« Contact sales »*. Il n'existe aucune
voie vers un tenant, même vide, qui ne passe pas par l'équipe commerciale de Fiddler.
Donc aucune portée n'a jamais été lue depuis une application Fiddler réelle par ce
connecteur, aucun score n'y a jamais été écrit, et **rien dans ce README ne prétend le
contraire**. [`LIMITATIONS.md`](LIMITATIONS.md) nomme la clé exacte et la permission
minimale qui le lèveraient.

Ce qui **est** établi : ce que ce connecteur demande et ce qu'il fait d'une réponse. Chaque
corps de requête, chaque refus, chaque score planifié et la règle de retenue sont éprouvés
par 129 tests hors ligne et trois exemples exécutables.

---

## La première chose à comprendre

Il existe **deux** façons de relier NeoMundi et Fiddler, elles vont en sens inverse, et il
faut celle qui correspond à ce que vous avez déjà.

| | ce paquet | `otel-neomundi`, recette 03 |
| --- | --- | --- |
| sens | Fiddler → NeoMundi (et retour) | application → Fiddler |
| quand | après coup, sur des portées stockées | à l'émission, dans le processus vivant |
| exige | une clé Fiddler en **lecture** | l'application instrumentée, et redéployée |
| touche l'application | **non** | oui — un second exportateur OTLP et un `SpanProcessor` |
| ce que cela donne | les appels de modèle de vos traces stockées, mesurés | un `request_id` NeoMundi sur la trace dès sa création |

Si vos agents sont déjà en production et rapportent déjà à Fiddler, ce paquet est le seul
des deux utilisable sans déploiement. Si vous instrumentez une application neuve et voulez
la clé de corrélation dès la première portée, c'est
[`integrations/otel`](../otel/examples/03_fiddler_recipe.py). Ce ne sont pas des rivaux et
les deux peuvent coexister ; [`VALUE.md`](VALUE.md) les compare en détail.

---

## Démarrage rapide

> ⚠ `fiddler-neomundi` n'est **pas publié** sur PyPI. Il est construit et éprouvé, et il n'y
> a ici aucune ligne d'installation à copier qui fonctionnerait. Depuis un clone de ce
> dépôt : `python -m pip install -e integrations/fiddler` — c'est le chemin que supposent
> les exemples et le carnet.

```python
from fiddler_neomundi import FiddlerMeasurementPipeline, FiddlerSpanReader

reader = FiddlerSpanReader(
    base_url="https://your-instance.fiddler.ai",  # votre propre adresse Fiddler
    api_key=FIDDLER_API_KEY,  # une clé de compte de service, fks_...
    application_id=APPLICATION_UUID,
)

# submit=False lit Fiddler, rapporte ce qui SERAIT mesuré, et ne facture rien.
pipeline = FiddlerMeasurementPipeline(reader, client=None, submit=False)
outcomes, summary = pipeline.run(
    start_time="2026-12-27T00:00:00Z",
    end_time="2026-12-28T00:00:00Z",
)
print(summary.spans_read, summary.refused, summary.billed_observations)
```

Cinq minutes, sans clé, sans tenant, sans coût :

```bash
python -m pip install -e integrations/fiddler
python integrations/fiddler/examples/01_five_minutes_no_key.py
```

qui affiche, et vérifie, ceci :

```
## the arithmetic of this window
spans read            : 6
measurable            : 2   (submit=False, so measured: 0)
refused               : 4
  not_measurable_not_an_llm_span         1
  not_measurable_span_error              1
  not_measurable_no_token_count          1
  not_measurable_invalid_token_count     1
billed observations   : 0
cost                  : 0.00 CHF -- submit=False opened no NeoMundi socket
```

---

## Ce qu'il lit, et ce qu'il refuse

Une portée Fiddler de type `llm` devient une observation NeoMundi quand — et seulement
quand — Fiddler en a stocké assez pour en faire une.

| refus | motif |
| --- | --- |
| `not_measurable_not_an_llm_span` | `fiddler.span.type` vaut `tool`, `chain` ou `agent`. Un appel d'outil n'est pas une invite et une complétion, et une chaîne est un conteneur. |
| `not_measurable_span_error` | le statut OTel de la portée est `Error` : l'appel de l'hôte a échoué, il n'y a pas d'interaction complète à mesurer. |
| `not_measurable_no_token_count` | la portée ne porte aucun compte `gen_ai.usage.*`, ni sous son concept canonique ni sous sa clé verbatim. **Rien n'est estimé depuis le texte.** |
| `not_measurable_invalid_token_count` | un attribut de jetons est présent mais ne se lit pas comme un entier positif. Fiddler sert les attributs de portée comme des **chaînes**, et un compte qui ne s'analyse pas est refusé plutôt que réparé. |
| `not_measurable_no_prompt` / `no_completion` | Fiddler peut être configuré pour ne pas conserver le contenu des portées. Sans le texte, il n'y a rien à mesurer. |
| `not_measurable_no_latency` | aucune durée exploitable. La latence est observée ou absente, jamais supposée. |

🔴 **Sur le compte de jetons, lire
[`docs/ARCHITECTURE_DECISION.md`](docs/ARCHITECTURE_DECISION.md).** `otel-neomundi`
*refuse* un compte lu dans un attribut de portée, parce qu'à l'émission l'appelant tient la
réponse du fournisseur et qu'un attribut en est une copie plus faible. Lire Fiddler après
coup n'offre pas cette alternative : l'attribut stocké est le seul compte qui existe. Ce
paquet le soumet donc et **appose `token_source` sur chaque enregistrement**, pour que la
provenance plus faible soit lisible dans l'observation au lieu d'être sous-entendue. Une
estimation serait une mesure fabriquée ; un nombre enregistré dont la provenance est
déclarée ne l'est pas, et la différence est écrite dans ce document.

---

## Ce qu'il réécrit

`POST /v3/scores/bulk`, `source: code`, `annotator_id: neomundi` — un score numérique par
signal que le serveur NeoMundi a **déclaré mesuré**, plus un résumé catégoriel portant la
décision, la couverture et le `request_id`.

🔴 **Un signal que le serveur n'a pas déclaré mesuré n'obtient aucun score numérique, pas
même sa valeur conventionnelle.** Un score de cohérence à `1.0` pour un contrôle qui n'a
jamais tourné poserait sur le tableau de bord de quelqu'un un nombre rassurant qu'aucune
mesure ne soutient. L'exemple 02 passe le même code sur deux mesures et affiche, pour
chaque signal retenu, le nombre que la charge porte encore et le motif du serveur.

L'idempotence est celle de Fiddler : sans `id` fourni, le serveur dérive un UUID v5
déterministe de `(application_id, target_id, name, annotator_id)`, donc réécrire la même
mesure met à jour les mêmes lignes au lieu de les dupliquer. Ce paquet ne fournit aucun
`id`, et c'est une décision, pas un oubli.

---

## Coût

🔴 **Chaque observation soumise est une mesure NeoMundi facturée.** Il n'y a pas de voie
« trace seule » sur l'API NeoMundi, et une fenêtre Fiddler peut contenir beaucoup de
portées. Deux leviers existent, et le premier est celui à utiliser d'abord :

- **`submit=False`** lit Fiddler, rapporte portée par portée ce qui *serait* soumis,
  n'ouvre aucune connexion NeoMundi et ne facture rien. Dimensionnez la fenêtre avant de la
  payer.
- **`sample_rate`** s'applique de façon déterministe sur l'**identifiant de trace
  Fiddler** — la même règle SHA-256 qu'`otel-neomundi` — donc la même fenêtre échantillonnée
  deux fois retient les mêmes traces. Un tirage est rejouable plutôt qu'un pile ou face que
  personne ne peut reproduire. `sample_rate=0.0` n'ouvre aucune connexion.

Lire Fiddler ne coûte rien côté NeoMundi, mais ce n'est pas gratuit côté Fiddler : la limite
**par défaut** du point d'entrée de requête de portées est de 10 req/s et 120 req/min, et
l'offre Developer facture **0,002 $ par trace** ingérée. Ce connecteur n'ingère rien — il
lit — mais les conditions de votre offre vous lient à Fiddler.

⚠ Ces limites sont des **valeurs par défaut qu'un administrateur Fiddler peut régler par
environnement**, et la limitation peut être désactivée par déploiement — à traiter comme un
point de départ, pas comme un contrat. Et `POST /v3/scores/bulk` ne publie **aucune limite** :
le débit de la réécriture n'est pas prévisible depuis la documentation.

---

## Exemples

| | ce que cela établit |
| --- | --- |
| [`01_five_minutes_no_key.py`](examples/01_five_minutes_no_key.py) | le vrai chemin de lecture, sur une vraie socket vers un stub local : le corps de requête, l'arbre de filtre, la pagination, et 4 refus pour 4 motifs distincts |
| [`02_write_back_scores.py`](examples/02_write_back_scores.py) | la règle de retenue, sur une mesure complète et une mesure partielle, et une ligne de score planifiée en entier |
| [`03_multi_agent_tool_chain.py`](examples/03_multi_agent_tool_chain.py) | une trace de onze portées et deux agents : la chaîne d'appels d'outils reconstruite, et la réponse honnête que **3 portées sur 11** sont mesurables |

[`notebooks/quickstart.ipynb`](notebooks/quickstart.ipynb) enchaîne tout cela de bout en
bout, sorties versionnées.

---

## Les refus, en une liste

- Une portée qui n'est pas de type `llm` n'est pas mesurée.
- Une portée dont le statut propre est `Error` n'est pas mesurée.
- Un compte de jetons absent, ou qui ne s'analyse pas comme un entier positif, est refusé —
  jamais estimé.
- Un signal que le serveur n'a pas déclaré mesuré est réécrit comme **aucun score
  numérique**.
- L'échantillonnage à zéro n'ouvre aucune connexion et ne facture rien.
- Aucune défaillance de Fiddler ni de NeoMundi n'atteint votre application : chacune revient
  comme un résultat avec son motif.
- Aucune clé, aucune invite et aucune complétion n'apparaît dans un résultat, un motif ou une
  ligne de journal.

---

## Documents

| | |
| --- | --- |
| [`docs/FEASIBILITY.md`](docs/FEASIBILITY.md) | l'étude : ce que Fiddler expose, ce qui est exploitable, ce qui ne l'est pas, et les deux blocages |
| [`docs/NATIVE_CAPABILITIES.md`](docs/NATIVE_CAPABILITIES.md) | ce que Fiddler fait déjà, pour que ce connecteur ne le redise pas |
| [`docs/ARCHITECTURE_DECISION.md`](docs/ARCHITECTURE_DECISION.md) | la décision sur la provenance du compte de jetons, et les deux options rejetées |
| [`docs/INTEGRATION_GUIDE.md`](docs/INTEGRATION_GUIDE.md) | permissions, clé, et conditions d'une intégration réelle |
| [`LIMITATIONS.md`](LIMITATIONS.md) | ce que cela ne fait pas, mesuré plutôt que supposé |
| [`VALUE.md`](VALUE.md) | complémentarité avec Fiddler, et avec `otel-neomundi` |

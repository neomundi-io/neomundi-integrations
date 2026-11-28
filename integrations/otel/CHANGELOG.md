# Changelog

All notable changes to this project are documented here.
This project adheres to [Semantic Versioning](https://semver.org/).

## 0.2.0 — 🔴 DEVELOPPEE, NON PUBLIEE

**2026-11-28.** Deux capacites generiques, **toutes deux en opt-in**, pour les
hotes qui terminent leur span de modele apres le rappel de l'application —
Google ADK en est un, mesure sur 2.15.1.

🔴 **Cette version n'est PAS sur PyPI.** `INTEGRATION.yaml` continue d'annoncer
**0.1.0**, parce que c'est la seule version installable : l'index rend un
`pip install` copiable et il ne doit jamais citer une version qui n'existe pas.
**La publication est une decision du proprietaire.**

### Ajoute

- **`processor.interaction(close_on_model_span=True)`** — la decision attend la
  fin du span de modele de l'hote au lieu de la sortie du bloc `with`.
  🔴 **Pourquoi** : certains hotes terminent leur span **apres** le rappel qu'une
  application peut brancher. Google ADK termine `generate_content` apres son
  rappel d'apres-modele, donc un bloc cote appelant fermait **trop tot** et le
  statut etait invariablement `not_submitted_no_genai_span`.
  🟢 **La decision attend le DERNIER des deux evenements** — la fin du span **et**
  la sortie du bloc — donc l'option est sure aussi sur un hote qui termine son
  span **dans** le bloc. ⚠ Une premiere version decidait sur le span seul, et un
  hote qui termine tot **perdait le decompte declare** : trouve par les tests.
- **`otel_neomundi.join`** et le module **`correlate`** — joint un span de modele
  au span d'outil dont il a consomme le resultat, dans la meme trace.
  🟢 **Lecture seule : il ne soumet rien**, donc il ne facture rien. Trois
  porteurs **declares en donnees** — `gen_ai.tool.call.result` (convention
  OpenTelemetry), `gcp.vertex.agent.tool_response` (ADK schema 1),
  `traceloop.entity.output` (OpenLLMetry). Quatre refus fermes, dont
  `ambiguous_tool_spans` : **deux resultats d'outil dans une trace ne se
  tranchent pas**.

### Inchange — et verifie, pas affirme

- 🟢 **Les 48 tests de 0.1.0 passent sans une modification.** Le defaut
  (`close_on_model_span=False`) est 0.1.0 a l'identique.
- 🟢 **Le decompte reste declare par l'appelant.** L'option change *quand* on
  decide, jamais *ce qu'on lit* : un test verifie `token_source=caller_declared`
  sur le chemin differe.
- 🟢 **Le jeu de refus est le meme**, et aucun statut n'est ajoute.
- 🟢 **L'API de mesure n'est pas touchee** : ni le client, ni le contrat
  `POST /v1/govern`, ni `source_type`, ni `mode`.

### 🔴 Ce que l'option differee change pour l'appelant, et il faut le lire

- **`interaction.outcome` vaut `None` a la sortie du bloc.** L'`Outcome` arrive
  par `on_outcome`, `processor.outcomes` ou `processor.last_outcome`.
- ⚠ **La decision tourne sur le fil qui termine le span de modele**, a
  l'interieur du `span.end()` de l'hote. Avec `submit=True`, **l'aller-retour
  reseau est paye la**, et non dans le bloc `with`. **Commencer par
  `submit=False`.**
- 🔴 **Une exception de l'application n'est JAMAIS differee** : un echec
  applicatif est refuse immediatement. Attendre un span qui n'arrivera
  peut-etre pas rendrait le refus silencieux.
- 🔴 **`shutdown()` finalise toute interaction differee encore pendante**, avec
  le statut que ses propres preuves meritent — `not_submitted_no_genai_span`
  si rien n'a ete observe, `not_submitted_unsupported_operation` si seul un span
  d'outil l'a ete. 🟢 **Aucun statut n'est invente pour ce cas.** Et `shutdown`
  est idempotent : un second `Outcome` serait une seconde observation.

### Ce que 0.2.0 n'etablit pas

- 🔴 **la concurrence.** Un agent, un fil. ⚠ Deux appels de modele simultanes
  partageant une interaction differee **n'ont pas ete eprouves** ;
- **le streaming** en mode differe ;
- 🔴 **aucune observation reelle de la jointure sur un fournisseur reel** : elle
  est demontree sur `google-adk` 2.15.1 avec un **modele factice** et une verite
  terrain **fabriquee** ;
- ⚠ **`traceloop.entity.output`** est **declare d'apres les attributs
  d'OpenLLMetry, non observe**.

## 0.1.0 — released 2026-11-26

First release. Measures model calls an application already traces with
OpenTelemetry. Evidence level E1: offline only.

### Added

- `NeoMundiSpanProcessor`, an OpenTelemetry `SpanProcessor` added next to
  the application's exporters, driving `NeoMundiClient.govern`.
- `processor.interaction()`, sync and async context manager: opens a
  `neomundi.interaction` span, finds the single GenAI span that ends inside
  it (direct child or deeper), and measures it with the count the caller
  declares through `interaction.declare(token_count=...)`.
- **A span's token count is never submitted.** `gen_ai.usage.*` is
  reported on the outcome as present or absent, never sent.
- Latency from the GenAI span's start and end; missing or negative is
  refused, never assumed.
- `neomundi.request_id`, `neomundi.status` and
  `neomundi.measurement_version` set on the interaction span, in the same
  trace as the model call.
- Content attributes are never read, whatever the instrumentation captured.
- Deterministic sampling in the trace id; `submit=False` runs every check
  with no key and no socket.
- Explicit outcomes for every case, and no exception from the processor
  ever reaches the host.
- `qualify.py` for the library's E2 harness.

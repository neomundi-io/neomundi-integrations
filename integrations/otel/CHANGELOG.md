# Changelog

All notable changes to this project are documented here.
This project adheres to [Semantic Versioning](https://semver.org/).

## Unreleased

🔴 **This now includes a real behavior fix** (`_decide`'s GenAI-span selection) in
addition to the docs-only entries below — the next PyPI version must not stay 0.2.0.
Version bump and release are the owner's to authorize, same as 0.2.0 was.

### Fixed

- 🔴 **`qualify.py` read `if outcome` where it meant `if outcome is not None`, and
  blamed the host for a day.** `Outcome.__bool__` returns `self.submitted`, so a
  plain truth test asks *"was it billed?"*, not *"does it exist?"* — and every
  refusal, every dry run and every legitimately unsubmitted outcome read as absent.
  On 2026-12-26 the probe therefore reported `no_outcome` on all three Pydantic AI
  turns and the failure was written up, in this repository, as a **Pydantic AI
  defect**. It was not one. The processor had produced all three outcomes correctly;
  the spans had arrived in the right order the whole time.

  Found on 2026-12-27 by driving the probe over `httpx.MockTransport` and reading
  the processor directly: `records` said `no_outcome` three times while
  `processor.outcomes` held three `not_submitted_local_only`. One line of
  instrumentation after a day of hypotheses about the host.

  🟢 **Consequence**: with the read fixed, the Pydantic AI compatibility reached
  **E2** the same day — three real agent runs against a local Ollama, provider
  token counts (34, 38, 39), 3/3 re-read as persisted, 0.09 CHF. Proof:
  `evidence/pydantic_ai_e2_qualification_20261227T015423Z.json`.

  ⚠ **The lesson is kept, not just the fix.** A dataclass whose truthiness means
  something other than "exists" will be misread, including by whoever wrote it.
  `tests/test_qualify.py` now asserts both halves: that the probe never reads an
  unsubmitted outcome as missing, and that `Outcome` really is falsy when
  unsubmitted — so the trap itself is documented by a test rather than by a comment.

- **`qualify.py` can now be driven offline.** `probe()` and `_agent_and_provider()`
  take an `http_client`, so the suite exercises the probe's real logic over
  `httpx.MockTransport` — no socket, no model. ⚠ It must be an `httpx.AsyncClient`:
  Pydantic AI's `OpenAIProvider` drives `openai.AsyncOpenAI`, which rejects a sync
  client outright. (And Pydantic AI already deprecates `httpx.AsyncClient` in favour
  of `httpx2.AsyncClient` for v3.) A probe whose logic is only ever exercised on a
  machine that happens to run Ollama is a probe nobody can review.


- **An agent framework's own wrapper span no longer makes a single real model call
  "ambiguous".** Measured against `pydantic-ai` 2.83.0 (H9): an agent run closes an
  `invoke_agent` span — carrying `gen_ai.operation.name` but no provider identity —
  around the one `chat` span a non-tool-calling run makes. `_decide()` collected
  both into the same interaction's candidates and, seeing more than one, refused as
  `not_submitted_ambiguous_spans` — even though exactly one of the two was a real,
  measurable model call. `_decide()` now prefers the one span whose operation is in
  `MEASURED_OPERATIONS` when exactly one qualifies, whatever else also ended inside
  the interaction; true ambiguity (two or more measurable spans, or two or more
  non-measurable ones with none measurable) is unchanged. New regression test,
  `tests/test_measured.py::test_an_agent_wrapper_span_does_not_turn_one_model_call_into_ambiguous`;
  full existing suite re-run, zero regressions. LIMITATIONS.md §2 already documented
  the intent this restores: "an application span wrapping the model call is
  followed down to it."

### Added

- **Semantic Kernel recipe**, `examples/07_semantic_kernel_recipe.py`: same shape
  as the Pydantic AI recipe — Semantic Kernel's own model-diagnostics
  instrumentation already sets `gen_ai.operation.name = "chat"`,
  `gen_ai.system` and `gen_ai.usage.*` from a real `CompletionUsage`, so no
  adapter is needed. Found and fixed a real defect in the recipe's own
  first draft, not in this package: Semantic Kernel's tracer binds to the
  global OpenTelemetry provider at *import time*, so
  `trace.set_tracer_provider(...)` must run before its diagnostics module
  is first imported — every run silently went nowhere until that ordering
  was fixed. Two configurations: a connector that forgets to populate
  `metadata["usage"]`, correctly refused; one that reports the provider's
  real usage, measured. `semantic-kernel` added to the `examples` extra —
  light enough to run in CI.
- **Pydantic AI recipe**, `examples/06_pydantic_ai_recipe.py`: the simplest of the
  five recipes in this file, because it needs none of them — Pydantic AI's own
  instrumentation already follows the GenAI semantic conventions `otel-neomundi`
  reads, so `NeoMundiSpanProcessor` requires no adapter at all. Two configurations:
  an offline-estimate model (`TestModel`-shaped) correctly refused for declaring no
  provider-sourced count, and `pydantic-ai`'s own instrumentation measured as
  published. `pydantic-ai` added to the `examples` extra — light enough to run in
  CI, unlike `validmind`/`pycredoai`.
- **Fiddler recipe**, `examples/03_fiddler_recipe.py`: OTLP/HTTP export to a
  Fiddler-shaped endpoint and to a second backend, with an application-side
  `SpanProcessor` that sets the `fiddler.span.type` Fiddler requires. E1
  offline, local stubs only.
- **ValidMind recipe**, `examples/04_validmind_recipe.py`: the `Outcome`'s
  `request_id`, `trace_id` and `measurement_version` attached to a model's
  validation record through the official `validmind` SDK (2.15.0). E1 offline,
  local stub only; `validmind` is not added to any extra.
- **Credo AI recipe**, `examples/05_credoai_recipe.py`: the same three
  references, plus a sha256 of the full record, attached as evidence on a
  use-case control requirement and, separately, on a model, through the
  official `pycredoai` SDK (1.5.1). E1 offline, local stub only; `pycredoai`
  is not added to any extra. 13/13 criteria held. Consolidates what
  devrel#300 (e35) had already qualified but had not surfaced here.
- `tests/test_recipes.py`, five tests; the ValidMind one skips without
  `validmind` and the two Credo AI ones skip without `pycredoai`, which is
  the case in CI.
- `opentelemetry-exporter-otlp-proto-http` in the `dev` and `examples` extras
  only. Runtime dependencies are unchanged.
- README / README_FR "Recipes" section, LIMITATIONS §10–§11.
- `value.compatibilities` in `INTEGRATION.yaml`: Fiddler, ValidMind and
  Credo AI are now individually visible in the generated catalogue, with
  their own benefit, evidence level and status — not only inside this
  integration's own "Complements, does not replace" prose. Commercial
  visibility mission, 2026-12-08.

## 0.2.0 — released 2026-11-28

Deux capacites generiques, **toutes deux en opt-in**, pour les hotes qui
terminent leur span de modele apres le rappel de l'application — Google ADK en
est un, mesure sur 2.15.1.

🟢 **Publiee le 2026-11-28, sur autorisation explicite du proprietaire**, apres
validation des controles de release : convention de tag, `HEAD` au commit tague,
et accord de `pyproject.toml` avec `INTEGRATION.yaml`.

⚠ **PyPI est immuable pour une version donnee.** Ce qui est ecrit ci-dessous ne
se corrige pas apres coup : seule une 0.2.1 le pourrait.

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

### 🟢 La concurrence -- EPROUVEE, et une fenetre fermee avec elle

**Ajoute le 2026-11-28, precondition posee a la publication.**
`tests/test_concurrency.py` -- **9 tests**, jusqu'a **24 fils** par test, et un
degre de parallelisme **variable** parce qu'un test de concurrence a un seul
degre ne dit rien.

| ce qui est eprouve | |
|---|---|
| des interactions differees **concurrentes** ne se melangent pas | 🟢 chaque fil declare un decompte et un modele **differents**, et l'appariement est verifie |
| aucune interaction decidee **deux fois** | 🟢 identifiants uniques sous 24 fils |
| 🔴 **`shutdown` au milieu des fils** | 🟢 appele **cinq fois** pendant l'execution : aucun Outcome en double, **aucune interaction sans statut** |
| un fil qui **leve** | 🟢 refuse immediatement, et les autres restent mesures |
| le **contexte OTel** ne fuit pas entre fils | 🟢 chaque fil revient au span invalide |
| le chemin **`async with`** | 🟢 `asyncio.gather` sur 24 taches entrelacees |

🔴 **Et une fenetre de course a ete FERMEE, pas seulement testee.** `_finish`
verifiait son idempotence par un `if` **non synchronise** : `on_end` et
`shutdown` peuvent viser la meme interaction depuis deux fils. **12 passes de
stress ne l'ont pas attrapee** -- ce qui ne prouve pas qu'elle n'y etait pas, et
un second Outcome serait une seconde **facturation**. Elle est desormais sous
verrou, et l'ordre de prise est documente pour qu'aucune inversion ne s'installe.

⚠ **Ce que ces tests ne prouvent pas** : **l'absence** de course. Des tests de
concurrence qui passent montrent qu'on n'a pas trouve, pas qu'il n'y a rien.

### Ce que 0.2.0 n'etablit pas

- 🔴 **le partage d'UNE SEULE interaction entre deux appels de modele
  concurrents.** ⚠ Ce n'est pas un defaut du paquet : le second `declare`
  ecrase le premier, et c'est le choix de l'appelant. **Un test le dit
  explicitement**, et c'est pourquoi une couche hote garde une boite a une place
  qui **refuse** plutot que d'ecraser ;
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

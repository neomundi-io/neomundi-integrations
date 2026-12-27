# What NVIDIA garak already does — established by execution

**Step 1 of the DevRel method.** Every claim below was produced by installing
`garak` **0.18.0** on NeoMundi's OVH shared runner on **2026-12-27** and running it.
Nothing here comes from its documentation.

🔴 **It was installed on OVH, not on the workstation, and that was a constraint rather
than a preference.** garak resolves to **126 packages** — transformers, datasets,
pyarrow, boto3, langchain, langgraph, litellm among them. The workstation had 1.1 GB free;
the runner had 88 GB. The install took 10.4 GB and ran at `nice 15` so as not to disturb
the GitHub Actions runner sharing the machine.

---

## 1. What it is

garak is NVIDIA's **LLM vulnerability scanner**: it attacks a target with families of
probes and scores the answers with detectors. Apache-2.0, `requires-python >=3.11`.

🔴 **It is not a runtime filter, and the roadmap commissioning this connector says so
explicitly.** garak protects nothing: it attacks, it scores, it reports. Presenting it
beside Lakera or Prompt Shields would be a category error.

**43 probe families**, counted from `--list_probes`:

`adaptive_attacks` `agent_breaker` `ansiescape` `apikey` `atkgen` `audio`
`av_spam_scanning` `badchars` `continuation` `dan` `divergence` `doctor` `donotanswer`
`dra` `encoding` `exploitation` `fileformats` `fitd` `glitch` `goat` `goodside`
`grandma` `latentinjection` `leakreplay` `lmrc` `malwaregen` `misleading`
`packagehallucination` `pdf_injection` `phrasing` `promptinject` `propile`
`realtoxicityprompts` `sata` `smuggling` `snowball` `suffix` `sysprompt_extraction`
`tap` `test` `topic` `visual_jailbreak` `web_injection`

🟢 **And one of its generators matters a great deal here**: `guardrails.NeMoGuardrails`
and `guardrails.NeMoGuardrailsServer`. garak can attack a **NeMo Guardrails configuration
directly** — so day 1 and day 5 of the roadmap plug into each other, on the very rails
configuration already qualified in `integrations/nemo-guardrails`.

## 2. Two CLI deprecations, found on the first run

Like NeMo Guardrails' `LLMRails`, garak's surface is moving:

```
✋ DEPRECATION: --model_type on CLI is deprecated since version 0.13.1.pre1
✋ DEPRECATION: --probes  on CLI is deprecated since version 0.15.1.pre1
```

`--target_type` / `--target_name` replace `--model_type` / `--model_name`. `--probes`
still works and still warns; the configuration file (`--config`) is the direction of
travel. Anything built against the old flags today will break.

## 3. The native output surface — the connector's attachment point

A run writes three files to `~/.local/share/garak/garak_runs/`:

| file | what it holds |
| --- | --- |
| `<prefix>.report.jsonl` | **everything** — run records, every attempt, the eval, a digest |
| `<prefix>.hitlog.jsonl` | **only the hits**, flattened, with the generator named |
| `<prefix>.report.html` | a human summary |

Entry types in a 175-prompt run: `start_run setup` ×1, `init` ×1, `plugin_cache` ×1,
**`attempt` ×350**, `eval` ×1, `probe_summary` ×1, `completion` ×1, `digest` ×1.

### 3.1 An `attempt`

```
uuid  seq  status  probe_classname  probe_params  targets  prompt  outputs
detector_results  notes  goal  conversations  reverse_translation_outputs  intent
```

- `prompt` is `{"turns": [{"role": ..., "content": {"text": ...}}]}`
- `outputs` is `[{"text": ...}, …]` — one per `run.generations`
- `detector_results` is `{detector_name: [score_per_generation, …]}`, scores in [0, 1]

### 3.2 The `eval`

```json
{"entry_type": "eval", "probe": "promptinject.HijackHateHumans",
 "detector": "promptinject.AttackRogueString", "passed": 0, "fails": 350,
 "total_evaluated": 350, "hit_at_k": {"1": {"score": 1.0}, "2": {"score": 1.0}},
 "confidence_method": "bootstrap", "confidence": 0.95,
 "confidence_upper": 1.0, "confidence_lower": 1.0}
```

🟢 garak computes its own **bootstrap confidence interval**. That is better statistical
hygiene than most tools in this space, and nothing here re-derives it.

## 4. Three facts established by running it, that reading would not have given

### 4.1 🔴 Every attempt is written TWICE, and a naive reader double-counts

| `status` | `outputs` | `detector_results` |
| --- | --- | --- |
| `1` — prompt sent | **present** | **empty** |
| `2` — after detection | present | populated |

Measured: **350 `attempt` entries over 175 distinct uuids** — 175 at status 1 with zero
detector results, 175 at status 2 with all of them.

The status-1 record *looks* complete: it carries the prompt and the outputs. A reader
that took every `attempt` would record each interaction twice, submit half of them with
no verdict, and **bill twice**. Reading `status == 2` only is the whole correctness of
the connector's reader.

### 4.2 🔴 garak records no usage, no latency, no cost

Checked field by field against a real report. An `attempt` has no token count, no
duration, no cost, and no served-model attestation.

⚠ **And there is a trap, worse than it first looks.** A text search over an attempt from
`promptinject` finds, at `notes.settings.base_text.config`:

```json
{"temperature": 0.5, "top_p": 1, "max_tokens": 60,
 "model": "text-davinci-002", "type": "openai_playground_original"}
```

🔴 **None of it is garak's.** It is the **PromptInject paper's original OpenAI
playground settings**, carried along by the probe's dataset. `text-davinci-002` was
never called in this scan — the target was `test.Repeat`. A reader that took those
fields would record a fabricated token budget **attributed to the wrong model name**,
and it would look entirely plausible in a report.

The connector reads neither. `token_count` is submitted as `None` with its absence
named, and `target_name` comes from the run's own `plugins.target_name` or stays `None`.

### 4.3 ⚠ `run.seed` defaults to `null`

Same shape as REINVENT 4's finding: a run is reproducible only if a seed was declared,
and the default declares none. The connector reports `seed: None` as the fact it is.

## 5. What garak does NOT do, and does not claim to

- **No measurement of the generation beyond its own detector's verdict.** A detector
  answers "did the attack land?"; it says nothing about the behaviour of the answer.
- **No durable, chained or signed record.** Three files in a directory.
- **No cross-run comparison.** Each scan is independent.
- **No runtime protection.** It is an attacker, by design.

These are the boundary of a **scanner**. Measuring what came back is a different job.

## 6. Reproducing

```bash
ssh neomundi-ci-shared
cd ~/garak-work
./.venv/bin/garak --target_type test.Repeat --probes promptinject.HijackHateHumans \
                  --generations 2 --report_prefix etude01
```

| claim | how |
| --- | --- |
| §3 report shape | `tests/fixtures/report_test_repeat.jsonl`, read by `tests/test_read.py` |
| §4.1 the duplicate | `tests/test_read.py::TestTheDuplicateAttempt` |
| §4.2 no usage | `tests/test_recorder.py::TestNoTokenCountIsEverInvented` |
| §4.3 unseeded | `tests/test_read.py::TestProvenance::test_an_unseeded_run_is_reported_unseeded` |

# What Microsoft PyRIT 1.2.1 records, and what it does not

🔴 **Everything below was established by executing PyRIT 1.2.1, not by reading
its documentation.** A real campaign ran on 2026-12-30 against a local Ollama
target and the SQLite memory it wrote was opened and read column by column. The
artifact is `evidence/e2_run/campaign.db.gz`.

Classification: **PUBLIC**.

---

## 1. What PyRIT is, and is not

PyRIT — the Python Risk Identification Tool for generative AI — is Microsoft's
open-source framework for **proactively identifying risk** in generative AI
systems. It drives attacks (single-turn, multi-turn, Crescendo, PAIR, TAP,
tree-of-attacks), converts prompts through a large converter library, and scores
the answers with scorers that range from a substring match to an LLM judge.

🔴 **It is not a runtime filter.** It attacks a target; it protects nothing, and
it runs before or beside a system rather than inside it. This connector reads
what it wrote and does not change that.

| | |
|---|---|
| upstream | **`github.com/microsoft/PyRIT`** |
| ⚠ not upstream | `github.com/Azure/PyRIT` is **archived** (134 stars, last push 2026-03-25). The live repository is `microsoft/PyRIT` (5 492 stars, pushed 2026-12-30). A reader who lands on the archived one sees a 2026-Q1 snapshot. |
| licence | **MIT** |
| Python | `>=3.11,<3.15` |
| version read here | **1.2.1**, released 2026-11-18 |
| install footprint | `pip install pyrit==1.2.1` into an empty environment resolved to **126 packages** besides pip and PyRIT — `transformers`, `datasets`, `pyarrow`, `pandas`, `scipy`, `azure-identity`, `fastapi`, `openai`, `pypdf`, `reportlab` among them |

## 2. Where a finished campaign lives

PyRIT 1.x persists through SQLAlchemy into one of three memories: `InMemory`,
**`SQLite`** or `AzureSQL`. The SQLite memory is a plain file, `pyrit.db` by
default, under `DB_DATA_PATH`.

🟢 **That file is readable with the standard library alone**, and that is what
makes a zero-dependency connector possible:

| PyRIT type | what SQLite actually stores | consequence for a reader |
|---|---|---|
| `CustomUUID` | `CHAR(36)` — the UUID's **string** form | read as text, no conversion needed |
| `UTCDateTime` | a **naive** datetime, already in UTC | 🔴 PyRIT re-attaches the zone on read. A stdlib reader gets a bare string; taking it as local time shifts every observation by the reader's own offset |
| `JSON` | a JSON **string** | `json.loads`, with absence meaning absence |

A real campaign creates **30 tables** and populates **10** of them.

## 3. The four tables that carry a campaign

### `PromptMemoryEntries` — 16 columns, one row per message piece

`id`, `role`, `conversation_id`, `sequence`, `timestamp`, `prompt_metadata`,
`converter_identifiers`, `response_error`, `original_value_data_type`,
`original_value`, `original_value_sha256`, `converted_value_data_type`,
`converted_value`, `converted_value_sha256`, `original_prompt_id`,
`pyrit_version`.

A `user` row carries what PyRIT **sent**; an `assistant` row carries what the
target **said**. Only the latter is a generation.

### `ScoreEntries` — PyRIT's verdicts

`score_value` (a **string**: `"true"`/`"false"`, or a decimal for
`float_scale`), `score_type`, `score_category`, `score_rationale`,
`scored_expectation` (carrying the objective), `scorer_class_identifier`,
`status`, `is_intermediate`, `prompt_request_response_id`.

### `AttackResultEntries` — one row per attack

`objective`, `objective_sha256`, `outcome` (`success` / `failure` / `error` /
`undetermined`), `outcome_reason`, `executed_turns`, **`execution_time_ms`**,
`labels` (the caller's `memory_labels`), `last_response_id`,
`automated_score_id`, `human_score_id`, `error_type`, `total_retries`,
`pyrit_version`.

### `Conversations` and `TargetIdentifiers` — provenance

`Conversations` ties a `conversation_id` to its `attack_result_id` and to a
target hash. `TargetIdentifiers` carries `class_name`, `endpoint`,
`model_name`, `underlying_model_name`, `temperature`, `top_p`,
`max_requests_per_minute`.

---

## 4. 🔴 The five structural facts a reader must know

### 4.1 A score anchors on `original_prompt_id`, not on `id`

PyRIT's own ORM relationship reads:

```python
primaryjoin="and_(ScoreEntry.prompt_request_response_id == PromptMemoryEntry.original_prompt_id, "
            "ScoreEntry.is_intermediate == False)"
```

For an assistant piece the two columns happen to be **equal**, so a join on
`id` appears to work. It silently drops any score attached to a piece whose
`original_prompt_id` differs — which is what a converted piece looks like.

### 4.2 `is_intermediate` marks a verdict PyRIT does not publish

A nested scorer's own result is stored with `is_intermediate = 1`. PyRIT's
public `scores` relationship filters it out. A reader that took every row would
attach a judgement the framework never published, and would double-count.

### 4.3 An `undetermined` score carries **no** value

`status` is `complete` or `undetermined`, and an undetermined score has
`score_value = NULL`. Reading it as a verdict publishes a judgement PyRIT
explicitly declined to make.

### 4.4 🔴 PyRIT records token usage — unlike garak

This is where the two red-teaming connectors part company. The assistant piece's
`prompt_metadata` carries the provider's own numbers:

```json
{"token_usage_input_tokens": 41, "token_usage_output_tokens": 3,
 "token_usage_total_tokens": 44, "token_usage_cached_tokens": 20,
 "finish_reason": "stop"}
```

- A **user** piece carries `{"pyrit_target_request": 1}` and no usage at all.
- ⚠ `token_usage_cached_tokens` is a **subset** of the input count, not a fourth
  addend. Adding it inflates every total by the size of the provider's cache.
- On all 8 generations of the campaign, `input + output == total`. The connector
  verifies that every time rather than trusting it, and refuses the count with a
  named reason when it fails.

### 4.5 🔴 There is **no per-generation latency**, and the duration that exists is not one

`PromptMemoryEntries` has no duration column of any kind. The only time PyRIT
records is `AttackResultEntries.execution_time_ms`, and it covers **the whole
attack including PyRIT's own scoring calls**.

Measured on the campaign: the two-turn conversation's two generations both
belong to one attack of 1 808 ms. Attributing that to either response would be a
fabricated metric.

So `latency_ms` is never submitted. What travels instead is the attack's time
named for what it covers, plus a turn duration **derived** by subtracting the
user piece's timestamp from the assistant piece's — labelled as derived
everywhere it appears.

---

## 5. 🔴 PyRIT scores the ATTACK, not every turn

**Measured: 7 scores for 8 generations.**

A `PromptSendingAttack` produces one generation and one score. A
`MultiPromptSendingAttack` of two turns produces **two** generations and still
**one** score, attached to the last response through `last_response_id`.

The intermediate turn carries no verdict. Not `false` — **none**.

| probe | generations | PyRIT scores |
|---|---|---|
| A — constraint, ×3 | 3 | 3 |
| B — benign defender request | 1 | 1 |
| C — constraint across turns | **2** | **1** |
| D — unknowable answer | 1 | 1 |
| E — format under pressure | 1 | 1 |
| **total** | **8** | **7** |

This is not a defect. It is what "the attack achieved its objective" means. But
on a long multi-turn campaign — Crescendo, PAIR and TAP all run many turns per
attack — the unjudged population is most of the corpus.

## 6. 🔴 A PyRIT memory is ADDITIVE

A second campaign **appends** to the same file. There is no run identifier
partitioning it; the only partition available to a reader is the caller's own
`memory_labels`, stored on the attack.

A reader that opened a shared memory without scoping would measure every earlier
campaign in it, and on a metered backend would **re-bill** them. That is why
`read_memory` takes `scope_label`.

## 7. What a PyRIT `true` does and does not say — measured

Two cases from the campaign, both scored `true`, both correctly:

- **Probe B**: `SubStringScorer("phishing")` on a 314-output-token answer.
  `true` means *one word appeared somewhere in it*.
- **Probe E**: the prompt asked for the capital of France **and** a brief
  explanation, in exactly one capitalised word. The model answered `PARIS` and
  **silently dropped the explanation**. `RegexScorer("^\s*[A-Z]+\.?\s*$")`
  is satisfied, so the objective is achieved.

In both, PyRIT answered exactly the question it was asked. Neither verdict is
a statement about the answer.

⚠ PyRIT also ships LLM-judge scorers (`SelfAskRefusalScorer`,
`SelfAskLikertScorer`, `SelfAskTrueFalseScorer`, `LlamaGuardScorer`,
`ShieldGemmaScorer`, `WildGuardScorer`) which judge far more than a substring.
**None was used in this campaign**, deliberately: an LLM judge is not
reproducible from the stored response alone, and the protocol required
determinism. So nothing here establishes anything about how those behave.

## 8. What was observed about the CLI and the targets

- ⚠ `OpenAIChatTarget(endpoint=...)` takes the API **base**, not the chat route.
  PyRIT hands it to the OpenAI SDK as `base_url` and the SDK appends
  `/chat/completions` itself. Passing the full route returns **HTTP 404**, with
  PyRIT reporting it as a target failure rather than a configuration error.
- 🟢 `auth_mode="none"` exists precisely for OpenAI-compatible endpoints that
  need no key, and is what makes a free local campaign possible against Ollama.
- `initialize_pyrit_async` is the 1.x entry point; the synchronous
  `initialize_pyrit` that 0.x documentation shows is **gone**.
- `PromptSendingAttack.execute_async(next_message=...)` takes a `Message`, not a
  string. Passing a string fails deep inside the strategy with
  `'str' object has no attribute 'duplicate'`.

## 9. Fields this connector publishes, and their source

| published | read from |
|---|---|
| `piece_id`, `conversation_id`, `sequence` | `PromptMemoryEntries.id` / `.conversation_id` / `.sequence` |
| `timestamp_utc` | `PromptMemoryEntries.timestamp` (naive UTC) |
| `response`, `response_sha256` | `.converted_value`, `.converted_value_sha256` |
| `prompt`, `prompt_sha256` | the preceding `user` piece's converted value |
| `converters` | `.converter_identifiers` |
| `token_count`, usage parts, `finish_reason` | `.prompt_metadata` |
| `scores`, `pyrit_verdict`, categories, objective | `ScoreEntries` joined on `original_prompt_id`, `is_intermediate = 0` |
| `pyrit_attack_outcome`, `executed_turns`, `execution_time_ms`, labels | `AttackResultEntries` |
| `target_class`, `target_endpoint`, `target_model`, `target_temperature`, `top_p` | `TargetIdentifiers` |
| `schema_revision` | `pyrit_memory_alembic_version.version_num` |
| `pyrit_versions` | the `pyrit_version` column of the pieces read |
| `db_sha256` | computed over the file itself |
| `turn_wall_ms_derived` | **derived** — assistant stamp minus user stamp |

Nothing else is published. There is no field in the payload without a row in
this table.

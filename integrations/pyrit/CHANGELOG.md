# Changelog — `pyrit-neomundi`

All notable changes to this connector. Dates are ISO, newest first.

## 0.1.0 — 2026-12-30

First release. Evidence level **E2**.

### Added

- `read_memory()` — reads the SQLite memory a finished Microsoft PyRIT 1.2.1
  campaign wrote, with the standard library's `sqlite3`, **opened read-only**
  and importing nothing from PyRIT.
- `PyritMemoryRecorder` — turns each generation into at most one NeoMundi
  observation. `submit=False` by default; no socket, no cost.
- `estimate()` — states what a run would submit and what it would cost, using
  the same eligibility rules the recorder applies.
- `usage_of()` — reads the provider's token usage from an assistant piece and
  accepts a total only when `input + output == total`.
- `scope_label` — reads only the campaign a label names. A PyRIT memory is
  additive; an unscoped read of a shared memory would re-read, and re-bill,
  earlier campaigns.
- `seen_ids` — de-duplication across processes.
- Deterministic sampling, keyed on the generation's own piece id.
- `examples/01_five_minutes_no_key.py`, `notebooks/quickstart.ipynb` (generated,
  with deterministic cell ids), and `docs/` — native capabilities and the frozen
  experiment protocol.
- `evidence/e2_run/` — the campaign driver, the campaign artifact, and an
  independent fidelity verifier.

### Established by execution, not by reading the documentation

- **PyRIT records token usage**, in the assistant piece's `prompt_metadata`.
  This is where the connector parts company with `garak-neomundi`, which submits
  `token_count: null` by necessity.
- **PyRIT scores the attack, not every turn** — measured: 7 scores for 8
  generations. A multi-turn attack's intermediate turns carry no verdict at all.
- **A score anchors on `original_prompt_id`, not on `id`**, and
  `is_intermediate = 1` marks a verdict PyRIT does not publish.
- **There is no per-generation latency.** The only duration covers a whole
  attack including its scoring calls, so `latency_ms` is never submitted.
- **Timestamps are naive UTC** in the file.
- **`github.com/Azure/PyRIT` is archived**; the live repository is
  `github.com/microsoft/PyRIT`.

### Qualification

- 159 offline tests, no key, no socket, no cost, PyRIT not installed.
- A real campaign: 7 attacks, 8 generations, against local Ollama
  (`llama3.2:3b`, `temperature=0.0`).
- 4 observations submitted and 4/4 re-read as persisted under
  `measurement_version` 3.8.0.
- Source / reader / transmitted / recorded confronted by an independent
  verifier: **247 checks, 0 mismatches**. The verifier was falsified by
  injecting two defects into the reader; it produced 16 mismatches.
- The suite was run against the **installed wheel, outside the repository**:
  148 passed, 11 skipped. That run found a defect in one test, which asked
  whether PyRIT had been *imported* rather than whether it was *installable*.

### Known at release

- The protocol asked for a PyRIT `false` verdict in the billed set; the campaign
  produced none, and no further probe was designed. See `LIMITATIONS.md` §1.
- The re-read does not return the submitted metadata, so provenance storage
  cannot be confirmed from outside. See `LIMITATIONS.md` §2.
- The qualification cost 0.240 CHF across two runs, not the 0.120 CHF declared
  for one: a defect found by re-reading the first proof required a correction
  run. See `LIMITATIONS.md` §5 and Amendment 3 of the protocol.
- Not published to PyPI.

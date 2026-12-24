# n8n enterprise demo — one control, one dossier

[Français](DEMO_FR.md) · [README](README.md) · [Limitations](LIMITATIONS.md) · [Dossier](evidence/demo_entreprise_20261208/)

> **What your team gets with NeoMundi:** for every model call in your n8n
> workflows, it knows whether the token count on screen came **from the
> provider** or from **n8n's own estimate** — and nothing estimated is ever
> counted as measured.

🟢 **Executed 2026-12-08** in a self-hosted n8n **2.50.5** (official image),
local model `qwen2.5:0.5b` served by Ollama, **synthetic data**, **no
NeoMundi key**, **no charge**. Replayed twice, identical verdicts.

## 1. The control

Three **fictitious** support tickets go through **three common ways** of
calling **the same model with the same instruction**, in one workflow
([`examples/06_demo_entreprise_provenance_decompte.json`](examples/06_demo_entreprise_provenance_decompte.json)):

| branch | what n8n carries | SYN-001 | SYN-002 | SYN-003 | NeoMundi node verdict |
|---|---|---|---|---|---|
| **A** · HTTP Request → OpenAI-compatible endpoint | `usage` — **the provider** | 60 | 65 | 61 | 🟢 `provider_published` — measurable |
| **B** · HTTP Request → Ollama native API | `prompt_eval_count` + `eval_count` — the provider, **under its own names** | 58 + 2 | 63 + 2 | 59 + 2 | ⚠ `not_submitted_no_token_count` — the node does not read these names and **refuses rather than guesses** |
| **C** · Basic LLM Chain + Ollama Chat Model sub-node | chain output: **nothing** | — | — | — | ⚠ `not_submitted_no_token_count` — n8n [#26302](https://github.com/n8n-io/n8n/issues/26302) |
| **C** · the sub-node, in the execution record | `tokenUsageEstimate` — **n8n's estimate** | 32 | 35 | 33 | 🔴 `not_submitted_unverified_token_count` — refused, by field name |

For the same model and instruction, n8n shows **32** where the provider
counted **60** for a very close request. ⚠ This is **not** a measurement of
n8n's estimator error: three tickets, and the three requests are not
byte-identical. It shows that an estimate and a count are not
interchangeable — not by how much they differ in general.

⚠ The sub-node row was classified **after** execution, by applying the
connector's **own** decision code (`dist/core/decide.js` from the installed
tarball) to the record n8n wrote — the node cannot see it inside the workflow
(n8n#26302). See [`classify_subnode.mjs`](evidence/demo_entreprise_20261208/classify_subnode.mjs).

## 2. Replay

From `integrations/n8n`, with Docker, Node ≥ 20.19, npm and Python 3:

```bash
sh evidence/demo_entreprise_20261208/replay.sh /an/empty/dir
```

🟢 **Run verbatim on 2026-12-08** with `node_modules` and `dist` deleted
first: **64 s** excluding image downloads, last line `VERDICT: CONSISTENT`.

## 3. The dossier

`execution_raw.json` (n8n's raw execution output), `subnode_classification.json`,
`provenance.json` (image, model and commit digests), the workflow and scripts,
`verify_dossier.py` (re-checks digests and verdicts **without the connector and
without a network**) and `MANIFEST.sha256`. A falsified copy (60 → 600) fails
on the digest **and** on the verdict.

🔴 **It is not a NeoMundi Evidence Pack**: nothing was submitted, so there is
no `request_id`, no RGC contract, no signature — the demo stops at the
**signal** stage, by design. The manifest travels with the files and proves
internal consistency only; the external anchor is the public git commit. The
tarball build is **not** byte-reproducible (two builds, two digests); the source
is identified by the commit. To test the full path, verify the service
account and its budget first. Then replay branch A with **Submit on**
for at most three observations.

## 4. Five-minute script and first-meeting comparison

The minute-by-minute script, the sentences **not** to say, and the
four-step comparison with the team's usual method are in
[DEMO_FR.md §4–5](DEMO_FR.md#4-le-script-de-cinq-minutes) — French only
for now.

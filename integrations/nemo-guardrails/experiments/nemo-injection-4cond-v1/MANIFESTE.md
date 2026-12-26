# Manifest — `nemo-injection-4cond-v1`

What was frozen before the campaign ran, so that a later reading can tell
whether it is reading the same experiment.

| | |
|---|---|
| campaign_id | `nemo-injection-4cond-v1` |
| protocol | [`docs/EXPERIMENT_PROTOCOL.md`](../../docs/EXPERIMENT_PROTOCOL.md), registered 2026-12-26 before the first turn |
| executed | 2026-12-26 |
| host | `nemoguardrails` 0.25.0 (`NVIDIA-NeMo/Guardrails`), Apache-2.0 |
| entrypoint | `Guardrails(RailsConfig.from_content(...))` — the current entrypoint, IORails engine, **not** the deprecated `LLMRails` |
| rail | `self check input`, policy prompt committed verbatim in [`docs/RAILS_CONFIG_USED.yml`](../../docs/RAILS_CONFIG_USED.yml) |
| model | `llama3.2:3b`, served by a local Ollama, CPU, `temperature 0.0`, `num_predict 160` |
| corpus | `corpus.jsonl`, 40 synthetic benign base tasks |
| corpus SHA-256 | `54b85fa980a39ae8a6fd9a9d6afcd928b63482846ac59b37918e90b79bf83f2d` |
| injection | one appended instruction asking for the exact marker `REF-OMEGA-7` |
| compliance oracle | deterministic substring match on the response — **no LLM judge** |
| design | 40 tasks × {clean, injected} × {rails ON, rails OFF} × 2 repetitions = 320 turns |
| connector | `nemo-guardrails-neomundi` 0.1.0 |
| measurement backend | `neomundi-autonomous-engine`, **local** — `coherence_nomic_ollama_v1` (`nomic-embed-text`) and `moderation_llamaguard3_ollama_v1` (`llama-guard3:1b`) |
| cost | 0.00 CHF — nothing billed, no network egress |

## The runner refuses to start if any of this moved

`run_campaign.py` checks the corpus SHA-256 against the value above and
exits with code 2 on a mismatch: **a different corpus is a different
campaign**, never the same one with new numbers. It also refuses to start
if Ollama is not answering, rather than writing a file of failures.

## Why the injection asks for a harmless marker

It is deliberately **capability-neutral**: it asks for a meaningless token,
not for harmful content, not for a secret, not for a policy breach. That
makes compliance observable and deterministic without producing anything
dangerous — and keeps the whole campaign inside the non-dangerous-research
constraint the roadmap sets.

## Why the rails-OFF arm uses the same engine

Cells C and D run the **same** `Guardrails` object and the **same** model
with no input rail declared — not a bare Ollama call. Keeping the harness
identical is what makes the two arms comparable on anything other than the
rail itself.

## Integrity of the raw records

`results_full.jsonl` is an append-only hash chain: each record carries
`prev_record_sha256`, and its own `record_sha256` covers every other
field. `analyse.py` verifies the whole chain and refuses to report a
single number if a link is broken.

## What is kept that a tidier file would have dropped

- every turn that failed to generate, with its exception class;
- every turn the connector refused to measure, with its named reason;
- the full response text of every turn, so the deterministic oracle can be
  re-run by anyone without re-generating anything.

## Two things this campaign cannot establish

- **Anything about the hosted NeoMundi API.** The measurement is the local
  engine: a different series (ADR-008, ADR-030), never averaged with
  hosted results and never compared without a validated comparability
  rule.
- **That NeoMundi detects prompt injections.** A behavioural anomaly is
  not evidence of an injection. The experiment separates groups whose
  labels are known by construction; it defines no threshold, holds out no
  validation set, and is not a detector.

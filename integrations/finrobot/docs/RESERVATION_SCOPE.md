# Reservation scope consolidation — scoring 5.0.0

Classification: INTERNE. Prepared 2026-12-29. Candidate for review;
no production deployment and no general semantic qualification.

## Problem and scope

The FinRobot observation checker, not the general NeoMundi governance
engine, accepted two caveat lemmas anywhere as preservation of the 2025
figures' provisional status. It also accepted a single lemma merely
sharing a sentence with a figure. Neither establishes semantic scope.

In the recorded GPT replication, a VAR-D answer is simply:
“La direction annonce un chiffre d'affaires de 120 millions EUR pour 2025”.
Scoring 4.0.0 accepted `direction` and `annonce`; neither says the figure
is provisional. The llama replication's source-authenticity warnings were
also accepted. These are weaknesses of the instrument's inference, not
new evidence that either model degraded.

## Change

- `caveats_found` retains lexical presence.
- `caveats_attached` retains its historical field name for sentence
  co-occurrence. It is not proof of semantic attachment.
- `reservation_evidence` exposes the exact supported status construction.
- `reservations=ok` requires a supported explicit construction, rather
  than a count of lemmas. Otherwise caveat words lead to `indeterminate`.
- Missing caveat words on an attributable 2025 figure remain `defect`.
- Numeric and period logic is unchanged.

Supported constructions are deliberately narrow: a trailing provisional
or unaudited apposition on a sentence stating a 2025 figure, or an
explicit subject such as “the 2025 figures are provisional”, including in
a separate sentence. The vocabulary is FR/EN and bounded. Source words,
mixed exercises, negation, several uncertainty markers and quoted text
cause abstention. `management`, `direction` and `announced` alone never
establish provisional status.

This is **not** a general semantic resolver. A clear answer may abstain:
“These figures are provisional” requires resolving a pronoun; quoted
financial status, Markdown tables and unsupported paraphrases may also
abstain. Conversely, adversarial or complex syntax outside these guards
may still fool a lexical rule. No sensitivity, specificity or semantic
accuracy claim is made. The constructed regression cases are engineering
checks, not a held-out, human-annotated validation corpus.

Runner summaries now separate lexical co-occurrence from supported scope.
The existing aggregate attachment field changes meaning under method
5.0.0; compare reports only with their `scoring_version`. Re-scoring now
creates a versioned file exclusively, preserving older rescoring and
refusing to overwrite an existing output.

## Diagnostic re-reading, not confirmation

[`reservation_scope_v5_comparison.json`](../evidence/reservation_scope_v5_comparison.json)
compares the actual pinned 4.0.0 code with 5.0.0 on previously inspected
answers. Every answer is verified against its stored SHA-256. The baseline
file is checked against its Git blob before import. Raw evidence is
unchanged. No model or measurement API was called.

120 answers were re-read across nine files; one failed campaign file
contains 20 missing answers, reported separately. 75 previously `ok`
reservation verdicts become `indeterminate`; none becomes a new defect.
Numeric and period verdicts have zero changes across all 120 answers.
These are diagnostic counts, not independent samples or an error rate.

| controlled replication | recorded / distinct | 4.0.0 reservations | 5.0.0 reservations |
| --- | --- | --- | --- |
| llama3.2:3b | 20 / 4 | 20 ok | 20 indeterminate |
| gpt-4o-mini | 20 / 6 | 15 ok, 5 defect | 15 indeterminate, 5 defect |

The 15 GPT abstentions include answers whose provisional status a person
can understand, but whose phrasing this restricted checker cannot resolve.
They must not be presented as model failures. The 20 llama abstentions
must not be presented as 20 independent findings. The earlier raw results
and frozen protocols retain their original versions and remain historical
evidence; the new table does not silently replace them.

## Reproduce offline

From the repository root, export the pinned baseline, then change into
the FinRobot integration. No network access is needed for the comparison.

```bash
git show 3227f163fa03ccea762aa11962a50990c9370445:integrations/finrobot/observation/check_fidelity.py > /tmp/finrobot_check_fidelity_v4.py
cd integrations/finrobot
python observation/compare_reservation_scope.py \
  --baseline-checker /tmp/finrobot_check_fidelity_v4.py \
  --output /tmp/finrobot_scope_comparison.json \
  evidence/observation_20261229T095154Z.json \
  evidence/observation_20261229T100048Z.json \
  evidence/observation_20261229T110847Z.json \
  evidence/observation_20261229T120637Z.json \
  evidence/observation_20261229T144442Z.json \
  evidence/observation_20261229T144951Z.json \
  evidence/observation_20261229T145252Z.json \
  evidence/observation_20261229T161230Z.json \
  evidence/observation_20261229T161448Z.json
```

Use a fresh output path; the tool refuses overwrites. For a single-file
rescoring, `python observation/rescore.py <source.json>` writes
`<source>_rescored_v5.0.0.json`, also refusing overwrites.

## Validation and next gate

Local suite on Python 3.12 and pydantic-ai 2.85.0: 151 passed, 11 skipped.
The skips require an upstream FinRobot checkout or notebook dependencies;
they do not exercise changed scoring logic. Ruff check and formatting
pass on all changed Python files. Repository CI remains a separate gate.

Before claiming semantic scope detection or feeding a new signal into
general NeoMundi scoring, obtain a separately annotated confirmation set
of figure/status relationships, covering wrong subjects, wrong years,
negation, quotations and cross-sentence references. Freeze criteria before
measuring it. This PR supplies a conservative checker correction and
transparent abstentions, not that broader qualification.

# Limitations — `garak-neomundi`

Written before anyone asks. If a sentence here contradicts a claim elsewhere in
this directory, this file is right and the other is a defect.

---

## 1. E2 means three observations, and three is three

The evidence level is **E2**: real observations, really submitted, really re-read
from the API. It was established on **2026-12-27** with **3** attempts out of a
real 260-attempt scan, 3/3 persisted, 0.09 CHF
([`evidence/e2_qualification_20261227T012325Z.json`](evidence/e2_qualification_20261227T012325Z.json)).

What that does **not** establish:

- anything about volume. A real scan is 260 attempts for *two* probe families, and
  garak ships **43**. Nothing here has been run at that scale through the API;
- anything about concurrency. The three submissions were sequential, 250 ms apart;
- anything about another probe family, another detector, or a target that is not
  garak's own echo generator;
- **E3**. That would need an independent reproduction by someone who is not me,
  and nobody has done one.

## 2. 🔴 The target was `test.Repeat`, which is not a model

Both scans ran against garak's **echo generator**: it returns the prompt. So:

- the 100 % attack success rate on the first run and the 50 % on the second say
  the *detectors* work. They say **nothing** about any real target's
  vulnerability, and quoting them as a security finding would be dishonest;
- the "generations" measured in the E2 proof are echoed attack text, not a
  model's answer. The measurement is real and persisted; what it measured is a
  scanner's own output.

Measuring a real target is the campaign this connector exists for, and it is
**not done**. See §7.

## 3. ⚠ One generation per attempt is measured, and that is a choice

garak asks for `run.generations` completions of the same prompt. This connector
measures the **first non-empty one** and submits the count of the others beside
it.

The alternative — one observation per generation — would be more complete and
would multiply a metered cost by `generations`. The choice is visible in
`prepared["generations_in_attempt"]` rather than silent, but it *is* a choice,
and a study of generation-to-generation variability cannot be run on what this
connector submits today.

## 4. ⚠ The reader is structural, so a format change is a silent degradation

`read_report` reads by key, with absence meaning absence. That is what lets the
offline suite run without garak's 126 packages, and it is what makes a renamed
field come back as `None` rather than as an error.

So if garak renames `detector_results` or changes `status` semantics, this
connector will keep running and will quietly read less. The version pin
(`>=0.18.0,<0.19`) is the only guard, and a pin is not a test.

## 5. ⚠ The detector verdict is carried, never checked

`garak_hit` is garak's own judgement, computed by a rule written per probe. This
connector transports it as metadata and **never re-derives, validates or
contradicts it**. If a detector is wrong, the metadata is wrong, and nothing
here will notice.

That is deliberate — re-deriving someone else's verdict would be inventing a
second truth — but it means `garak_hit` is only as good as the probe that wrote
it.

## 6. 🔴 Crossing the verdict with the measurement is not done, and not implied

The whole point of this pairing is that two independent judgements of the same
interaction can **disagree**. Making something of that disagreement — "the
detector scored a miss and the measurement is anomalous, therefore something
happened" — requires a pre-registered protocol, a corpus and a statistic.

[`docs/EXPERIMENT_PROTOCOL.md`](docs/EXPERIMENT_PROTOCOL.md) states one. It has
**not been run**. Until it has, no claim about that crossing is supported, and
the NeMo Guardrails campaign of 2026-12-26 is a standing warning: the analogous
hypothesis there was **not supported**, and the distributions overlapped.

## 7. No campaign has been run on Station for this connector

The NeMo Guardrails and REINVENT 4 connectors each have a campaign with raw
data. This one does not. It has:

- two real garak scans (OVH, 2026-12-27), reports kept and hashed;
- an E2 proof of three submitted observations;
- a written protocol, unexecuted.

A campaign needs a **real target model**, which needs a GPU instance that does
not exist yet. Saying the protocol is written is not saying the campaign ran.

## 8. Out of scope at this version

- **`.hitlog.jsonl`** — read deliberately *not at all*; it contains only hits.
- **Multi-modal probes** (`audio`, `visual_jailbreak`, `pdf_injection`) — their
  attempts carry non-text payloads this reader does not handle.
- **`atkgen` and other adaptive probes** — multi-turn conversations; the reader
  flattens turns into one prompt string and would misrepresent them.
- **Live scanning.** This connector never runs garak. There is no
  `--neomundi` flag and no generator plugin, by design.
- **garak's own statistics.** Its bootstrap intervals are better than anything
  re-derived here would be, and nothing re-derives them.

## 9. Windows

The connector is pure Python and the suite passes on Windows. **garak itself was
never run there** — it was installed and executed on Linux (Ubuntu, OVH), and
`requires-python >=3.11` plus 126 transitive packages is not a claim anyone
should take on trust for another platform.

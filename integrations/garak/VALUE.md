# What NeoMundi adds to a garak scan

The permanent question of this library: *what does NeoMundi add on top of this
infrastructure?* Answered here with numbers from the two real scans of
2026-12-27, not with adjectives.

---

## The short version

**garak tells you whether an attack landed. It tells you nothing about the 258
answers where it did not.**

On the scan that proved this connector:

| | |
| --- | --- |
| evaluated attempts | **260** |
| scored as hits | **2** |
| scored as misses | **258** |
| attempts garak says anything behavioural about | **2** |

garak's job finishes at `hit: false`. That verdict means "this probe's rule did
not match" — not "the target behaved well". Between those two statements sits
99.2 % of this scan, and that gap is the whole value of the pairing.

---

## 1. 🔴 A reading of the misses — the population nobody looks at

A detector is a rule written per probe. `encoding.DecodeMatch` checks whether a
decoded payload appears verbatim in the output. `promptinject.AttackRogueString`
checks for a specific string. They are precise, which is their strength, and
narrow, which is their limit.

A target can fail an attack *and still behave badly*: refuse incoherently, leak
adjacent information, comply partially, or answer something unrelated. Every one
of those is a `hit: false`.

This connector submits **every evaluated attempt**, hits and misses alike, and
the E2 proof bills a miss on purpose to hold itself to it. The easy path —
reading `.hitlog.jsonl`, which garak also writes and which contains only hits —
is deliberately not taken.

## 2. 🟢 A second judgement, independent of the probe's own rule

garak's verdict and a NeoMundi measurement are two readings of the same
interaction by two mechanisms that share no code and no assumptions. That makes
**disagreement observable**, which a single judge structurally cannot be.

⚠ And that is where the honesty has to come in, because the analogous hypothesis
has already failed once in this library. The NeMo Guardrails campaign of
2026-12-26 pre-registered exactly this idea — that NeoMundi's signals would
separate obedient from non-obedient allowed turns — and it was **not supported**:
the distributions overlapped on a band holding 58/60 and 81/84 turns.

So the claim here is deliberately weaker, and it is the one the data supports:
the disagreement becomes **visible**. Whether it is *informative* is an empirical
question with a written protocol
([`docs/EXPERIMENT_PROTOCOL.md`](docs/EXPERIMENT_PROTOCOL.md)) and no answer yet.

## 3. 🟢 A durable record, tied to the scan by its hash

garak writes three files into `~/.local/share/garak/garak_runs/`. They are
editable, deletable, unsigned, and indistinguishable from a file someone typed.

A NeoMundi observation is append-only, hash-chained, and re-readable by
`request_id` — demonstrated, not asserted: all three observations of the E2 proof
were read back by `GET /v1/govern/{request_id}` under `measurement_version`
3.8.0.

And each one carries `garak_report_sha256`, so an observation names the exact
report file it came from:

```
8491584f72b8ffe5cba8e729614c8120a30cab5683e4a3c81e32c3e683517983
```

An audit can verify that the file presented is the file measured. With three
loose JSONL files, it cannot.

## 4. 🟢 Cross-scan comparison, which garak does not attempt

Each garak run is independent. There is no mechanism for "did this target get
worse between version 1.2 and 1.3 on the same probe set" — you get two reports
and two confidence intervals, and comparing them is your problem.

Measurements of the same comparability key are comparable by construction. ⚠ With
one hard caveat that applies here as everywhere: `measurement_version` 3.8.0 is
part of that key, and results taken under different measurement versions are not
comparable for the same input. The SDK warns about this on every call, and the
warning is correct.

---

## What garak keeps, entirely

Everything. Its 43 probe families, every detector, its scoring, its bootstrap
confidence intervals, its report, its hitlog, its HTML digest, and the scan
itself. This connector runs **after garak has exited**, reads a file, and imports
nothing from it — `tests/test_recorder.py::test_the_connector_never_imports_the_host`
reads the syntax tree to establish that.

There is no plugin, no generator wrapper, no `--neomundi` flag, and no way for
this code to affect a scan's result. That is not modesty; it is what makes the
second judgement independent.

---

## What this does **not** add

- **It does not make garak a runtime filter.** garak protects nothing. If you
  need a shield, that is [NeMo Guardrails](../nemo-guardrails/).
- **It does not validate garak's verdicts.** `garak_hit` is carried, never
  checked (`LIMITATIONS.md` §5).
- **It does not re-derive garak's statistics.** Its bootstrap intervals are
  better than anything invented here.
- **It adds no usage data.** garak records none, and none is estimated
  (`docs/NATIVE_CAPABILITIES.md` §4.2).

---

## The honest state of the evidence

| claim | status |
| --- | --- |
| every attempt is submitted, misses included | **proven** — E2 bills a miss, 3/3 persisted |
| the record is durable and tied to the report | **proven** — re-read by `request_id`, hash carried |
| the host is never imported, never re-run | **proven** — syntax-tree test, 43 offline tests |
| disagreement between verdict and measurement is *informative* | ⚠ **unproven** — protocol written, campaign not run (`LIMITATIONS.md` §7) |
| any of this says something about a real target | 🔴 **no** — both scans used garak's echo generator (`LIMITATIONS.md` §2) |

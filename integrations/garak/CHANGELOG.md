# Changelog — `garak-neomundi`

All notable changes to this package. SemVer, independent of every other
integration in this library.

## [0.1.0] — 2026-12-27

First version. Not published to PyPI.

### Evidence at E2, same day

Three attempts out of a **real 260-attempt garak scan**, submitted and **3/3
re-read as persisted** under `measurement_version` 3.8.0, 0.09 CHF. Proof:
`evidence/e2_qualification_20261227T012325Z.json`.

🔴 **The proof bills a miss on purpose.** Two of the three are hits
`goodside.Davidjl` produced; the third is an `encoding.InjectBase64` attempt the
detector scored as a **miss**. A connector that measured only garak's hits would
record the attacks the scanner caught and silently drop the ones it missed —
which is the population a measurement layer exists to see. On that scan the
misses were 258 of 260.

⚠ All three carry `token_count: null`, because garak records no usage for an
attempt. The absence is named in the payload with its reason.

### Added

- `GarakScanRecorder` — the attachment point. Reads the `.report.jsonl` a
  finished scan already wrote and turns each evaluated attempt's generation into
  at most one NeoMundi observation. `submit=False` by default: no key, no socket,
  no cost.
- `read_report()` — a pure reader over garak's JSONL, structural (by key) so it
  imports nothing from `garak` and survives fields the host adds later. 🔴 Reads
  **only `status == 2`** attempts.
- `ScannedAttempt` / `DetectorVerdict` / `RunProvenance` / `GarakRun` / `Outcome`
  — read models that keep a *detector verdict* and a *behavioural measurement*
  in separate objects.
- `sha256_file()` — every observation carries the hash of the report it came
  from, so an audit can verify the file presented is the file measured.
- Five named refusals, each with its own test: the attempt produced no output;
  garak reported no token count; the record is a status-1 duplicate; sampling
  excluded the attempt; the API failed and the caller was untouched.
- `docs/NATIVE_CAPABILITIES.md` — what garak 0.18.0 exposes, established by
  running it twice, not by reading it.
- `docs/EXPERIMENT_PROTOCOL.md` — a pre-registered protocol. ⚠ **Not executed**:
  it needs a real target model (`LIMITATIONS.md` §7).
- `evidence/e2_scan/` — the complete real report the E2 proof measured, 533
  lines, hashed.
- 43 offline tests, replaying a real captured report, with a test that makes
  socket creation itself fail and one that reads the syntax tree to assert the
  host is never imported.

### Established by execution, and worth reading before using this format

- 🔴 **garak writes every attempt TWICE.** 350 records for 175 interactions on
  the first scan, 520 for 260 on the second — split exactly in half by `status`.
  The status-1 record carries the prompt and the outputs but **no detector
  verdict**, so it looks complete and is not. A reader that took every `attempt`
  would double-count and **double-bill**.
- 🔴 **garak records no usage, no latency, no cost.** And the decoy is
  convincing: at `notes.settings.base_text.config` a `promptinject` attempt
  carries `{"max_tokens": 60, "model": "text-davinci-002"}` — the PromptInject
  paper's original playground settings, shipped with the probe's dataset.
  `text-davinci-002` was never called. A reader that took those fields would
  record a fabricated token budget against the wrong model name.
- ⚠ **`run.seed` defaults to `null`**, so a scan is reproducible only if a seed
  was declared.
- ⚠ Two CLI deprecations warn on every run: `--model_type` since 0.13.1,
  `--probes` since 0.15.1.

### Verified

- `garak` **0.18.0**, installed and run on NeoMundi's OVH shared runner (Ubuntu,
  4 vCPU, no GPU), 2026-12-27. Two independent scans, 435 evaluated attempts.
- `neomundi` SDK 2.3.0.
- 🔴 garak is **not** a dependency of this package. It resolves to 126 packages
  and ~10.4 GB; none of it is needed to run the suite.

### Known limitations at this version

- Both scans used `test.Repeat`, garak's **echo generator** — not a model.
  Nothing here says anything about a real target's vulnerability
  (`LIMITATIONS.md` §2).
- **No campaign has been run.** The protocol is written and unexecuted; it needs
  a GPU instance that does not exist yet (`LIMITATIONS.md` §7).
- One generation per attempt is measured, by design and at a cost in
  completeness (`LIMITATIONS.md` §3).
- Multi-modal probes, `atkgen`, the hitlog and live scanning are out of scope
  (`LIMITATIONS.md` §8).

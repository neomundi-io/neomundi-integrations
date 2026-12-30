# Changelog — wazuh-neomundi

SemVer, independent of every other integration in this library.

## 0.1.0 — 2026-12-30

First delivery. **E1**: 108 offline tests, no key, no socket, no cost.

### Added

- `read_alerts` / `parse_alert`: a reader for the JSON-lines `alerts.json` a
  Wazuh manager exports. Field names from Wazuh's own index template at
  `v4.14.12`, SHA-256 recorded in `docs/PROVENANCE.md`.
- `build_prompt`: a frozen, versioned SOC-triage prompt
  (`wazuh-soc-triage/1.0.0`), hashed per render, that names every field the
  alert does **not** carry as `ABSENT`.
- `OllamaProvider` and `ScriptedProvider`, sharing one
  `parse_generate_payload` so the offline suite drives the production parser.
- `run_checks`: nine deterministic axes comparing an answer to its own input,
  each declaring whether its rule applied; `summarise` counts every axis on
  its own denominator.
- `detect_contradiction`: one structural case, named — same instant, same
  source, same account, both `authentication_success` and `invalid_login`.
- `find_duplicates`: reports alert ids appearing twice -- a redelivered export
  would otherwise bill two measurements for one event. It **reports** and never
  deduplicates; the count is carried in every chain record.
- `build_submission`: the post-hoc NeoMundi submission, **built and never
  sent**, with its refusals.
- `analyse`: one `ChainRecord` linking alert → prompt → answer → checks →
  submission, every field declared measured / declared / derived /
  unavailable.
- `qualify.py`: the E2 probe, four real phases and two refusal phases, driven
  by `tools/qualify_e2.py`. Exercised in `--dry-run`: 0 billed, 0 CHF.
- A frozen campaign protocol, committed before the first call, and its
  results over 12 real executions.

### Findings published with this release

- 🔴 On a documented alert carrying rule 5712 and nothing else, the
  demonstration assistant answered `RULE: 5712, 5713` in **6 runs out of 6**,
  deterministically. `5713` appears nowhere in the prompt. See
  `campaign/RESULTS.md` §3.
- 🔴 Two structurally irreconcilable alerts were reconciled into a narrative
  rather than flagged, **3 times out of 3**, despite the prompt instructing
  otherwise. §4.
- 🟢 On an alert with no source IP and no MITRE technique, the assistant
  answered `UNKNOWN` for both and produced **no IPv4 anywhere**, 3 runs out of
  3. §5.
- 🔴 The repetitions agreed unanimously — including on the invented rule id.
  **Consistency is not grounding.** §6.

### Known limitations at this version

- No Wazuh instance produced the alerts it was tested on; the reason is
  measured, not estimated (`LIMITATIONS.md` §1).
- Wazuh 5.0.0 was not read beyond its `LICENSE`; the 5.x alert schema is
  outside this version's claims (§2).
- **No NeoMundi observation has been submitted**, so no NeoMundi signal
  appears in any result (§3).

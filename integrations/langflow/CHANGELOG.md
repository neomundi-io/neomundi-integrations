# Changelog

All notable changes to this project are documented here.
This project adheres to [Semantic Versioning](https://semver.org/).

## 0.1.1

Correct the PyPI installation instructions. The package is available with `pip install langflow-neomundi`. No runtime changes.

## 0.1.0 — released 2026-12-27

First version, evidence level E2: three real observations, re-read as persisted
(measurement 3.8.0).

### Added

- LangFlow component *NeoMundi Measured Model Call* (`lfx` 1.14): calls the
  connected model once, times the call, reads the provider's token count with
  LangFlow's `extract_usage_from_message`, submits one observation to
  `POST /v1/govern`, and returns the answer and the measurement.
- Free local mode: without a key, or with *Send Measurement* off, the payload
  is prepared and returned, and nothing is sent.
- Named refusals, never an estimate.
- Deterministic sampling in the run id.
- A components folder for `LANGFLOW_COMPONENTS_PATH`.

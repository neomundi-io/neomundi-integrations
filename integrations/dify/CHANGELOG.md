# Changelog

All notable changes to this project are documented here.
This project adheres to [Semantic Versioning](https://semver.org/).

## 0.1.0 — unreleased

First version, evidence level E2: three real observations, re-read as persisted
(measurement 3.8.0).

### Added

- Tool plugin `neomundi` for Dify (`dify_plugin` 0.11.1, Python 3.12) with one
  tool, *Measure an LLM call*: maps an LLM node's text and `usage`, submits one
  observation to `POST /v1/govern`, and returns `request_id`, `decision`,
  `measurement_status` and `stability_score` as workflow variables.
- Free local mode: without a key, or with *Submit* off, the payload is prepared
  and returned, and nothing is sent.
- Named refusals, never an estimate: no token count, an invalid count, no
  latency, an empty answer.
- Deterministic sampling in the run id.
- The only network destination is `api.neomundi.io`, declared in the manifest.

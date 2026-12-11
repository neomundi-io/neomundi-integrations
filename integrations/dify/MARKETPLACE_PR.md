# Plugin Submission

## Plugin information

- **Author**: neomundi
- **Plugin name**: neomundi
- **Version**: 0.1.0
- **Source repository**: https://github.com/neomundi-io/neomundi-integrations/tree/main/integrations/dify
- **Contact**: contact@neomundi.org

## Submission type

- [x] New plugin
- [ ] Version update

## What changed

New tool plugin for [NeoMundi](https://neomundi.io), which measures the behaviour of LLM calls and returns a signed,
verifiable record of each one. One tool, *Measure an LLM call*, is placed after an LLM node in a workflow: the author
maps the node's `text`, `usage.total_tokens` and `usage.latency`, and the tool submits one observation to NeoMundi's
documented REST API (`POST https://api.neomundi.io/v1/govern`). It returns `status`, `submitted`, `request_id`,
`decision`, `measurement_status` and `stability_score` as workflow variables, so a workflow can branch on its own
measurement with no code.

The API key is optional. Without it, or with *Submit* off, the tool runs in a free local mode: it prepares the
measurement, returns the payload that would be sent, and opens no socket. A call that cannot be measured honestly (no
token count, a non-integer count, no latency, an empty answer) is refused by name and never estimated.

## Risk level

- [ ] Low risk
- [x] Medium risk
- [ ] High risk

The plugin calls one fixed, documented HTTPS API (`api.neomundi.io`, declared in `network.domains`), but it sends user
content (the model answer and, if mapped, the prompt) to that external service, so the medium level applies. It runs
no code, commands, SQL or file operations, fetches no user-provided URL, and bundles no binaries.

## Required checks

- [x] I have read and followed the [Marketplace submission requirements](https://github.com/langgenius/dify-plugins/blob/main/docs/plugin-submission-requirements.md).
- [x] I have read and comply with the [Plugin Development Guidelines](https://docs.dify.ai/en/develop-plugin/publishing/standards/contributor-covenant-code-of-conduct).
- [x] I tested this plugin on Dify Community Edition and Dify Cloud, or documented any limitation below.
- [x] The package contains only files needed at runtime.
- [x] The package does not contain secrets, local credentials, `.env` files, `.git` directories, virtual environments, caches, logs, or IDE files.
- [x] The package does not contain executables or bundled binaries, or I explained why they are required below.
- [x] The plugin README includes setup steps, usage instructions, required APIs or credentials, connection requirements, and the source repository link.
- [x] The plugin includes `PRIVACY.md` or a hosted privacy policy, and `manifest.yaml` references it.
- [x] All user-facing text is primarily in English, with any localized README files following the [i18n guidance](https://docs.dify.ai/en/develop-plugin/features-and-specs/plugin-types/multilingual-readme).

## Security and privacy notes

- Sends user content to an external service: the model answer and, if mapped, the prompt, the model name, token
  count and latency go to `api.neomundi.io` only. PRIVACY.md names them.
- No arbitrary URL: the host is fixed in code and declared in `network.domains`; the user cannot change it.
- Every request has a 30 s timeout. The key travels in the `X-API-Key` header only and is scrubbed from every error
  message; the credential is not checked on save, because the only authenticated route is billed.
- Dependency: `dify_plugin==0.11.1` only; HTTP is the standard library.

## Local validation

Built and checked in CI with Dify's own tools (`dify-plugin-daemon` packager, `dify-marketplace-toolkit`
`validate-difypkg.py` and `test-plugin-install.py`): see the source repository's `Dify package` workflow.

```
$ pytest integrations/dify        # 33 offline tests: no Dify host, no key, no socket
33 passed
```

## Reviewer notes

Limitation, stated rather than hidden: the plugin has been exercised in-process with `dify_plugin` 0.11.1's own Tool
and entity models, and its install test registers it with the plugin daemon, but it has not yet run inside a full
Dify Community Edition server or on Dify Cloud. Against the real API, three real model calls were measured through the
plugin's own tool class and transport and re-read as persisted (NeoMundi measurement version 3.8.0).

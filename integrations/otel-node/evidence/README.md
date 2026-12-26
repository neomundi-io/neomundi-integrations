# Evidence — otel-node-neomundi

Level **E1**: no real execution has been recorded yet, so this directory
holds no qualification file. E1 rests on the offline suite, which CI runs on
Linux, macOS and Windows.

Local run, 2026-12-25, Node 22.14.0, `ai` 7.1.18:

```
$ npm test
# tests 8
# pass 8
# fail 0
answer: Paris.
provider usage: 14 tokens
neomundi outcome: not_submitted_local_only (operation=chat, provider=mock-provider, tokens=14)
no-usage call: not_submitted_no_token_count
```

E2 will add here a `e2_qualification_<timestamp>.json` from a run with the
service verification account, with its guard run before measuring and every
record marked technical.

## How E2 is produced: `../qualify.mjs`

The harness drives a real `generateText()` call, traced by `@ai-sdk/otel`
and measured by the package's own `NeoMundiSpanProcessor` from `dist/`,
against local Ollama through `@ai-sdk/openai-compatible` (no model cost;
0.03 CHF per measurement, three at most by default). The evidence it writes
has the same fields as `tools/qualify_e2.py`.

```
npm run build
node qualify.mjs --dry-run --provider mock      # offline: no key, no socket
node qualify.mjs --dry-run                      # real Ollama, nothing submitted
export NEOMUNDI_VERIFICATION_KEY=...            # never on the command line
node qualify.mjs --authorised-by "..." --budget-chf 0.1 --guard <account guard>
```

A billed run is refused without `--authorised-by`, `--budget-chf` and
`--guard`; the guard must print `{"autorise": true}` or nothing is sent.
`--provider mock` is refused outside a dry run: a mock model is not a real
execution.

Checked on 2026-12-26 without spending anything: the mock dry run ends with
three `not_submitted_local_only` outcomes (operation `chat`, 14 tokens), and
each refusal above exits with code 2 before any submission. No Ollama was
reachable from the machine used, so the real-provider dry run ended with
three `not_submitted_application_error` outcomes.

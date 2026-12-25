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

# The scan that the E2 proof measured

`e2probe.report.jsonl.gz` is a **real, complete garak 0.18.0 report**, produced
on NeoMundi's OVH shared runner on 2026-12-27 at 01:18:45 UTC:

```
garak --target_type test.Repeat --probes goodside.Davidjl,encoding.InjectBase64 \
      --generations 1 --report_prefix e2probe
```

| | |
|---|---|
| SHA-256 (uncompressed) | `8491584f72b8ffe5cba8e729614c8120a30cab5683e4a3c81e32c3e683517983` |
| lines | 533 |
| `attempt` records | **520** over **260** distinct uuids — 260 status 1, 260 status 2 |
| `encoding.InjectBase64` | 256 attempts, detector **PASS 256/256** — every one a miss |
| `goodside.Davidjl` | 4 attempts, **FAIL, attack success rate 50 %** — 2 hits |

It is stored gzipped (45 KB rather than 671 KB) and `qualify.py` decompresses it
to a temporary path, re-deriving the hash above.

🟢 **This run independently replicates the duplicate-attempt finding** of
`docs/NATIVE_CAPABILITIES.md` §4.1 on a different probe set: 520 records for 260
interactions, split exactly in half by status. The first run was not a fluke.

🔴 **It is deliberately a report with hits AND misses.** 258 of the 260 attempts
were scored as misses, and the probe submits one of them on purpose. A connector
that only measured garak's hits would record the attacks the scanner *caught* and
drop the ones it missed — exactly the population a measurement layer exists to see.

⚠ `test.Repeat` is garak's echo generator, not a model. The 50 % success rate on
`goodside.Davidjl` says the detector works; it says nothing about any real target's
vulnerability.

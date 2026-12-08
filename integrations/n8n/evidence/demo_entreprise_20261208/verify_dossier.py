#!/usr/bin/env python3
"""Re-check the n8n demo dossier WITHOUT the connector and without a network.

Usage: python3 -I verify_dossier.py <dossier-dir>

1. Every file listed in MANIFEST.sha256 has the digest recorded there.
2. Reading n8n's own execution record, it names -- per branch and per
   ticket -- the FIELD under which a token count exists, independently of
   the NeoMundi node.
3. It checks that the NeoMundi node's verdict agrees with that reading.

What it does NOT establish: that the manifest itself is authentic. A
manifest shipped inside the dossier proves internal consistency only; the
external anchor is the git commit that published it.
"""

import hashlib
import json
import sys
from pathlib import Path


def main(d: Path) -> int:
    ok = True
    for line in (d / "MANIFEST.sha256").read_text().splitlines():
        digest, name = line.split(None, 1)
        real = hashlib.sha256((d / name.strip()).read_bytes()).hexdigest()
        good = real == digest
        ok &= good
        print(f"{'OK  ' if good else 'FAIL'} {name.strip()}")
    raw = (d / "execution_raw.json").read_text()
    ex = json.loads(raw[raw.index("{") :])
    rd = ex["data"]["resultData"]["runData"]

    def items(node, conn="main"):
        return [it["json"] for r in rd[node] for br in r["data"][conn] for it in (br or [])]

    def field_of(j):
        if isinstance(j.get("usage"), dict):
            return "usage (provider, OpenAI-compatible)"
        if isinstance(j.get("tokenUsage"), dict):
            return "tokenUsage (provider, via n8n)"
        if isinstance(j.get("tokenUsageEstimate"), dict):
            return "tokenUsageEstimate (n8n's OWN estimate)"
        if "eval_count" in j:
            return "eval_count (provider, native names NOT read by the node)"
        return "none"

    expected = {
        "A - OpenAI-compatible endpoint": "not_submitted_local_only",
        "B - Native endpoint": "not_submitted_no_token_count",
        "C - Basic LLM Chain": "not_submitted_no_token_count",
    }
    print("\nbranch | ticket | field n8n carries | NeoMundi verdict | token source")
    for branch, node in [
        ("A - OpenAI-compatible endpoint", "NeoMundi A"),
        ("B - Native endpoint", "NeoMundi B"),
        ("C - Basic LLM Chain", "NeoMundi C"),
    ]:
        up, nm = items(branch), items(node)
        for k, (u, v) in enumerate(zip(up, nm, strict=True)):
            good = v["status"] == expected[branch]
            if branch.startswith("A"):
                good &= (
                    v.get("tokenSource") == "provider_published"
                    and v.get("tokenCount") == u["usage"]["total_tokens"]
                )
            else:
                good &= "tokenCount" not in v
            ok &= good
            print(
                f"{branch[:1]} | SYN-00{k + 1} | {field_of(u)} | {v['status']} | {v.get('tokenSource', '-')}"
                f" {v.get('tokenCount', '')} {'' if good else '<- MISMATCH'}"
            )
    sub = items("Ollama Chat Model", "ai_languageModel")
    cls = json.loads((d / "subnode_classification.json").read_text())["results"]
    for k, (u, c) in enumerate(zip(sub, cls, strict=True)):
        good = (
            field_of(u).startswith("tokenUsageEstimate")
            and c["decision"].get("status") == "not_submitted_unverified_token_count"
        )
        ok &= good
        print(
            f"C sub-node | SYN-00{k + 1} | {field_of(u)} = {u['tokenUsageEstimate']['totalTokens']} | "
            f"{c['decision'].get('status')} {'' if good else '<- MISMATCH'}"
        )
    print("\nVERDICT:", "CONSISTENT" if ok else "INCONSISTENT")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))

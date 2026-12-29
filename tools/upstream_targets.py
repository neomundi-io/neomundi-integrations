#!/usr/bin/env python3
"""Print the upstream packages to force to their newest release.

Used by the weekly drift watch, after the integration has been installed.
Reads the integration's declared target and SDK rather than guessing, so a
new integration is covered automatically.

Only packages the integration's own install brought in are printed. A target
can be a product with no Python package (Squid, a REST API), or a tool whose
output is read without importing it. Its name must never reach `pip install`:
it fails, or fetches an unrelated package that happens to share the name.
What is left out is reported on stderr.

    python tools/upstream_targets.py integrations/langchain
"""

from __future__ import annotations

import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import yaml  # noqa: E402


def is_installed(name: str) -> bool:
    try:
        version(name)
    except (PackageNotFoundError, ValueError):
        return False
    return True


def split_targets(compat: dict) -> tuple[list[str], list[str]]:
    """Return (installed packages to upgrade, declared names left out)."""
    names: list[str] = []
    target = (compat.get("target") or {}).get("name")
    if target:
        names.append(str(target))
    # The SDK block names no package, by convention: it is always `neomundi`.
    if compat.get("neomundi_sdk") and "neomundi" not in names:
        names.append("neomundi")
    upgrade = [name for name in names if is_installed(name)]
    return upgrade, [name for name in names if name not in upgrade]


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: upstream_targets.py <integration directory>", file=sys.stderr)
        return 2
    manifest = Path(sys.argv[1]) / "INTEGRATION.yaml"
    data = yaml.safe_load(manifest.read_text(encoding="utf-8")) or {}
    compat = data.get("compatibility") or {}

    upgrade, left_out = split_targets(compat)
    for name in left_out:
        print(
            f"::notice::not covered by the drift watch, not installed here: {name}", file=sys.stderr
        )
    print(" ".join(upgrade))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Replay the counter-proofs against an earlier build of the verifier.

    git show f1d88ff:tools/verify_provenance.py > /tmp/verify_provenance_v1.py
    python tools/replay_counter_proofs.py /tmp/verify_provenance_v1.py

🔴 **Why this exists.** `tools/test_verify_provenance.py` asserts what the
counter-proofs yield **today**. That is only half the claim. A counter-proof is
discriminating when it also yielded something WRONG before the fix, and the only
way to show that is to run the earlier build. This script does exactly that and
prints the two columns side by side.

It is deliberately **not** wired into CI: it needs the repository's git history,
and a shallow clone does not have it. The two commands above are the protocol,
and the table they print is the evidence.

Exit `0` only if every counter-proof BOTH flips against the earlier build AND
matches the expectation recorded in the corpus.
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument(
        "earlier",
        type=Path,
        help="a copy of an earlier tools/verify_provenance.py, e.g. from `git show`",
    )
    arguments = parser.parse_args(argv)

    if not arguments.earlier.is_file():
        print(f"[UNREADABLE] {arguments.earlier} is not a file", file=sys.stderr)
        return 3

    earlier = _load(arguments.earlier, "verify_provenance_earlier")
    current = _load(HERE / "verify_provenance.py", "verify_provenance_current")
    sys.path.insert(0, str(HERE))
    corpus = _load(HERE / "test_verify_provenance.py", "verify_provenance_corpus")

    header = f"{'counter-proof':<46} {'earlier':<16} {'current':<16} flips  as expected"
    print(header)
    print("-" * len(header))

    everything = True
    with tempfile.TemporaryDirectory() as tmp:
        for index, entry in enumerate(corpus.COUNTER_PROOFS):
            defect, name, rule, expected, manifest, files, _note = entry
            root = corpus.build(Path(tmp) / f"{index}-{name}", manifest, files)
            now = [
                (f["state"], f["basis"]) for f in current.run(root).findings if f["rule"] == rule
            ]
            try:
                before = [f["state"] for f in earlier.run(root).findings if f["rule"] == rule]
            except Exception as exc:  # the earlier build may not read this manifest at all
                before = [f"ERROR {type(exc).__name__}"]
            left = ",".join(before)
            right = ",".join(state for state, _ in now)
            flips = left != right
            conforms = now == expected
            everything &= flips and conforms
            print(
                f"{defect}-{name:<44} {left:<16} {right:<16} "
                f"{'yes' if flips else 'NO ':<6} {'yes' if conforms else 'NO'}"
            )

    print()
    if everything:
        print(
            "Every counter-proof flips against the earlier build and matches the corpus. "
            "This establishes the three defects were real and are now caught -- over THESE "
            "cases, and nothing beyond them."
        )
    else:
        print("At least one counter-proof does not discriminate. See the NO column.")
    return 0 if everything else 1


if __name__ == "__main__":
    sys.exit(main())

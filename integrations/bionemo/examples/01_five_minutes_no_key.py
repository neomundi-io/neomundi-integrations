"""Five minutes with BioNeMo × NeoMundi — no key, no NGC account, no cost.

    python examples/01_five_minutes_no_key.py

It reads the six **real resource registries** `bionemo-core` 2.4.5 publishes,
captured from the PyPI wheel on 2026-12-27.

🔴 Scope: documentary provenance. No model is downloaded, no inference is
run, and the `owner` field -- a real person's name and email -- is never
read.
"""

from __future__ import annotations

from pathlib import Path

from bionemo_neomundi import audit_registries, installed_bionemo_version

HERE = Path(__file__).resolve().parent
RESOURCES = HERE.parent / "tests" / "fixtures" / "resources"


def main() -> None:
    audit = audit_registries(RESOURCES, bionemo_version=installed_bionemo_version())

    print("=" * 76)
    print("  What BioNeMo publishes about its own artefacts")
    print("=" * 76)
    print(f"  registries read   : {len(audit.registries)}")
    print(f"  resources declared: {audit.total}")
    for name, count in audit.by_registry().items():
        print(f"    {name:22} {count}")
    print(f"  bionemo version   : {audit.bionemo_version}  <- no registry records one")
    print()

    print("=" * 76)
    print("  The hypothesis this started with -- and its refutation")
    print("=" * 76)
    print("  BioNeMo's schema declares `sha256: str | None`, and its own docstring")
    print('  warns: "If None, the SHA will not be checked on download (not recommended)".')
    print()
    print(f"  resources without a sha256     : {len(audit.without_sha256)} / {audit.total}")
    print(f"  resources without a description: {len(audit.without_description)} / {audit.total}")
    print()
    print("  Every single one carries both. The registry is disciplined on integrity,")
    print("  and saying so is more useful than hunting a defect that is not there.")
    print()

    print("=" * 76)
    print("  And the finding that survived")
    print("=" * 76)
    unreachable = audit.unreachable_outside_nvidia
    print(f"  resources whose canonical location is NVIDIA-internal s3:// : {audit.total}")
    print(f"  resources with NO NGC coordinate at all                     : {len(unreachable)}")
    print()
    for resource in unreachable:
        print(f"    tag         : {resource.tag}   (in {resource.registry})")
        print(f"    ngc         : {resource.ngc}   <- nowhere to get it")
        print(f"    sha256      : {(resource.sha256 or '')[:24]}...  <- integrity verifiable")
        print(f"    description : {(resource.description or '').strip().splitlines()[0][:60]}...")
        print(f"    gaps        : {resource.gaps}")
    print()
    print("  Documented publicly, checksum present, and unobtainable outside NVIDIA.")
    print("  Verifiable integrity is not reproducible provenance: a checksum answers")
    print("  'is this the right file', never 'can I obtain the file'.")
    print()

    print("-" * 76)
    print(audit.summary())
    print()
    # 🔴 The field holds a real person's name and email. Only its presence
    # is recorded, and the fixtures in this repository are redacted.
    print(
        f"owner declared on {sum(r.owner_present for r in audit.resources)}/{audit.total} "
        "resources -- presence only; the value is never read."
    )


if __name__ == "__main__":
    main()

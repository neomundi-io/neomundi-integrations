"""Build `quickstart.ipynb` from one readable source, so the notebook is
reviewable as code and regenerable rather than hand-edited JSON.

    python notebooks/build_notebook.py
"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

CELLS: list[tuple[str, str]] = [
    (
        "markdown",
        """# NVIDIA BioNeMo × NeoMundi — the whole path, no key

This notebook runs end to end on a fresh machine. It needs **no NeoMundi key,
no NGC account, no GPU, no network**, and **BioNeMo is not installed** — it
pulls `torch` and `ngcsdk`, and the registries are plain YAML.

It reads the six **real resource registries** `bionemo-core` 2.4.5 publishes,
captured from the PyPI wheel on 2026-12-27.

🔴 **Scope: documentary provenance.** No model is downloaded, no inference is
run, no molecule is designed or evaluated, and the `owner` field — a real
person's name and email — is never read.""",
    ),
    (
        "code",
        """from pathlib import Path

from bionemo_neomundi import audit_registries

RESOURCES = Path.cwd().parent / "tests" / "fixtures" / "resources"
if not RESOURCES.is_dir():  # run from the repo root instead
    RESOURCES = Path("integrations/bionemo/tests/fixtures/resources")

audit = audit_registries(RESOURCES)
audit.total, audit.by_registry()""",
    ),
    (
        "markdown",
        """## 1. ⚠ The hypothesis this started with, and its refutation

BioNeMo's schema declares:

```python
sha256: str | None
"""
        + '"""The SHA256 checksum of the resource. '
        + """If None, the SHA will not be checked on download (not recommended)."\""
```

So the schema **permits** artefacts nobody can verify. The expected finding was
that some exist.""",
    ),
    (
        "code",
        """print(f"resources declared      : {audit.total}")
print(f"without a sha256        : {len(audit.without_sha256)}")
print(f"without a description   : {len(audit.without_description)}")""",
    ),
    (
        "markdown",
        """🟢 **Every single one carries both.** The hypothesis is refuted.

A library whose argument is *"evidence is computed, not claimed"* has to be
able to report a third party's discipline as readily as a defect. BioNeMo's
registry is disciplined on integrity, and that is the finding.""",
    ),
    (
        "markdown",
        """## 2. 🔴 And the finding that survived

Integrity is one question. **Reachability is another**, and the registry
answers it separately — in a field most readers never look at.""",
    ),
    (
        "code",
        """print("canonical location scheme:", {str(r.pbss).split("://")[0] for r in audit.resources})
print("resources with no NGC coordinate:", len(audit.unreachable_outside_nvidia))
print()
for r in audit.unreachable_outside_nvidia:
    print("  tag        :", r.tag, f"({r.registry})")
    print("  ngc        :", r.ngc)
    print("  pbss       :", str(r.pbss)[:62], "...")
    print("  sha256     :", (r.sha256 or "")[:24], "...")
    print("  gaps       :", r.gaps)""",
    ),
    (
        "markdown",
        """All 31 name an `s3://` URL on **NVIDIA-internal** storage as canonical. Thirty
have an NGC coordinate alongside, so an outside reader can fetch them.

**One does not.** A 7-billion-parameter Evo2-Mamba model: documented publicly,
checksum present, and **nowhere for anyone outside NVIDIA to get it**. BioNeMo's
own schema comment on `ngc` is explicit — *"If None, the resource is not
available on NGC."*

🔴 **Verifiable integrity is not reproducible provenance.** A checksum answers
*is this the right file*; it cannot answer *can I obtain the file*.""",
    ),
    (
        "markdown",
        """## 3. The two properties are kept apart

That is the whole design. `integrity_is_verifiable` and
`is_reachable_outside_nvidia` are separate, and `gaps` names which is missing.""",
    ),
    (
        "code",
        """from bionemo_neomundi import Resource

for label, r in (
    ("no checksum", Resource(tag="a/1", ngc="org/a:1")),
    ("no NGC", Resource(tag="b/1", sha256="deadbeef")),
    ("neither", Resource(tag="c/1")),
    ("both", Resource(tag="d/1", ngc="org/d:1", sha256="deadbeef", description="x")),
):
    print(
        f"{label:12} verifiable={r.integrity_is_verifiable!s:5} "
        f"reachable={r.is_reachable_outside_nvidia!s:5} gaps={r.gaps}"
    )""",
    ),
    (
        "markdown",
        """## 4. 🔴 One field is never read

The schema declares `owner: pydantic.NameEmail` — a real NVIDIA employee's name
and email, **seven distinct people** across the 31 entries.

Only its **presence** is recorded. The fixtures in this repository are
redacted, and `tests/fixtures/README.md` says exactly what was changed.""",
    ),
    (
        "code",
        """import dataclasses

print("owner declared on:", sum(r.owner_present for r in audit.resources), "/", audit.total)
print("any Resource field holding an address?")
leaks = [
    v
    for r in audit.resources
    for v in (getattr(r, f.name) for f in dataclasses.fields(r))
    if "@" in str(v) and "redacted.invalid" not in str(v)
]
print("  ", leaks or "none")""",
    ),
    (
        "markdown",
        """## 5. 🔴 And what no registry records at all

Searched across all six files: **nothing names the BioNeMo release that
published them.** A registry read in isolation cannot say which version it
belongs to, so the caller supplies it or it stays `None`.""",
    ),
    (
        "code",
        """print("version in the audit         :", audit.bionemo_version)
files = list(RESOURCES.glob("*.yaml"))
in_any = any("bionemo_version" in p.read_text(encoding="utf-8") for p in files)
print("the word 'version' in any file:", in_any)
print()
declared = audit_registries(RESOURCES, bionemo_version="2.4.5")
print("the caller can declare it    :", declared.bionemo_version)""",
    ),
    (
        "markdown",
        """## 6. What this is, and what it is not

🟢 **Measured** on real published data: 31/31 carry a checksum; exactly one has
no NGC coordinate; no registry records a version; `owner` never reaches an
object.

🔴 **Not established**, and stated as such:

- **the checksums are not verified** — nothing was downloaded;
- **the NGC coordinates are not resolved** — nothing was fetched. Presence is
  not correctness;
- **only `bionemo-core` was read.** Other `bionemo-*` packages may publish more;
- **nothing scientific.** NeoMundi claims no biological, chemical, therapeutic
  or clinical validation of anything BioNeMo produces, and a well-provenanced
  resource may be useless or superseded.

🔴 **And nothing is submitted to the NeoMundi API**, which caps this connector
at **E1** on purpose: a registry carries no textual generation, and the
applicability of NeoMundi's signals to molecular output was *measured and
refuted* by the REINVENT 4 study of 2026-12-26.

---

**Next:** [`README.md`](../README.md) · [`LIMITATIONS.md`](../LIMITATIONS.md) ·
[`docs/NATIVE_CAPABILITIES.md`](../docs/NATIVE_CAPABILITIES.md)""",
    ),
]


def build() -> dict:
    cells = []
    for index, (kind, source) in enumerate(CELLS, start=1):
        lines = source.split("\n")
        body = [line + "\n" for line in lines[:-1]] + [lines[-1]]
        cell = {"cell_type": kind, "id": f"cell-{index:02d}", "metadata": {}, "source": body}
        if kind == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
        cells.append(cell)
    return {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {
                "codemirror_mode": {"name": "ipython", "version": 3},
                "file_extension": ".py",
                "mimetype": "text/x-python",
                "name": "python",
                "nbconvert_exporter": "python",
                "pygments_lexer": "ipython3",
                "version": "3.12.10",
            },
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


if __name__ == "__main__":
    target = HERE / "quickstart.ipynb"
    target.write_text(json.dumps(build(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {target} ({len(CELLS)} cells)")

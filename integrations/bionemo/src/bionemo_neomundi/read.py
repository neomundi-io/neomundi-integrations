"""Read BioNeMo's published resource registries.

Pure: no network, no NeoMundi client, **no `bionemo` import**, and no
model download. A test reads the syntax tree to establish the import
point -- `bionemo-core` pulls `torch>=2.2.1` and `ngcsdk`, and the
registries are plain YAML that needs neither.

🔴 The `owner` field is deliberately NOT read into any model. It holds a
real person's name and email. Only its presence is recorded.
"""

from __future__ import annotations

from pathlib import Path

import yaml

from bionemo_neomundi.models import RegistryAudit, Resource


def _text(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def read_registry(path: str | Path) -> tuple[Resource, ...]:
    """Read one `*.yaml` registry into resources.

    A malformed entry is skipped rather than guessed at; a file that does
    not parse raises, and `audit_registries` records the reason instead.
    """
    file = Path(path)
    raw = yaml.safe_load(file.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        return ()

    found: list[Resource] = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        tag = _text(entry.get("tag"))
        if tag is None:
            # A resource with no tag cannot be addressed; skipping it is
            # the only honest option, and it is visible in the count.
            continue
        found.append(
            Resource(
                tag=tag,
                ngc=_text(entry.get("ngc")),
                ngc_registry=_text(entry.get("ngc_registry")),
                pbss=_text(entry.get("pbss")),
                sha256=_text(entry.get("sha256")),
                description=_text(entry.get("description")),
                registry=file.name,
                # 🔴 Presence only. The value is personal data.
                owner_present=bool(_text(entry.get("owner"))),
            )
        )
    return tuple(found)


def audit_registries(directory: str | Path, *, bionemo_version: str | None = None) -> RegistryAudit:
    """Read every `*.yaml` registry in a directory.

    `bionemo_version` is supplied by the caller: 🔴 the YAML files carry
    no version of their own, so a registry read in isolation cannot say
    which release of BioNeMo published it.
    """
    root = Path(directory)
    resources: list[Resource] = []
    registries: list[str] = []
    unreadable: dict[str, str] = {}

    for file in sorted(root.glob("*.yaml")):
        registries.append(file.name)
        try:
            resources.extend(read_registry(file))
        except (OSError, yaml.YAMLError) as exc:
            # Named rather than dropped: a registry nobody could read is
            # not a registry with no resources in it.
            unreadable[file.name] = type(exc).__name__

    return RegistryAudit(
        resources=tuple(resources),
        registries=tuple(registries),
        unreadable=unreadable,
        bionemo_version=bionemo_version,
    )


def installed_bionemo_version() -> str | None:
    """The version of `bionemo-core` installed here, or `None`.

    🔴 The only place a version can come from: no registry file records
    one. Importing it is optional and failure is an answer, not an error.
    """
    try:
        from importlib.metadata import version

        return version("bionemo-core")
    except Exception:  # noqa: BLE001 - absence is an answer
        return None

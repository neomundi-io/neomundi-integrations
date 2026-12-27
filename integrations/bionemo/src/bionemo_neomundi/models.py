"""Read models for NVIDIA BioNeMo's published resource registry.

🔴 **Scope, fixed before any code.** Documentary governance only: where a
published artefact comes from, whether its integrity can be verified, and
whether anyone outside NVIDIA can actually fetch it.

This package does **not** design, generate, optimise or evaluate molecules
or biological systems, downloads no model, and runs no inference. NeoMundi
claims no biological, chemical, therapeutic or clinical validation of
anything BioNeMo produces.

🔴 **And it never handles the `owner` field.** The registry records a real
NVIDIA employee's name and email per resource. That is personal data, it
is never read into these models, never submitted, and it is redacted in
this repository's fixtures. `Resource.owner_present` records only
*whether* the field was there.
"""

from __future__ import annotations

from dataclasses import dataclass, field

#: The schema `bionemo.core.data.resource.Resource` declares, read from
#: `bionemo-core` 2.4.5 on 2026-12-27.
#:
#: 🔴 `sha256` is `str | None` in that schema, and its own docstring warns
#: "If None, the SHA will not be checked on download (not recommended)".
NGC_REGISTRIES: tuple[str, ...] = ("model", "resource")

#: The scheme of the `pbss` field on every resource measured: `s3://`,
#: pointing at NVIDIA-internal storage.
PBSS_SCHEME = "s3"


@dataclass(frozen=True, slots=True)
class Resource:
    """One published artefact, and what can be established about it."""

    tag: str
    #: The NGC coordinate. 🔴 `None` means the artefact is NOT on NGC.
    ngc: str | None = None
    ngc_registry: str | None = None
    #: The canonical location, an `s3://` URL on NVIDIA-internal storage.
    pbss: str | None = None
    #: 🔴 Optional in BioNeMo's own schema. `None` means integrity will
    #: not be checked on download.
    sha256: str | None = None
    description: str | None = None
    #: Which registry file declared it, e.g. `esm2.yaml`.
    registry: str | None = None
    #: 🔴 Whether an `owner` was declared -- never who. The value is
    #: personal data and is not read.
    owner_present: bool = False

    @property
    def integrity_is_verifiable(self) -> bool:
        """Whether a download of this artefact can be checked."""
        return bool(self.sha256)

    @property
    def is_reachable_outside_nvidia(self) -> bool:
        """🔴 Whether anyone outside NVIDIA can fetch it at all.

        `pbss` is an `s3://` URL on NVIDIA-internal storage. Without an
        NGC coordinate, the artefact is described publicly and cannot be
        retrieved — which is a provenance fact, not a download problem.
        """
        return bool(self.ngc)

    @property
    def gaps(self) -> tuple[str, ...]:
        """What cannot be established about this resource, named."""
        found: list[str] = []
        if not self.integrity_is_verifiable:
            found.append("no_sha256")
        if not self.is_reachable_outside_nvidia:
            found.append("no_ngc_coordinate")
        if not self.description:
            found.append("no_description")
        return tuple(found)


@dataclass(frozen=True, slots=True)
class RegistryAudit:
    """What a whole set of registries declares, counted."""

    resources: tuple[Resource, ...] = ()
    registries: tuple[str, ...] = ()
    #: Files that could not be parsed, with the reason. Never silent.
    unreadable: dict[str, str] = field(default_factory=dict)
    #: The version of `bionemo-core` these registries came from, when the
    #: caller declared it. 🔴 The YAML files carry no version of their own.
    bionemo_version: str | None = None

    @property
    def total(self) -> int:
        return len(self.resources)

    @property
    def without_sha256(self) -> tuple[Resource, ...]:
        return tuple(r for r in self.resources if not r.integrity_is_verifiable)

    @property
    def unreachable_outside_nvidia(self) -> tuple[Resource, ...]:
        return tuple(r for r in self.resources if not r.is_reachable_outside_nvidia)

    @property
    def without_description(self) -> tuple[Resource, ...]:
        return tuple(r for r in self.resources if not r.description)

    def by_registry(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for resource in self.resources:
            key = resource.registry or "(unknown)"
            counts[key] = counts.get(key, 0) + 1
        return dict(sorted(counts.items()))

    def summary(self) -> str:
        """One readable paragraph, with both halves of the finding."""
        if not self.total:
            return "no resource read."
        return (
            f"{self.total} resource(s) across {len(self.registries)} registry/registries. "
            f"{len(self.without_sha256)} without a sha256 -- integrity unverifiable. "
            f"{len(self.unreachable_outside_nvidia)} with no NGC coordinate -- described "
            f"publicly and reachable only inside NVIDIA."
        )

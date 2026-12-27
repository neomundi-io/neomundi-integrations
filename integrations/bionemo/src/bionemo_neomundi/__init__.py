"""NeoMundi provenance reader for NVIDIA BioNeMo's resource registry.

Read-only, offline: it reads the `*.yaml` registries `bionemo-core`
publishes and reports, per artefact, whether its integrity can be
verified and whether anyone outside NVIDIA can fetch it at all.

    from bionemo_neomundi import audit_registries

    audit = audit_registries("bionemo/core/data/resources")
    print(audit.summary())
    print(len(audit.without_sha256), len(audit.unreachable_outside_nvidia))

🔴 Scope: documentary governance. No model is downloaded, no inference is
run, no molecule is designed or evaluated, and NeoMundi claims no
biological, chemical, therapeutic or clinical validation of anything
BioNeMo produces.

🔴 The `owner` field holds a real person's name and email. It is never
read into any model, never submitted, and it is redacted in this
repository's fixtures. Only its presence is recorded.
"""

from bionemo_neomundi.models import NGC_REGISTRIES, PBSS_SCHEME, RegistryAudit, Resource
from bionemo_neomundi.read import (
    audit_registries,
    installed_bionemo_version,
    read_registry,
)
from bionemo_neomundi.version import __version__

__all__ = [
    "NGC_REGISTRIES",
    "PBSS_SCHEME",
    "RegistryAudit",
    "Resource",
    "__version__",
    "audit_registries",
    "installed_bionemo_version",
    "read_registry",
]

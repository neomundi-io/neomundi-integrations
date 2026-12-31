"""Refuse live model qualification outside the registered OVH inference VM."""

import hashlib
from pathlib import Path

# Fingerprint of the cloud instance UUID in the private environment register.
# Replacing the VM requires reviewing this pin before resuming qualification.
_INSTANCE_PIN = "17a3fa9a46172227df7b759b8a82d0db7b358627bb80607fb4fa8e220de535de"
_INSTANCE_ID = Path("/var/lib/cloud/data/instance-id")


def require_ovh_model_host() -> None:
    try:
        instance_id = _INSTANCE_ID.read_bytes().strip().lower()
    except OSError:
        instance_id = b""
    if hashlib.sha256(instance_id).hexdigest() != _INSTANCE_PIN:
        raise SystemExit(
            "REFUSED: run live model qualification on the registered OVH inference VM. "
            "Dry runs also invoke the model. Use offline tests on workstations."
        )

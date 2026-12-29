"""Single source of the package version.

Kept in its own module so ``pyproject.toml``, ``INTEGRATION.yaml`` and the
runtime all read the same string instead of three copies drifting apart.
"""

from __future__ import annotations

__version__ = "0.1.0"

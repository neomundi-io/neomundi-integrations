"""Measure a Google ADK agent's model calls with NeoMundi.

🔴 **This package is deliberately thin.** It contains two ADK callbacks and a
one-slot mailbox -- and **nothing else**. The span processor, the ``Outcome``,
the parentage, the closed set of refusals, the deferred close and the
model-to-tool join all live in **``otel-neomundi``** and are imported, because
**none of them knows anything about Google**.

⚠ **If you find yourself re-implementing an `Outcome` here, stop**: that is the
duplication this package exists to avoid.

See ``LIMITATIONS.md`` before drawing a conclusion from anything it produces.
"""

from .callbacks import Mailbox, callbacks
from .version import __version__

__all__ = ["__version__", "Mailbox", "callbacks"]

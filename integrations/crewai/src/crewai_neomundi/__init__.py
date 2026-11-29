"""Mesurer les appels de modèle d'un agent CrewAI avec NeoMundi.

🔴 **Cette couche fait une chose que `adk-neomundi` ne fait PAS : elle émet le
span GenAI.** Mesuré le 2026-11-29 — le `TracerProvider` de l'application reçoit
**0 span** de CrewAI, donc `otel-neomundi` refuserait tout avec
`not_submitted_no_genai_span`.

⚠ **Elle reste mince sur tout le reste** : l'`Outcome`, le jeu fermé de refus,
la décision et la soumission vivent dans `otel-neomundi` et sont **importés**.

🔴 **Et elle n'affirme jamais le modèle servi** : CrewAI ne le publie pas.
`gen_ai.request.model` porte le **demandé**, et rien d'autre ne le prétend.

Lire `LIMITATIONS.md` avant de tirer une conclusion de ce qu'elle produit.
"""

from .listeners import Mailbox, listen
from .version import __version__

__all__ = ["__version__", "Mailbox", "listen"]

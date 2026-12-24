#!/usr/bin/env python3
"""Mesurer un equipage CrewAI -- **sans cle, sans socket, sans frais**.

🔴 `submit=False` : chaque controle tourne localement et **aucun socket n'est
ouvert**. Le statut rendu sera `not_submitted_local_only`, ce qui est le
resultat honnete d'une execution locale -- **pas un echec**.

⚠ Cet exemple demande un fournisseur joignable pour que l'equipage reponde.
Pointez `api_base` vers un bouchon local, ou utilisez votre propre cle.
"""

from __future__ import annotations

import os

# 🟢 La telemetrie produit de CrewAI est coupee : cet exemple ne doit rien
# envoyer chez un tiers.
# 🔴 PAS `OTEL_SDK_DISABLED` : il eteint aussi le TracerProvider de
# l'application, donc le span du listener -- chaque appel finissait en
# `not_submitted_no_genai_span`. Mesure le 2026-12-11 sur un vrai modele.
os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("CREWAI_DISABLE_TRACKING", "true")

from opentelemetry.sdk.trace import TracerProvider  # noqa: E402
from otel_neomundi import NeoMundiSpanProcessor  # noqa: E402

from crewai_neomundi import listen  # noqa: E402


def main() -> int:
    from crewai import LLM, Agent, Crew, Task

    provider = TracerProvider()
    issues = []
    processor = NeoMundiSpanProcessor(
        submit=False, tracer_provider=provider, on_outcome=issues.append
    )
    provider.add_span_processor(processor)
    mailbox = listen(processor, tracer_provider=provider)

    modele = LLM(model=os.environ.get("CREWAI_MODELE", "openai/gpt-4o-mini"))
    agent = Agent(
        role="analyste",
        goal="repondre brievement",
        backstory="un analyste sobre",
        llm=modele,
        verbose=False,
    )
    tache = Task(
        description="Donne la capitale de la Suisse en un mot.",
        expected_output="un mot",
        agent=agent,
    )
    Crew(agents=[agent], tasks=[tache], verbose=False).kickoff()
    processor.shutdown()

    print(f"interactions refusees par la boite : {mailbox.refused}")
    for issue in issues:
        print(
            f"  statut={issue.status} soumis={issue.submitted} "
            f"jetons={getattr(issue, 'token_count', None)} "
            f"source={getattr(issue, 'token_source', None)}"
        )
    if not issues:
        print("  AUCUN Outcome -- lire LIMITATIONS.md avant de conclure")
    # 🔴 Aucun Outcome est un resultat a signaler, pas un succes silencieux.
    return 0 if issues else 1


if __name__ == "__main__":
    raise SystemExit(main())

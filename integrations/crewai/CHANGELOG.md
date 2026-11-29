# Changelog

## 0.1.0 — non publiée

🔴 **`Private :: Do Not Upload` est posé, et il y reste** jusqu'à une
autorisation explicite et une campagne réelle.

**Première version.** Deux écouteurs du bus d'événements de CrewAI, une boîte à
une place, et **le span GenAI que CrewAI ne fournit pas** à l'application.

| | |
|---|---|
| mesuré le 2026-11-29 | le `TracerProvider` de l'application reçoit **0 span** de CrewAI |
| conséquence | sans span, `otel-neomundi` refuse tout : **cette couche émet le span** |
| 🔴 le modèle servi | **jamais affirmé** — CrewAI ne le publie pas |
| fermeture différée | **non demandée**, contrairement à `adk-neomundi` : le span est le nôtre |
| double instrumentation | **refusée au câblage** |

**Niveau de preuve : E1.** Vingt-quatre tests hors ligne, `crewai` **non
importé** par la suite. Aucun appel réel.

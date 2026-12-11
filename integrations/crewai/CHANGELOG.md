# Changelog

## Non publiée — 2026-12-11

### Qualified

- 🟢 **E2** : trois vrais appels de modèle (`crewai.LLM` sur un modèle Ollama
  local), 3/3 relus comme enregistrés, mesure 3.8.0, 0,09 CHF. `qualify.py`
  est la sonde.

### Fixed

- 🔴 L'exemple et le notebook coupaient la télémétrie de CrewAI par
  `OTEL_SDK_DISABLED`, qui éteint aussi le `TracerProvider` de l'application :
  aucun appel n'était mesuré. Remplacé par `CREWAI_DISABLE_TELEMETRY`, et le
  message du refus de double instrumentation ne conseille plus cette variable.

## Non publiée — 2026-11-30

### Changed

- 🔴 **Le plancher monte à `crewai>=1.15.46`, et c'est un rétrécissement de
  compatibilité, pas de l'entretien.** `1.15.46` (déposée le
  2026-11-30T10:31:07Z) résout les alias `inputTokens` / `outputTokens` d'une
  charge Bedrock que `1.15.45` laissait tomber. Le connecteur déclare donc
  désormais un total sur cette charge, là où il refusait honnêtement avant.
  Mesuré en A/B sur le même poste, même code, seule la version de l'hôte
  changeant :

  | charge | 1.15.45 | 1.15.46 |
  |---|---|---|
  | `openai` · `gemini` · `anthropic` | 40 · 18 · 8 | 40 · 18 · 8 |
  | **`bedrock`** | **`None`** | **`8`** |
  | `partielle` · `vide` | `None` · `None` | `None` · `None` |

  🟢 **Une seule cellule bouge, et l'invariant tient** : `partielle` rend
  toujours `None`. Ce que le connecteur garde — *déclarer un total seulement
  si la charge le soutient* — est inchangé ; la charge Bedrock est simplement
  devenue soutenue.

  ⚠ Le plancher monte **parce que la suite l'exige** : sous `1.15.45` le cas
  Bedrock échouerait désormais. Promettre `>=1.15.45` serait promettre une
  compatibilité que les tests ne tiennent plus.

  ⚠ Et `crewAIInc/crewAI#8197` reste **OUVERTE** : elle porte aussi sur les
  spans OTel et `flow usage_metrics`, que rien ici ne mesure. **Ne pas lire
  ceci comme « #8197 est corrigée ».**

### Fixed

- 🔴 **La CI de la bibliothèque a rougi sur les cinq plateformes dix minutes
  après la publication de `1.15.46`**, sur ce seul cas. 🟢 C'est exactement ce
  que `upstream.yml` surveille : *un hôte qui change sa surface en silence
  casse une intégration dont tous les tests passaient*. Ici, l'inverse utile —
  le test encodait un **défaut de l'hôte**, et l'hôte l'a corrigé.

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

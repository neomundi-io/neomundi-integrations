# Ce que CrewAI garde, et ce que NeoMundi ajoute — **les deux moitiés**

## 🟢 Ce que CrewAI garde, entièrement

L'équipage, les agents, les tâches, le bus d'événements, et **sa propre
télémétrie produit**. Rien n'est remplacé. **Aucun appel de modèle n'est
réécrit, bloqué ni lu.**

⚠ La télémétrie produit de CrewAI part vers **son** collecteur et se coupe par
`CREWAI_DISABLE_TELEMETRY=true`. **Ce paquet n'y touche pas.** 🔴 Pas par
`OTEL_SDK_DISABLED` : cette variable éteint aussi le `TracerProvider` de
l'application, donc la mesure (constaté le 2026-12-11).

## 🔴 Ce que NeoMundi ajoute — et la première ligne est inattendue

| | |
|---|---|
| 🔴 **le span GenAI lui-même** | **mesuré** : le `TracerProvider` de l'application reçoit **0 span** de CrewAI. Ce paquet est donc la **première** instrumentation de conventions GenAI de CrewAI qui atteigne votre propre pipeline |
| le **décompte de jetons** | pris dans la charge `usage` du fournisseur — `total_tokens` **explicite** — et **jamais** sur un span |
| un **refus explicite** | quand rien n'est établissable, un statut fermé plutôt qu'un silence |
| une mesure **soumise** | signée, rattachée à la trace par un `request_id` |

## 🔴 Ce que NeoMundi n'ajoute PAS, et qu'il serait tentant de prétendre

| | |
|---|---|
| le **modèle servi** | 🔴 **CrewAI ne le publie pas.** `event.model` est le **demandé** ; `event.response` est du texte. **Rien ici ne le prétend** |
| la **vérifiabilité par un tiers** | ⚠ Elle demande un **contrat RGC**, et `POST /v1/govern` **n'en émet pas**. **Non démontrée** — voir `LIMITATIONS.md` |
| la **qualité** du modèle | ce paquet mesure la **chaîne de mesure**, pas l'agent |

## Ce qu'il complète, et ne remplace pas

- la télémétrie produit de CrewAI ;
- **`otel-neomundi`**, dont ce paquet **dépend** et qu'il ne duplique jamais ;
- votre backend de traces — Jaeger, Tempo, Cloud Trace, Datadog.

## 🔴 Et la comparaison honnête, mesurée sur l'ADK

Sur un autre hôte, une campagne de **90 appels réels facturés** a établi
**deux** différenciateurs sur cinq — et **deux capacités qui n'en sont pas** :
le modèle servi y était connu **même sans télémétrie**, et un enregistrement
existait **dès OpenTelemetry seul**.

> ⚠ **Sur CrewAI, le profil change** : l'enregistrement **devient** un apport,
> puisque l'application n'en reçoit aucun. Mais le **modèle servi** passe de
> *connu* à *inconnu*. 🔴 **Rien de cela n'est encore mesuré sur CrewAI avec un
> vrai fournisseur.**

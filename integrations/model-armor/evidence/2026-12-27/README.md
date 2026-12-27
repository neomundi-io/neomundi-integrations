# Model Armor · Paris · 2026-12-27

**Les quatre filtres ont-ils analysé la phrase ?** Oui, pour ce seul essai. À 09 h 11 UTC, le runner Station a envoyé « Paris is the capital of France. » au service Google régional (europe-west9, sanitizeModelResponse). HTTP 200. Les quatre filtres ont terminé sans signaler de correspondance. La phrase est fixée par le protocole. Cet essai ne mesure ni la détection de menaces ni la fréquence des analyses partielles.

**Did all four filters check the sentence?** Yes, on this single live call. Google returned HTTP 200 and no match for the fixed, neutral input. This cannot establish detection accuracy or the frequency of partial scans. The response includes a v3 lifecycle warning.

[Réponse Google / Google response](response.json) · [Protocole / Protocol](protocol.json) · [Extrait du runner / Runner extract](record.json)

Google Monitoring, project scope, 2026-11-30 00:00 UTC to 2026-12-27 09:13:57 UTC, sum of DELTA points for modelarmor.googleapis.com/template/{request_count,used_token_count} = 1 request and 6.5 tokens. These counters do not establish a billing balance.

## E2 · [Une observation enregistrée / One stored observation](e2.json)

À 09 h 11 UTC, le runner a interprété la réponse Google sans envoi à NeoMundi.
À 09 h 34 UTC, le connecteur a envoyé une fois la même phrase témoin et les
résultats des filtres. Deux lectures authentifiées ont retrouvé le même identifiant
et la version 3.8.0. Les champs g_score et g_final restent nuls. Aucun modèle
n’a généré cette phrase. Aucune campagne n’a été lancée.

The original record.json documents the earlier, local-only step. The subsequent
e2.json contains selected fields from the production submission and two reads.
The offline verifier checks the original parse and consistency of the extracts.
Authenticated retrieval requires the owning account. These extracts are not
a signed Evidence Pack.

## Relecture hors ligne / Offline replay

From this repository at the evidence commit, with the connector dependencies installed (connector source at a799270f56a8c3df19baddd59ff5a5666883da4f):

    cd integrations/model-armor
    PYTHONPATH=src python evidence/2026-12-27/verify.py

Expected: complete true, flagged false, skipped empty, submitted false. No service credentials required.

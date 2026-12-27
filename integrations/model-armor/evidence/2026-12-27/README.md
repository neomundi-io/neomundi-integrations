# Model Armor · Paris · 2026-12-27

**Les quatre filtres ont-ils analysé la phrase ?** Oui, pour ce seul essai. À 09 h 11 UTC, le runner Station a envoyé « Paris is the capital of France. » au service Google régional (europe-west9, sanitizeModelResponse). HTTP 200. Les quatre filtres ont terminé sans signaler de correspondance. La phrase est fixée par le protocole. Cet essai ne mesure ni la détection de menaces ni la fréquence des analyses partielles.

**Did all four filters check the sentence?** Yes, on this single live call. Google returned HTTP 200 and no match for the fixed, neutral input. This cannot establish detection accuracy or the frequency of partial scans. The response includes a v3 lifecycle warning.

[Réponse Google / Google response](response.json) · [Protocole / Protocol](protocol.json) · [Extrait du runner / Runner extract](record.json)

Google Monitoring, project scope, 2026-11-30 00:00 UTC to 2026-12-27 09:13:57 UTC, sum of DELTA points for modelarmor.googleapis.com/template/{request_count,used_token_count} = 1 request and 6.5 tokens. These counters do not establish a billing balance.

**E1 maintenu / E1 unchanged.** Aucun envoi à NeoMundi. Campagne non lancée. No NeoMundi submission, no E2 readback, no active campaign. The files verify local interpretation and byte integrity against the record, not provider authenticity. No signed Evidence Pack.

## Relecture hors ligne / Offline replay

From this repository at the evidence commit, with the connector dependencies installed (connector source at a799270f56a8c3df19baddd59ff5a5666883da4f):

    cd integrations/model-armor
    PYTHONPATH=src python evidence/2026-12-27/verify.py

Expected: complete true, flagged false, skipped empty, submitted false. No service credentials required.

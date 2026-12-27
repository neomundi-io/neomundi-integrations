<div align="center">

[![English](https://img.shields.io/badge/EN-English-2563eb?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-6b7280?style=flat-square)](README_FR.md)

# Palo Alto AI Access Security × NeoMundi — découverte réseau du Shadow AI

**Lit le « AI Conversation Log » propre au Strata Logging Service de Palo Alto (métadonnées uniquement), classe les domaines de destination, et qualifie le résultat selon une politique configurable et selon le verdict propre de Palo Alto (Sanctioned/Unsanctioned/Tolerated) — entièrement en local, sans aucun appel à l'API NeoMundi.**

**[Ce que c'est](#ce-que-cest)** · **[Ce que ce n'est pas](#ce-que-ce-nest-pas)** · **[Décision d'architecture](docs/ARCHITECTURE_DECISION.md)** · **[Limites](LIMITATIONS.md)** · **[État honnête](#état-honnête)**

</div>

---

🔴 **Ce connecteur ne lit jamais `content` ni `content_extracted`, même si les deux existent dans le schéma réel de Palo Alto et portent du texte de prompt/réponse réel.** Les lire exigerait que le déchiffrement SSL/TLS propre à Palo Alto soit déjà activé sur leur plateforme — franchissant exactement la ligne que ce backlog ([ticket `neomundi-team` #20](https://github.com/neomundi-io/neomundi-team/issues/20)) trace pour chaque candidat : aucun déchiffrement de conversations privées. C'est un refus voulu, pas une limite technique — voir [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §1 et le test dédié qui le prouve (`tests/test_parser.py::test_never_reads_content_fields_even_when_present`).

🟢 **Ce que ce connecteur apporte, que les autres connecteurs Shadow AI de ce catalogue ne peuvent pas** : le verdict DLP propre de Palo Alto (`verdict`) et sa propre classification de gouvernance d'application (`app_classification` : Sanctioned/Unsanctioned/Tolerated) — deux étiquettes calculées par la plateforme de Palo Alto, jamais du contenu. `RiskQualifier` les confronte à la propre `AccessPolicy` de ce connecteur, signalant les désaccords entre les deux.

## Ce que c'est

Un lecteur d'un fichier de lot « AI Conversation Log » du Strata Logging Service déjà téléchargé (NDJSON, éventuellement compressé gzip). Chaque ligne est analysée (`parser.py`) en champs de métadonnées uniquement — horodatages, `user_id` (email), URL de destination de l'API, `conversation_id`, les propres `verdict`/`app_classification`/`prompt_intents`/`prompt_topics` de Palo Alto — classée selon une liste de référence versionnée de domaines IA connus (la même liste que `squid` et `cloudflare-one`), et qualifiée selon une liste d'autorisation fournie par l'appelant en un `RiskReport`.

## Ce que ce n'est pas

- **Pas un lecteur de contenu de conversation.** `content`/`content_extracted` existent dans le schéma réel ; ce paquet ne les analyse jamais, par conception — voir [LIMITATIONS.md](LIMITATIONS.md) #1.
- **Pas une mesure d'une interaction IA.** Il n'appelle jamais `neomundi.NeoMundiClient`, à aucun niveau de preuve — `govern()` exige un véritable `token_count`, que ce schéma ne rapporte pas non plus (une seconde raison, indépendante du refus de lire le contenu). Voir [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §2.
- **Pas un consommateur du Strata Logging Service.** Ce connecteur ne récupère pas les lots depuis Cortex Data Lake lui-même.
- **Pas un verdict d'autorisation.** Un domaine absent de l'`AccessPolicy` configurée est rapporté `unauthorized`-vis-à-vis-de-cette-politique, ce qui signifie « non revu », jamais « une violation » — indépendamment de ce que dit le propre `app_classification` de Palo Alto pour la même ligne, même si les deux sont comparés.
- **Pas un audit de Microsoft Defender for Cloud Apps ou Netskope.** Ceux-ci restent documentés ailleurs dans ce backlog, non construits.

## Installation

```bash
pip install palo-alto-ai-access-neomundi
```

Pour travailler depuis les sources, utilisez cette autre commande.

```bash
pip install "git+https://github.com/neomundi-io/neomundi-integrations.git@main#subdirectory=integrations/palo-alto-ai-access"
```

## Démarrage rapide

```python
from palo_alto_ai_access_neomundi import AIdomainClassifier, AccessPolicy, scan_file

classifier = AIdomainClassifier.from_default_list()
policy = AccessPolicy(allowed_domains=frozenset({"api.openai.com"}))  # votre vraie politique

result = scan_file(
    "ai_conversation_log_20261225.ndjson.gz",  # un export Strata Logging Service déjà téléchargé
    classifier=classifier,
    policy=policy,
)

for row in result.report.unauthorized:
    drapeau = " <- en désaccord avec Palo Alto" if row.disagrees_with_palo_alto else ""
    print(
        f"{row.vendor:12s} {row.domain:20s} {row.event_count:3d} évènements, "
        f"{row.distinct_users} utilisateur(s), {row.dlp_matched_count} correspondance(s) DLP{drapeau}"
    )
```

🟢 **S'exécute sans clé, sans ouvrir de connexion réseau, sur un lot
synthétique fourni** — voir
[examples/01_scan_sample_log.py](examples/01_scan_sample_log.py) et
[notebooks/quickstart.ipynb](notebooks/quickstart.ipynb).

## Refus

| Situation | Ce qu'il se passe |
|---|---|
| Une ligne porte `content`/`content_extracted` | Jamais lu, jamais restitué nulle part — pas un filtre appliqué en sortie, un champ que ce module n'analyse jamais du tout |
| Une ligne n'est pas du JSON valide, ou lui manque `time_generated`/`action.value` | Collectée dans `ScanResult.unparseable`, ignorée |
| Un domaine de destination ne correspond à aucune entrée de la liste de référence | Ni un évènement, ni une erreur |
| Une ligne ne peut pas être soumise à l'API de mesure NeoMundi | `govern()` exige un véritable `token_count` que ce schéma ne rapporte jamais — aucune soumission n'est jamais tentée |

## Ce que cela coûte

**Rien pour exécuter ce connecteur lui-même.** Obtenir l'export AI
Conversation Log exige un abonnement Strata Logging Service plus une
licence AI Access Security (ou un ensemble équivalent) — non vérifié
indépendamment contre la documentation de tarification de Palo Alto.
Aucun compte Palo Alto n'a été créé et aucun frais n'a été payé pour
construire ou tester ce connecteur.

## État honnête

| | |
|---|---|
| Suite de tests hors ligne | 42 tests, verte, sans clé, aucune connexion réseau ouverte |
| Exécution réelle contre un tenant Palo Alto réel | Aucune à ce jour — exigerait de chiffrer la pile de licences d'abord |
| Niveau de preuve | **E1** |
| Maturité | experimental |

Lire [LIMITATIONS.md](LIMITATIONS.md) avant de tirer une conclusion.

## Licence

Apache-2.0. Voir [../../LICENSE](../../LICENSE).

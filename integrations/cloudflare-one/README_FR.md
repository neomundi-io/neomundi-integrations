<div align="center">

[![English](https://img.shields.io/badge/EN-English-2563eb?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-6b7280?style=flat-square)](README_FR.md)

# Cloudflare One × NeoMundi — découverte réseau du Shadow AI

**Lit les jeux de données Logpush `gateway_http`/`gateway_network` de Cloudflare Gateway, classe les domaines de destination selon une liste versionnée de domaines IA connus, et qualifie le résultat vis-à-vis d'une politique d'accès configurable — entièrement en local, sans aucun appel à l'API NeoMundi.**

**[Ce que c'est](#ce-que-cest)** · **[Ce que ce n'est pas](#ce-que-ce-nest-pas)** · **[Décision d'architecture](docs/ARCHITECTURE_DECISION.md)** · **[Limites](LIMITATIONS.md)** · **[État honnête](#état-honnête)**

</div>

---

🟢 **Attribution utilisateur réelle par enregistrement, contrairement au connecteur `squid` de ce catalogue.** Les deux jeux de données Logpush que ce connecteur lit portent `Email`/`UserID`/`DeviceID` sur chaque enregistrement, via l'inscription WARP + fournisseur d'identité propre à Cloudflare — confirmé en lisant directement la documentation de référence des champs de Cloudflare, jamais supposé. Ceci est le deuxième connecteur du [ticket `neomundi-team` #20](https://github.com/neomundi-io/neomundi-team/issues/20) (« Shadow AI — 5 pistes d'intégration de sécurité »), construit après l'avoir audité comme le candidat GTM le plus solide entre les deux étudiés (Microsoft Defender for Cloud Apps et Cloudflare One) — voir [neomundi-technical-architecture#475](https://github.com/neomundi-io/neomundi-technical-architecture/pull/475).

## Ce que c'est

Un lecteur en lecture seule d'un fichier de lot Cloudflare Logpush déjà téléchargé (NDJSON, éventuellement compressé gzip) pour l'un des deux jeux de données `gateway_http` ou `gateway_network` — une tâche Logpush est configurée pour un seul jeu de données, donc l'appelant le nomme, jamais deviné. Chaque ligne est analysée (`parser.py`), son domaine de destination extrait (`HTTPHost`/`URL` pour les enregistrements HTTP, `SNI`/`ResolvedFQDN` pour les enregistrements réseau — jamais un chemin ni un contenu), classé selon une liste de référence versionnée de domaines IA connus (`AIdomainClassifier`, la même liste que celle utilisée par le connecteur `squid` de ce catalogue), et qualifié selon une liste d'autorisation fournie par l'appelant (`RiskQualifier`/`AccessPolicy`) en un `RiskReport`.

## Ce que ce n'est pas

- **Pas une mesure d'une interaction IA.** Il n'appelle jamais
  `neomundi.NeoMundiClient`, à aucun niveau de preuve — `govern()` exige
  un véritable `token_count`, qu'aucun des deux jeux de données Logpush
  ne porte, et il n'existe aucune route de traçage sans facturation. Voir
  [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) et
  [LIMITATIONS.md](LIMITATIONS.md) #1.
- **Pas un consommateur Logpush.** Ce connecteur ne récupère pas les
  lots depuis R2/S3/Splunk/etc. lui-même — il lit un fichier déjà
  téléchargé par la configuration de livraison Logpush de l'appelant.
- **Pas un signal de volume en octets.** Ni `gateway_http` ni
  `gateway_network` ne portent, dans leur schéma documenté, de champ de
  volume total en octets pour une requête/session — voir
  [LIMITATIONS.md](LIMITATIONS.md) #2. C'est un constat réel, pas un
  oubli.
- **Pas un verdict d'autorisation.** Un domaine absent de l'`AccessPolicy`
  configurée est rapporté `unauthorized`-vis-à-vis-de-cette-politique, ce
  qui signifie « non revu », jamais « une violation ».
- **Pas un audit de Microsoft Defender for Cloud Apps, Netskope ou Palo
  Alto AI Access Security.** Ceux-ci restent hors du périmètre de ce
  connecteur.

## Installation

Niveau de preuve **E1** — voir [État honnête](#état-honnête).

```bash
pip install cloudflare-one-neomundi
```

Pour travailler depuis les sources, utilisez cette autre commande.

```bash
pip install "git+https://github.com/neomundi-io/neomundi-integrations.git@main#subdirectory=integrations/cloudflare-one"
```

## Démarrage rapide

```python
from cloudflare_one_neomundi import AIdomainClassifier, AccessPolicy, scan_file
from cloudflare_one_neomundi.dedup_store import FileDedupStore

classifier = AIdomainClassifier.from_default_list()
policy = AccessPolicy(allowed_domains=frozenset({"api.openai.com"}))  # votre vraie politique

result = scan_file(
    "gateway_http_20261225T0900Z.log.gz",  # un lot Logpush déjà téléchargé
    dataset="http",
    classifier=classifier,
    policy=policy,
    dedup_store=FileDedupStore("cloudflare_one_neomundi_dedup.json"),  # survit à un redémarrage
)

for row in result.report.unauthorized:
    print(
        f"{row.vendor:24s} {row.domain:35s} {row.event_count:4d} évènements, "
        f"{row.distinct_users} utilisateur(s), {row.distinct_devices} appareil(s)"
    )
```

🟢 **S'exécute sans clé, sans ouvrir de connexion réseau, sur des lots
synthétiques fournis** — voir
[examples/01_scan_sample_logs.py](examples/01_scan_sample_logs.py), et
[notebooks/quickstart.ipynb](notebooks/quickstart.ipynb) pour le même
parcours, reproductible de bout en bout.

## Refus

| Situation | Ce qu'il se passe |
|---|---|
| Un fichier de lot n'existe pas au chemin donné | `FileNotFoundError`, levée immédiatement — jamais un résultat vide silencieux |
| Une ligne n'est pas du JSON valide, ou lui manque `Datetime`/`Action`/`HTTPMethod` | Collectée dans `ScanResult.unparseable`, ignorée — ne plante jamais l'appelant |
| Le même `RequestID`/`SessionID` est vu deux fois (un lot redélivré) | Ignoré, comptabilisé dans `ScanResult.duplicates_skipped` — jamais compté deux fois dans le rapport de risque |
| Un domaine de destination ne correspond à aucune entrée de la liste de référence | Ni un évènement, ni une erreur — la liste de référence est déclarée comme la meilleure effort possible |
| Toute étape qui exigerait de lire un contenu au-delà du domaine de destination | Jamais tentée — le domaine est le plafond, par construction |

## Ce que cela coûte

**Rien pour exécuter ce connecteur lui-même** — il n'ouvre jamais de
connexion réseau et n'appelle jamais l'API NeoMundi. **Obtenir les
fichiers de lot Logpush au départ peut ne pas être gratuit** : la plupart
des jeux de données Zero Trust pour Logpush exigent un plan Cloudflare
Zero Trust payant (confirmé depuis la documentation Cloudflare
elle-même ; le seuil de palier exact n'a pas été vérifié
indépendamment — voir
[docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md)). Aucun
compte Cloudflare n'a été créé et aucun frais n'a été payé pour
construire ou tester ce connecteur — seuls des lots synthétiques,
fabriqués localement, ont été utilisés.

## État honnête

| | |
|---|---|
| Suite de tests hors ligne | 55 tests, verte, sans clé, aucune connexion réseau ouverte (vérifié directement, voir `tests/test_pipeline.py`) |
| Exécution réelle contre un compte Cloudflare One réel | Aucune à ce jour — exigerait de chiffrer le palier Zero Trust d'abord, selon la règle « chiffrer avant toute qualification payante » du ticket `neomundi-team#20` |
| Niveau de preuve | **E1** |
| Maturité | experimental |

Lire [LIMITATIONS.md](LIMITATIONS.md) avant de tirer une conclusion de ce
que produit ce connecteur.

## Licence

Apache-2.0. Voir [../../LICENSE](../../LICENSE).

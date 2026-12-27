<div align="center">

[![English](https://img.shields.io/badge/EN-English-2563eb?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-6b7280?style=flat-square)](README_FR.md)

# Microsoft Defender for Cloud Apps × NeoMundi — découverte du Shadow AI

**Lit le rapport agrégé propre à Cloud App Discovery de Microsoft (métadonnées uniquement), classe les domaines de chaque application découverte, et qualifie le résultat selon une politique configurable et selon le marqueur `"Sanctioned"` propre de Microsoft — entièrement en local, sans aucun appel à l'API NeoMundi.**

**[Ce que c'est](#ce-que-cest)** · **[Ce que ce n'est pas](#ce-que-ce-nest-pas)** · **[Décision d'architecture](docs/ARCHITECTURE_DECISION.md)** · **[Limites](LIMITATIONS.md)** · **[État honnête](#état-honnête)**

</div>

---

🔴 **La donnée de ce connecteur est structurellement différente des trois autres connecteurs Shadow AI de ce catalogue (`squid`, `cloudflare-one`, `palo-alto-ai-access`).** Ceux-ci lisent un journal par évènement. L'appel `aggregatedAppsDetails` de Defender for Cloud Apps renvoie au contraire **une ligne par application découverte, déjà agrégée par Microsoft sur toute une période de reporting** (`P7D`/`P30D`/`P90D`) — il n'y a aucun horodatage par évènement à lire, et `user_count` est un **compte** d'utilisateurs distincts vus par Microsoft, jamais un ensemble d'identités. Voir [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §1.

🟢 **Ce que ce connecteur apporte, que les autres connecteurs Shadow AI de ce catalogue ne peuvent pas** : un volume d'octets réel (`upload_bytes`/`download_bytes`) et un score de risque, tous deux calculés par la plateforme propre de Microsoft — ni `cloudflare-one` ni `palo-alto-ai-access` n'ont de champ de comptage d'octets dans leur schéma réel (voir leurs propres LIMITATIONS.md). `RiskQualifier` les restitue par fournisseur, confrontés au marqueur `"Sanctioned"` propre de Microsoft.

## Ce que c'est

Un lecteur d'une réponse Microsoft Graph `aggregatedAppsDetails` (ou d'un fichier JSON exporté équivalent) — la fonctionnalité Cloud App Discovery propre de Microsoft, alimentée par un export de journal réseau (pare-feu/proxy) déjà configuré par le tenant de l'appelant. Chaque application découverte (`parser.py`) est analysée en champs de métadonnées uniquement — `riskScore`, `transactionCount`, `ipAddressCount`, `userCount`, `lastSeenDateTime`, `domains`, `category`, `tags`, et (si présents) `uploadNetworkTrafficInBytes`/`downloadNetworkTrafficInBytes` — classée selon la même liste de référence versionnée de domaines IA connus que `squid`/`cloudflare-one`/`palo-alto-ai-access`, et qualifiée selon une liste d'autorisation fournie par l'appelant en un `RiskReport`, regroupé par fournisseur.

## Ce que ce n'est pas

- **Pas un journal par évènement.** Chaque ligne est une agrégation propre de Microsoft sur toute une fenêtre de reporting — il n'y a ici aucun enregistrement au niveau d'une connexion réseau. Voir [LIMITATIONS.md](LIMITATIONS.md) #1.
- **Pas une source d'identité utilisateur réelle.** `userCount` est un compte ; ce paquet ne prétend jamais savoir qui a utilisé une application. Voir [LIMITATIONS.md](LIMITATIONS.md) #2.
- **Pas une mesure d'une interaction IA.** Il n'appelle jamais `neomundi.NeoMundiClient`, à aucun niveau de preuve — `govern()` exige un véritable `token_count`, que ce schéma ne rapporte nulle part. Voir [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §2.
- **Pas un client de l'API Microsoft Graph.** Ce connecteur n'appelle jamais Microsoft Graph lui-même — il lit un document JSON déjà récupéré par l'outillage propre de l'appelant.
- **Pas un verdict d'autorisation.** Un fournisseur absent de l'`AccessPolicy` configurée est rapporté `unauthorized`-vis-à-vis-de-cette-politique, ce qui signifie « non revu », jamais « une violation » — indépendamment de ce que dit le propre `tags` de Microsoft pour le même fournisseur, même si les deux sont comparés.
- **Pas une énumération complète des valeurs de `tags` de Defender for Cloud Apps.** Seule la valeur littérale `"Sanctioned"` est confirmée face à l'exemple de référence propre de Microsoft dans cette session — voir [LIMITATIONS.md](LIMITATIONS.md) #3.

## Installation

```bash
pip install defender-cloud-apps-neomundi
```

Pour travailler depuis les sources, utilisez cette autre commande.

```bash
pip install "git+https://github.com/neomundi-io/neomundi-integrations.git@main#subdirectory=integrations/defender-cloud-apps"
```

## Démarrage rapide

```python
from defender_cloud_apps_neomundi import AIdomainClassifier, AccessPolicy, scan_file

classifier = AIdomainClassifier.from_default_list()
policy = AccessPolicy(allowed_domains=frozenset({"api.openai.com"}))  # votre vraie politique

result = scan_file(
    "aggregated_apps_details_p30d.json",  # une réponse Graph aggregatedAppsDetails sauvegardée
    classifier=classifier,
    policy=policy,
)

for row in result.report.unauthorized:
    drapeau = " <- en désaccord avec Defender" if row.disagrees_with_defender else ""
    print(
        f"{row.vendor:12s} {row.app_count:3d} appli(s), {row.transaction_count} transaction(s), "
        f"{row.user_count_sum} compte-utilisateurs(somme), risque {row.max_risk_score}{drapeau}"
    )
```

🟢 **S'exécute sans clé, sans ouvrir de connexion réseau, sur un rapport
synthétique fourni** — voir
[examples/01_scan_sample_report.py](examples/01_scan_sample_report.py) et
[notebooks/quickstart.ipynb](notebooks/quickstart.ipynb).

## Refus

| Situation | Ce qu'il se passe |
|---|---|
| Une ligne manque un champ requis (`id`, `displayName`, `riskScore`, …) | Collectée dans `ScanResult.unparseable`, ignorée |
| Aucun domaine d'une application découverte ne correspond à la liste de référence | Ni une application, ni une erreur |
| `uploadNetworkTrafficInBytes`/`downloadNetworkTrafficInBytes` est absent | `None`, jamais `0` — ce connecteur n'invente jamais un volume que Microsoft n'a pas rapporté |
| Un fournisseur ne peut pas être soumis à l'API de mesure NeoMundi | `govern()` exige un véritable `token_count` que ce schéma ne rapporte jamais — aucune soumission n'est jamais tentée |

## Ce que cela coûte

**Rien pour exécuter ce connecteur lui-même.** Obtenir l'export
`aggregatedAppsDetails` exige une licence Microsoft Defender for Cloud
Apps plus la permission Graph `CloudApp-Discovery.Read.All` — non
vérifié indépendamment contre la documentation de tarification de
Microsoft. Aucun tenant Microsoft n'a été créé et aucun frais n'a été
payé pour construire ou tester ce connecteur.

## État honnête

| | |
|---|---|
| Suite de tests hors ligne | verte, sans clé, aucune connexion réseau ouverte |
| Exécution réelle contre un tenant Microsoft réel | Aucune à ce jour — exigerait de provisionner la pile de licences d'abord |
| Niveau de preuve | **E1** |
| Maturité | experimental |

Lire [LIMITATIONS.md](LIMITATIONS.md) avant de tirer une conclusion.

## Licence

Apache-2.0. Voir [../../LICENSE](../../LICENSE).

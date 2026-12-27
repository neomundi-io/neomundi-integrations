<div align="center">

[![English](https://img.shields.io/badge/EN-English-2563eb?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-6b7280?style=flat-square)](README_FR.md)

# Netskope × NeoMundi — découverte réseau du Shadow AI

**Lit les évènements de visibilité applicative propres à l'API REST v2 générale de Netskope (métadonnées uniquement), classe les domaines de destination, et qualifie le résultat selon une politique configurable — entièrement en local, sans aucun appel à l'API NeoMundi.**

**[Ce que c'est](#ce-que-cest)** · **[Ce que ce n'est pas](#ce-que-ce-nest-pas)** · **[Décision d'architecture](docs/ARCHITECTURE_DECISION.md)** · **[Limites](LIMITATIONS.md)** · **[État honnête](#état-honnête)**

</div>

---

🔴 **Ce connecteur cible délibérément le schéma général de visibilité applicative de Netskope, pas sa propre fonctionnalité de classification spécifique à l'IA.** Netskope commercialise aussi une surface dédiée AI-API Security / SkopeAI ; sa structure de champs n'a pas été confirmée indépendamment face à une source primaire dans cette session, donc ce connecteur classe le trafic général selon la même liste de référence `ai_domains.yaml` que les autres connecteurs de ce catalogue, plutôt que de construire sur un schéma non confirmé. Voir [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §1.

🟢 **Ce que ce connecteur apporte, que `cloudflare-one` et `palo-alto-ai-access` ne peuvent pas** : un volume d'octets réel (`numbytes`/`client_bytes`/`server_bytes`) — le même avantage que `defender-cloud-apps`, mais au niveau de chaque évènement plutôt qu'en agrégat de toute une période.

## Ce que c'est

Un lecteur d'un export d'évènements Netskope déjà aplati (NDJSON, éventuellement compressé gzip) — un objet JSON par ligne, déjà extrait de la réponse paginée propre de l'API de Netskope par l'outillage de l'appelant. Chaque ligne est analysée (`parser.py`) en champs de métadonnées uniquement — `timestamp`, `user`, `device`, `app`, `domain`/`url`, `numbytes`/`client_bytes`/`server_bytes`, `appcategory`, `ccl`, `action`, `activity` — classée selon la même liste de référence versionnée de domaines IA connus que `squid`/`cloudflare-one`/`palo-alto-ai-access`/`defender-cloud-apps`, et qualifiée selon une liste d'autorisation fournie par l'appelant en un `RiskReport`.

## Ce que ce n'est pas

- **Pas un lecteur de la fonctionnalité de classification IA propre de Netskope.** Voir la note 🔴 ci-dessus et [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §1.
- **Pas une mesure d'une interaction IA.** Il n'appelle jamais `neomundi.NeoMundiClient`, à aucun niveau de preuve — `govern()` exige un véritable `token_count`, que ce schéma ne rapporte pas. Voir [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §2.
- **Pas un client de l'API REST de Netskope.** Ce connecteur n'appelle jamais l'API de Netskope lui-même, et ne définit ni ne suppose son enveloppe de pagination — il lit un objet JSON déjà aplati par ligne. Voir [LIMITATIONS.md](LIMITATIONS.md) #1.
- **Pas un interprète du `ccl` propre de Netskope ("Cloud Confidence Level").** Restitué comme champ brut, jamais confronté à la propre politique de ce connecteur. Voir [LIMITATIONS.md](LIMITATIONS.md) #2.
- **Pas un verdict d'autorisation.** Un domaine absent de l'`AccessPolicy` configurée est rapporté `unauthorized`-vis-à-vis-de-cette-politique, ce qui signifie « non revu », jamais « une violation ».

## Installation

```bash
pip install netskope-neomundi
```

Pour travailler depuis les sources, utilisez cette autre commande.

```bash
pip install "git+https://github.com/neomundi-io/neomundi-integrations.git@main#subdirectory=integrations/netskope"
```

## Démarrage rapide

```python
from netskope_neomundi import AIdomainClassifier, AccessPolicy, scan_file

classifier = AIdomainClassifier.from_default_list()
policy = AccessPolicy(allowed_domains=frozenset({"api.openai.com"}))  # votre vraie politique

result = scan_file(
    "netskope_events_20261225.ndjson.gz",  # un export aplati de l'API d'évènements de Netskope
    classifier=classifier,
    policy=policy,
)

for row in result.report.unauthorized:
    print(
        f"{row.vendor:12s} {row.domain:20s} {row.event_count:3d} évènements, "
        f"{row.distinct_users} utilisateur(s), {row.total_bytes} octets"
    )
```

🟢 **S'exécute sans clé, sans ouvrir de connexion réseau, sur un journal
synthétique fourni** — voir
[examples/01_scan_sample_log.py](examples/01_scan_sample_log.py) et
[notebooks/quickstart.ipynb](notebooks/quickstart.ipynb).

## Refus

| Situation | Ce qu'il se passe |
|---|---|
| Une ligne n'est pas du JSON valide, ou lui manque `timestamp` | Collectée dans `ScanResult.unparseable`, ignorée |
| Un domaine de destination ne correspond à aucune entrée de la liste de référence | Ni un évènement, ni une erreur |
| `numbytes`/`client_bytes`/`server_bytes` est absent | `None`, jamais `0` — ce connecteur n'invente jamais un volume que Netskope n'a pas rapporté |
| Un fournisseur ne peut pas être soumis à l'API de mesure NeoMundi | `govern()` exige un véritable `token_count` que ce schéma ne rapporte jamais |

## Ce que cela coûte

**Rien pour exécuter ce connecteur lui-même.** Obtenir l'export
d'évènements exige un tenant Netskope avec l'API REST v2
Events/Alerts activée — non vérifié indépendamment contre la
documentation de tarification de Netskope. Aucun compte Netskope n'a
été créé et aucun frais n'a été payé pour construire ou tester ce
connecteur.

## État honnête

| | |
|---|---|
| Suite de tests hors ligne | verte, sans clé, aucune connexion réseau ouverte |
| Exécution réelle contre un tenant Netskope réel | Aucune à ce jour |
| Niveau de preuve | **E1** |
| Maturité | experimental |

Lire [LIMITATIONS.md](LIMITATIONS.md) avant de tirer une conclusion.

## Licence

Apache-2.0. Voir [../../LICENSE](../../LICENSE).

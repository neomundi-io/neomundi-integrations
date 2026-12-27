<div align="center">

[![English](https://img.shields.io/badge/EN-English-2563eb?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-6b7280?style=flat-square)](README_FR.md)

# Squid × NeoMundi — découverte réseau du Shadow AI

**Lit le `access.log` de Squid, classe les domaines de destination selon une liste versionnée de domaines IA connus, et qualifie le résultat vis-à-vis d'une politique d'accès configurable — entièrement en local, sans aucun appel à l'API NeoMundi.**

**[Ce que c'est](#ce-que-cest)** · **[Ce que ce n'est pas](#ce-que-ce-nest-pas)** · **[Décision d'architecture](docs/ARCHITECTURE_DECISION.md)** · **[Limites](LIMITATIONS.md)** · **[État honnête](#état-honnête)**

</div>

---

🔴 **Ce connecteur ne voit jamais de contenu.** Squid, exécuté sans
`ssl_bump` (jamais supposé activé ici — voir
[docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md)), n'expose
jamais que le *domaine* de destination d'une connexion HTTPS, jamais un
chemin, un en-tête ou un corps. Tout ce que produit ce paquet est un
signal réseau de **découverte et de qualification de risque**, jamais une
affirmation sur ce qui a été dit à un fournisseur d'IA. Ceci est l'étape 2
du [ticket `neomundi-team` #20](https://github.com/neomundi-io/neomundi-team/issues/20)
(« Shadow AI — 5 pistes d'intégration de sécurité ») : Squid, audité et
construit ; les quatre autres candidats restent « à étudier » et ne sont
pas construits ici.

## Ce que c'est

Un lecteur externe, en lecture seule, du `access.log` de Squid
(`AccessLogTailer`), qui analyse son format natif (dix champs : horodatage,
temps écoulé, adresse client, résultat/statut, octets, méthode, URL,
identité, hiérarchie, type de contenu — voir
[docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §2 pour la
citation exacte), extrait uniquement le domaine de destination
(`parser.extract_domain`), le classe selon une liste de référence
versionnée de domaines IA connus (`AIdomainClassifier`, adossée à
[`src/squid_neomundi/data/ai_domains.yaml`](src/squid_neomundi/data/ai_domains.yaml)),
et qualifie le résultat selon une liste d'autorisation fournie par
l'appelant (`RiskQualifier` / `AccessPolicy`) en un `RiskReport` séparé en
synthèses par fournisseur `authorized` / `unauthorized`.

## Ce que ce n'est pas

- **Pas une mesure d'une interaction IA.** Il n'appelle jamais
  `neomundi.NeoMundiClient`, à aucun niveau de preuve — `govern()` exige un
  véritable `token_count`, que le journal d'accès de Squid ne porte
  structurellement jamais, et il n'existe aucune route de traçage sans
  facturation. Voir
  [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §3 et
  [LIMITATIONS.md](LIMITATIONS.md) #1.
- **Pas une modification de Squid.** Aucune configuration ni aucun code
  de Squid n'est touché ; ceci est un lecteur externe, en lecture seule,
  d'un seul fichier journal.
- **Pas un inspecteur de contenu.** Aucune interception TLS, aucun
  `ssl_bump`, aucun déchiffrement d'aucune sorte — voir le non-négociable
  du ticket #20.
- **Pas un verdict d'autorisation.** Un domaine absent de l'`AccessPolicy`
  configurée est rapporté `unauthorized`-vis-à-vis-de-cette-politique, ce
  qui signifie « non revu », jamais « une violation » — voir
  [LIMITATIONS.md](LIMITATIONS.md) #3.
- **Pas un audit de Microsoft Defender for Cloud Apps, Cloudflare One,
  Netskope ou Palo Alto AI Access Security.** Ceux-ci restent « à
  étudier » selon le ticket #20 ; rien ici ne construit ni n'affirme quoi
  que ce soit à leur sujet.

## Installation

Niveau de preuve **E1** — voir [État honnête](#état-honnête).

```bash
pip install squid-neomundi
```

Pour travailler depuis les sources, utilisez cette autre commande.

```bash
pip install "git+https://github.com/neomundi-io/neomundi-integrations.git@main#subdirectory=integrations/squid"
```

## Démarrage rapide

```python
from squid_neomundi import AIdomainClassifier, AccessPolicy, scan_once
from squid_neomundi.cursor_store import FileCursorStore

classifier = AIdomainClassifier.from_default_list()
policy = AccessPolicy(allowed_domains=frozenset({"api.openai.com"}))  # votre vraie politique

result = scan_once(
    "/var/log/squid/access.log",
    classifier=classifier,
    policy=policy,
    cursor_store=FileCursorStore("squid_neomundi_cursor.json"),  # survit à un redémarrage
)

for row in result.report.unauthorized:
    print(
        f"{row.vendor:24s} {row.domain:35s} {row.event_count:4d} évènements, "
        f"{row.distinct_clients} client(s), vu pour la première fois {row.first_seen}"
    )
```

🟢 **S'exécute sans clé, sans ouvrir de connexion réseau, sur un journal
synthétique fourni** — voir
[examples/01_scan_sample_log.py](examples/01_scan_sample_log.py), et
[notebooks/quickstart.ipynb](notebooks/quickstart.ipynb) pour le même
parcours, reproductible de bout en bout.

## Refus

| Situation | Ce qu'il se passe |
|---|---|
| `access.log` n'existe pas au chemin donné | `FileNotFoundError`, levée immédiatement — jamais un résultat vide silencieux |
| Une ligne de journal ne correspond pas au format natif de Squid | Collectée dans `TailResult.unparseable`, ignorée — ne plante jamais l'appelant, ne la lit jamais à tort comme autre chose |
| Le fichier journal a été pivoté (identité changée, ou désormais plus court que le curseur stocké) | Détecté (`TailResult.rotation_detected`) ; la lecture reprend depuis le début du nouveau fichier plutôt que de rejouer un décalage périmé sur des octets sans rapport |
| Un domaine de destination ne correspond à aucune entrée de la liste de référence | Ni un évènement, ni une erreur — la liste de référence est déclarée comme la meilleure effort possible, voir [LIMITATIONS.md](LIMITATIONS.md) #2 |
| Toute étape qui exigerait de déchiffrer le contenu TLS pour classer plus précisément (par exemple par chemin) | Jamais tentée — le domaine est le plafond, par construction, jamais contourné |

## Ce que cela coûte

**Rien.** Ce connecteur n'ouvre jamais de connexion réseau et n'appelle
jamais l'API NeoMundi — voir
[docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §3. Il n'y
a aucune politique d'échantillonnage à configurer puisqu'il n'y a aucun
appel facturé à échantillonner.

## État honnête

| | |
|---|---|
| Suite de tests hors ligne | 54 tests, verts, sans clé, aucune connexion réseau ouverte (vérifié directement, voir `tests/test_pipeline.py`) |
| Exécution réelle contre une instance Squid réelle | Aucune à ce jour — non atteignable avec cette conception, voir [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §3 |
| Niveau de preuve | **E1** |
| Maturité | experimental |

Lire [LIMITATIONS.md](LIMITATIONS.md) avant de tirer une conclusion de ce
que produit ce connecteur.

## Licence

Apache-2.0. Voir [../../LICENSE](../../LICENSE).

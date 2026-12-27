<div align="center">

[![English](https://img.shields.io/badge/EN-English-2563eb?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-6b7280?style=flat-square)](README_FR.md)

# OpenGateLLM × NeoMundi

**Connecteur expérimental · qualification E2 sur une instance auto-hébergée.** [Dépôt du connecteur](https://github.com/neomundi-io/neomundi-opengatellm-connector) · [Quatre cas d’usage et résultats](https://github.com/neomundi-io/neomundi-use-cases/blob/main/evidence/opengatellm/README_FR.md)

Le connecteur lit la table d’usage en lecture seule. Des essais de contenu distincts ont permis de comparer les réponses sur le RSA, France Travail, les impôts et la santé. Sur un cas France Travail, l’ajout d’un document de référence a rendu dix affirmations relevées par l’évaluateur vérifiables par un relecteur.

**Un connecteur externe et non intrusif qui transforme la table `usage`
d'OpenGateLLM en mesures comportementales signées et vérifiables
indépendamment — aucune modification du cœur d'OpenGateLLM.**

**[Ce que c'est](#ce-que-c-est)** · **[Ce que ce n'est pas](#ce-que-ce-n-est-pas)** · **[Décision d'architecture](docs/ARCHITECTURE_DECISION.md)** · **[Limites](LIMITATIONS.md)** · **[Matrice d'expérimentation](docs/EXPERIMENTATION_MATRIX.md)** · **[État](#état-honnête)**

</div>

---

🔴 **Aucun engagement de la DINUM, aucune affirmation sur l'instance
institutionnelle Albert API.** Ce connecteur cible
[OpenGateLLM](https://github.com/etalab-ia/OpenGateLLM), le moteur open
source que la DINUM (l'agence numérique de l'État) publie — c'est un fait
public sur le dépôt d'OpenGateLLM lui-même, pas une affirmation de
partenariat. Tout ici, y compris les résultats d'expérimentation liés
plus bas, est construit et qualifié contre une **instance OpenGateLLM
auto-hébergée de test**, avec des **données strictement synthétiques**.
La DINUM n'a engagé aucune collaboration avec NeoMundi sur ce travail ;
rien ici ne doit être lu comme une preuve du contraire.

## Ce que c'est

Un connecteur qui observe les interactions LLM **après** leur exécution
par OpenGateLLM, en lisant la table Postgres durable `usage` d'OpenGateLLM
(une ligne par requête terminée : `request_id`, `router_name`,
`provider_model_name`, `latency`, `ttft`, comptages de jetons, `cost`,
`kwh`, `kgco2eq`) via un rôle de base de données en lecture seule, et en
soumettant chaque nouvelle ligne comme une mesure NeoMundi signée. Il pilote
le contrat de mesure `neomundi` (l'interface JSON RGC déjà partagée par les
produits NeoMundi) et n'en réimplémente rien. Voir
[docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) pour les
raisons de ce choix face aux alternatives d'OpenGateLLM (`/metrics`
Prometheus, agrégé uniquement ; `GET /v1/usage`, REST, agrégé par jour).

## Ce que ce n'est pas

- **Pas une modification d'OpenGateLLM.** Aucun fichier d'OpenGateLLM n'est
  modifié. Le connecteur est un client externe, en lecture seule, d'une
  seule table.
- **Pas un évaluateur.** Il transporte des mesures, il ne les interprète pas.
- **Pas un traceur.** Il n'existe aucune voie « trace seule » : clore une
  mesure est une observation facturée.
- **Pas un vérificateur de vérité.** NeoMundi vérifie l'intégrité et
  l'authenticité, pas si une réponse était correcte — et OpenGateLLM ne
  stocke jamais le texte des prompts ou des réponses nulle part dans sa
  propre pile, donc toute affirmation au niveau du contenu est hors de
  portée de ce connecteur par construction, pas par omission.
- **Pas la preuve d'un pilote Albert API.** La DINUM n'est pas présentée
  comme partenaire ; l'instance institutionnelle Albert API n'est jamais
  ciblée.

## Installation

Niveau de preuve **E2** — voir [État honnête](#état-honnête).

```bash
pip install opengatellm-neomundi
```

Pour travailler depuis les sources, utilisez cette autre commande.

```bash
pip install "git+https://github.com/neomundi-io/neomundi-integrations.git@main#subdirectory=integrations/opengatellm"
```

## Démarrage rapide

```python
from opengatellm_neomundi import UsageTablePoller, MeasurementSink
from opengatellm_neomundi.cursor_store import FileCursorStore

poller = UsageTablePoller(
    dsn="postgresql://ro_user:***@host:5432/postgres",  # nom de base par défaut d'OpenGateLLM
    sink=MeasurementSink(base_url="https://api.neomundi.io", api_key=...),
    cursor_store=FileCursorStore("poller_cursor.json"),  # survit à un redémarrage
)
poller.run_once()
```

🟢 **Exécuté contre une instance réelle auto-hébergée, 2026-12-24** — voir
[evidence/e2_qualification_20261224T140600Z.json](evidence/e2_qualification_20261224T140600Z.json)
et [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §9-§12.
5 requêtes synthétiques mesurées et soumises réellement ; cinq défauts
réels trouvés et corrigés par l'exécution — voir [CHANGELOG.md](CHANGELOG.md).

## État honnête

| | |
|---|---|
| Suite de tests hors ligne | 19 tests, verts sur les 6 déclinaisons de la matrice CI (Linux/macOS/Windows × Python 3.12/3.13), 2026-12-24 |
| Exécution réelle | **5 observations réelles**, soumises via le compte de service-vérification NeoMundi, 2026-12-24 — voir [evidence/e2_qualification_20261224T140600Z.json](evidence/e2_qualification_20261224T140600Z.json) |
| Relecture indépendante | **Établie** — `GET /v1/govern/{request_id}` (non documenté dans le SDK) a relu indépendamment les 5 observations réelles |
| Qualification approfondie | Tests réels de charge concurrente, d'interruption/reprise, d'application de la lecture seule et de résilience — voir [docs/QUALIFICATION_PLAN.md](docs/QUALIFICATION_PLAN.md) |
| Expérimentation (plus-value) | Un harnais séparé, sensible au contenu, a trouvé de vraies erreurs factuelles citables sur **quatre** domaines administratifs : 6 appels sur 8 pour un scénario RSA, 4 situations sur 5 pour l'assurance chômage (France Travail / ARE), et — avec le juge d'ancrage documentaire Cohere de NeoMundi activé — 30 appels sur 30 signalés à la fois sur l'impôt sur le revenu (DGFiP, dont une citation légale fabriquée accolée à une date fausse de quatre ans) et sur les remboursements de santé (CPAM, dont une règle fictive d'arrêt de travail menant à un montant ~25 % au-dessus du vrai plafond légal) — voir [docs/EXPERIMENTATION_MATRIX.md](docs/EXPERIMENTATION_MATRIX.md) |
| Instance OpenGateLLM auto-hébergée | **Déployée** — OVHcloud Public Cloud, GRA11, empreinte d'image `sha256:963c281a…` (voir INTEGRATION.yaml) |
| Maturité | experimental |

Lire [LIMITATIONS.md](LIMITATIONS.md) avant de tirer une conclusion de quoi
que ce soit dans cette intégration.

## Licence

Apache-2.0. Voir [../../LICENSE](../../LICENSE).

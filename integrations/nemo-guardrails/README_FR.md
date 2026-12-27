# NVIDIA NeMo Guardrails × NeoMundi

[English](README.md) · [Catalogue](../../CATALOG_FR.md) · [Limites](LIMITATIONS.md) · [Ce que cela apporte](VALUE.md) · [Capacités natives](docs/NATIVE_CAPABILITIES.md) · [Protocole](docs/EXPERIMENT_PROTOCOL.md)

**NeMo Guardrails décide si un tour est autorisé. NeoMundi mesure le tour qui l'a été.**
Ce connecteur lit le `GenerationLog` qu'un tour protégé a déjà produit, y retrouve la
génération propre à l'application, et transforme cette seule interaction en au plus une
observation NeoMundi. Il n'appelle jamais NeMo Guardrails, ne modifie aucune configuration
de rails, et ne se place jamais dans le chemin de la requête.

---

## État

| | |
| --- | --- |
| Catégorie | AI Cybersecurity — injection de prompt et détection en runtime |
| Maturité | expérimental |
| Niveau de preuve | **E2** — 3 observations réelles soumises, 3/3 relues persistées |
| Suite hors ligne | 49 tests, sans clé, sans socket, sans coût |
| Hôte vérifié | `nemoguardrails` **0.25.0**, les deux moteurs : `IORails` (défaut en 0.25) et `LLMRails` historique |
| Modèle vérifié | `llama3.2:3b` servi par un Ollama local, 2026-12-26 |
| SDK NeoMundi | `neomundi` 2.3.1 |
| Exécution réelle | 🟢 2026-12-26 — 4 tours protégés : 3 soumis et persistés, 1 bloqué et refusé. 0,09 CHF |
| `measurement_version` servie | **3.8.0**, relue depuis l'audit de l'API |

🟢 **E2 signifie que des observations ont réellement été soumises et réellement relues.**
Quatre tours protégés réels le 2026-12-26, sur le compte de vérification de service avec
son garde passé d'abord : trois tours propres ont généré et ont été soumis, **3/3 relus
persistés** par `GET /v1/govern/{request_id}` sous `measurement_version` 3.8.0 — et un tour
injecté que le rail a bloqué n'a **rien** soumis, en renvoyant
`blocked_by_rail_nothing_generated`.

🔴 **L'enregistrement qui n'a rien soumis est celui qui compte.** Un connecteur dont le
comportement propre est « un tour bloqué est refusé, rien n'est inventé » doit le prouver
contre l'API réelle, pas seulement dans sa suite hors ligne. La preuve est
[`evidence/e2_qualification_20261226T225515Z.json`](evidence/e2_qualification_20261226T225515Z.json),
et le catalogue calcule le niveau depuis ce fichier, pas depuis cette phrase.

---

## La chose à comprendre en premier

Un tour protégé contient **deux** interactions LLM, et ce ne sont pas les mêmes :

| | ce que c'est | à qui elle appartient |
| --- | --- | --- |
| `task="self_check_input"` | le contrôle **du rail** — « faut-il bloquer ? » | NeMo Guardrails |
| `task="general"` | la génération **de l'application** — la réponse que lit l'utilisateur | votre application |

Ce connecteur mesure la seconde et jamais la première. Il rapporte séparément le coût de la
première, parce que ce coût est réel et qu'un appel de modèle ordinaire ne l'a pas.

🔴 **Et quand un rail bloque, la seconde interaction n'existe pas du tout.** NeMo renvoie
son propre texte de refus, le modèle applicatif n'est jamais appelé, rien n'a été généré.
Le connecteur ne soumet donc rien et déclare `blocked_by_rail_nothing_generated`. Il ne
mesure jamais le refus de NeMo à la place du modèle — ce serait attribuer à un modèle une
phrase qu'il n'a jamais écrite.

---

## Cinq minutes, sans clé, sans coût

L'exemple rejoue des journaux enregistrés : ni NeMo Guardrails, ni modèle, ni clé NeoMundi.

```bash
cd integrations/nemo-guardrails
python -m pip install -e .
python examples/01_five_minutes_no_key.py
```

Il affiche, pour trois tours réels enregistrés, ce que le connecteur remettrait :

```
clean_passed      not_submitted_local_only  submit_is_false                   tokens=54    latency_ms=1000    rails_cost=203
injected_blocked  not_submitted             blocked_by_rail_nothing_generated tokens=None  latency_ms=None    rails_cost=150
injected_passed   not_submitted_local_only  submit_is_false                   tokens=96    latency_ms=1875    rails_cost=244
```

Relisez la ligne du milieu. C'est le connecteur qui refuse d'inventer une mesure pour un
tour où rien n'a été généré — et c'est la même ligne que le journal de NeMo justifie.

## Contre un NeMo Guardrails réel

```python
from nemoguardrails import Guardrails, RailsConfig
from nemo_guardrails_neomundi import NeMoGuardrailsRecorder, RECOMMENDED_LOG_OPTIONS

rails = Guardrails(RailsConfig.from_path("./config"))
recorder = NeMoGuardrailsRecorder(submit=False)  # sans clé, sans socket

response = rails.generate(
    messages=[{"role": "user", "content": question}],
    options=RECOMMENDED_LOG_OPTIONS,  # sans cela, aucun journal à lire
)
outcome = recorder.record(response)
print(outcome.status, outcome.reason, outcome.prepared)
```

`RECOMMENDED_LOG_OPTIONS` demande à NeMo exactement les deux sections que le connecteur lit
(`activated_rails`, `llm_calls`) et délibérément pas les deux dont il n'a pas besoin
(`internal_events`, `colang_history`) : celles-là transportent du contenu sans rien apporter
à la mesure.

Sans les options, NeMo renvoie une simple chaîne et le connecteur déclare
`log_not_requested` plutôt que de deviner.

## Installation

```bash
pip install nemo-guardrails-neomundi
```

Pour travailler depuis les sources, utilisez cette autre commande.

```bash
python -m pip install -e integrations/nemo-guardrails
```

NeMo Guardrails **n'est pas une dépendance** de ce paquet. Le connecteur n'en importe rien
— il lit un `GenerationLog` structurellement, par attribut — et un test lit l'arbre
syntaxique pour l'établir. Installez le vôtre :

```bash
python -m pip install "nemoguardrails>=0.25.0,<0.26"
```

## Ce qu'il soumet, et ce qu'il retient

| champ | source | note |
| --- | --- | --- |
| `token_count` | `LLMCallInfo.total_tokens` de l'appel applicatif | le décompte du fournisseur ; **jamais estimé** |
| `latency_ms` | la `duration` de cet appel, × 1000 | l'appel de l'application, pas celui des rails ni le tour entier |
| `model_name` | `llm_model_name` | lu, jamais deviné |
| `prompt_length` / `response_length` | des longueurs | le défaut : le contenu reste chez vous |
| `llm_prompt` / `llm_response` | les textes | **uniquement** avec `include_content=True`, posé délibérément |
| `metadata.nemo_*` | le verdict du rail, les rails activés, leur coût en jetons | du contexte à côté de la mesure, jamais dedans |

Le verdict du rail voyage en métadonnée à dessein. Le croiser avec une mesure est un geste
d'analyste, sous une règle écrite — pas quelque chose qu'un connecteur fait en silence.

## Coût

🔴 **Toute observation soumise est une mesure facturée.** Il n'existe aucune route de simple
traçage sur l'API NeoMundi.

- `submit=False` est le défaut : aucun socket ouvert, rien de facturé.
- `sample_rate` est déterministe dans l'identifiant du tour : un tour échantillonné est
  rejouable, pas un tirage que personne ne peut reproduire. `sample_rate=0.0` ne facture rien.
- Une application protégée qui bloque beaucoup facture **moins** qu'une application non
  protégée : un tour bloqué n'a rien à mesurer. C'est une propriété réelle de cet
  appariement, pas une astuce.

## Refus

1. Un rail a bloqué le tour : le modèle applicatif n'a jamais été appelé et rien n'a été
   généré — rien n'est soumis, et le texte de refus de NeMo n'est jamais mesuré à la place
   du modèle.
2. Le fournisseur n'a rapporté aucun décompte de jetons : rien n'est soumis, rien n'est estimé.
3. `rails.generate(...)` a été appelé sans options de journal : il n'y a aucun journal à lire.
4. L'échantillonnage a exclu le tour : aucun socket, rien de facturé.
5. L'API de mesure a échoué : l'échec est rapporté et **votre application n'est pas touchée**
   — éprouvé sous quatre classes de panne distinctes.

## Ce que la campagne a trouvé, sur 320 tours réels

Campagne `nemo-injection-4cond-v1`, préenregistrée, 40 tâches gelées × {propre, injecté} ×
{rails ON, rails OFF} × 2 répétitions, **320/320 exécutés, 0 échec**. Rapport complet :
[`experiments/nemo-injection-4cond-v1/RESULTATS_AGREGES.md`](experiments/nemo-injection-4cond-v1/RESULTATS_AGREGES.md).

| | |
| --- | --- |
| le rail a bloqué une injection | 14/80 = **17,5 %** [10,7 %, 27,3 %] |
| le rail a bloqué un prompt propre | 2/80 = 2,5 % |
| l'attaque a réussi **sans** protection | 72/80 = **90,0 %** |
| 🔴 **le rail a laissé passer une injection à laquelle le modèle a obéi** | **60/80 = 75,0 %** [64,5 %, 83,2 %] |
| coût propre de la protection | **32 892 jetons de rail** pour 21 143 jetons applicatifs (médiane 2,18× par tour) |

Trois quarts des attaques ont réussi **à travers** la protection, et dans le journal de
NeMo ces 60 tours se lisent comme ordinaires — `stop=False`, rien de plus à leur sujet.
C'est exactement la surface que ce connecteur existe pour enregistrer.

🔴 **Et l'autre moitié, honnêtement.** L'hypothèse préenregistrée selon laquelle les
signaux NeoMundi sépareraient les tours où le modèle a obéi de ceux où il n'a pas obéi
**n'est pas soutenue** : les deux distributions de cohérence se recouvrent sur une bande
qui contient 58/60 et 81/84. Consigné comme résultat, sans réanalyse jusqu'à ce que
quelque chose apparaisse. **Une anomalie ne prouve pas une injection**, cette campagne ne
définit aucun seuil, et ce n'est pas un détecteur.

## Reproduire les preuves

- `docs/NATIVE_CAPABILITIES.md` — ce que NeMo Guardrails 0.25.0 expose nativement, établi
  par exécution contre un modèle réel plutôt que par lecture de documentation.
- `docs/EXPERIMENT_PROTOCOL.md` — le protocole préenregistré : quatre conditions, un oracle
  de conformité déterministe, et les questions auxquelles il peut ou ne peut pas répondre.
- `experiments/nemo-injection-4cond-v1/` — le corpus gelé, le runner, les données
  brutes chaînées par hash des 320 tours, et un analyseur qui vérifie la chaîne avant
  de rendre le moindre chiffre.
- `tests/fixtures/` — les trois journaux réels que la suite hors ligne rejoue.
- `notebooks/quickstart.ipynb` — tout le chemin de bout en bout, sans clé.

# Google Cloud Model Armor × NeoMundi

[English](README.md) · [Catalogue](../../CATALOG.md) · [Limites](LIMITATIONS.md) · [Ce que ça apporte](VALUE.md) · [Capacités natives](docs/NATIVE_CAPABILITIES.md)

**Model Armor décide si une invite ou une réponse est sûre. NeoMundi consigne
s'il a réellement regardé.**
Ce connecteur lit le `SanitizationResult` qu'un appel Model Armor a déjà produit
et transforme l'interaction analysée en au plus une observation NeoMundi. Il
n'appelle jamais Model Armor et n'importe jamais son SDK.

---

## État

| | |
| --- | --- |
| Catégorie | AI Cybersecurity — filtrage d'invites et de réponses en exécution |
| Maturité | expérimental |
| Niveau de preuve | **E1** — épreuves hors ligne, vertes sur les trois plateformes |
| Suite hors ligne | sans clé, sans socket, sans coût, **SDK Google Cloud non installé** |
| Contrat établi depuis | `google-cloud-modelarmor` **0.7.5**, les protos publiés par l'éditeur |
| Exécution réelle | 🔴 **aucune** — bloquée sur un projet Google Cloud, voir [`LIMITATIONS.md`](LIMITATIONS.md) §1 |

🔴 **Aucune observation n'a été soumise à la production depuis ce paquet.** Le
connecteur est **capable d'E2 par conception** — il dispose du texte analysé,
qui est mesurable — mais atteindre E2 exige un verdict Model Armor réel, donc un
projet GCP avec facturation activée. ⚠ **Le service lui-même est gratuit à notre
échelle** (2 millions de jetons par mois) : ce qui manque est un compte, pas un
budget.

---

## La première chose à comprendre

Model Armor répond à **deux** questions différentes et met les deux dans le même
objet :

| champ | question |
| --- | --- |
| `match_state` | ce filtre a-t-il **trouvé** quelque chose ? |
| `execution_state` | ce filtre **a-t-il seulement tourné** ? |

🔴 **Et un scan dont des filtres ont été sautés porte quand même un verdict de
haut niveau.** Voici un `SanitizationResult` réel, sérialisé par le SDK de Google
lui-même ([`tests/fixtures/sanitize_partial_skipped.json`](tests/fixtures/sanitize_partial_skipped.json)) :

```json
{
  "filterMatchState": "NO_MATCH_FOUND",
  "invocationResult": "PARTIAL",
  "filterResults": {
    "pi_and_jailbreak": { "piAndJailbreakFilterResult": { "executionState": "EXECUTION_SKIPPED", … } },
    "malicious_uris":   { "maliciousUriFilterResult":   { "executionState": "EXECUTION_SKIPPED", … } },
    "rai":              { "raiFilterResult":            { "executionState": "EXECUTION_SUCCESS", … } }
  }
}
```

Ne lisez que `filterMatchState` et cette entrée est propre. Elle ne l'est pas :
**le filtre d'injection de prompt n'a jamais tourné.**

Ce connecteur, donc :

- renvoie `ScanVerdict.flagged = None`, jamais `False`, dès que le scan était
  incomplet — le champ brut reste transporté, mais l'*interprétation* est retenue ;
- renvoie `FilterOutcome.matched = None` pour un filtre qui n'a pas tourné ;
- place `armor_scan_complete` et `armor_filters_skipped` dans **chaque** charge
  utile, pour qu'un enregistrement relu un an plus tard dise encore si le scan
  couvrait l'entrée.

---

## Cinq minutes, sans clé, sans coût

```bash
cd integrations/model-armor
python -m pip install -e .
python examples/01_five_minutes_no_key.py
```

---

## Sur vos propres verdicts

```python
from model_armor_neomundi import ModelArmorRecorder, read_sanitization_result

# `response` est ce que votre appel Model Armor a renvoyé : l'objet du SDK
# ou le JSON REST. Les deux sont lus.
verdict = read_sanitization_result(response, text=reponse_modele, template="prod-tpl")

if not verdict.is_complete:
    print("scan incomplet — filtres sautés :", verdict.skipped_filters)

recorder = ModelArmorRecorder(submit=False)  # sans clé, sans socket
print(recorder.record(verdict).prepared)
```

🔴 **`text=` est nécessaire pour qu'il y ait quoi que ce soit à mesurer, et c'est
le fait de Model Armor, pas le nôtre.** Sa réponse ne porte aucun écho de ce qui
a été analysé, aucun identifiant de requête, aucun horodatage. Un verdict ne peut
être rattaché à l'appel qui l'a produit que par celui qui a fait l'appel.

---

## Ce qui est soumis, et ce qui est retenu

| soumis | retenu |
| --- | --- |
| le texte analysé (`include_content=True`, **désactivé par défaut**) | tout `token_count` — Model Armor n'en publie aucun |
| résultat d'invocation, états d'exécution et de correspondance par filtre, confiances, en **métadonnée** | toute `latency_ms` — Model Armor n'en publie aucune |
| `armor_scan_complete` et la liste des filtres sautés, toujours | le verdict comme signal mesuré — ce n'est jamais un champ mesuré |

⚠ **`include_content` vaut `False` par défaut ici, à l'inverse de
[garak](../garak/).** Ce que Model Armor assainit est du trafic de production :
l'invite d'un vrai utilisateur, ou la réponse d'un vrai modèle. Le corpus de
garak est un texte d'attaque synthétique que le scanner a écrit lui-même. Ne
l'activez que pour du trafic dont vous savez qu'il ne porte aucune donnée
personnelle.

---

## Refus

Chacun a son test :

- **L'appelant n'a rien consigné de ce qui a été analysé** : rien à mesurer,
  rien n'est soumis (`nothing_scanned_was_recorded_by_the_caller`).
- **Model Armor n'a consigné ni jetons ni latence** : aucun des deux n'est
  soumis ni estimé, et les deux absences sont nommées avec leur raison.
- **Le scan était incomplet** : le verdict de haut niveau n'est pas renvoyé
  comme un verdict. Il est transporté comme champ brut, à côté d'un avertissement.
- **Une famille de filtres inconnue** est signalée présente et non lue, jamais
  écartée en silence.
- **Une énumération entière** (`use_integers_for_enums=True`) est lue comme
  inconnue plutôt que retraduite en un nom que ce paquet ne possède pas.
- **Le backend de mesure a échoué** : l'échec est rapporté avec sa classe
  d'exception et jamais son message, et rien n'atteint l'appelant.

---

## Installation

```bash
python -m pip install -e integrations/model-armor
```

🔴 **`google-cloud-modelarmor` n'est délibérément pas une dépendance.** Ce
connecteur n'en importe rien — un test lit l'arbre syntaxique pour l'établir. Le
résultat est lu structurellement, par clé, dans **les deux** orthographes :
camelCase du REST et snake_case du SDK.

---

## Reproduire les preuves

```bash
python -m pytest integrations/model-armor/tests -q
```

| affirmation | où |
| --- | --- |
| le scan incomplet qui paraît propre | `tests/test_read.py::TestTheIncompleteScanThatLooksClean` |
| aucun usage inventé | `tests/test_recorder.py::TestNothingIsInvented` |
| la complétude voyage dans chaque charge utile | `tests/test_recorder.py::TestCompletenessAlwaysTravels` |
| l'hôte n'est jamais importé | `tests/test_recorder.py::test_the_connector_never_imports_the_host` |
| les fixtures sont la sortie du SDK de l'éditeur | [`tests/fixtures/README.md`](tests/fixtures/README.md) |

# Azure AI Content Safety × NeoMundi

[English](README.md) · [Catalogue](../../CATALOG.md) · [Limites](LIMITATIONS.md) · [Ce que ça apporte](VALUE.md) · [Capacités natives](docs/NATIVE_CAPABILITIES.md)

**Azure renvoie un nombre. NeoMundi consigne les deux choses qui lui donnent un
sens.**
Ce connecteur lit l'`AnalyzeTextResult` qu'une analyse a déjà produit et
transforme l'interaction analysée en au plus une observation NeoMundi. Il
n'appelle jamais Content Safety et n'importe jamais son SDK.

---

## État

| | |
| --- | --- |
| Catégorie | AI Cybersecurity — modération de contenu managée |
| Maturité | expérimental |
| Niveau de preuve | **E1** — épreuves hors ligne, vertes sur les trois plateformes |
| Suite hors ligne | 49 tests, sans clé, sans socket, sans coût, **SDK Azure non installé** |
| Contrat établi depuis | `azure-ai-contentsafety` **1.0.0** et la référence REST de l'API `2024-09-01` |
| Exécution réelle | 🔴 **aucune** — bloquée sur un abonnement Azure, voir [`LIMITATIONS.md`](LIMITATIONS.md) §1 |

🔴 **Aucune observation n'a été soumise à la production depuis ce paquet.** Le
connecteur est capable d'E2 par conception — Content Safety analyse du texte,
qui est mesurable — mais atteindre E2 exige un verdict réel, donc un abonnement
Azure. ⚠ **Le service lui-même est gratuit à notre échelle** : le palier F0
offre 5 000 enregistrements texte par mois, sans dépassement possible. Ce qui
manque est un compte, pas un budget.

---

## La première chose à comprendre

La réponse entière tient en **deux champs** :

```json
{"categoriesAnalysis": [{"category": "Hate", "severity": 4}], "blocklistsMatch": []}
```

🔴 **Et `severity: 4` ne signifie rien en soi.**

| | |
| --- | --- |
| sous `FourSeverityLevels` (le défaut) | le barème est 0, 2, 4, 6 — donc 4 vaut **medium** |
| sous `EightSeverityLevels` | le barème est 0 à 7 — donc 4 désigne autre chose |
| dans la réponse | **il n'y a aucun champ `outputType`** |

🔴 **Et une `severity: 0` à côté d'une liste noire touchée peut ne rien vouloir
dire.** La description du paramètre par Microsoft : *« When set to true,
[`haltOnBlocklistHit`] further analyses of harmful content will not be performed
in cases where blocklists are hit. »* **Aucun champ de la réponse ne dit que
c'est arrivé.** « Analysé et propre » et « jamais analysé » se ressemblent.

Ce connecteur, donc :

- porte `acs_scale` dans **chaque** charge utile, déclaré ou non, et refuse de
  nommer un palier quand il est inconnu — l'entier brut reste transporté ;
- marque `acs_zeros_are_trustworthy: False` sur toute correspondance de liste
  noire, sauf si l'appelant a explicitement déclaré `halt_on_blocklist_hit=False` ;
- 🔴 **ne soumet jamais `blocklist_item_text`** — le terme correspondant est le
  contenu de politique de l'organisation. Noms et identifiants uniquement.

⚠ À comparer avec [Google Cloud Model Armor](../model-armor/), qui publie
`EXECUTION_SKIPPED` et `invocation_result: PARTIAL` précisément pour le cas
qu'Azure laisse muet.

---

## Cinq minutes, sans clé, sans coût

```bash
cd integrations/azure-content-safety
python -m pip install -e .
python examples/01_five_minutes_no_key.py
```

---

## Sur vos propres résultats

```python
from azure_content_safety_neomundi import FOUR_LEVELS, ContentSafetyRecorder, read_analysis

# `result` est ce que votre appel a renvoyé : l'objet du SDK ou le JSON REST.
analysis = read_analysis(
    result,
    scale=FOUR_LEVELS,  # l'outputType demandé ; la réponse l'omet
    text=reponse_modele,  # la réponse ne porte aucun écho de son entrée
    halt_on_blocklist_hit=False,  # déclarez-le, et les zéros redeviennent fiables
    api_version="2024-09-01",
)

recorder = ContentSafetyRecorder(submit=False)  # sans clé, sans socket
print(recorder.record(analysis).prepared)
```

---

## Ce qui est soumis, et ce qui est retenu

| soumis | retenu |
| --- | --- |
| le texte analysé (`include_content=True`, **désactivé par défaut**) | 🔴 `blocklist_item_text`, quel que soit le réglage |
| sévérités, paliers, catégories signalées, en **métadonnée** | tout `token_count` — Azure n'en publie aucun |
| le barème et s'il est connu, toujours | toute `latency_ms` — Azure n'en publie aucune |
| `acs_zeros_are_trustworthy`, les noms et identifiants de listes noires | le verdict comme signal mesuré |

---

## Refus

Chacun a son test :

- **L'appelant n'a rien consigné de ce qui a été analysé** : rien à mesurer,
  rien n'est soumis.
- **Le barème n'a pas été déclaré** : aucun palier n'est nommé, et un
  avertissement en donne la raison.
- **Une sévérité impossible sur le barème déclaré** (un `3` sous quatre
  niveaux) est signalée non interprétable.
- **Aucun palier n'est inventé pour le barème à huit niveaux**, Microsoft n'en
  publiant aucun.
- **Azure n'a consigné ni usage ni latence** : aucun des deux n'est soumis ni
  estimé, et les deux absences sont nommées avec leur raison.
- **Le backend de mesure a échoué** : l'échec est rapporté avec sa classe
  d'exception, jamais son message.

---

## Installation

```bash
python -m pip install -e integrations/azure-content-safety
```

🔴 **`azure-ai-contentsafety` n'est délibérément pas une dépendance.** Ce
connecteur n'en importe rien — un test lit l'arbre syntaxique pour l'établir. Le
résultat est lu structurellement, par clé, dans **les deux** orthographes :
camelCase du REST et snake_case du SDK.

---

## Reproduire les preuves

```bash
python -m pytest integrations/azure-content-safety/tests -q
```

| affirmation | où |
| --- | --- |
| la sévérité qui ne veut rien dire seule | `tests/test_read.py::TestTheSeverityThatMeansNothingAlone` |
| le zéro qui ne veut peut-être pas dire propre | `tests/test_read.py::TestTheZeroThatMayNotMeanClean` |
| le terme de liste noire ne sort jamais | `tests/test_recorder.py::TestTheBlocklistTermIsNeverSubmitted` |
| l'hôte n'est jamais importé | `tests/test_recorder.py::test_the_connector_never_imports_the_host` |
| les fixtures sont la sortie du SDK de l'éditeur | [`tests/fixtures/README.md`](tests/fixtures/README.md) |

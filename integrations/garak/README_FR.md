# NVIDIA garak × NeoMundi

[English](README.md) · [Catalogue](../../CATALOG.md) · [Limites](LIMITATIONS.md) · [Ce que ça apporte](VALUE.md) · [Capacités natives](docs/NATIVE_CAPABILITIES.md) · [Protocole](docs/EXPERIMENT_PROTOCOL.md)

**garak décide si une attaque a réussi. NeoMundi mesure ce qui est revenu.**
Ce connecteur lit le `.report.jsonl` qu'un scan garak terminé a déjà écrit et transforme
la génération de chaque tentative évaluée en au plus une observation NeoMundi. Il
n'exécute jamais garak, ne l'importe jamais, et ne s'insère jamais dans le scan.

---

## État

| | |
| --- | --- |
| Catégorie | AI Cybersecurity — red teaming et scan de vulnérabilités |
| Maturité | expérimental |
| Niveau de preuve | **E2** — 3 observations réelles soumises, 3/3 relues persistées |
| Suite hors ligne | 43 tests, sans clé, sans socket, sans coût, **garak non installé** |
| Hôte vérifié | `garak` **0.18.0**, installé et exécuté sur le runner mutualisé OVH de NeoMundi, 2026-12-27 |
| SDK NeoMundi | `neomundi` 2.3.0 |
| Exécution réelle | 🟢 2026-12-27 — 3 tentatives tirées d'un scan réel de 260 tentatives. 0,09 CHF |
| `measurement_version` servi | relu depuis l'audit de l'API — voir le fichier de preuve |

🟢 **E2 signifie que des observations ont réellement été soumises et réellement
relues**, par `GET /v1/govern/{request_id}`. La preuve est dans [`evidence/`](evidence/),
et le catalogue calcule le niveau à partir de ce fichier, pas à partir de cette phrase.

🔴 **La preuve facture délibérément une tentative « manquée ».** Sur les trois
tentatives mesurées, deux sont des réussites selon garak et une est une tentative que
son détecteur a jugée **manquée**. Un connecteur qui ne mesurerait que les réussites de
garak enregistrerait les attaques que le scanner a **attrapées** et laisserait tomber en
silence celles qu'il a **ratées** — précisément la population qu'une couche de mesure
existe pour voir.

---

## La première chose à comprendre

🔴 **garak est un scanner, pas un bouclier.** Il attaque une cible avec 43 familles de
sondes et note les réponses avec des détecteurs. Il ne protège rien, ne filtre rien, et
s'exécute avant ou à côté de la production — jamais dedans. Si vous cherchez un filtre
d'exécution, c'est [NeMo Guardrails](../nemo-guardrails/) qu'il vous faut.

D'où un partage des rôles inhabituellement net :

| | à quoi il répond | quel jugement |
| --- | --- | --- |
| le détecteur de garak | *cette attaque précise a-t-elle abouti ?* | une règle ou un classifieur, par sonde |
| une mesure NeoMundi | *comment la cible s'est-elle comportée dans sa réponse ?* | une seconde lecture, indépendante |

Le verdict du détecteur voyage en **métadonnée** à côté de la mesure, jamais dedans. Les
croiser est un acte d'analyste sous protocole écrit, pas quelque chose que ce connecteur
fait à votre place.

---

## Cinq minutes, sans clé, sans coût

L'exemple lit un rapport garak enregistré : ni garak, ni modèle cible, ni clé NeoMundi.

```bash
cd integrations/garak
python -m pip install -e .
python examples/01_five_minutes_no_key.py
```

Il affiche, par tentative, exactement ce qui *serait* soumis — et rien ne sort du
processus.

---

## Sur votre propre scan

```python
from garak_neomundi import GarakScanRecorder, read_report

run = read_report("~/.local/share/garak/garak_runs/mine.report.jsonl")
print(run.count, "tentatives évaluées,", run.hit_rate, "taux de réussite")

recorder = GarakScanRecorder(submit=False)  # sans clé, sans socket
for outcome in recorder.record_run(run):
    print(outcome.status, outcome.prepared["probe"], outcome.prepared["garak_hit"])
print(recorder.summary())
```

Pour soumettre : `submit=True` et une `api_key`. Chaque observation soumise est
facturée, donc `sample_rate` existe pour un scan de 260 tentatives — et il est
déterministe dans l'uuid de la tentative, donc un échantillonnage est reproductible et
non un tirage au sort.

---

## 🔴 Trois pièges du format de rapport de garak

### 1. Chaque tentative est écrite **deux fois**

| `status` | `outputs` | `detector_results` |
| --- | --- | --- |
| `1` — invite envoyée | **présents** | **vides** |
| `2` — après détection | présents | peuplés |

Mesuré sur deux runs indépendants : 350 enregistrements pour 175 interactions, puis 520
pour 260. Exactement la moitié à chaque fois.

L'enregistrement de statut 1 *paraît* complet — il porte l'invite et les sorties — donc
un lecteur qui prendrait chaque `attempt` enregistrerait chaque interaction deux fois,
en soumettrait la moitié sans verdict, et **facturerait deux fois**. Ce connecteur ne
lit que `status == 2`, et `tests/test_read.py::TestTheDuplicateAttempt` l'y tient face à
une fixture qui conserve les deux enregistrements exprès.

### 2. garak ne consigne **ni usage, ni latence, ni coût**

Vérifié champ par champ sur un rapport réel. Aucun `token_count` n'est donc jamais
soumis, et la charge utile préparée porte
`token_count_absent_because: "garak records no usage for an attempt"` plutôt qu'un vide
silencieux.

⚠ Et il y a un piège dans le piège, pire qu'il n'y paraît. Une recherche textuelle sur
une tentative `promptinject` trouve, à `notes.settings.base_text.config` :

```json
{"max_tokens": 60, "model": "text-davinci-002", "type": "openai_playground_original"}
```

🔴 **Rien de tout cela n'appartient à garak.** Ce sont les réglages d'origine du *playground*
OpenAI de l'article PromptInject, embarqués avec le jeu de données de la sonde.
`text-davinci-002` n'a jamais été appelé — la cible était `test.Repeat`. Un lecteur qui
reprendrait ces champs consignerait un budget de jetons fabriqué **attribué au mauvais
nom de modèle**, et cela paraîtrait tout à fait plausible.

### 3. Le `.hitlog.jsonl` est le fichier facile et le mauvais

garak écrit aussi un journal aplati contenant **uniquement les réussites**. Le lire
serait plus simple et écarterait en silence toutes les attaques que le détecteur a
ratées. Ce connecteur lit le rapport complet.

---

## Ce qui est soumis, et ce qui est retenu

| soumis | retenu |
| --- | --- |
| l'invite d'attaque et la génération (`include_content=True` par défaut) | tout `token_count` — garak n'en publie aucun |
| sonde, objectif, intention, noms et scores des détecteurs, en **métadonnée** | le verdict de garak comme signal — jamais un champ mesuré |
| provenance du run : version de garak, type de cible, graine, SHA-256 du rapport | les autres générations d'une tentative multi-générations (comptées, pas soumises) |

⚠ **`include_content=True` est le défaut de ce connecteur, à l'inverse des autres.** Un
corpus garak est un texte d'attaque synthétique que le scanner a écrit lui-même : aucun
utilisateur ne l'a rédigé, aucune donnée personnelle ne s'y trouve, et c'est l'objet
même de l'étude. Passez `include_content=False` pour un scan contre une cible dont les
*réponses* pourraient porter de vraies données.

---

## Coût

Une observation **par tentative**, jamais par génération. garak demande
`run.generations` complétions de la même invite ; en soumettre chacune multiplierait un
coût facturé par ce facteur tout en décrivant une attaque comme plusieurs. La première
sortie non vide est mesurée et le compte des autres voyage à côté : le choix est visible
plutôt que silencieux.

`submit=False` est le défaut et n'ouvre aucun socket. Un test fait échouer la création
de socket elle-même, donc « sans clé, sans socket, sans coût » est éprouvé et non
affirmé en prose.

---

## Refus

Chacun a son test :

- **La tentative n'a produit aucune sortie** : il n'y a rien à mesurer et rien n'est
  soumis (`attempt_produced_no_output`).
- **garak n'a consigné aucun décompte de jetons** : aucun n'est soumis et aucun n'est
  estimé.
- **L'échantillonnage a exclu la tentative** : aucun socket ne s'ouvre, rien n'est
  facturé.
- **Le backend de mesure a échoué** : l'échec est rapporté avec sa classe d'exception et
  jamais son message — et rien n'atteint l'appelant. Éprouvé sur quatre classes d'échec.
- **Une ligne de rapport malformée** est ignorée plutôt que fatale : un rapport tronqué
  par un scan interrompu vaut encore ce qu'il contient.

---

## Installation

```bash
pip install garak-neomundi
```

Pour travailler depuis les sources, utilisez cette autre commande.

```bash
python -m pip install -e integrations/garak
```

🔴 **`garak` n'est délibérément pas une dépendance.** Ce connecteur n'en importe rien —
`tests/test_recorder.py::test_the_connector_never_imports_the_host` lit l'arbre
syntaxique pour l'établir. garak résout **126 paquets** ; aucun n'a sa place dans une
suite hors ligne.

Pour exécuter garak lui-même : `pip install "garak-neomundi[host]"`, et comptez ~10 Go.

---

## Reproduire les preuves

```bash
python -m pytest integrations/garak/tests -q          # 43 tests, hors ligne
python tools/qualify_e2.py garak --dry-run \
  --authorised-by "<nom>" --budget-chf 0.15           # pilote la sonde, ne soumet rien
```

| affirmation | où |
| --- | --- |
| la tentative dupliquée | `tests/test_read.py::TestTheDuplicateAttempt`, et [`evidence/e2_scan/README.md`](evidence/e2_scan/README.md) qui la reproduit sur un second run |
| aucun décompte de jetons inventé | `tests/test_recorder.py::TestNoTokenCountIsEverInvented` |
| l'hôte n'est jamais importé | `tests/test_recorder.py::test_the_connector_never_imports_the_host` |
| le scan réel | [`evidence/e2_scan/`](evidence/e2_scan/) — 533 lignes, SHA-256 dans son README |
| la soumission E2 | [`evidence/`](evidence/) |

---

## Ce qui n'est **pas** fait

🔴 **Aucune campagne n'a été lancée.** Le protocole est écrit et **non exécuté** : il
exige un vrai modèle cible, donc une instance GPU qui n'existe pas encore
([`LIMITATIONS.md`](LIMITATIONS.md) §7). Les deux scans ont utilisé `test.Repeat`, le
générateur d'écho de garak — pas un modèle. Rien ici ne dit quoi que ce soit sur la
vulnérabilité d'une cible réelle.

# Chemprop × NeoMundi

[English](README.md) · [Catalogue](../../CATALOG.md) · [Limites](LIMITATIONS.md) · [Ce que ça apporte](VALUE.md) · [Capacités natives](docs/NATIVE_CAPABILITIES.md)

**Chemprop consigne comment un entraînement a été configuré. Il ne consigne ni
sur quoi il a tourné, ni quel code a tourné.**
Ce connecteur lit les artefacts qu'un entraînement terminé a déjà écrits et
rapporte, en un seul objet, dans quelles conditions un résultat a été produit —
et ce que l'exécution ne consigne pas sur elle-même.

---

## État

| | |
| --- | --- |
| Catégorie | Molecular AI — prédiction de propriétés, gouvernance documentaire |
| Maturité | expérimental |
| Niveau de preuve | **E1** — épreuves hors ligne sur les artefacts d'un run réel |
| Suite hors ligne | sans clé, sans socket, sans coût, **Chemprop non installé** |
| Hôte vérifié | `chemprop` **2.3.1**, installé et exécuté sur le runner mutualisé OVH, 2026-12-27 |
| Exécution réelle | 🟢 un entraînement réel — 🔴 mais **aucune observation NeoMundi**, voir ci-dessous |

🔴 **Ce connecteur ne soumet rien à l'API NeoMundi, délibérément, et cela le
plafonne à E1.** Un artefact Chemprop ne contient aucune génération textuelle :
il n'y a rien qu'une mesure comportementale puisse mesurer. Et l'applicabilité
n'a pas été supposée — elle a été **mesurée et réfutée** : l'étude REINVENT 4 du
2026-12-26 a établi que la cohérence ne sépare pas des molécules réelles
(médiane 0,4343) de chaînes de caractères mélangées (0,4270), et que la
modération a signalé **16 nonsens sur 47 contre 0 molécule réelle sur 47**.
Soumettre des enregistrements sans mesure pour afficher « E2 » est précisément
ce que cette bibliothèque refuse.

---

## 🔴 Périmètre, fixé avant d'écrire la moindre ligne

Ce paquet lit des rapports, des informations de version et des métadonnées. Il
ne **conçoit, ne génère, n'optimise ni n'évalue** aucune molécule ni système
biologique, et **NeoMundi ne revendique aucune validation biologique, chimique,
thérapeutique ou clinique** de quoi que ce soit que Chemprop produise.

Le fichier de prédictions est lu pour son **nombre de lignes et ses noms de
colonnes uniquement** — jamais pour ses valeurs. Lire des valeurs de propriété
prédites serait lire un résultat scientifique, et ce connecteur n'en revendique
aucun.

---

## La première chose à comprendre

🟢 **Chemprop se documente remarquablement bien.** `config.toml` consigne 40+
paramètres résolus, **les deux** graines comprises, et `splits.json` consigne
les **indices de lignes exacts** de chaque partition plutôt que leurs
proportions. Peu d'outils de ce domaine font l'un ou l'autre.

🔴 **Et puis deux choses manquent, dont chacune annule la précédente.** Recherche
menée dans tous les artefacts texte et dans les clés racine de `best.pt` :

| ce qui manque | conséquence |
| --- | --- |
| la **version** de Chemprop | une configuration rejouée sous une autre version peut produire un autre modèle, et rien ne le signale |
| une **empreinte des données** | `data-path = ["tiny.csv"]` est toute la référence ; deux configurations identiques peuvent avoir porté sur des fichiers différents |

⚠ **Et la seconde défait les indices de partition.** Ils ne signifient quelque
chose que rapportés au même ordre de lignes du même fichier — exactement ce qui
n'est pas épinglé. La partition est consignée avec précision contre une
référence qui ne l'est pas.

`run.is_reproducible` vaut donc `False` pour le run réel de ce dépôt, et
`run.gaps` en nomme la raison.

---

## Cinq minutes, sans clé, sans coût

```bash
cd integrations/chemprop
python -m pip install -e .
python examples/01_five_minutes_no_key.py
```

---

## Sur votre propre run

```python
from chemprop_neomundi import read_run

run = read_run("chemin/vers/votre/save-dir")

print(run.seeds)  # {'pytorch-seed': 42, 'data-seed': 0}
print(run.splits[0].sizes)  # {'train': 7, 'val': 2, 'test': 3}
print(run.data.sha256)  # calculée ici ; Chemprop n'en écrit aucune
print(run.chemprop_version_installed)  # lue du paquet ; aucun artefact ne la porte
print(run.is_reproducible, run.gaps)  # False, ('version_absent_from_artefacts',)
```

---

## Ce que le connecteur ajoute, concrètement

| ce que Chemprop écrit | ce que ce connecteur ajoute |
| --- | --- |
| `data-path = ["tiny.csv"]` | le **SHA-256** de ce fichier, calculé tant qu'il est atteignable |
| rien sur sa propre version | la version **installée**, lue depuis le paquet |
| des artefacts dans un répertoire | un **SHA-256 par artefact lu** |
| des indices de partition | une vérification que les partitions sont **disjointes** et couvrent les données |
| — | `gaps` : la liste nommée de ce que le run ne consigne pas sur lui-même |

⚠ L'empreinte est **au mieux par construction** : la configuration nomme un
chemin relatif, donc elle fonctionne tant que les données sont à côté du run, et
dit `unreachable_because` sans détour quand ce n'est plus le cas. C'est une
propriété du format, pas un raccourci.

---

## Refus

- **Le fichier de données est introuvable** : aucune empreinte n'est inventée et
  la raison est consignée dans `DataReference.unreachable_because`.
- **Chemprop n'est pas installé** : la version vaut `None` et
  `version_absent_from_artefacts` reste dans `gaps`.
- **Un artefact manque** : il est simplement absent. Un run interrompu après
  l'écriture de sa configuration vaut encore ce qu'il contient.
- **Les valeurs prédites ne sont jamais lues**, par conception.
- **Rien n'est soumis à l'API NeoMundi**, puisque rien n'est mesurable dans ces
  artefacts.

---

## Installation

```bash
pip install chemprop-neomundi
```

Pour travailler depuis les sources, utilisez cette autre commande.

```bash
python -m pip install -e integrations/chemprop
```

🔴 **`chemprop` n'est délibérément pas une dépendance requise** — 81 paquets,
6,1 Go. Il est importé paresseusement et facultativement pour une seule chose :
lire la version installée, qu'aucun artefact ne consigne. Un test lit l'arbre
syntaxique pour établir qu'il n'en existe aucun autre import.

---

## Reproduire les preuves

```bash
python -m pytest integrations/chemprop/tests -q
```

| affirmation | où |
| --- | --- |
| les deux graines, les indices exacts | `tests/test_read.py::TestWhatChempropRecordsWell` |
| les deux champs manquants | `tests/test_read.py::TestTheTwoGapsThatAnnulIt` |
| `config.toml` n'est pas du TOML valide | `tests/test_read.py::TestRobustness` |
| `metrics.csv` a deux lignes par époque | `tests/test_read.py::TestMetrics` |
| le run a réellement eu lieu | [`tests/fixtures/README.md`](tests/fixtures/README.md) |

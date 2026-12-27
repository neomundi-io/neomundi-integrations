# NVIDIA BioNeMo × NeoMundi

[English](README.md) · [Catalogue](../../CATALOG.md) · [Limites](LIMITATIONS.md) · [Ce que ça apporte](VALUE.md) · [Capacités natives](docs/NATIVE_CAPABILITIES.md)

**Le registre de BioNeMo dit que chaque artefact est vérifiable. Il ne dit pas
que chaque artefact est atteignable.**
Ce connecteur lit les registres de ressources que `bionemo-core` publie et
rapporte, par artefact, si son intégrité est vérifiable et si quiconque hors de
NVIDIA peut seulement le récupérer.

---

## État

| | |
| --- | --- |
| Catégorie | Molecular AI — provenance documentaire |
| Maturité | expérimental |
| Niveau de preuve | **E1** — épreuves hors ligne sur les registres réellement publiés |
| Suite hors ligne | 18 tests, sans clé, sans socket, sans coût, **BioNeMo non installé** |
| Hôte lu | `bionemo-core` **2.4.5**, lu depuis la roue PyPI, 2026-12-27 |
| Exécution réelle | 🟢 des données réellement publiées — 🔴 mais **aucune observation NeoMundi** |

🔴 **Ce connecteur ne soumet rien à l'API NeoMundi, délibérément, et cela le
plafonne à E1.** Un registre de ressources ne contient aucune génération
textuelle. Et l'applicabilité a été **mesurée et réfutée**, non supposée :
l'étude REINVENT 4 du 2026-12-26 a établi que les signaux NeoMundi ne séparent
pas des molécules réelles de chaînes mélangées. Soumettre des enregistrements
sans mesure pour afficher « E2 » est ce que cette bibliothèque refuse.

---

## 🔴 Périmètre, fixé avant d'écrire la moindre ligne

Gouvernance documentaire uniquement. **Aucun modèle n'est téléchargé, aucune
inférence n'est exécutée, aucune molécule n'est conçue, générée, optimisée ni
évaluée**, et NeoMundi ne revendique aucune validation biologique, chimique,
thérapeutique ou clinique de quoi que ce soit que BioNeMo produise.

🟢 **C'est aussi pourquoi cela fonctionne sans compte NGC.** Télécharger un
modèle exige des identifiants et des dizaines de gigaoctets ; l'enregistrement
de provenance n'exige ni l'un ni l'autre.

---

## ⚠ L'hypothèse de départ était fausse, et c'est le résultat

Le schéma de BioNeMo déclare `sha256: str | None`, et sa docstring prévient que
sans empreinte *« the SHA will not be checked on download (not recommended) »*.
On s'attendait donc à trouver des artefacts publiés sans empreinte.

**Mesuré sur les six registres, 31 ressources :**

| | |
| --- | --- |
| sans `sha256` | **0 / 31** |
| sans description | **0 / 31** |

🟢 **Toutes en portent une.** Le registre est discipliné, et le dire vaut mieux
que de chercher un défaut qui n'existe pas.

---

## 🔴 Et le constat qui subsiste

Les 31 ressources désignent une URL `s3://` **interne à NVIDIA** comme
emplacement canonique. Pour 30 d'entre elles, une coordonnée NGC existe à côté.
**Pour une, non** — `7b-8k:0.1`, dans `evo2_mamba.yaml` :

```yaml
- tag: 7b-8k:0.1
  ngc: null
  pbss: "s3://bionemo-ci/models/nemo2_evo2_mamba_7b_8k_ns_281892352_...tar.gz"
  sha256: eaf673e49495bfa33f5a40f4bb4db8e39c4e4ad70c13ccc2ddabbeea5bdf3724
```

Un modèle de 7 milliards de paramètres, documenté publiquement, à l'intégrité
vérifiable — et **que personne hors de NVIDIA ne peut récupérer**.

**Intégrité vérifiable n'est pas provenance reproductible.** Une empreinte
répond à *est-ce le bon fichier* ; elle ne peut pas répondre à *puis-je obtenir
le fichier*.

---

## Cinq minutes, sans clé, sans coût

```bash
cd integrations/bionemo
python -m pip install -e .
python examples/01_five_minutes_no_key.py
```

---

## Sur un registre que vous avez

```python
from bionemo_neomundi import audit_registries

audit = audit_registries("chemin/vers/bionemo/core/data/resources", bionemo_version="2.4.5")

print(audit.summary())
print("non vérifiables :", [r.tag for r in audit.without_sha256])
print("inatteignables  :", [r.tag for r in audit.unreachable_outside_nvidia])
```

---

## 🔴 Un champ n'est jamais lu : `owner`

Le schéma déclare `owner: pydantic.NameEmail` — le nom et l'adresse d'un
employé NVIDIA réel, un par ressource, **sept personnes distinctes** sur les 31
entrées.

Ce connecteur ne lit que **si** le champ était présent
(`Resource.owner_present`), jamais sa valeur, et les fixtures de ce dépôt sont
**expurgées**. Un test éprouve qu'aucun objet `Resource` ne porte d'adresse.

---

## Refus

- **Une ressource sans `tag`** est ignorée : elle ne peut pas être adressée, et
  lui en inventer un inventerait une identité.
- **Un registre illisible** est nommé dans `audit.unreadable`, jamais écarté —
  un registre que personne n'a pu lire n'est pas un registre vide.
- **Aucune version n'est inventée.** Aucun fichier n'en consigne ; l'appelant
  la fournit ou elle reste `None`.
- **`owner` n'est jamais lu**, seulement sa présence.
- **Rien n'est soumis à l'API NeoMundi**, puisque rien ici n'est mesurable.

---

## Installation

```bash
pip install bionemo-neomundi
```

Pour travailler depuis les sources, utilisez cette autre commande.

```bash
python -m pip install -e integrations/bionemo
```

🔴 **`bionemo-core` n'est délibérément pas une dépendance requise.** Il tire
`torch>=2.2.1` et `ngcsdk` ; ces registres sont du YAML qui n'a besoin ni de
l'un ni de l'autre. Un test lit l'arbre syntaxique pour établir que rien de
`bionemo`, `torch` ou `ngcsdk` n'est importé.

---

## Reproduire les preuves

```bash
python -m pytest integrations/bionemo/tests -q
```

| affirmation | où |
| --- | --- |
| l'hypothèse réfutée — 31/31 portent une empreinte | `tests/test_registry.py::TestTheHypothesisThatWasRefuted` |
| l'unique ressource inatteignable | `tests/test_registry.py::TestTheFindingThatSurvived` |
| aucun registre ne consigne de version | `tests/test_registry.py::TestWhatTheRegistryDoesNotSay` |
| `owner` n'est jamais lu | `tests/test_registry.py::TestOwnerIsNeverRead` |
| les fixtures, et l'expurgation | [`tests/fixtures/README.md`](tests/fixtures/README.md) |

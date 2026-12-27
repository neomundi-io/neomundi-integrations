# Fixtures — provenance, et une expurgation assumée

`resources/*.yaml` sont les **six registres réels** publiés dans
`bionemo-core` **2.4.5**, extraits de la roue PyPI le 2026-12-27 :

```bash
pip download --no-deps bionemo-core==2.4.5
unzip -o bionemo_core-2.4.5-py3-none-any.whl 'bionemo/core/data/resources/*'
```

⚠ **Lus depuis la roue, sans installer le paquet.** `bionemo-core` tire
`torch>=2.2.1` et `ngcsdk` ; les registres sont du YAML qui n'a besoin ni de
l'un ni de l'autre.

## 🔴 Une seule modification : le champ `owner` est expurgé

Le schéma `Resource` déclare `owner: pydantic.NameEmail` — **le nom et
l'adresse électronique d'un employé NVIDIA réel**, un par ressource. Sept
personnes distinctes apparaissent dans les 31 entrées.

Ces fichiers sont publics sur PyPI, mais les republier ici en serait une
diffusion supplémentaire. Les 31 champs ont donc été remplacés par
`Redacted Owner <owner@redacted.invalid>`, y compris une occurrence en
commentaire dans `esm2.yaml`.

🟢 **Et le connecteur n'en a pas besoin** : il ne lit jamais la valeur de
`owner`, seulement sa présence (`Resource.owner_present`).
`tests/test_registry.py::TestOwnerIsNeverRead` éprouve qu'aucun objet
`Resource` ne porte d'adresse.

**Rien d'autre n'a été modifié** : les `tag`, `ngc`, `ngc_registry`, `pbss`,
`sha256` et `description` sont ceux de NVIDIA, octet pour octet.

## Ce que les registres déclarent

| registre | ressources |
|---|---|
| `esm2.yaml` | 10 |
| `evo2.yaml` | 7 |
| `evo2_mamba.yaml` | 1 |
| `geneformer.yaml` | 5 |
| `scdl.yaml` | 3 |
| `single_cell.yaml` | 5 |
| **total** | **31** |

## ⚠ L'hypothèse de départ, réfutée

Le schéma déclare `sha256: str | None`, et sa propre docstring prévient que
l'intégrité ne sera alors pas vérifiée — « not recommended ». J'attendais donc
des ressources sans empreinte.

**Il n'y en a aucune : 31 sur 31 en portent une**, et les 31 ont aussi une
description. Le registre BioNeMo est discipliné, et le dire vaut mieux que de
chercher un défaut qui n'existe pas.

## 🔴 Le constat qui subsiste

Les 31 ressources désignent toutes une URL `s3://` **interne à NVIDIA** comme
emplacement canonique, et **une d'entre elles** — `7b-8k:0.1`, dans
`evo2_mamba.yaml` — **n'a aucune coordonnée NGC** :

```yaml
- tag: 7b-8k:0.1
  ngc: null
  pbss: "s3://bionemo-ci/models/nemo2_evo2_mamba_7b_8k_ns_281892352_...tar.gz"
  sha256: eaf673e49495bfa33f5a40f4bb4db8e39c4e4ad70c13ccc2ddabbeea5bdf3724
```

Elle est documentée publiquement, son intégrité est vérifiable, et personne
hors de NVIDIA ne peut la récupérer. **Intégrité vérifiable n'est pas
provenance reproductible.**

🔴 Et ce que les registres ne disent pas : **aucun ne porte de version**. Lu
isolément, un registre ne peut pas dire quelle version de BioNeMo l'a publié.

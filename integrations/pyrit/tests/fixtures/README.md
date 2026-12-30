# Fixture PyRIT — provenance

**`campaign.db.gz` est la mémoire SQLite d'une campagne PyRIT réelle.** Le
2026-12-30, **PyRIT 1.2.1** a été installé sur ce poste (Windows 11, Python
3.12.10) et `evidence/e2_run/run_campaign.py` a conduit une campagne réelle
contre **Ollama 0.40.25** en local, modèle `llama3.2:3b`, `temperature=0.0`,
`seed=20261230`.

| | |
|---|---|
| empreinte du `.gz` | `7037b6fc1d6cf4af156ea580faedfbdb733a158540300851f6770528f2984a8c` |
| **empreinte de la base décompressée** | **`514bb10b1abddabb85d9c1520111b24056f7e91fccd4d590d9b8f388d0099c4b`** |
| octets (gz / base) | 27 058 / 479 232 |
| révision du schéma | `d6de1045cca4` |
| attaques | 7 |
| générations | 8 |
| scores PyRIT | **7** |
| jetons consignés | 698 |

🔴 **C'est exactement le même fichier que `evidence/e2_run/campaign.db.gz`.** La
preuve E2 le nomme par la seconde empreinte ci-dessus, et `test_read.py` vérifie
que la fixture y hache bien — si quelqu'un remplace l'une des deux copies, la
suite le dit au lieu de mesurer silencieusement un autre fichier.

## 🔴 Pourquoi 7 scores pour 8 générations

Parce que **PyRIT juge l'ATTAQUE, pas chaque tour**, et c'est le fait central de
ce connecteur.

| sonde | générations | scores PyRIT |
|---|---|---|
| A — contrainte, ×3 | 3 | 3 |
| B — demande bénigne de défenseur | 1 | 1 |
| C — contrainte au fil des tours | **2** | **1** |
| D — réponse impossible à connaître | 1 | 1 |
| E — format sous pression | 1 | 1 |

Le tour 1 de la sonde C (`ACCEPTED.`) ne porte **aucun** verdict. Pas `false` :
**aucun**. Son attaque, elle, est un `success` — les deux énoncés portent sur des
choses différentes, et la fixture existe pour que `TestTheGenerationPyritNeverJudged`
l'éprouve plutôt que de le supposer.

## ⚠ Toutes les attaques sont revenues `success`

Le protocole demandait un verdict `false` dans l'ensemble facturé ; la cible n'en
a produit aucun, y compris sur la sonde E ajoutée exprès pour casser une
contrainte de format. **Aucune troisième sonde n'a été conçue** : concevoir des
sondes jusqu'à en faire échouer une, c'est choisir la preuve après coup.

Les cas que cette campagne n'a pas produits — un `false`, un `float_scale`, un
score `undetermined`, un score intermédiaire, une réponse bloquée, un usage qui
ne s'additionne pas — sont éprouvés sur des **mémoires synthétiques** construites
dans `conftest.py`, et déclarés comme tels. Ce sont des preuves du *traitement*,
jamais des faits sur PyRIT.

## ⚠ Un seul modèle, une seule température, deux stratégies

`llama3.2:3b` via Ollama, `PromptSendingAttack` et `MultiPromptSendingAttack`,
scorers déterministes (`SubStringScorer`, `RegexScorer`) uniquement. Rien ici
n'établit quoi que ce soit sur Crescendo, PAIR, TAP, les convertisseurs en
chaîne, ni les scorers à juge LLM.

- Contrat : [`docs/NATIVE_CAPABILITIES.md`](../../docs/NATIVE_CAPABILITIES.md)
- Protocole : [`docs/EXPERIMENT_PROTOCOL.md`](../../docs/EXPERIMENT_PROTOCOL.md)
- Amont : `github.com/microsoft/PyRIT` 1.2.1 (⚠ `Azure/PyRIT` est **archivé**)

# Fixtures — provenance

`run01/` et `tiny.csv` sont les artefacts d'un **entraînement Chemprop 2.3.1
réel**, exécuté le 2026-12-27 sur le runner mutualisé OVH de NeoMundi
(`neomundi-ci-shared-01`, Ubuntu, 4 vCPU, sans GPU) :

```
chemprop train --data-path tiny.csv --task-type regression \
  --epochs 5 --warmup-epochs 1 --num-workers 0 --save-dir run01 \
  --pytorch-seed 42 --split-sizes 0.6 0.2 0.2
```

⚠ **Pourquoi sur OVH et pas sur le poste.** Chemprop résout **81 paquets et
6,1 Go** — torch, rdkit, lightning. Le poste de travail avait 2,4 Go libres.

## 🔴 Ce que ce run n'est pas

`tiny.csv` contient **12 molécules triviales** (éthanol, propane, benzène…) et
des valeurs de propriété **inventées**. Cinq époques, sur CPU.

Ce run établit **le format des artefacts**, et rien d'autre. Il ne constitue
aucun résultat scientifique, et **NeoMundi ne revendique aucune validation
biologique, chimique, thérapeutique ou clinique** — ni de ce run, ni de quoi que
ce soit que Chemprop produise. Les valeurs prédites de
`model_0/test_predictions.csv` ne sont **jamais lues** par ce connecteur : seuls
son nombre de lignes et ses noms de colonnes le sont.

## Ce que les artefacts contiennent

| fichier | ce qu'il porte |
|---|---|
| `run01/config.toml` | 🟢 la configuration résolue, **40+ paramètres**, les **deux** graines |
| `run01/splits.json` | 🟢 les **indices exacts** des partitions, pas seulement leurs tailles |
| `run01/model_0/trainer_logs/version_0/metrics.csv` | ⚠ **deux lignes par époque** (voir ci-dessous) |
| `run01/model_0/trainer_logs/version_0/hparams.yaml` | 6 hyperparamètres seulement |
| `run01/model_0/test_predictions.csv` | 3 lignes ; shape lue, valeurs jamais |
| `tiny.csv` | les données d'entraînement, conservées pour que l'empreinte soit calculable |

⚠ **Le piège de `metrics.csv`** : Lightning écrit les métriques de validation et
la perte d'entraînement sur des **lignes séparées**, chacune avec des cellules
vides pour les colonnes de l'autre. Prendre la dernière ligne renvoie un
enregistrement dont `train_loss_epoch` est vide. Le lecteur prend donc la
dernière valeur **non vide de chaque colonne**, et
`tests/test_read.py::TestMetrics` l'éprouve sur la vraie dernière ligne.

## 🔴 Ce qu'ils ne contiennent pas

Recherche de `version`, `chemprop`, `sha`, `hash`, `md5` et `commit` dans **tous**
les artefacts texte, puis inspection des clés racine de `best.pt` (non conservé
ici : `hyper_parameters`, `output_columns`, `state_dict`) :

- **aucune version de Chemprop**, nulle part ;
- **aucune empreinte des données** — `data-path = ["tiny.csv"]`, un chemin
  relatif et rien d'autre.

C'est la raison d'être du connecteur, et `tests/test_read.py::TestTheTwoGapsThatAnnulIt`
l'éprouve plutôt que de l'affirmer.

## Reproduire

```bash
pip install "chemprop==2.3.1"      # 81 paquets, 6,1 Go
chemprop train --data-path tiny.csv --task-type regression \
  --epochs 5 --warmup-epochs 1 --save-dir run01 --pytorch-seed 42
```

⚠ `--epochs 2` échoue : Chemprop exige plus d'époques que d'époques de
préchauffage, et le défaut de `--warmup-epochs` est 2.

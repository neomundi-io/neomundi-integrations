# REINVENT 4 (AstraZeneca) × NeoMundi

[English](README.md) · [Catalogue](../../CATALOG_FR.md) · [Limites](LIMITATIONS.md) · [Ce que cela apporte](VALUE.md) · [Capacités natives](docs/NATIVE_CAPABILITIES.md) · [Applicabilité](docs/APPLICABILITY.md) · [Protocole](docs/EXPERIMENT_PROTOCOL.md)

**Note de recherche** · [Deux fichiers identiques. Où est passé le 123 ?](docs/SEED_PROVENANCE_FR.md)

**Dans deux essais de REINVENT 4.9.34, les deux lancements indiquent 123 et les deux CSV contiennent les mêmes 46 lignes de données. Le JSON indique 123 quand la valeur vient du fichier initial et null quand elle est fournie au lancement.**

**À conserver pour chaque essai**

1. La ligne de commande exacte du lancement, avec tous ses arguments.
2. Le fichier de configuration initial (TOML).
3. La version exacte de REINVENT.
4. Le fichier JSON exporté par REINVENT.
5. Les fichiers de résultats (CSV) et leurs empreintes SHA-256.

Gardez les originaux en lieu sûr. Retirez les secrets et les chemins privés des copies partagées.

**Ce que la campagne MOLECULAR-02 enregistre**

Les outils de la campagne, distincts de ce connecteur, produisent un reçu de lancement (receipt.json). Il conserve les arguments de la commande (args) et la graine inscrite dans le JSON (saved_seed). Dans l’essai C, on retrouve ainsi 123 dans les arguments alors que le JSON indique null. REINVENT seul ne produit pas ce reçu.

Ce connecteur lit le CSV d'échantillonnage, la configuration résolue et les métadonnées du
prior qu'une exécution REINVENT terminée a déjà écrits. Il n'exécute jamais REINVENT, ne
redérive jamais ses verdicts, et ne l'importe pas.

---

## État

| | |
| --- | --- |
| Catégorie | Molecular AI |
| Maturité | expérimental |
| Niveau de preuve | **E2** — 3 observations réelles soumises, 3/3 relues persistées |
| Suite hors ligne | 42 tests, sans clé, sans socket, sans coût |
| Hôte vérifié | `reinvent` **4.9.34**, mode `sampling`, générateur `Reinvent` (LSTM de novo) |
| Prior vérifié | `reinvent_pubchem.prior`, PubChem 2024-06-03, Zenodo 10.5281/zenodo.20701824 |
| SDK NeoMundi | `neomundi` 2.3.1 |
| Exécution réelle | 🟢 2026-12-26 — 3 exécutions soumises et persistées, `measurement_version` 3.8.0, 0,09 CHF |

🟢 **E2 : trois observations réelles, soumises et relues.** Trois exécutions REINVENT
réelles le 2026-12-26, sur le compte de vérification de service avec son garde passé
d'abord, **3/3 relues persistées** sous `measurement_version` 3.8.0.

🔴 **Trois, pas 570.** Une observation est une EXÉCUTION. Une preuve qui aurait soumis une
observation par molécule aurait facturé 190 fois plus et mal décrit ce qui s'est passé.

🔴 **Et aucun SMILES n'est allé dans un champ textuel — dans la preuve comme par défaut.**
L'étude d'applicabilité a conclu que les signaux textuels ne portent aucune information
chimique sur un SMILES ; une exécution E2 qui aurait basculé ce drapeau pour obtenir des
signaux d'apparence plus riche aurait contredit le constat du connecteur lui-même. Ces
observations portent donc la provenance, les comptes, la validité, l'unicité et les
statistiques de NLL, et **aucun signal sémantique**.

⚠ À part, la campagne de 19 exécutions a été mesurée par le moteur **local** — une autre
série, et **pas** partie de cette preuve E2. Voir [LIMITATIONS](LIMITATIONS.md) §2.

---

## Deux choses à comprendre avant tout

### Une observation est une EXÉCUTION, jamais une molécule

Une seule invocation de REINVENT produit des centaines ou des milliers de SMILES en une
passe. Ce ne sont pas des centaines d'interactions indépendantes. Les soumettre ainsi
décrirait mal l'exécution **et** multiplierait un coût facturé par la taille du lot.

L'observation, c'est l'exécution : sa provenance, sa taille, sa validité et son unicité, la
distribution de ses NLL, l'empreinte de son fichier de sortie.

### Un SMILES n'est pas du texte conversationnel, et le défaut le dit

`O=C(CC1CSC(=S)N1Cc1ccc(Cl)c(Cl)c1)Nc1ccc(Cl)cc1` est une notation chimique structurée.
Savoir si un signal d'embedding textuel porte la moindre information chimique à son sujet
est une **question empirique**, et ce connecteur refuse d'en présumer la réponse : par
défaut, aucun SMILES n'atteint le champ `llm_response` de l'API.

`treat_smiles_as_text=True` existe pour que la question puisse être **éprouvée** — et
[docs/APPLICABILITY.md](docs/APPLICABILITY.md) rapporte ce que l'épreuve a trouvé, y
compris là où la réponse est non.

---

## Cinq minutes, sans clé, sans coût, sans REINVENT

L'exemple rejoue de vraies sorties REINVENT versionnées dans ce dépôt. Ni REINVENT, ni
torch, ni clé NeoMundi :

```bash
cd integrations/reinvent4
python -m pip install -e .
python examples/01_five_minutes_no_key.py
```

Il lit trois exécutions réelles — deux sous la même graine, une sous une autre — affiche ce
que le connecteur remettrait pour chacune, puis la comparaison de reproductibilité.

## Contre vos propres exécutions

```python
from reinvent4_neomundi import ReinventRunRecorder, read_run

run = read_run(
    "sampling.csv",  # la sortie de REINVENT
    config_path="_sampling.json",  # ce que `json_out_config` a écrit
    model_file="priors/reinvent.prior",  # pour le model_id et le hash_id
)
outcome = ReinventRunRecorder(submit=False).record(run)
print(outcome.prepared)
```

`config_path` et `model_file` sont facultatifs. Sans eux les molécules sont lues quand
même ; les champs de provenance sont simplement déclarés absents, jamais remplis.

## Installation

```bash
pip install reinvent4-neomundi
```

Pour travailler depuis les sources, utilisez cette autre commande.

```bash
python -m pip install -e integrations/reinvent4
```

Ni `reinvent` ni `torch` ne sont des dépendances : le connecteur lit des fichiers, il
n'exécute pas de modèle. Deux extras facultatifs :

```bash
python -m pip install -e "integrations/reinvent4[rdkit]"        # les contrôles de référence
python -m pip install -e "integrations/reinvent4[provenance]"   # lire le model_id d'un .prior
```

🔴 **RDKit est une référence, jamais un correcteur.** Quand RDKit et REINVENT divergent sur
la validité d'une molécule, **les deux réponses sont conservées** et le désaccord est
compté. Sans RDKit, chaque champ de référence reste `None` — « non mesuré », jamais « zéro ».

## Ce que le connecteur transmet

| Champ | Contenu |
| --- | --- |
| `model_name` | Identifiant du modèle lu dans le fichier du modèle |
| `metadata.reinvent_*` | Type d’exécution, générateur, graine enregistrée, appareil, stratégie, température, quantité demandée, empreinte du CSV et version |
| | Nombre de molécules, validité, unicité, squelettes distincts, désaccords et statistiques de vraisemblance |
| `response_length` | Longueur totale des chaînes SMILES. Leur texte reste local par défaut. |

Une mesure indisponible reste à `null`.

## Ce que la campagne a établi, en l'exécutant

🟢 **Reproductibilité sur l’échantillon testé.** Six paires
d'exécutions sous graine déclarée : Jaccard 1,0, sorties identiques au bit près. Et sur 114
paires à graines différentes ou absentes, couvrant les 3 102 molécules des 16 exécutions
mesurées, le recouvrement était
**0,0000 à chaque fois** — pas une molécule tirée deux fois.

**Origine de la graine.** Lors de la qualification antérieure, la graine 42 fournie en ligne de commande apparaissait également sous la forme null dans le JSON. Cet essai est distinct des essais avec la graine 123 décrits plus haut.

**Un test distinct sur la température**

Les essais A et B ont produit des CSV identiques avec deux températures, 0,5 et 2,0. Dans REINVENT 4.9.34, le code applique ce réglage uniquement aux modèles Transformer. Cet essai portait sur un seul modèle LSTM et une seule graine. Ce résultat est donc attendu et ne fait pas partie du signalement sur la graine. [Voir le code](https://github.com/MolecularAI/REINVENT4/blob/0f075b349ed22015e0406350c6f426701bb0815d/reinvent/runmodes/setup_sampler.py#L34-L54)

## Coût

🔴 **Toute observation soumise est une mesure facturée.** `submit=False` est le défaut :
aucun socket, rien de facturé. Une exécution est une observation : un échantillonnage de
10 000 molécules coûte une mesure, pas dix mille.

## Refus

1. L'exécution n'a produit aucune molécule : il n'y a rien à observer, rien n'est soumis.
2. `reinvent_seeded` vaut `true` si la configuration indique une graine, même zéro.
   Si le fichier, le champ ou la valeur manque, `reinvent_seed` et `reinvent_seeded` valent `null`.
   Les clients doivent conserver cet état inconnu. Ces champs ne prouvent pas que la graine a été appliquée.
3. RDKit est absent : unicité, squelettes et contrôle de référence sont déclarés non
   mesurés, jamais zéro.
4. Un SMILES n'est jamais placé dans un champ textuel sauf si `treat_smiles_as_text=True`
   a été posé délibérément, et la charge utile enregistre que ce fut le cas.
5. Le moteur de mesure a échoué : l'échec est rapporté avec sa classe d'exception et jamais
   son message — et le script appelant n'est pas touché.

## Sécurité et périmètre

La campagne et les exemples utilisent un prior de novo **sans objectif, sans fonction de
score, sans optimisation d'aucune propriété et sans cible**. Rien n'optimise la toxicité et
rien ne produit de voie d'accès à une substance.

🔴 **Aucune mesure NeoMundi ne vaut validation chimique, biologique, clinique ou
réglementaire.** La reproductibilité numérique d'une génération ne dit rien de la
synthétisabilité, de la stabilité, de l'utilité ni de l'innocuité d'une molécule. Un
Jaccard de 1,0 signifie que deux exécutions ont produit les mêmes chaînes de caractères.

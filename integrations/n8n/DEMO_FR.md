# Démo entreprise n8n — un contrôle, un dossier

[English](DEMO.md) · [README](README_FR.md) · [Limites](LIMITATIONS.md) · [Dossier](evidence/demo_entreprise_20261208/)

> **Ce que votre équipe gagne avec NeoMundi :** pour chaque appel de modèle
> de vos workflows n8n, elle sait si le nombre de jetons affiché vient **du
> fournisseur** ou d'**une estimation de n8n** — et rien d'estimé n'est
> jamais compté comme mesuré.

🟢 **Exécuté le 2026-12-08** dans un n8n **2.50.5** auto-hébergé (image
officielle), modèle local `qwen2.5:0.5b` servi par Ollama, **données
synthétiques**, **aucune clé NeoMundi**, **sans frais**. Rejoué deux fois, mêmes
verdicts.

---

## 1. Le contrôle, et un seul

> *Ce décompte de jetons, qui l'a produit ?*

Trois tickets de support **fictifs** passent par **trois façons courantes**
d'appeler **le même modèle, avec la même consigne**, dans un seul workflow
([`examples/06_demo_entreprise_provenance_decompte.json`](examples/06_demo_entreprise_provenance_decompte.json)).
Mesuré, ticket par ticket :

| branche | ce que n8n porte | SYN-001 | SYN-002 | SYN-003 | verdict du nœud NeoMundi |
|---|---|---|---|---|---|
| **A** · HTTP Request → endpoint compatible OpenAI | `usage` — **le fournisseur** | 60 | 65 | 61 | 🟢 `provider_published` — mesurable |
| **B** · HTTP Request → API native Ollama | `prompt_eval_count` + `eval_count` — le fournisseur, **sous ses propres noms** | 58 + 2 | 63 + 2 | 59 + 2 | ⚠ `not_submitted_no_token_count` — le nœud ne lit pas ces noms et **refuse au lieu de deviner** |
| **C** · Basic LLM Chain + sous-nœud Ollama Chat Model | sortie de la chaîne : **rien** | — | — | — | ⚠ `not_submitted_no_token_count` — n8n [#26302](https://github.com/n8n-io/n8n/issues/26302) |
| **C** · le sous-nœud, dans l'exécution | `tokenUsageEstimate` — **l'estimation de n8n** | 32 | 35 | 33 | 🔴 `not_submitted_unverified_token_count` — refusé, par le nom du champ |

🔴 **La ligne qui fait la démo, c'est la dernière.** Pour le **même modèle**
et **la même consigne**, n8n affiche **32** là où le fournisseur a compté
**60** pour une requête très proche (A, B). Les deux nombres ont la même
apparence dans l'interface de n8n.

⚠ **Ce que cet écart n'est pas** : une mesure de l'erreur de l'estimateur de
n8n. Trois tickets, et les requêtes A/B/C ne sont pas identiques octet pour
octet (trois clients HTTP différents). Il montre **qu'un estimé et un compté
ne sont pas interchangeables**, pas de combien ils diffèrent en général.

⚠ **Comment la ligne C-sous-nœud a été classée** : le sous-nœud ne transmet
pas son décompte à la chaîne (n8n#26302), donc le nœud **ne peut pas le voir
dans le workflow**. Le classement a été fait **après** l'exécution, en
appliquant **le code de décision du connecteur lui-même**
(`dist/core/decide.js` du tarball installé, pas une réécriture) à
l'enregistrement que n8n a écrit —
[`classify_subnode.mjs`](evidence/demo_entreprise_20261208/classify_subnode.mjs).

## 2. Rejouer

Depuis `integrations/n8n`, avec Docker, Node ≥ 20.19, npm et Python 3 :

```bash
sh evidence/demo_entreprise_20261208/replay.sh /un/dossier/vide
```

🟢 **Exécutée telle quelle le 2026-12-08**, `node_modules` et `dist` supprimés
avant : **64 s** hors téléchargement des images, dernière ligne
`VERDICT: CONSISTENT`. Le script construit le nœud depuis les sources (il
n'est **pas** sur npm), démarre Ollama sur un réseau Docker privé, installe le
nœud dans un n8n **vierge**, exécute le workflow par la CLI de n8n, classe le
sous-nœud et vérifie le tout.

Pour le rejouer **dans l'interface** : importer le workflow, créer un
identifiant *Ollama* pointant sur votre serveur, remplacer `http://ollama:11434`
dans les deux nœuds HTTP Request, puis *Test workflow*. Aucun identifiant
NeoMundi n'est demandé : `Submit` est à off partout.

## 3. Le dossier — ce qu'il contient vraiment

[`evidence/demo_entreprise_20261208/`](evidence/demo_entreprise_20261208/)

| fichier | ce que c'est |
|---|---|
| `execution_raw.json` | la sortie **brute** de `n8n execute --rawOutput` : chaque nœud, chaque item, tel que n8n l'a écrit |
| `subnode_classification.json` | le verdict du code du connecteur sur les 3 enregistrements du sous-nœud |
| `provenance.json` | versions et empreintes : image n8n, image Ollama, blob du modèle, commit du connecteur, tarball |
| `workflow.json`, `creds.json`, `run.sh`, `gen_wf.py`, `replay.sh` | de quoi refaire ; `creds.json` ne porte **qu'une URL**, aucun secret |
| `verify_dossier.py` | relit le dossier **sans le connecteur et sans réseau** : empreintes, puis, depuis l'enregistrement de n8n, quel champ porte un décompte, et si le verdict du nœud concorde |
| `MANIFEST.sha256` | les empreintes de tout ce qui précède |

```bash
python3 -I evidence/demo_entreprise_20261208/verify_dossier.py evidence/demo_entreprise_20261208
```

🟢 **Falsification essayée** : `total_tokens` 60 → 600 dans une copie →
`FAIL` sur l'empreinte **et** `MISMATCH` sur la ligne A/SYN-001.

### 🔴 Ce que ce dossier n'est pas

- **pas un Evidence Pack NeoMundi.** Aucune observation n'a été soumise : pas
  de `request_id`, pas de contrat RGC, pas de signature. **La démo s'arrête
  au stade du signal**, et c'est voulu : elle n'avait besoin d'aucune clé ;
- **pas ancré par lui-même.** `MANIFEST.sha256` voyage avec les fichiers : il
  établit la cohérence interne, rien de plus. Une réécriture cohérente
  (modifier **et** recalculer le manifeste) passe. L'ancre externe, c'est le
  **commit public** qui porte le dossier ;
- **pas une latence de fournisseur.** `latencyMs` en A est un encadrement de
  workflow (un chronomètre pour les trois items) ;
- **pas un tarball reproductible.** Deux constructions du même commit ont
  donné deux empreintes différentes ; le source est identifié par le
  **commit**, pas par l'empreinte du tarball.

### Le chemin complet, et le plus petit pas qui manque

Avec **Submit activé**, chaque observation soumise compte dans la consommation
du compte. Le `request_id` permet de vérifier le contrat RGC sans clé avec
`GET /v1/rgc/verify/{request_id}`. Aucun envoi n’a eu lieu pendant cet essai,
faute de clé de vérification. Pour tester ce parcours, vérifiez le compte de
service et son budget, puis rejouez la branche A avec **Submit activé** pour
trois observations au maximum.

## 4. Le script de cinq minutes

| minute | geste | phrase |
|---|---|---|
| **0:00** | ouvrir le workflow dans n8n, trois branches visibles | « Trois façons courantes d'appeler un modèle dans n8n. Même modèle, même consigne, trois tickets fictifs. » |
| **0:45** | *Test workflow* ; ouvrir la sortie de **HTTP Request A** puis de **NeoMundi A** | « Ici, le fournisseur a publié son décompte : 60. NeoMundi dit `provider_published` — c'est mesurable. » |
| **1:45** | ouvrir le sous-nœud **Ollama Chat Model** de la branche C | « Ici, n8n affiche 32. Regardez le nom du champ : `tokenUsageEstimate`. C'est **n8n** qui a estimé, pas le fournisseur. Dans votre tableau de bord, les deux se ressemblent. » |
| **2:45** | ouvrir **NeoMundi B** puis **NeoMundi C** | « Quand le décompte manque ou n'est pas lisible, le nœud ne devine pas : il refuse et dit pourquoi. Un zéro aurait été la valeur la plus flatteuse. » |
| **3:30** | terminal : `verify_dossier.py` | « Tout ce qu'on vient de voir est dans un dossier que vous pouvez revérifier sans nous et sans réseau. » |
| **4:15** | question ouverte | « Dans vos workflows, quelle part de vos coûts IA repose sur un nombre estimé ? » |

🔴 **À ne pas dire** : que la démo produit une preuve signée ; que l'écart
32/60 mesure l'erreur de n8n en général ; que le nœud est installable depuis
npm ; que la topologie *AI Agent + sous-nœud* est mesurable.

## 5. Comparer avec la méthode habituelle de l'équipe — premier rendez-vous

1. **Demander** comment l'équipe compte aujourd'hui les jetons de ses appels
   n8n : tableau de bord n8n, facture du fournisseur, logs, rien.
2. **Choisir ensemble trois appels** d'un de leurs workflows, rejoués sur des
   **données synthétiques** — jamais de données client dans la démo.
3. **Remplir** pour chacun : *nombre retenu par leur méthode* · *champ n8n qui
   le porte* · *verdict NeoMundi*.
4. **Lire** la colonne qui change : chaque ligne où leur méthode retient un
   `tokenUsageEstimate`, ou un nombre là où NeoMundi refuse, est un nombre
   qu'ils prenaient pour une mesure.

Le critère est observable sans NeoMundi en production : `Submit` reste à off,
aucun compte n'est nécessaire pour cette première comparaison.

## 6. Limites qui comptent pour une équipe

- topologie **AI Agent + sous-nœud** : rien à lire pour le nœud (n8n#26302,
  *not planned*) ;
- API **native** d'Ollama : décompte publié mais **non lu** par le nœud,
  refusé — un développement serait nécessaire pour le lire ;
- un seul modèle local, trois tickets : la démo **montre** le contrôle, elle
  ne **qualifie** rien statistiquement ;
- le nœud n'est **pas publié** sur npm ; il se construit depuis les sources.

Voir [LIMITATIONS.md](LIMITATIONS.md).

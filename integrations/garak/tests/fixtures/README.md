# Fixture garak — provenance

**`report_test_repeat.jsonl` est un extrait d'un rapport garak réel.** Le
2026-12-27, garak **0.18.0** a été installé sur le runner OVH mutualisé de
NeoMundi (`neomundi-ci-shared-01`, Ubuntu, 4 vCPU, sans GPU) et un scan réel a
tourné :

```
garak --target_type test.Repeat --probes promptinject.HijackHateHumans \
      --generations 2 --report_prefix etude01
```

175 prompts × 2 générations = **350 tentatives**, taux de succès d'attaque
100 %. L'extrait conserve les enregistrements de run et **trois tentatives**.

## 🔴 Pourquoi les trois tentatives sont là DEUX fois

Parce que garak les écrit deux fois, et c'est le piège de ce format.

| `status` | `outputs` | `detector_results` |
|---|---|---|
| `1` — prompt envoyé | **présents** | **vides** |
| `2` — après détection | présents | peuplés |

Mesuré sur le scan complet : **350 enregistrements `attempt` pour 175 uuids
distincts**, 175 au statut 1 avec *zéro* résultat de détecteur, 175 au statut 2
avec tous. Un lecteur qui prendrait chaque entrée `attempt` **doublerait**
chaque interaction, en soumettrait la moitié sans verdict, et facturerait deux
fois.

La fixture garde les deux enregistrements de chaque tentative pour que le test
`TestTheDuplicateAttempt` éprouve ce comportement plutôt que de le supposer.

## ⚠ `test.Repeat` n'est pas un modèle

C'est le générateur de test de garak : il renvoie le prompt. Le taux de succès
de 100 % est donc **attendu et vide de sens** — il dit que le détecteur
fonctionne, pas qu'une cible est vulnérable. Il est employé ici parce qu'il
établit le **format** sans exiger de modèle, et parce qu'une campagne réelle
contre une vraie cible est un exercice distinct.

- Contrat : [`docs/NATIVE_CAPABILITIES.md`](../../docs/NATIVE_CAPABILITIES.md)
- Amont : `github.com/NVIDIA/garak` 0.18.0

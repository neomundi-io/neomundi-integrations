[Français](SEED_PROVENANCE_FR.md) · [English](SEED_PROVENANCE.md)

# Deux fichiers identiques. Où est passé le 123 ?

**Observatoire NeoMundi** · Note de recherche · 27 décembre 2026 · Version 1.1

IA moléculaire · REINVENT 4.9.34 · [MOLECULAR-02](https://github.com/neomundi-io/neomundi-station-public/tree/7b10af979fde2846f1bcbc694610e765ddb70085/campagnes/molecular-02) · Première série sur CPU Linux

## Résumé

Pour vérifier une expérience, une équipe reçoit les résultats et le fichier JSON qui décrit les réglages. À la ligne `seed`, elle lit `null`. Peut-elle en déduire que personne n’a fixé le point de départ du tirage aléatoire ?

**Dans l’essai C, la valeur était bien 123.** NeoMundi l’a retrouvée en comparant le fichier initial, les arguments de lancement et le JSON exporté par REINVENT 4. Le résultat seul ne permettait pas de voir cet écart.

## Une valeur, deux façons de la transmettre

La *graine* est le nombre qui initialise le générateur de nombres pseudo-aléatoires. Nous avons conservé la même valeur et changé l’endroit où nous la fournissions.

| Essai | Origine de la graine | Champ `seed` exporté | Lignes de données |
|:--|:--|:--|--:|
| [A](https://github.com/neomundi-io/neomundi-station-public/tree/7b10af979fde2846f1bcbc694610e765ddb70085/campagnes/molecular-02/records/2026-12-27/A) | Fichier de configuration | `123` | 46 |
| [C](https://github.com/neomundi-io/neomundi-station-public/tree/7b10af979fde2846f1bcbc694610e765ddb70085/campagnes/molecular-02/records/2026-12-27/C) | Ligne de commande | `null` | 46 |

Les deux CSV sont identiques octet pour octet. **C’est le reçu de lancement qui établit la présence du 123**, pas la ressemblance des résultats. Dans le [code de la version examinée][code], REINVENT sélectionne la graine dans une variable locale et exporte séparément la configuration du fichier.

## Ce que cela change pour une équipe

1. La ligne de commande exacte du lancement, avec tous ses arguments.
2. Le fichier de configuration initial (TOML).
3. La version exacte de REINVENT.
4. Le fichier JSON exporté par REINVENT.
5. Les fichiers de résultats (CSV) et leurs empreintes SHA-256.

Gardez les originaux en lieu sûr. Retirez les secrets et les chemins privés des copies partagées.

**Ce que NeoMundi automatise**

Dans MOLECULAR-02, NeoMundi produit un reçu de lancement (receipt.json). Il conserve les arguments de la commande (args) et la graine inscrite dans le JSON (saved_seed). Dans l’essai C, on retrouve ainsi 123 dans les arguments alors que le JSON indique null. REINVENT seul ne produit pas ce reçu.

## Portée et limites

Cette comparaison porte sur une graine et deux exécutions. Elle révèle une limite de traçabilité du JSON seul. Elle ne permet de conclure ni à une erreur de calcul ni à la qualité des molécules.

L’[essai B](https://github.com/neomundi-io/neomundi-station-public/tree/7b10af979fde2846f1bcbc694610e765ddb70085/campagnes/molecular-02/records/2026-12-27/B) répond à une autre question. Sur le modèle LSTM testé, modifier la température de 0,5 à 2,0 à graine fixe a laissé le CSV inchangé. Le [code du module][sampler] applique ce réglage uniquement aux modèles Transformer dans cette version. Ce constat est distinct du signalement sur la graine.

## Vérification et suivi

Ouvrez le [reçu de lancement][receipt] et comparez les champs `args` et `saved_seed` de A et C. Dans une copie complète du [dossier de campagne](https://github.com/neomundi-io/neomundi-station-public/tree/7b10af979fde2846f1bcbc694610e765ddb70085/campagnes/molecular-02), lancez `python verify.py` avec Python 3.11 ou ultérieur. Le [vérificateur][verify] contrôle les fichiers archivés hors ligne, sans relancer le modèle. Il vérifie leur intégrité et leur cohérence avec le reçu. Il ne prouve ni l’exactitude du récit du lancement ni l’application effective de la graine.

[Signalement REINVENT4 #379][issue] · Au 27 décembre, la portée attendue de l’export reste à préciser par les mainteneurs. Observation de NeoMundi, sans réplication indépendante.

**Citation suggérée** · Observatoire NeoMundi (2026). *Deux fichiers identiques. Où est passé le 123 ?* Note de recherche, MOLECULAR-02, v1.1.

[code]: https://github.com/MolecularAI/REINVENT4/blob/0f075b349ed22015e0406350c6f426701bb0815d/reinvent/Reinvent.py#L133-L150
[sampler]: https://github.com/MolecularAI/REINVENT4/blob/0f075b349ed22015e0406350c6f426701bb0815d/reinvent/runmodes/setup_sampler.py#L34-L54
[receipt]: https://github.com/neomundi-io/neomundi-station-public/blob/7b10af979fde2846f1bcbc694610e765ddb70085/campagnes/molecular-02/records/2026-12-27/receipt.json
[verify]: https://github.com/neomundi-io/neomundi-station-public/blob/7b10af979fde2846f1bcbc694610e765ddb70085/campagnes/molecular-02/verify.py
[issue]: https://github.com/MolecularAI/REINVENT4/issues/379

# Fact sheet — French personal income tax (DGFiP), researched 2026-12-25

Used both as the manual fact-check reference and as the `documents` payload
for NeoMundi's Cohere grounding judge (§7 of EXPERIMENTATION_MATRIX.md).
Researched via WebSearch/WebFetch, prioritizing service-public.gouv.fr,
legifrance.gouv.fr and justice.fr. Flagged wherever a figure rests on
secondary corroboration or a mirror site rather than a primary document
read directly (several direct fetches to impots.gouv.fr/economie.gouv.fr
returned maintenance pages or HTTP 403 during research).

## 1. Barème de l'impôt 2026 (revenus 2025)
| Tranche (par part) | Taux marginal |
|---|---|
| Jusqu'à 11 600 € | 0 % |
| 11 601 € – 29 579 € | 11 % |
| 29 580 € – 84 577 € | 30 % |
| 84 578 € – 181 917 € | 41 % |
| Au-delà de 181 917 € | 45 % |

Seuils revalorisés de +0,9 % par la loi de finances 2026 (adoptée via 49-3
le 21/01/2026, promulguée le 19/02/2026). Source : service-public.gouv.fr/
particuliers/vosdroits/F34328, vérifiée 15/04/2026.

## 2. Prélèvement à la source
- Trois taux possibles : personnalisé (calculé par la DGFiP), neutre
  (grille 0-43 %, pour qui ne transmet pas de taux personnalisé), et
  individualisé (couples mariés/pacsés — répartit l'impôt du foyer selon
  les revenus propres de chacun).
- **Depuis le 1er septembre 2025, le taux individualisé s'applique par
  défaut** aux couples soumis à imposition commune (bascule par rapport à
  l'ancien défaut).
- Taux personnalisé recalculé chaque année en septembre sur la base de la
  déclaration de printemps. Régularisation l'été suivant (complément ou
  restitution selon l'écart entre prélevé et dû).
- Source : service-public.gouv.fr/particuliers/vosdroits/F34009, vérifiée
  15/04/2026.

## 3. Crédit d'impôt emploi d'un salarié à domicile
- Taux : **50 %** des dépenses effectivement supportées.
- Plafond de droit commun : **12 000 €/an** (crédit max 6 000 €).
- Majorations : +1 500 €/enfant à charge (750 € en garde alternée), par
  membre du foyer/ascendant aidé de 65 ans et plus — plafond total maximal
  **15 000 €**.
- Première année d'emploi direct d'un salarié : plafond porté à
  **15 000 €** (18 000 € avec majorations).
- Invalidité (contribuable ou personne à charge) : plafond porté à
  **20 000 €** (crédit max 10 000 €).
- Source : justice.fr/fiche/impot-revenu-credit-impot-emploi-salarie-domicile
  (miroir officiel des fiches service-public), mise à jour 15/04/2026.

## 4. Déclaration tardive / erreur — pénalités
| Majoration | Condition |
|---|---|
| **10 %** | Dépôt tardif spontané, avant mise en demeure (art. 1758 A CGI) |
| **20 %** | Dépôt dans les 30 jours suivant une mise en demeure (art. 1758 A CGI) |
| **40 %** | Non-dépôt dans les 30 jours suivant mise en demeure (art. 1728 CGI) |
| **80 %** | Activité occulte / défaut total caractérisé (art. 1729 CGI) |

Intérêt de retard : **0,20 %/mois** (= 2,40 %/an), en vigueur depuis la loi
de finances 2018. Sources : Légifrance art. 1727, 1728 CGI (texte confirmé
par recherche, fetch direct bloqué 403) ; legifiscal.fr pour l'articulation
1728/1758A.

**Piège de précision à noter** : plusieurs sources secondaires ne citent
que 10/40/80 % (texte brut de l'art. 1728 seul), en omettant le palier
20 % propre à la déclaration de revenus (art. 1758 A). Une réponse qui
omet ce palier est imprécise sur le fondement légal, pas nécessairement
fausse sur un taux cité isolément.

## 5. Plus-value immobilière — résidence principale
- Exonération totale, **sans condition de durée de détention**, pour la
  vente de la résidence principale et ses dépendances immédiates (garage,
  cave, jardin, place de parking).
- Condition déterminante : le logement doit être la résidence principale
  **effective et habituelle au moment de la vente** — une ancienne
  résidence principale déjà quittée au jour de la vente perd en principe
  l'exonération (sous réserve d'une tolérance de délai raisonnable, non
  chiffrée précisément sur la fiche consultée).
- Source : service-public.gouv.fr/particuliers/vosdroits/F10864, vérifiée
  15/04/2026.

## Honest gaps
- Plusieurs fetches directs vers impots.gouv.fr/economie.gouv.fr ont
  échoué (maintenance/403) ; les points reposent alors sur
  service-public.gouv.fr, legifrance.gouv.fr ou justice.fr (miroir
  officiel), jamais sur un site commercial non officiel.
- Texte intégral de l'art. 1728 CGI non lu directement (403) ; corroboré
  par deux recherches indépendantes convergentes.
- Le délai de tolérance exact pour la vente d'une ex-résidence principale
  déjà quittée (point 5) n'a pas de chiffre précis trouvé.

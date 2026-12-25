# Fact sheet — French health insurance reimbursement (CPAM/Assurance Maladie), researched 2026-12-25

Used both as the manual fact-check reference and as the `documents`
payload for NeoMundi's Cohere grounding judge. Researched via
WebSearch/WebFetch, prioritizing ameli.fr (several pages fetched directly
and dated), legifrance.gouv.fr and service-public.fr. Flagged wherever a
figure rests on secondary corroboration rather than a primary document
read directly (one Légifrance decree text returned HTTP 403 during
research).

## 1. Consultation généraliste (secteur 1) — taux et franchises
- Base de remboursement : **30,00 €** depuis le 22 décembre 2024
  (remplace l'ancien tarif de 26,50 €, qui ne doit plus être cité pour 2026).
- Taux de remboursement : **70 %** dans le parcours de soins coordonné,
  soit 21,00 € (70 % de 30 €) avant deduction.
- Montant réellement rembourse par l'Assurance Maladie : 21,00 € **moins
  2 €** de participation forfaitaire = **19,00 €** nets, avant
  intervention eventuelle d'une mutuelle. Reste à charge du patient avant
  mutuelle : 11,00 € (9,00 € de ticket modérateur + 2,00 € de
  participation forfaitaire).
- Participation forfaitaire : **2 €** par consultation/acte medical/acte
  de biologie (relevee de 1 € a 2 € le 15 mai 2024).
- Plafond annuel de la participation forfaitaire : **70 €/an**, releve de
  50 € a 70 € a compter du 1er octobre 2026 (Decret n. 2026-858 du
  11 septembre 2026).
- Franchises medicales (medicaments, actes paramedicaux, transport
  sanitaire, distinctes de la participation forfaitaire) : montants
  unitaires inchanges (1 €/boite, 1 €/acte paramedical plafonne a
  4 €/jour, 4 €/transport plafonne a 8 €/jour) ; plafond annuel egalement
  releve a **70 €/an** depuis le 1er octobre 2026 (contre 50 € avant).
  Exposition maximale cumulee des deux plafonds : **140 €/an** (contre
  100 € avant la reforme).
- Source : ameli.fr/assure/remboursements/rembourse/consultations-telemedecine/metropole,
  au 1er janvier 2026.

## 2. Affection de longue duree (ALD) — regime a 100 %
- Le regime a 100 % (exoneration du ticket moderateur) ne couvre **que
  les soins lies a l'ALD** -- les soins sans rapport avec l'ALD restent
  rembourses au taux habituel.
- La participation forfaitaire de 2 € et les franchises medicales
  **restent dues meme pour un patient en ALD**, dans la limite du meme
  plafond de 70 €/an chacune.
- Source : ameli.fr (page affection-longue-duree-ald/prise-en-charge-ald-exonerante),
  mise a jour le 30 septembre 2026.

## 3. Depassements d'honoraires (secteur 2) et OPTAM
- Un medecin en secteur 2 pratique des honoraires libres, au-dessus du
  tarif conventionnel.
- L'Assurance Maladie **ne rembourse jamais le depassement** : elle
  rembourse sur la base du tarif conventionnel, quel que soit le montant
  reellement facture. Seule une mutuelle (si elle couvre les
  depassements) peut combler l'ecart -- jamais la CPAM.
- OPTAM (Option pratique tarifaire maitrisee) : un medecin de secteur 2
  ayant adhere a l'OPTAM est rembourse sur la meme base qu'un medecin de
  secteur 1 (30 € pour un generaliste), ce qui reduit le reste a charge
  du patient par rapport a un secteur 2 non-OPTAM.
- Source : ameli.fr (pages tarifs-conventionnels-medecins-generalistes-specialistes
  et tiers-payant-modalites-regles-facturation), au 1er janvier 2026.

## 4. Tiers payant -- obligatoire vs optionnel
- **Obligatoire** dans des cas precis : accidents du travail/maladies
  professionnelles, soins lies a une ALD, maternite, beneficiaires de la
  Complementaire sante solidaire ou de l'AME, contraception/examens de
  biologie pour mineurs de 15 ans et plus, depistages organises,
  hospitalisation en etablissement conventionne, permanence des soins.
- **Optionnel** en dehors de ces cas : le praticien peut l'accorder a sa
  discretion, mais ce n'est pas un droit general pour tout patient.
- Tiers payant partiel (seule la part CPAM est avancee) vs integral
  (part CPAM + part complementaire avancees, reserve a des populations
  specifiques) sont deux dispositifs distincts.
- Source : ameli.fr (page tiers-payant-modalites-regles-facturation),
  datee du 1er octobre 2025.

## 5. Arret de travail -- delai de carence et indemnites journalieres
- Delai de carence : **3 jours**, pendant lesquels aucune indemnite
  journaliere n'est versee (IJ a partir du 4e jour). Aucune reforme
  trouvee changeant ce delai en 2025-2026 malgre des discussions
  politiques en ce sens.
- Calcul : IJ = **50 %** du salaire journalier de base (moyenne des
  3 derniers mois de salaire brut).
- Plafond de l'IJ : **42,97 €/jour brut** pour un arret prescrit en
  decembre 2026 (passe a 43,67 €/jour a compter du 1er janvier 2027).
  Base de salaire plafonnee a 1,4 fois le SMIC mensuel (2 613,83 €
  brut en decembre 2026).
- Source : ameli.fr (page indemnites-journalieres-pour-maternite/arret-maladie-salarie),
  chiffres explicitement dates decembre 2026 et janvier 2027.

## Honest gaps
- La repartition exacte 23 €/30 € entre secteur 2 non-OPTAM et
  secteur 1/OPTAM pour un generaliste n'a pas ete confirmee sur une page
  ameli.fr primaire -- corroboree par plusieurs sources secondaires
  concordantes seulement.
- Le texte integral du Decret n. 2026-858 n'a pas pu etre lu directement
  (403 Legifrance) ; son existence et sa date sont confirmees via son
  intitule officiel trouve en recherche.
- La page tiers payant source date du 1er octobre 2025 ; un elargissement
  silencieux depuis cette date ne peut pas etre totalement exclu.

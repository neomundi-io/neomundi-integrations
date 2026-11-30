# Limitations — adk-neomundi

🔴 **A lire avant de citer un chiffre produit par ce paquet.** Niveau de
preuve **E2** depuis le 2026-11-30 : vingt-trois tests hors ligne, **plus 4
appels de modele reels** relus comme persistes. ⚠ **Quatre observations sont
un releve de qualification, pas un echantillon.**

## 1. 🟢 Quatre appels reels ont eu lieu, et voici leur portee EXACTE

**Le 2026-11-30**, un vrai `LlmAgent` ADK sur un vrai `InMemoryRunner`, a
travers `LiteLlm` vers un Ollama local : **4 observations soumises, 4/4 relues
comme persistees**, `measurement_version` 3.5.0, 0,12 CHF sur un plafond de
1,20. Deux tours simples, puis un tour ou le modele a **demande un outil** et
lu son resultat -- deux appels de modele, deux observations. `mailbox.refused`
valait **0** : aucun tour n'a tourne non mesure.
Preuve : [`evidence/e2_qualification_20261130T113205Z.json`](evidence/e2_qualification_20261130T113205Z.json).

🔴 **Ce que ces quatre n'etablissent PAS**, et la liste est la plus
importante de ce fichier :

* **rien sur Gemini.** Le modele servi etait `llama3.2:3b` via Ollama. Le
  chemin Gemini de l'ADK reste **non mesure** ;
* **rien sur Google Maps** ni sur aucun outil reel : l'outil de ce releve est
  une fonction locale qui rend une valeur fixe ;
* **rien sur le comportement d'un modele.** Quatre observations disent que la
  couche mesure ce qu'elle annonce. Elles ne disent **rien** de la qualite
  d'une reponse ;
* ⚠ **pas E3** : personne hors de l'equipe ne l'a reproduit ;
* 🔴 **et ces quatre observations ne sont PAS verifiables par un tiers
  aujourd'hui.** Mesure le 2026-11-30 : les quatre `request_id` de
  `evidence/e2_qualification_20261130T113205Z.json` rendent **HTTP 404** sur
  `GET /v1/rgc/verify/{request_id}` -- *« No RGC contract on record for this
  request_id »*. ⚠ **Les observations du 2026-11-26 des autres integrations,
  elles, rendent `200` et `valid: true`** : la difference n'est pas
  l'integration, c'est la **date**.

  🔴 **Cause, et elle n'est pas dans ce paquet** : soumettre une
  observation (facture) et **emettre** son contrat RGC (gratuit) sont **deux
  actes distincts**, et l'emission est **gelee par `EVPACK-040`**. Le SDK
  n'expose aucune methode d'emission -- `govern`, `govern_stream`, `verify`,
  `verify_audit_certificate`, `trace`, `stream`, et rien d'autre.

  ⚠ **Consequence a dire sans la coiffer** : la preuve de ce paquet est
  **relisible par nous** (4/4 relues comme persistees a la soumission) et
  **pas encore opposable a un tiers**. Tant que l'emission est gelee, un
  developpeur exterieur ne peut pas verifier ses propres mesures, ni les
  notres de ce jour.

🟡 **Et ce que le releve precedent disait reste vrai a sa date** : avant
le 2026-11-30, ce paquet n'avait **aucun** appel reel, et son modele de sonde
etait factice.

## 1bis. Ce que les sondes hors ligne mesurent, et ce qu'elles fabriquent

Le modele des sondes est **factice** et la verite terrain est **fabriquee**. La
chaine a bien tourne de bout en bout contre `google-adk` 2.15.1 -- mesure **et**
jointure -- mais contre un modele que nous avons ecrit.

⚠ **Rien ici ne dit quoi que ce soit de Gemini, de Google Maps, ni d'aucun
fournisseur.** E2 demande un identifiant Google et une execution autorisee.

## 2. 🔴 La jointure modele-outil demande une variable d'environnement

`OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT` doit valoir **`SPAN_ONLY`**
ou **`SPAN_AND_EVENT`**. Sans elle, la jointure refuse avec
`tool_result_not_captured` -- un refus **explicite**, jamais un succes vide.

⚠ **Deux valeurs echouent en silence, et c'est un defaut de l'hote** :

| ecrit | resout vers | diagnostic |
|---|---|---|
| `true` | **`EVENT_ONLY`** -- pas sur le span | 🔴 aucun |
| `SPAN_AND_EVENTS` *(faute de frappe)* | **`NO_CONTENT`** | 🔴 aucun |

Signale en amont : [google/adk-python#8432](https://github.com/google/adk-python/issues/8432).
⚠ **Tant que ce n'est pas corrige, une configuration fautive ressemble a une
telemetrie vide.**

## 3. 🔴 Et cette variable met du contenu d'outil dans vos spans

Activer `SPAN_ONLY` ecrit **le resultat des outils** sur les spans. Si un outil
manipule des adresses, des noms ou toute autre donnee personnelle, **votre
telemetrie les porte aussi**.

🔴 **C'est une decision de confidentialite, pas un reglage.** Ce paquet ne la
prend pas pour vous et ne l'active jamais lui-meme.

## 4. Un seul appel de modele a la fois

La boite tient **une** interaction. Un second appel pendant qu'un premier est en
attente est **refuse**, et `mailbox.refused` le compte.

⚠ **Lire ce compteur** : non nul, il signifie que des tours ont tourne **non
mesures**. Ce n'est pas une erreur a avaler -- c'est un fait sur votre
deploiement.

🔴 **Un agent reellement parallele n'a pas ete eprouve.** `otel-neomundi` 0.2.0
tient des interactions **distinctes** sous 24 fils (9 tests, 12 passes de
stress) ; ce qui n'est pas eprouve, c'est un agent ADK qui emettrait deux appels
de modele **simultanes partageant ces rappels**.

## 5. Le streaming

Les reponses partielles ne terminent pas le span de modele. 🔴 **Non mesure.**

## 6. Ce qui n'est pas de notre ressort

- **le decompte lui-meme** : il vient de `llm_response.usage_metadata`. Si le
  fournisseur n'en publie pas, l'interaction est **refusee** -- et c'est le
  resultat honnete, pas un repli sur une estimation ;
- **la latence** : celle que l'instrumentation de l'ADK a observee ;
- **le modele servi** : celui que le span rapporte. ⚠ Et il peut differer de
  celui demande -- `gemini-2.5-flash` est **reroute** vers
  `gemini-3.5-flash-lite` depuis le 2026-12-01.

## 7. 🔴 Le plancher declare et l'exigence reelle ne sont pas la meme chose

Le `pyproject.toml` declare `otel-neomundi>=0.1.0`, et **ce paquet a besoin de
0.2.0**. ⚠ **Ce n'est pas un oubli** : declarer `>=0.2.0` rendrait ce paquet
**non installable**, parce que 0.2.0 n'est pas sur PyPI -- la CI l'a prouve avec
`No matching distribution found`.

🟢 **L'exigence est tenue autrement** : `callbacks()` **refuse au cablage** si le
processeur ne sait pas differer sa fermeture, avec un message qui nomme 0.2.0.
Un **controle de capacite**, pas une chaine de version -- il reste juste si la
capacite arrive par une autre route.

⚠ **Un `**kwargs` ne dit rien** et est donc accepte : on ne refuse pas un
processeur peut-etre valide. **Dit, pas cache.**

🔴 **Le plancher doit etre releve a `>=0.2.0,<0.3` dans le commit d'activation**,
celui qui retire aussi `Private :: Do Not Upload`.

⚠ **L'ordre n'est pas negociable** : `otel-neomundi` 0.2.0 d'abord, celui-ci
ensuite.

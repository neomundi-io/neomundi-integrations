# Value — adk-neomundi

## Ce que Google ADK garde

**Tout.** L'agent, les outils, le runner, sa propre telemetrie
OpenTelemetry, et le backend de traces que vous exploitez deja. 🔴 **Aucun
appel de modele n'est reecrit, bloque ni lu**, et aucune instrumentation n'est
remplacee.

## Ce que NeoMundi ajoute

Une **mesure comportementale signee et verifiable independamment** des tours de
modele que votre agent trace deja -- avec le `request_id` NeoMundi ecrit dans la
**meme trace**, donc un aller-retour entre votre backend et l'observation.

🟢 **Et une chose que la telemetrie seule ne donne pas** : le **resultat de
l'outil** que l'appel de modele a consomme, **joint depuis la trace** plutot que
devine -- par un attribut de **convention OpenTelemetry**, pas un champ
propietaire.

## 🔴 Ce qu'il ne pretend pas etre

| | |
|---|---|
| un juge de la qualite d'un modele | 🔴 **non.** Il mesure un appel, il ne note pas une reponse |
| une preuve de conformite | 🔴 **aucune.** Ni certification, ni determination juridique |
| un remplacement de la telemetrie de l'ADK | 🔴 **non** : il s'y ajoute, et il la lit |
| une reimplementation de `otel-neomundi` | 🔴 **surtout pas.** C'est exactement la duplication que ce paquet existe pour eviter |

## Pourquoi il est mince, et pourquoi c'est la valeur

Mesure : **16 lignes** de logique cote hote. Tout le reste est importe.

⚠ **Un paquet par hote qui recopierait le processeur, l'`Outcome` et les refus
serait plus gros, plus facile a livrer, et faux** : chaque copie derive, et la
garantie *« un decompte lu sur un span n'est jamais soumis »* ne vaut que si
**une seule** implementation la tient.

## Usages typiques

- mesurer les tours de modele d'un agent ADK **sans** un second chronometre ni
  une seconde instrumentation ;
- lire le **resultat d'un outil** a cote de la reponse de modele qui l'a
  consomme, depuis la telemetrie seule ;
- savoir **gratuitement** lesquels de vos tours sont mesurables, avec
  `submit=False` : aucune cle, aucun socket.

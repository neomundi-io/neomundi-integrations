[Français](TELEMETRY_FR.md) · [English](TELEMETRY.md)

# Une trace vide signifie-t-elle que l’agent n’a rien dit ?

**Observatoire NeoMundi** · Note de recherche · 27 décembre 2026 · Version 1.0

## Un « S » de trop

Une équipe veut retrouver le contenu des échanges de son agent. Elle saisit `SPAN_AND_EVENTS` au lieu de `SPAN_AND_EVENT`. Dans Google ADK 2.15.1, le réglage prend alors la valeur `NO_CONTENT`. Aucun avertissement ne signale la faute de frappe.

**Une trace sans contenu ne suffit donc pas à établir que l’agent n’a rien produit.** Avant de chercher un incident côté modèle, vérifiez quel réglage a réellement été appliqué.

## Cinq valeurs testées, deux effets différents

NeoMundi a testé séparément cinq valeurs non reconnues pour deux réglages de télémétrie sous Python 3.12.10. Le premier règle le format des traces. Le second détermine si elles contiennent les messages.

| Réglage | Valeurs testées | Résultat dans ADK 2.15.1 |
|---|---|---|
| Version du format | `v1`, `V1`, `legacy` | Format 2 sans avertissement |
| Capture des messages | `SPAN_AND_EVENTS`, `span-and-event` | `NO_CONTENT` sans avertissement |

## Du signalement au contrôle du correctif

Dans le [test publié par NeoMundi][test] le 29 novembre, la branche proposée avertit pour **5 valeurs sur 5** et conserve les mêmes réglages de repli. Le 4 décembre, [un autre contributeur][confirmation] a confirmé le comportement silencieux sur ADK 2.16.0 et sur la branche principale examinée ce jour-là.

Au 27 décembre, la [proposition de correction #8440][pr] reste ouverte. Le test porte sur la branche examinée, sans présumer du comportement d’une version distribuée ultérieurement.

## Ce que l’on peut vérifier

Le [signalement #8432][issue] contient les noms des variables, le code de reproduction et les sorties observées. Ces cinq cas contrôlés ne mesurent ni la fréquence des erreurs en production ni le nombre de messages perdus. La valeur reconnue `true` correspond à `EVENT_ONLY` et ne fait pas partie des cinq cas.

Pour une revue, conservez la version du logiciel, le réglage demandé et le réglage appliqué. Vérifiez d’abord ces éléments avec un message fictif. La capture de contenus réels peut exposer des données personnelles.

[issue]: https://github.com/google/adk-python/issues/8432
[test]: https://github.com/google/adk-python/issues/8432#issuecomment-7253145796
[confirmation]: https://github.com/google/adk-python/issues/8432#issuecomment-7405587331
[pr]: https://github.com/google/adk-python/pull/8440

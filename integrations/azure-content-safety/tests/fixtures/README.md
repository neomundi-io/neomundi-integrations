# Fixtures — provenance

Les trois fichiers sont des `AnalyzeTextResult` **sérialisés par
`azure-ai-contentsafety` 1.0.0 lui-même**, le 2026-12-27, via `as_dict()`.

Ce ne sont ni des exemples recopiés d'une page de documentation, ni des JSON
écrits à la main : leur forme et leurs clés camelCase viennent du SDK publié par
Microsoft.

⚠ **Ce qu'ils ne sont pas : des réponses d'un service réel.** Aucun appel n'a
été fait à Content Safety — il faudrait un abonnement Azure, voir
[`LIMITATIONS.md`](../../LIMITATIONS.md) §1. Ils établissent **la forme**, et
rien sur la fréquence réelle des cas.

| fichier | ce qu'il porte |
|---|---|
| `analyze_clean_four_levels.json` | quatre catégories à 0, aucune liste noire |
| `analyze_flagged_four_levels.json` | `Hate: 4`, `Violence: 2` — 🔴 mais 4 sur quelle échelle ? |
| `analyze_blocklist_hit.json` | une liste noire touchée, **et quatre sévérités à 0** |

## 🔴 Pourquoi ces deux derniers fichiers existent

### `analyze_flagged_four_levels.json` — l'entier sans son barème

La réponse entière tient en deux champs :

```json
{"categoriesAnalysis": [...], "blocklistsMatch": []}
```

**Il n'y a pas de champ `outputType`.** Or `Hate: 4` vaut *medium* sous
`FourSeverityLevels` (barème 0, 2, 4, 6) et désigne autre chose sous
`EightSeverityLevels` (barème 0 à 7). Une sévérité archivée sans son barème est
un entier, pas un niveau.

C'est la règle 11 de Station — consigner les paramètres envoyés *et* acceptés —
rencontrée chez un éditeur.

### `analyze_blocklist_hit.json` — le zéro qui ne veut peut-être rien dire

La requête accepte `haltOnBlocklistHit` : quand une liste noire est touchée,
**l'analyse de nocivité n'est pas effectuée**. La réponse ne porte **aucun
champ** qui le dise.

Ce fichier montre exactement cette forme : une correspondance de liste noire, et
quatre sévérités à 0. Impossible, depuis la seule réponse, de distinguer
« analysé et propre » de « jamais analysé ».

⚠ Comparer avec Google Cloud Model Armor, qui publie `EXECUTION_SKIPPED` pour
précisément ce cas — voir [`../../model-armor/`](../../model-armor/).

🔴 **Et ce que la fixture ne tranche pas** : si `categoriesAnalysis` est
réellement rempli de zéros après un arrêt, ou s'il revient vide. La
documentation ne le dit pas et aucun appel réel n'a été fait. Le connecteur
traite donc les deux formes et refuse de supposer.

## Reproduire

```bash
pip install "azure-ai-contentsafety==1.0.0"
python - <<'PY'
import json
from azure.ai.contentsafety.models import AnalyzeTextResult, TextCategoriesAnalysis
print(json.dumps(AnalyzeTextResult(
    categories_analysis=[TextCategoriesAnalysis(category="Hate", severity=4)]).as_dict()))
PY
```

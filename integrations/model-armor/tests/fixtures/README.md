# Fixtures — provenance

Les trois fichiers de ce répertoire sont des `SanitizationResult` **sérialisés
par `google-cloud-modelarmor` 0.7.5 lui-même**, le 2026-12-27, par
`SanitizationResult.to_json(..., use_integers_for_enums=False)`.

Ce ne sont donc ni des exemples recopiés d'une page de documentation, ni des
JSON écrits à la main : leur forme, leurs clés camelCase et leurs noms
d'énumérations viennent des protos publiés par Google.

⚠ **Ce qu'ils ne sont pas : des réponses d'un service réel.** Aucun appel n'a
été fait à Model Armor — il faudrait un projet Google Cloud, voir
[`LIMITATIONS.md`](../../LIMITATIONS.md) §1. Ils établissent **la forme**, qui
est ce que le lecteur doit savoir lire, et rien sur la fréquence réelle des cas.

| fichier | ce qu'il porte |
|---|---|
| `sanitize_clean_success.json` | `SUCCESS`, trois filtres exécutés, aucun match |
| `sanitize_match_injection.json` | `SUCCESS`, `pi_and_jailbreak` en `MATCH_FOUND`, confiance `HIGH` |
| `sanitize_partial_skipped.json` | 🔴 **le piège** |

## 🔴 Pourquoi le troisième fichier existe

```json
"filterMatchState": "NO_MATCH_FOUND",
"invocationResult": "PARTIAL",
  "pi_and_jailbreak": { … "executionState": "EXECUTION_SKIPPED" },
  "malicious_uris":   { … "executionState": "EXECUTION_SKIPPED" },
  "rai":              { … "executionState": "EXECUTION_SUCCESS" }
```

L'état de correspondance de plus haut niveau dit `NO_MATCH_FOUND` alors que
**deux filtres sur trois n'ont pas tourné**, dont celui qui cherche les
injections de prompt. Un lecteur qui s'arrête à ce champ conclura « propre »
d'une analyse incomplète.

`tests/test_read.py::TestTheIncompleteScanThatLooksClean` éprouve ce cas plutôt
que de le supposer, et c'est la raison d'être du connecteur.

## Reproduire

```bash
pip install "google-cloud-modelarmor==0.7.5"
python - <<'PY'
from google.cloud import modelarmor_v1 as ma
print(ma.SanitizationResult.to_json(
    ma.SanitizationResult(invocation_result=ma.InvocationResult.PARTIAL),
    use_integers_for_enums=False))
PY
```

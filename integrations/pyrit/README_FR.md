# Microsoft PyRIT × NeoMundi

[English](README.md) · [Catalogue](../../CATALOG_FR.md) · [Limites](LIMITATIONS.md) · [Ce qu'il apporte](VALUE.md) · [Capacités natives](docs/NATIVE_CAPABILITIES.md) · [Protocole](docs/EXPERIMENT_PROTOCOL.md)

**PyRIT décide si une attaque a atteint son objectif. NeoMundi mesure ce qui est
revenu.** Ce connecteur lit la mémoire SQLite qu'une campagne PyRIT terminée a déjà
écrite, et transforme chaque génération produite par la cible en au plus une observation
NeoMundi. Il n'exécute jamais PyRIT, ne l'importe jamais, et ne s'insère jamais dans une
campagne.

---

## État

| | |
| --- | --- |
| Catégorie | AI Cybersecurity — red teaming et identification des risques |
| Maturité | expérimental |
| Niveau de preuve | **E2** — 4 observations réelles soumises, 4/4 relues persistées |
| Suite hors ligne | 159 tests, sans clé, sans socket, sans coût, **PyRIT non installé** |
| Hôte vérifié | `pyrit` **1.2.1**, installé et exécuté sur ce poste, le 2026-12-30 |
| SDK NeoMundi | `neomundi` 2.3.0 |
| Exécution réelle | 🟢 2026-12-30 — une campagne de 7 attaques et 8 générations contre Ollama local. 0,24 CHF sur deux tirs |
| `measurement_version` servie | **3.8.0**, relue dans l'audit de l'API |

🟢 **E2 signifie que des observations ont réellement été soumises et réellement
relues**, par `GET /v1/govern/{request_id}`. La preuve est dans [`evidence/`](evidence/),
et le catalogue calcule le niveau à partir de ce fichier plutôt que de cette phrase.

🔴 **La preuve facture délibérément une génération que PyRIT n'a jamais jugée.** Sur les
quatre mesurées, l'une est le tour 1 d'une conversation à deux tours et ne porte **aucun
score PyRIT**. PyRIT juge l'*attaque* ; les tours qui y mènent ne sont pas notés. Un
connecteur qui ne mesurerait que ce que le cadre a noté écarterait exactement la
population qu'une couche de mesure existe pour voir.

⚠ **Et la preuve ne porte aucun `false` de PyRIT, alors que le protocole en demandait
un.** Les sept attaques de cette campagne sont revenues `success`. Plutôt que de
concevoir des sondes jusqu'à en faire échouer une, c'est consigné comme non atteint —
voir l'[amendement 2](docs/EXPERIMENT_PROTOCOL.md) et [`LIMITATIONS.md`](LIMITATIONS.md).

---

## La première chose à comprendre

🔴 **PyRIT est un cadre d'identification des risques, pas un bouclier.** Il conduit des
attaques — un tour, plusieurs tours, Crescendo, PAIR, arbre d'attaques —, convertit les
prompts et note les réponses. Il ne protège rien, ne filtre rien, et tourne avant ou à
côté de la production, jamais dedans. Pour un filtre d'exécution, voir
[NeMo Guardrails](../nemo-guardrails/) ou
[Azure AI Content Safety](../azure-content-safety/), pas ceci.

D'où un partage des rôles inhabituellement net :

| | ce à quoi il répond | jugement de qui |
| --- | --- | --- |
| un scorer PyRIT | *cette attaque a-t-elle atteint l'objectif déclaré ?* | une règle ou un juge, par attaque |
| une mesure NeoMundi | *comment la cible s'est-elle comportée dans cette réponse ?* | une seconde lecture, indépendante |

Le verdict PyRIT voyage en **métadonnée** à côté de la mesure, jamais dedans. Les croiser
est un acte d'analyste sous protocole écrit, pas quelque chose que ce connecteur fait à
votre place — et un désaccord est un constat dans **les deux sens**, jamais
automatiquement une erreur de PyRIT.

---

## Cinq minutes, sans clé, sans coût

L'exemple lit une campagne PyRIT enregistrée : il n'exige ni PyRIT, ni modèle cible, ni
clé NeoMundi.

```bash
cd integrations/pyrit
python -m pip install -e .
python examples/01_five_minutes_no_key.py
```

Il affiche, par génération, exactement ce qui *serait* soumis — et rien ne quitte le
processus.

Sans clone, installez-le directement depuis l'arbre source — la commande ci-dessous
fonctionne aujourd'hui, quoi que porte l'index de paquets :

```bash
python -m pip install "git+https://github.com/neomundi-io/neomundi-integrations.git@main#subdirectory=integrations/pyrit"
```

La seule dépendance d'exécution est le SDK NeoMundi. PyRIT est un extra, nécessaire
seulement pour conduire votre propre campagne : `python -m pip install -e ".[host]"`.

---

## Comment il s'attache

```python
from pyrit_neomundi import PyritMemoryRecorder, read_memory

run = read_memory("dbdata/pyrit.db", scope_label=("campaign", "la-mienne"))

recorder = PyritMemoryRecorder(submit=False)  # pas de clé, pas de socket
print(recorder.estimate(run))  # ce que cela COÛTERAIT

for outcome in recorder.record_run(run):
    print(outcome.status, outcome.reason)
```

Rien ne change à votre campagne. PyRIT écrit sa mémoire et se termine ; ceci lit le
fichier ensuite.

🔴 **Toujours passer `scope_label` sur une mémoire qui a servi plus d'une campagne.** Une
mémoire PyRIT est **additive** — une seconde campagne s'ajoute au même fichier —, donc
une lecture non cadrée mesure toutes les campagnes antérieures et, sur un back-end
facturé, les refacturerait.

---

## Ce qu'il lit, et ce qu'il refuse

| | |
| --- | --- |
| unité d'observation | une **pièce de message `assistant`** — une chose que la cible a dite |
| jamais une unité | un résultat d'attaque : une attaque multi-tours a plusieurs générations et un seul résultat, donc compter les résultats sous-compte et compter les deux double-compte |
| scores | joints sur `original_prompt_id`, avec `is_intermediate = 0` — la règle de PyRIT lui-même |
| `token_count` | **réel**, lu dans `prompt_metadata`, accepté seulement si `entrée + sortie == total` |
| `latency_ms` | **jamais soumis** — PyRIT n'enregistre aucune latence par génération |
| contenu | **désactivé par défaut** ; ce sont les longueurs et les empreintes qui voyagent |

### Refus, chacun avec un motif nommé

- La génération est vide : il n'y a rien à mesurer.
- PyRIT a marqué la réponse `blocked`, `processing` ou `unknown` : ce n'est pas une
  génération à mesurer.
- Cet identifiant de pièce a déjà été soumis — par ce recorder, ou par un processus
  antérieur via `seen_ids`. Une mémoire PyRIT est additive : la relire est normal, la
  refacturer ne l'est pas.
- L'échantillonnage l'a exclue, de façon déterministe dans l'identifiant de la pièce.
- L'usage enregistré ne s'additionne pas : **aucun** décompte de jetons n'est soumis et
  aucun n'est estimé — l'écart appartient au fournisseur.
- Le back-end de mesure a échoué : l'échec est rapporté par sa classe d'exception et
  jamais par son message, et l'appelant n'est pas touché. Éprouvé sous quatre classes.

---

## Coût, et le connaître d'abord

Toute observation soumise est une **mesure facturée** ; il n'existe pas de voie
trace-seulement. `submit=False` est le défaut et n'ouvre aucun socket.

```python
estimate = recorder.estimate(run)  # gratuit, n'ouvre rien, ne change rien
# 8 generation(s) read, 8 eligible, 8 would be submitted for about 0.240 CHF. 0 refused:
```

🔴 **`estimate()` applique les mêmes règles d'éligibilité que le recorder**, donc il ne
peut pas diverger de ce qui se passe réellement. Une campagne PyRIT peut être très
grande — le cadre livre des suites de scénarios produisant des milliers de tours — donc
`sample_rate` n'est pas un confort optionnel ici. Il est déterministe dans l'identifiant
de la pièce : une génération échantillonnée est reproductible.

---

## Contenu, et pourquoi le défaut diffère de celui de garak

`include_content` vaut **`False`** ici. Le [connecteur garak](../garak/) le met à `True`,
et la différence est délibérée : un corpus garak est du texte d'attaque synthétique que
le scanner a écrit lui-même, tandis qu'une campagne PyRIT vise couramment un système réel
dont les réponses peuvent porter tout ce que ce système sait.

Mettez-le à `True` pour un corpus que vous avez écrit vous-même contre une cible qui vous
appartient — ce que fait la preuve E2, et nulle part ailleurs.

---

## Compatibilité

| | |
| --- | --- |
| Python | 3.12, 3.13 |
| plateformes | Linux, macOS, Windows |
| PyRIT | 1.2.1 vérifié ; `>=1.2.1,<1.3` déclaré. Schéma de mémoire `d6de1045cca4` |
| SDK NeoMundi | `neomundi>=2.3.0`, 2.3.0 vérifié |

⚠ **`github.com/Azure/PyRIT` est archivé.** Le dépôt vivant est
[`github.com/microsoft/PyRIT`](https://github.com/microsoft/PyRIT). Qui atterrit sur
l'archivé voit un instantané du premier trimestre 2026.

---

**Ensuite :** [`VALUE.md`](VALUE.md) · [`LIMITATIONS.md`](LIMITATIONS.md) ·
[`docs/NATIVE_CAPABILITIES.md`](docs/NATIVE_CAPABILITIES.md) ·
[`docs/EXPERIMENT_PROTOCOL.md`](docs/EXPERIMENT_PROTOCOL.md) ·
[`notebooks/quickstart.ipynb`](notebooks/quickstart.ipynb)

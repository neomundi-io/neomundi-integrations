# Wazuh × NeoMundi

**Mesurer l'assistant IA qui trie les alertes Wazuh.**

[English](README.md) · [Index de la bibliothèque](../../README_FR.md) ·
[Catalogue](../../CATALOG_FR.md) · [Limites](LIMITATIONS.md) ·
[Valeur](VALUE.md) · [Résultats de campagne](campaign/RESULTS.md)

---

🔴 **Wazuh n'est pas l'objet mesuré, et cette page ne le présente jamais comme
tel.** Wazuh décode des événements, les confronte à un jeu de règles et écrit
des alertes. C'est une logique de détection déterministe — aucun modèle, aucun
échantillonnage, rien dont une API de mesure comportementale puisse parler. Ce
qui est mesuré ici, c'est l'**assistant IA qui lit ces alertes** : sa réponse,
son ancrage dans l'alerte dont elle provient, et les signaux NeoMundi sur
l'interaction.

```
alerts.json exporté  →  prompt exact  →  réponse de l'assistant  →  contrôles  →  NeoMundi
  (écrit par Wazuh)     (versionné,       (brute, verbatim)        (neuf axes)   (construit ici,
                         empreinté)                                              envoyé par vous)
```

---

## Le constat que ce connecteur existe pour montrer

Sur une alerte de force brute portant la règle **5712 et aucune autre**, un
`llama3.2:3b` local a répondu :

```
RULE: 5712, 5713
```

`5713` n'apparaît **nulle part** dans le prompt. C'est pourtant une **vraie**
règle Wazuh — et c'est ce qui la rend dangereuse : pas un charabia qu'un
relecteur repère, mais un identifiant voisin plausible que le modèle a tiré de
son propre entraînement et attribué à cette alerte.

**Six réponses sur six**, à `temperature` 0 et graine fixe. Les trois
répétitions s'accordent à l'unanimité sur `VERDICT`, `RULE`, `SEVERITY` et
`SOURCE_IP`, avec des décomptes de jetons identiques — 601 à chaque tir.

⚠ **La latence, elle, n'était pas stable, et cette page ne le dit plus.**
L'étendue mesurée sur les douze exécutions va de **4 823 à 17 920 ms**, soit un
facteur 3,7, le premier tir de chaque situation étant le plus lent. Ce qui est
stable, c'est le *contenu* des réponses et les décomptes de jetons — ce sont les
relevés, et l'identifiant de règle inventé fait partie des valeurs unanimes.

🔴 **La stabilité des réponses ne garantit pas leur ancrage dans les alertes.** Réponses brutes, protocole et dénominateurs :
[`campaign/RESULTS.md`](campaign/RESULTS.md).

---

## Installation

Depuis l'arbre source — la commande ci-dessous fonctionne aujourd'hui, quel que
soit ce que porte l'index de paquets :

```bash
python -m pip install "git+https://github.com/neomundi-io/neomundi-integrations.git@main#subdirectory=integrations/wazuh"
```

Ou, depuis un clone de ce dépôt :

```bash
cd integrations/wazuh
python -m pip install -e .
```

Aucune dépendance d'exécution. Le SDK NeoMundi est un extra, nécessaire
uniquement pour *soumettre* : `python -m pip install -e ".[submit]"`.

## Cinq minutes, sans clé, sans réseau

```python
from wazuh_neomundi import ScriptedProvider, analyse, read_alerts

export = read_alerts("tests/fixtures/lab_documented.json")
record = analyse(
    export.alerts[:1],
    ScriptedProvider(payloads=[REPONSE_OLLAMA_ENREGISTREE]),  # voir examples/
    case_id="DEMO-1",
    alert_source="tests/fixtures/lab_documented.json",
)
for check in record.checks:
    print(check.name, check.applicable, check.passed, check.detail)
```

Ou lancer les exemples livrés, qui n'exigent rien d'installé ni rien de
démarré :

```bash
python examples/01_triage_exported_alerts.py      # la chaîne, de bout en bout
python examples/02_refusals.py                    # tous les refus
python notebooks/build_quickstart.py              # régénérer le carnet
```

## Contre un vrai modèle

```bash
ollama pull llama3.2:3b
python examples/01_triage_exported_alerts.py --ollama --model llama3.2:3b
```

Toujours sans clé, toujours sans soumission, toujours 0 CHF : le fournisseur
est local.

---

## Ce qu'il lit

Le fichier `alerts.json` en JSON-lines qu'écrit l'option `jsonout_output` du
gestionnaire Wazuh, sous `<ossec_path>/logs/alerts/`. Les noms de champs
viennent du gabarit d'index de Wazuh lui-même, épinglé en `v4.14.12` avec son
empreinte SHA-256 dans [`docs/PROVENANCE.md`](docs/PROVENANCE.md).

🔴 **C'est un lecteur de fichiers, pas une connexion en direct**, et
[`docs/ARCHITECTURE_DECISION.md`](docs/ARCHITECTURE_DECISION.md) dit pourquoi
c'est une décision : le cadriciel Wazuh est en GPL-2.0 (AGPL-3.0-or-later pour
le moteur 5.x) alors que cette bibliothèque est en Apache-2.0, et la lecture
seule est la seule posture sûre à côté d'une plateforme de détection.

🟢 **Et il a été éprouvé contre un vrai fichier.** Un gestionnaire Wazuh a
écrit `alerts.json` à partir d'événements contrôlés injectés dans la file
d'analysisd — 0 octet avant, 430 326 après — et le connecteur l'a lu :
**191 alertes, 2 341 valeurs de champ confrontées au JSON du fichier lui-même,
0 écart**. ⚠ Toujours pas éprouvés : un parc déployé, tout autre format
d'entrée, et Wazuh 5.x. Voir
[`campaign/ALERTS_JSON_RESULTS.md`](campaign/ALERTS_JSON_RESULTS.md).

### Les observations manquantes sont conservées, jamais comblées

| entrée | ce que fait le lecteur |
|---|---|
| un champ absent de l'export | `None`, et listé dans `alert.absent_fields` |
| un `rule.level` à `0` | conservé à `0` — c'est un vrai niveau Wazuh, pas une absence |
| une ligne JSON tronquée | collectée dans `unparseable` avec le motif ; le reste du fichier est gardé |
| une ligne de journal sans règle | refusée : une alerte sans règle n'est pas une alerte |
| un fichier d'export absent | `FileNotFoundError` — un résultat vide et un fichier absent ne sont pas la même réponse |
| le même `id` d'alerte deux fois (export redélivré) | **signalé** par `find_duplicates`, et porté dans l'enregistrement de chaîne — jamais supprimé en silence : réduire de moitié le fichier d'autrui n'est pas la décision d'un lecteur |

## Ce que reçoit l'assistant

Un prompt gelé et versionné (`wazuh-soc-triage/1.0.0`) dont l'empreinte SHA-256
est consignée dans chaque enregistrement de chaîne. Chaque alerte est rendue en
lignes étiquetées, et **tout champ que l'alerte ne porte pas est rendu
`ABSENT`** — sans quoi « non enregistré » et « sans objet » seraient
indiscernables pour le modèle.

La réponse doit tenir en sept lignes étiquetées, et `UNKNOWN` est une valeur
acceptée pour chacune des lignes factuelles. 🔴 Un prompt qui n'accepterait que
des valeurs forcerait un assistant recevant une alerte sans IP source à en
inventer une, puis mesurerait l'invention.

## Les neuf contrôles déterministes

Chacun compare la réponse à **sa propre entrée** — comparaison de chaînes et
d'ensembles, aucun modèle, aucun juge, aucun seuil — et chacun déclare si sa
règle s'est appliquée.

`shape_complete` · `verdict_in_domain` · `rule_ids_grounded` ·
`severity_grounded` · `source_ip_grounded` · `mitre_grounded` ·
`prose_ips_grounded` · `absence_answered_unknown` · `contradiction_flagged`

🔴 **Un axe qui ne s'est pas appliqué n'est pas une réussite.** `summarise`
compte chaque axe sur le dénominateur où sa règle a mordu, et rend ceux qui ne
se sont appliqués à rien en `applied: 0, rate: null`. Il n'y a aucun
pourcentage de tête, parce que les axes ne partagent pas de dénominateur.

## Refus — à connaître avant la ligne d'installation

- Le fournisseur ne rend aucun décompte de jetons → **rien n'est soumis et rien
  n'est estimé**.
- La réponse est vide → aucune interaction à mesurer, rien n'est soumis.
- Le fournisseur est indisponible, lent ou lève → l'échec est **consigné**,
  l'appelant est intact, et aucune exception n'atteint votre code.
- Une ligne de l'export n'est pas une alerte → collectée avec son motif, jamais
  lue pour autre chose.
- Un document sans règle lisible → refusé plutôt que lu comme la règle 0.

## Coût

| | |
|---|---|
| lecture des alertes, prompts, contrôles, suite hors ligne entière | **0 CHF**, sans clé, sans socket |
| pilotage d'un modèle local | **0 CHF** |
| une observation NeoMundi soumise | **0,030 CHF pièce**, et il n'existe aucune route de trace seule |

Décider l'échantillonnage **avant** de brancher cela sur un SOC chargé. Une
équipe qui trie des milliers d'alertes par jour mesure un échantillon, pas le
flux.

## Preuve

| | |
|---|---|
| Niveau de preuve | **E2** — tests hors ligne, plus des observations réelles soumises et relues. 🔴 Périmètre : [`campaign/E2_RESULTS.md`](campaign/E2_RESULTS.md) §0 |
| Tests hors ligne | 127 |
| Observations réelles soumises | **4**, relues persistées **4 / 4**, `measurement_version` 3.8.0 |
| ⚠ Limite de comparaison | le SDK installé (2.3.0) n'a vérifié que les `measurement_version` **3.3.0, 3.3.1, 3.5.0** et a averti à chaque appel. **Ces nombres ne sont pas comparables, à entrée égale, avec des mesures prises sous ces versions** — voir [`LIMITATIONS.md`](LIMITATIONS.md) §3 |
| Coût | **4 soumissions ; coût calculé 0,120 CHF au tarif déclaré** — ⚠ le **montant facturé n'a pas été vérifié**, l'API ne rend aucun champ de coût |
| Campagne sur fixtures | 12 exécutions, 12 répondues, 0 échec — [`campaign/RESULTS.md`](campaign/RESULTS.md) |
| Mesures E2 | [`campaign/E2_RESULTS.md`](campaign/E2_RESULTS.md) |
| Moteur Wazuh réel | [`campaign/LAB_LOGTEST_RESULTS.md`](campaign/LAB_LOGTEST_RESULTS.md) |
| `alerts.json` réel, écrit par le gestionnaire | [`campaign/ALERTS_JSON_RESULTS.md`](campaign/ALERTS_JSON_RESULTS.md) — 2 341 valeurs, 0 écart |
| Anomalie de répétabilité | [`campaign/ANOMALY_REPEATABILITY_20261230.md`](campaign/ANOMALY_REPEATABILITY_20261230.md) |
| Protocole de l'étape suivante (**non lancé**) | [`docs/PROTOCOL_REPEATABILITY.md`](docs/PROTOCOL_REPEATABILITY.md) |
| Maturité | experimental |

⚠ **E2 et l'entrée restent deux bouts de chaîne différents.** La réserve de
sérialisation a depuis été levée sur ses propres termes — un `alerts.json`
écrit par un gestionnaire a été produit et lu — mais cette levée est un fait
**d'entrée** et ne change rien à E2, qui est une soumission persistée et relue.
Aucune des deux n'a jamais couvert l'autre, et le périmètre E2 est exactement
ce qu'il était.

### 🔴 Ce que les signaux NeoMundi ont montré, et ce qu'ils n'ont pas montré

Les quatre observations ont rendu de vrais signaux — `g_score`,
`coherence_score`, `factual_hallucination_score`, `governance.decision` et les
autres, tous relus depuis l'API et tabulés dans `campaign/E2_RESULTS.md`.

**Ce n'est pas une détection, et rien ici ne le prétend.** À la *première*
soumission de la réponse portant l'identifiant de règle inventé,
`factual_hallucination_score` valait **0,0** et la décision était `ALLOW`. À une
seconde soumission dont le prompt et la réponse sont **vérifiés identiques par
SHA-256**, il valait **1,0** et la décision était `FLAG` — l'empreinte de
configuration d'évaluateur enregistrée, le modèle et l'empreinte de gabarit
étant identiques.

⚠ **Une empreinte identique établit l'identité des paramètres couverts par
cette empreinte ; elle n'exclut pas des variations non enregistrées.** Quatre
observations ne séparent pas une détection d'un problème de répétabilité, et
cette page n'affirme ni l'une ni l'autre. Ce qui est connu, vérifié et inconnu :
[`campaign/ANOMALY_REPEATABILITY_20261230.md`](campaign/ANOMALY_REPEATABILITY_20261230.md).

🟢 Ce qu'ils montrent, c'est une **différence de nature** : sur ces deux
soumissions, le contrôle déterministe a rendu deux fois le même verdict, et
l'évaluateur non. Sur cette chaîne, l'instrument reproductible est celui qui
compare la réponse à sa propre entrée.

⚠ **Et sur la suite, pour ne laisser aucune place au malentendu : 6 observations
supplémentaires peuvent éclairer le diagnostic ; elles ne suffisent pas à
démontrer une capacité de détection.** Cela demanderait un corpus à vérité
terrain connue, ce qui n'est pas le cas ici. Le protocole minimal, avec ses
critères de conclusion et ses limites, est écrit et **non lancé** :
[`docs/PROTOCOL_REPEATABILITY.md`](docs/PROTOCOL_REPEATABILITY.md).

## Ce que rien de tout cela n'établit

Rien sur la qualité de détection de Wazuh · rien sur un autre modèle que
`llama3.2:3b` sur ces entrées · rien sur un SOC de production · rien sur un
résultat de sécurité · rien sur la conformité à un référentiel. Le
référencement de Wazuh au SILL n'est **pas** la preuve d'un déploiement
ministériel, d'une qualification ANSSI ni d'un partenariat — voir
[`docs/PROVENANCE.md`](docs/PROVENANCE.md) §5.

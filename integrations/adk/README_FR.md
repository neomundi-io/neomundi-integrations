# adk-neomundi

> 🟢 **Vous arrivez ? Commencez par [Getting Started — From Integration to Verifiable Evidence](https://github.com/neomundi-io/neomundi-integrations/blob/main/GETTING_STARTED.md).** C'est la **source de vérité unique** de tout le parcours : versions exactes, commandes exécutables, sorties mesurées, erreurs courantes — et 🔴 **quelles étapes restent bloquées, et pourquoi**.

Mesurer les appels de modele d'un agent **Google ADK** avec NeoMundi, par les
spans OpenTelemetry que l'ADK emet deja.

> 🟢 **Publie sur PyPI depuis le 2026-11-28** — [`adk-neomundi`](https://pypi.org/project/adk-neomundi/) · **niveau de preuve
> `E2`** depuis le 2026-11-30 : quatre appels de modele reels, 4/4 relus comme
> persistes. ⚠ **Lire [`LIMITATIONS.md`](LIMITATIONS.md) §1 avant d'en citer
> un chiffre**, et en particulier que ces quatre observations ne sont **pas
> verifiables par un tiers aujourd'hui**.

## Ce qu'il est, et ce qu'il n'est pas

🔴 **Ce paquet est deliberement mince** : **deux rappels ADK et une boite a
une place**. Le processeur de spans, l'`Outcome`, l'appartenance par parente, le
jeu ferme de refus, la fermeture differee et la jointure modele-outil vivent
tous dans [`otel-neomundi`](../otel/README_FR.md) et sont **importes**.

⚠ **Pourquoi cela compte** : aucune de ces pieces ne connait Google. Une copie
dans un paquet nomme `adk-neomundi` ferait payer le prochain hote une seconde
fois.

## Installation

```sh
pip install adk-neomundi
```

🟢 **Publié sur PyPI depuis le 2026-11-28** —
[`adk-neomundi`](https://pypi.org/project/adk-neomundi/).

⚠ **Cette page n'a jamais porté de commande d'installation**, dans aucune de ses
versions — mesuré le 2026-12-01 : `grep -n "pip install"` ne rendait **rien** sur
ce fichier, alors que la page anglaise la porte depuis le 2026-11-30. 🔴 **Un
lecteur francophone ne pouvait donc pas installer ce paquet depuis sa page**, et
aucun contrôle ne le voyait : `check_conformance.py` refuse un `pip install`
copiable quand le manifeste dit `published_on: none`, jamais l'absence de
commande quand il dit `pypi`.


🔴 **`pip install` ne livre ni `examples/`, ni `notebooks/`, ni `evidence/`.** Mesuré le 2026-12-01 sur les huit roues publiées : chacune livre son paquet et ses métadonnées, et **aucune** ne porte ces répertoires. Ils vivent dans le dépôt — [`integrations/adk/`](https://github.com/neomundi-io/neomundi-integrations/tree/main/integrations/adk) — donc tout chemin que cette page énonce par rapport à eux est un chemin du dépôt, pas un fichier que votre installation contient.
## Utiliser

⚠ **Un schéma de câblage, pas un programme exécutable.** Mesuré sur un `pip install adk-neomundi` nu : il lève `NameError` sur `LlmAgent`, que la page n'importe pas, et sur `validate_address`, qui est votre propre outil. **Le bloc qui tourne tel qu'il est publié est juste en dessous**, et l'exemple plus complet est [`examples/measure_an_agent.py`](https://github.com/neomundi-io/neomundi-integrations/blob/main/integrations/adk/examples/measure_an_agent.py) — 🔴 **dans le dépôt, pas dans la roue.**

```python
from opentelemetry.sdk.trace import TracerProvider
from otel_neomundi import NeoMundiSpanProcessor, join
from adk_neomundi import callbacks

provider = TracerProvider()
# Commencer ici : submit=False ne demande aucune cle et n'ouvre aucun socket.
processor = NeoMundiSpanProcessor(submit=False, tracer_provider=provider)
provider.add_span_processor(processor)

before, after, mailbox = callbacks(processor)

agent = LlmAgent(
    name="validateur",
    model="gemini-3.5-flash-lite",
    tools=[valider_adresse],
    before_model_callback=before,
    after_model_callback=after,
)
```

### Exécutable tel qu'il est publié — sans clé, sans fournisseur, sans réseau

🟢 **Ne demande rien d'autre que `pip install adk-neomundi`.** 🔴 **Et il ne produit AUCUNE observation — à dessein.** Il n'existe pas ici de chemin sans clé qui rende un `Outcome` : cela demande un vrai tour de modèle derrière un vrai agent ADK, ce qui est un appel facturé et une décision. Ce que ce bloc établit, c'est le câblage, et il imprime son état.

⚠ **`turns refused` est le nombre à surveiller ensuite** : non nul, il signifie que des tours de modèle ont tourné **sans être mesurés**, parce qu'une interaction précédente était encore en attente.

```python
from opentelemetry.sdk.trace import TracerProvider
from otel_neomundi import NeoMundiSpanProcessor

from adk_neomundi import callbacks

tracer_provider = TracerProvider()
# submit=False needs no key and opens no socket.
processor = NeoMundiSpanProcessor(submit=False, tracer_provider=tracer_provider)
tracer_provider.add_span_processor(processor)

before, after, mailbox = callbacks(processor)

print("callbacks ready  :", callable(before) and callable(after))
print("mailbox empty    :", not mailbox.pending)
print("turns refused    :", mailbox.refused)
print("outcomes so far  :", len(processor.outcomes))
print()
print("Wire them onto your agent, then read processor.outcomes after the run:")
print("    agent = LlmAgent(..., before_model_callback=before,")
print("                          after_model_callback=after)")
```

Il imprime exactement ceci :

```
callbacks ready  : True
mailbox empty    : True
turns refused    : 0
outcomes so far  : 0

Wire them onto your agent, then read processor.outcomes after the run:
    agent = LlmAgent(..., before_model_callback=before,
                          after_model_callback=after)
```

### D'où vient une vraie clé

**Demandez-en une sur <https://neomundi.io/contact-us/>** — vérifié joignable,
et c'est la seule voie que cette page affirme. ⚠ Ce n'est **pas** une
affirmation qu'aucune autre voie n'existe : c'est celle vers laquelle nous
pouvons vous orienter aujourd'hui.

🟢 **Vous n'en avez pas besoin pour évaluer ce paquet.** La suite de tests hors
ligne ne demande aucun identifiant, et la preuve versionnée dans `evidence/` se
contrôle sans compte.


L'`Outcome` arrive sur `processor.outcomes` **apres que l'ADK a termine son span
de modele** -- plus tard que la fin de n'importe quel rappel. C'est toute la
raison d'etre de `close_on_model_span=True`.

### Lire le resultat d'outil que le modele a consomme

🔴 **Demande `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=SPAN_ONLY`.**
⚠ **Et cette valeur met le contenu des reponses d'outil dans les spans** : si
votre outil manipule des donnees personnelles, votre telemetrie aussi.

⚠ **La valeur `true` NE MARCHE PAS pour cela** : elle resout vers `EVENT_ONLY`,
donc sur l'evenement et **pas** sur le span.

Cinq valeurs non reconnues ont fait l’objet du signalement
[google/adk-python#8432](https://github.com/google/adk-python/issues/8432).

[Une trace vide signifie-t-elle que l’agent n’a rien dit ?](docs/TELEMETRY_FR.md)

## Ce qu'il refuse de faire

- soumettre un decompte **lu sur un span** -- seulement celui que le fournisseur
  a rendu ;
- mesurer un **second** appel de modele pendant qu'un premier est en attente : la
  boite **refuse**, et `mailbox.refused` les compte. ⚠ **Lire ce nombre** : non
  nul, il signifie que des tours ont tourne **non mesures** ;
- differer une interaction dans laquelle l'**application a leve** ;
- **deviner** quel resultat d'outil un appel de modele a consomme quand plusieurs
  sont candidats.

## Avant d'en tirer une conclusion

Lire [`LIMITATIONS.md`](LIMITATIONS.md). Le niveau de preuve est **E2** :
vingt-trois tests hors ligne, plus **4 appels de modele reels** d'un vrai agent
ADK, soumis et **4/4 relus comme persistes** le 2026-11-30 sous
`measurement_version` 3.5.0. Preuve : [`evidence/`](evidence/).

🔴 **Ce que E2 ne veut PAS dire.** Quatre observations sont un releve de
qualification, pas un echantillon : elles etablissent que la couche mesure ce
qu'elle annonce, et **rien** sur le comportement d'un modele. ⚠ **Pas E3** —
personne hors de l'equipe ne l'a reproduit.

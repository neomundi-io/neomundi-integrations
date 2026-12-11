# Limites de `crewai-neomundi`

> **Niveau de preuve E2 · maturité experimental.**
> Trois vrais appels de modèle mesurés le 2026-12-11, sur une seule forme de
> fournisseur.

---

## 1. 🟢 Ce que E2 couvre ici, exactement

Le 2026-12-11, trois équipages CrewAI à un agent (`crewai 1.15.51`) ont appelé
un **vrai modèle** : `crewai.LLM` pointé sur un serveur Ollama local
(`llama3.2:3b`). Le listener a émis le span GenAI et déclaré le total publié
par le fournisseur ; `otel-neomundi` a soumis par le client SDK ; **3/3 relus
comme enregistrés**, mesure 3.8.0
(`evidence/e2_qualification_20261211T172149Z.json`).

🔴 **Non exercés** : un fournisseur hébergé (OpenAI, Anthropic, Gemini,
Bedrock…), les outils, les équipages multi-agents, le streaming.

🔴 **Piège constaté pendant ce passage** : `OTEL_SDK_DISABLED=true`, que
l'exemple employait pour couper la télémétrie produit de CrewAI, éteint aussi
le `TracerProvider` de l'application — chaque appel finissait en
`not_submitted_no_genai_span`. Utiliser `CREWAI_DISABLE_TELEMETRY=true`.

### Avant E2 : la suite hors ligne

**Vingt-quatre tests déterministes, hors ligne, sans identifiant et sans
socket.** `crewai` **n'est pas importé** par la suite : le bus et les deux
classes d'événements sont **injectés**.

La chaîne a par ailleurs tourné **de bout en bout** contre `crewai 1.15.45`,
avec un **bouchon local** et de **vrais appels HTTP**.

> 🔴 **Un bouchon n'est pas un fournisseur.** `real_observations: 0`,
> `cost_chf: 0.0`.

## 2. Les six choses que ce paquet n'établit pas

1. 🔴 **le modèle servi.** CrewAI ne le publie **nulle part** — ni sur
   l'événement, ni dans la réponse, qui est du texte. **Ce paquet ne l'affirme
   pas**, et c'est délibéré ;
2. 🔴 **la vérifiabilité par un tiers.** Elle demande un contrat RGC, et
   `POST /v1/govern` **n'en émet pas** : un appel séparé est requis, et il
   **n'a jamais été fait**. Mesuré `0/30` sur un autre hôte ;
3. 🔴 **le comportement sous plusieurs appels simultanés.** La boîte tient
   **une** place et **refuse** — testé sous 20 fils — mais un équipage émettant
   deux appels **en parallèle** mesurerait **un seul** des deux, et
   `mailbox.refused` compterait l'autre. ⚠ **Lisez-le** ;
4. 🔴 **le streaming.** `LLMStreamChunkEvent` existe dans CrewAI et **n'est pas
   écouté**. Non éprouvé ;
5. 🔴 **les outils.** La corrélation modèle↔outil de `otel-neomundi` **n'est pas
   câblée ici**, et aucun outil n'a été éprouvé ;
6. ⚠ **la détection de double instrumentation est grossière** : elle lit les
   noms des traceurs déjà obtenus du provider. **Un traçage CrewAI activé après
   le câblage ne serait pas vu.**

## 3. ⚠ Et une limite de méthode, qui mérite d'être dite

Trois conclusions sur l'instrumentation de CrewAI, tirées d'une recherche
textuelle, se sont révélées **fausses** avant que l'exécution ne tranche :

| cru | mesuré |
|---|---|
| *« CrewAI ne pose aucun attribut `gen_ai` »* | 🔴 il en déclare **plus de vingt** |
| *« OTel en dépendance dure ⇒ le développeur a des spans »* | 🔴 **0 span** dans le provider de l'application |
| *« CrewAI exporte le contenu des messages »* | ⚠ **à ne pas affirmer** : chemin **sous identifiant** |

> 🔴 **Sur de l'instrumentation, une recherche textuelle ne conclut pas.**

## 4. Ce qu'il faudrait pour E2

Une campagne réelle facturée, un seul fournisseur, un corpus scellé, et les
cinq capacités tenues **sur tous** les relevés. ⚠ **La cinquième — la
vérifiabilité — est bloquée en amont**, donc E2 n'est **pas** atteignable
aujourd'hui, quel que soit l'hôte.

# otel-node-neomundi — Vercel AI SDK

[English](README.md) · [Limites](LIMITATIONS.md) · [Valeur](VALUE.md) · [Journal des versions](CHANGELOG.md)

Mesurer, avec l'API de mesure NeoMundi, un appel de modèle qu'une application
**Node.js** trace déjà avec OpenTelemetry. Vérifié d'abord avec
**Vercel AI SDK**, dont l'instrumentation `@ai-sdk/otel` émet les spans
OpenTelemetry GenAI que ce processeur lit — sans code d'adaptation.

C'est le portage Node de [`otel-neomundi`](../otel/) (Python) : même
vocabulaire de refus, même échantillonnage déterministe, même contrat
`/v1/govern`.

> **Niveau de preuve E2** — 3 observations réelles soumises le 2026-12-26,
> **3/3 relues persistées** sous `measurement_version` 3.8.0, 0,09 CHF. Trois
> appels `generateText()` réels contre un Ollama local, tracés par
> `@ai-sdk/otel` et mesurés par **le processeur compilé de ce paquet** — et
> non par le SDK Python, ce qui aurait prouvé autre chose. Preuve :
> [`evidence/e2_qualification_20261226T230047Z.json`](evidence/e2_qualification_20261226T230047Z.json).
> Plus 8 épreuves hors ligne, vertes sous Linux, macOS et Windows.
> **Non publié sur npm** : il se construit depuis les sources.

## Cinq minutes, sans clé, sans coût

```bash
cd integrations/otel-node
npm install
npm run example
```

L'exemple ([`examples/01_vercel_ai_sdk_no_key.mjs`](examples/01_vercel_ai_sdk_no_key.mjs))
fait un vrai appel `generateText()` contre le `MockLanguageModelV4` de
`ai/test`, avec `submit: false`. Sortie attendue :

```
answer: Paris.
provider usage: 14 tokens
neomundi outcome: not_submitted_local_only (operation=chat, provider=mock-provider, tokens=14)
no-usage call: not_submitted_no_token_count
```

Le premier appel était entièrement mesurable et ne s'arrête que parce que la
soumission est coupée. Le second fournisseur n'a publié aucun décompte : il
est refusé par son nom, jamais estimé.

## Le brancher dans votre application

```ts
import { NodeTracerProvider } from '@opentelemetry/sdk-trace-node';
import { OpenTelemetry } from '@ai-sdk/otel';
import { generateText, registerTelemetry } from 'ai';
import { NeoMundiSpanProcessor } from 'otel-node-neomundi';

const neomundi = new NeoMundiSpanProcessor({ submit: false }); // ni clé, ni socket
const provider = new NodeTracerProvider({ spanProcessors: [neomundi] });
neomundi.tracerProvider = provider;
registerTelemetry(new OpenTelemetry({ tracer: provider.getTracer('ai') }));

await neomundi.interaction(async (interaction) => {
  const result = await generateText({ model, prompt });
  interaction.declare({ tokenCount: result.usage.totalTokens });
});
console.log(neomundi.lastOutcome);
```

Deux détails du SDK OpenTelemetry JS actuel (2.x) comptent :

- les processeurs de spans se passent au constructeur du fournisseur
  (`addSpanProcessor()` n'existe plus) : construire le processeur d'abord,
  puis le faire pointer vers le fournisseur ;
- le gestionnaire de contexte et le fournisseur de traces globaux ne
  s'enregistrent **qu'une fois par processus** ; un gestionnaire de contexte
  (par exemple `AsyncLocalStorageContextManager`) doit être actif pour que
  `interaction()` voie les spans de l'appel.

## Ce qui est mesuré, ce qui est refusé

Une interaction n'est mesurée que si l'application la délimite par
`interaction()` **et déclare** le décompte publié par le fournisseur. Le
décompte d'un span n'est jamais transformé seul en mesure. Chaque passage
rend un résultat explicite (`processor.lastOutcome`, ou `onOutcome`) ; la
liste des statuts est dans le [README anglais](README.md#what-gets-measured-and-what-is-refused).

Aucune exception du processeur n'atteint votre application ; une exception
de **votre** code dans `interaction()` est relancée telle quelle.

## Coût

🔴 **Chaque observation soumise est une mesure facturée.** L'API NeoMundi
n'a pas de voie « trace seule ».

- `sampleRate` (0,0–1,0, défaut 1,0) est déterministe dans l'identifiant de
  trace.
- `submit: false` ne demande aucune clé et n'ouvre aucune socket.
- Avec `submit: true`, passer `apiKey` et `baseUrl`, la clé lue depuis
  l'environnement ; elle voyage dans un en-tête et n'apparaît dans aucun
  résultat.

## Épreuves

```bash
npm test     # 8 épreuves hors ligne + l'exemple ; ni clé, ni réseau
```

Lire [LIMITATIONS.md](LIMITATIONS.md) avant de s'y fier.

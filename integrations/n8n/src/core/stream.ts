/**
 * Consommer le flux gouverne, et rendre ses signaux au workflow.
 *
 * 🔴 POURQUOI CE FICHIER EXISTE : n8n NE SAIT PAS LIRE UN FLUX
 *
 * Mesure du 2026-12-03 sur la source livree de n8n 3.4.1 (`n8n-nodes-base`
 * 3.4.1 et `@n8n/task-runner` 3.4.1). Trois chemins natifs, trois bloqueurs
 * independants :
 *
 *   `SseTrigger`    `inputs: []` -- c est un declencheur, rien ne s y branche.
 *                   Son SEUL parametre est `url`, donc il emet un GET et ne
 *                   peut pas porter le corps de `POST /v1/govern/stream`. Il
 *                   n ecoute que `onmessage`, donc un evenement NOMME comme
 *                   `governance_signal` ne lui est jamais delivre. Et chaque
 *                   evenement declenche une EXECUTION, pas une branche.
 *   `HTTP Request`  quatre formats de reponse -- `autodetect`, `file`, `json`,
 *                   `text`. Aucun flux : il tamponne.
 *   `Code`          `getNativeVariables()` est la liste EXHAUSTIVE de ses
 *                   globales : Buffer, les sept timers, btoa/atob, les quatre
 *                   Text*Coder*, FormData. Ni `fetch`, ni `EventSource`, ni
 *                   `http`. Et `require` est vide par defaut
 *                   (`NODE_FUNCTION_ALLOW_BUILTIN` / `_EXTERNAL`). Son seul
 *                   acces reseau est `helpers.httpRequest*`, qui tamponne.
 *
 * 🟢 CE QU UN NŒUD COMMUNAUTAIRE PEUT FAIRE, LUI
 *
 * Un nœud tourne dans le processus de n8n, pas dans le bac a sable du Code.
 * `fetch` y est disponible, et ce paquet l emploie deja dans `submit.ts` --
 * passe par le scanner communautaire, qui interdit `globalThis` et les
 * globales de timer, pas `fetch`.
 *
 * Le chemin le plus court vers le GOAL est donc : **le nœud lit le flux**.
 * Aucun point d entree nouveau cote serveur, aucun moteur, et c est une
 * EXTENSION du paquet existant.
 *
 * 🔴 ET LA LIMITE QU IL FAUT DIRE, PARCE QU ELLE EST STRUCTURELLE
 *
 * Un nœud n8n ordinaire rend ses elements A LA FIN de son execution : il n
 * existe aucun moyen d emettre a mi-chemin. Donc une bifurcation DANS LE
 * GRAPHE du workflow avant la fin de la generation est **impossible**, et
 * aucune version de ce fichier ne la rendra possible.
 *
 * Ce qui EST possible, et que ce fichier fait : une bifurcation dans le
 * chemin d execution du CONSOMMATEUR -- le nœud cesse de lire et ferme le
 * flux quand une condition DECLAREE PAR L AUTEUR se produit. La difference
 * compte, et elle est ecrite ici pour que personne ne lise la seconde comme
 * la premiere.
 *
 * 🔴 ET L AUTORITE RESTE AU CLIENT
 *
 * `stopWhen` vaut `never` par defaut. La condition est declaree par l auteur
 * du workflow, dans son propre workflow ; NeoMundi n en propose aucune et n en
 * recommande aucune. Quand elle se produit, le resultat le DIT -- voir
 * `stoppedEarly`. Le signal du serveur, lui, continue de porter
 * `enforcement.applied: false`, qui reste vrai : **NeoMundi** n a rien
 * applique. Ce qui a agi, c est le workflow, et c est un autre champ.
 */

import type { RuntimeSignal } from './outcome';
import {
  asIntOrNull,
  asNumberOrNull,
  asRecord,
  asStringArray,
  asStringOrNull,
} from './shape';

/** La route du flux gouverne. */
export const STREAM_PATH = '/v1/govern/stream';

/** Nom de l'evenement de signal, tel que le serveur l'emet. */
export const SIGNAL_EVENT = 'governance_signal';

/**
 * Ce qui peut faire cesser la lecture, declare par l'auteur du workflow.
 *
 * 🔴 Domaine FERME, et aligne sur les causes que le serveur publie dans
 * `changed`. Aucun nom nouveau : un troisieme vocabulaire, apres celui du
 * serveur et celui de la librairie, serait la pire option.
 *
 * ⚠ `never` est le defaut. Rien ne s arrete si l auteur ne l a pas demande.
 */
export const STOP_NEVER = 'never' as const;
export const STOP_ON_COVERAGE = 'coverage' as const;
export const STOP_ON_FRESHNESS = 'freshness' as const;
export const STOP_ON_STABILITY = 'stability' as const;
export const STOP_ON_DECISION = 'decision' as const;
export const STOP_ON_ANY_SIGNAL = 'any_signal' as const;

export type StopWhen =
  | typeof STOP_NEVER
  | typeof STOP_ON_COVERAGE
  | typeof STOP_ON_FRESHNESS
  | typeof STOP_ON_STABILITY
  | typeof STOP_ON_DECISION
  | typeof STOP_ON_ANY_SIGNAL;

/**
 * Le domaine, enumere -- et ce n'est pas une commodite.
 *
 * 🔴 CE QU IL EMPECHE, ET QUI EST DEJA ARRIVE
 *
 * La premiere version de l interface du nœud offrait `coverage`, que le
 * serveur emet bien, mais que ce type ne portait PAS : l auteur l aurait
 * choisi dans une liste deroulante et la lecture ne se serait jamais arretee,
 * en silence. Un test compare desormais cette liste aux valeurs offertes par
 * le nœud, et il rougit si les deux divergent.
 *
 * ⚠ `first` est emis par le serveur mais n est PAS un arret offert : le
 * premier signal le porte toujours, donc la condition serait un doublon
 * deroutant de `any_signal`.
 */
export const STOP_WHEN_VALUES: readonly StopWhen[] = [
  STOP_NEVER,
  STOP_ON_COVERAGE,
  STOP_ON_FRESHNESS,
  STOP_ON_STABILITY,
  STOP_ON_DECISION,
  STOP_ON_ANY_SIGNAL,
];

/** Pourquoi la lecture s'est terminee. Domaine ferme. */
export const ENDED_COMPLETED = 'stream_completed' as const;
export const ENDED_STOPPED_BY_WORKFLOW = 'stream_stopped_by_workflow' as const;
export const ENDED_WITHOUT_DONE = 'stream_ended_without_done' as const;

export type StreamEnding =
  | typeof ENDED_COMPLETED
  | typeof ENDED_STOPPED_BY_WORKFLOW
  | typeof ENDED_WITHOUT_DONE;

/**
 * `RUNTIME-EXT-41` -- le contrat de l'ENREGISTREMENT DE DECISION, versionne a
 * part du contrat du signal.
 *
 * 🔴 Deux axes, deux versions. `neomundi.govern.signal/1.0` decrit ce que le
 * SERVEUR emet ; celui-ci decrit ce que le CONSOMMATEUR a fait. Les confondre
 * rendrait impossible de faire evoluer l'un sans casser les lecteurs de
 * l'autre.
 */
export const DECISION_CONTRACT = 'neomundi.consumer.decision/1.0' as const;

/**
 * L'issue de la politique declaree par l'auteur du workflow.
 *
 * 🔴 TROIS VALEURS, PARCE QU'IL Y A TROIS CAS -- et `stoppedEarly` n'en
 * distinguait que deux.
 *
 * Un `stoppedEarly: false` recouvrait « aucune politique n a ete declaree » ET
 * « une politique a ete declaree et ne s est jamais produite ». Ce sont deux
 * situations opposees : la premiere ne dit rien du flux, la seconde dit que
 * rien dans le flux n a atteint le seuil de l auteur. C est la meme famille
 * d ambiguite que « zero signal » cote serveur, fermee par
 * `done.runtime.silence_means`.
 *
 * C est aussi le champ sur lequel un `Switch` n8n peut router : une valeur,
 * trois branches.
 */
export const DECIDED_NO_POLICY = 'no_policy' as const;
export const DECIDED_NOT_SATISFIED = 'declared_not_satisfied' as const;
export const DECIDED_SATISFIED = 'satisfied' as const;

export type DecisionOutcome =
  | typeof DECIDED_NO_POLICY
  | typeof DECIDED_NOT_SATISFIED
  | typeof DECIDED_SATISFIED;

export const DECISION_OUTCOMES: readonly DecisionOutcome[] = [
  DECIDED_NO_POLICY,
  DECIDED_NOT_SATISFIED,
  DECIDED_SATISFIED,
];

/** Ce que le consommateur a REELLEMENT fait de sa lecture. */
export type ConsumerAction = 'kept_reading' | 'stopped_reading';

/**
 * La trace de la decision, joignable a l'observation persistee.
 *
 * ⚠ Elle n affirme RIEN sur l effet de cette decision. Les deux champs
 * `neomundiApplied` et `effectMeasured` existent pour que cette separation
 * soit STRUCTURELLE et non seulement documentee : un lecteur qui ne lit que la
 * charge ne doit pas pouvoir croire a une efficacite qui n a pas ete mesuree.
 */
export interface ConsumerDecision {
  /** La version de CET enregistrement. Voir `DECISION_CONTRACT`. */
  readonly decisionContract: typeof DECISION_CONTRACT;
  /** La condition declaree par l auteur, verbatim. */
  readonly policy: StopWhen;
  /** Laquelle des trois situations s est produite. Routable. */
  readonly outcome: DecisionOutcome;
  /** Ce que le consommateur a fait de sa lecture. */
  readonly action: ConsumerAction;
  /**
   * Les clefs de JOINTURE du signal qui a satisfait la politique, ou `null`.
   *
   * 🟢 `sequence` et `requestId` suffisent a rejoindre l observation
   * persistee : c est ce qui rendra une qualification d efficacite possible
   * plus tard, et c est pour cela qu elles sont conservees ici.
   */
  readonly satisfiedBy: {
    readonly sequence: number | null;
    readonly requestId: string | null;
    readonly receivedAfterMs: number;
    readonly atToken: number | null;
    /**
     * ⚠ `changed`, et non un nom neuf : c est le champ que le signal porte et
     * que `satisfiesStop` lit. Un troisieme vocabulaire, apres celui du
     * serveur et celui de la librairie, serait la pire option.
     */
    readonly changed: readonly string[] | null;
  } | null;
  /** Combien de signaux ont ete confrontes a la politique. */
  readonly signalsConsidered: number;
  /**
   * 🔴 TOUJOURS `false`, et ce n est pas une valeur par defaut.
   *
   * NeoMundi n applique rien : il mesure et il emet. L arret vient du
   * workflow. Le signal du serveur porte `enforcement.applied: false`, et ce
   * champ le redit du cote du consommateur pour qu aucune lecture partielle ne
   * puisse l attribuer a NeoMundi.
   */
  readonly neomundiApplied: false;
  readonly neomundiAppliedMeans: string;
  /**
   * 🔴 TOUJOURS `null`. Cet enregistrement dit ce qui a ete DECIDE, jamais ce
   * que la decision a PRODUIT. Mesurer un effet demande un bras de comparaison
   * et un plancher de bruit declare -- rien de cela n est ici.
   */
  readonly effectMeasured: null;
  readonly effectMeasuredMeans: string;
}

/** Un signal recu, plus quand il est arrive du point de vue du consommateur. */
export interface ReceivedSignal {
  readonly signal: RuntimeSignal;
  /**
   * Millisecondes entre l'ouverture du flux et la reception de CE signal,
   * mesurees par le consommateur.
   *
   * 🔴 Ce n'est PAS la latence d'emission du serveur. Le signal porte son
   * propre `emitted_at`; cette valeur dit quand le consommateur l'a vu. L'ecart
   * entre les deux est le transport, et le confondre avec la mesure serait
   * attribuer au serveur un retard de reseau.
   */
  readonly receivedAfterMs: number;
}

export interface StreamResult {
  readonly ending: StreamEnding;
  readonly signals: readonly ReceivedSignal[];
  /** La charge de l'evenement `done`, ou `null` si le flux n'y est pas arrive. */
  readonly done: Record<string, unknown> | null;
  /**
   * 🔴 Ce que LE WORKFLOW a fait, et non ce que NeoMundi a fait.
   *
   * `true` quand la condition declaree par l'auteur s'est produite et que la
   * lecture a cesse. Le signal du serveur garde `enforcement.applied: false`,
   * qui reste vrai -- NeoMundi n'a rien applique. Les deux faits sont
   * distincts et portes par deux champs distincts.
   */
  readonly stoppedEarly: boolean;
  /** Le signal qui a satisfait la condition, ou `null`. */
  readonly stoppedOn: ReceivedSignal | null;
  /** Nombre de fragments de texte vus avant l'arret. */
  readonly chunksSeen: number;
  /** Millisecondes entre l'ouverture et la fin de la lecture. */
  readonly totalMs: number;
  /**
   * `RUNTIME-EXT-41` -- la TRACE de la decision, toujours presente.
   *
   * 🔴 Presente meme quand aucune politique n a ete declaree : c est ce qui
   * permet de distinguer « pas de politique » de « politique jamais
   * satisfaite ». Un enregistrement absent se lirait comme « rien ne s est
   * passe », ce qui est precisement l ambiguite a fermer.
   */
  readonly decision: ConsumerDecision;
}

/** Une couture de test : la meme signature que `fetch`, en lecture de flux. */
export type StreamFetchLike = (
  url: string,
  init: Record<string, unknown>,
) => Promise<{
  ok: boolean;
  status: number;
  text: () => Promise<string>;
  body?: {
    getReader(): {
      read(): Promise<{ done: boolean; value?: Uint8Array }>;
      cancel(): Promise<void>;
    };
  } | null;
}>;

/** Une horloge injectable, pour que les latences soient testables. */
export type ClockLike = () => number;

export class StreamError extends Error {
  constructor(
    message: string,
    readonly httpStatus: number | null = null,
  ) {
    super(message);
    this.name = 'StreamError';
  }
}

export interface StreamRequestBody {
  prompt: string;
  providerApiKey: string;
  model?: string;
  provider?: string;
  systemPrompt?: string;
  maxTokens?: number;
  temperature?: number;
  metadata?: Record<string, unknown>;
  /**
   * `RUNTIME-EXT-37` -- la mesure continue, demandee par REQUETE.
   *
   * `undefined` : le champ n est PAS envoye, et le serveur decide seul comme
   * aujourd hui. C est ce qui garantit qu aucun workflow existant ne change.
   *
   * `true` : actif si la plateforme et le compte l autorisent ; sinon REFUSE,
   * et le refus est declare dans `done.runtime.resolved_from`.
   *
   * `false` : inerte, toujours.
   */
  runtime?: boolean;
}

/**
 * Le corps de `POST /v1/govern/stream`, assemble a part pour etre teste sans
 * socket -- la meme separation que `buildGovernBody` dans `submit.ts`.
 *
 * 🔴 Un champ inconnu est OMIS, jamais defaulte : le serveur documente ses
 * propres valeurs par defaut, et en inventer une ici ferait divorcer ce nœud
 * et le SDK sur ce qui a ete demande.
 */
export function buildStreamBody(req: StreamRequestBody): Record<string, unknown> {
  if (typeof req.prompt !== 'string' || req.prompt.length === 0) {
    throw new StreamError('prompt must be a non-empty string');
  }
  if (typeof req.providerApiKey !== 'string' || req.providerApiKey.length < 10) {
    throw new StreamError('providerApiKey must be at least 10 characters');
  }
  const body: Record<string, unknown> = {
    prompt: req.prompt,
    provider_api_key: req.providerApiKey,
  };
  if (req.model) body.model = req.model;
  if (req.provider) body.provider = req.provider;
  if (req.systemPrompt) body.system_prompt = req.systemPrompt;
  if (typeof req.maxTokens === 'number') body.max_tokens = req.maxTokens;
  if (typeof req.temperature === 'number') body.temperature = req.temperature;
  if (req.metadata) body.metadata = req.metadata;
  // 🔴 `typeof === 'boolean'` et non une verite JS : `false` doit partir sur le
  // fil, car il DESACTIVE. Un `if (req.runtime)` l aurait avale, et le canal
  // serait reste actif alors que l auteur du workflow l a coupe.
  if (typeof req.runtime === 'boolean') body.runtime = req.runtime;
  return body;
}

/**
 * Traduire la charge snake_case du serveur dans la forme du paquet.
 *
 * 🔴 UN SEUL ANALYSEUR, DEUX SURFACES. Les gardes viennent de `shape.ts`,
 * partages avec `submit.ts` : le meme defaut de contenu refuse de la meme
 * facon, quelle que soit la route. En particulier un agregat retenu reste
 * `null` et ne devient jamais `0`.
 *
 * ⚠ Ce qui est ABSENT devient `null`, et jamais une valeur inventee. Un
 * consommateur doit pouvoir distinguer « le serveur n a pas publie ce champ »
 * de « il a publie zero ».
 *
 * 🔴 `enforcement` est reconstruit en dur a `{applied: false, by: null}`
 * plutot que recopie. Le type l exige deja, mais le dire ici ferme la derniere
 * porte : meme si un serveur futur, altere ou usurpe emettait
 * `applied: true`, ce nœud ne le transmettrait PAS au workflow. L autorite sur
 * l action appartient au consommateur, et aucune charge reseau ne doit pouvoir
 * la lui retirer.
 */
export function normaliseRuntimeSignal(raw: unknown): RuntimeSignal {
  const r = asRecord(raw) ?? {};
  const m = asRecord(r.measurement) ?? {};
  const g = asRecord(r.governance) ?? {};
  const changed = asStringArray(r.changed);
  return {
    signalContract: asStringOrNull(r.signal_contract),
    requestId: asStringOrNull(r.request_id),
    sequence: asIntOrNull(r.sequence),
    emittedAt: asStringOrNull(r.emitted_at),
    atToken: asIntOrNull(r.at_token),
    atTokenUnit: asStringOrNull(r.at_token_unit),
    measurementVersion: asStringOrNull(r.measurement_version),
    measurement: {
      status: asStringOrNull(m.status),
      stabilityScore: asNumberOrNull(m.stability_score),
      valueKind: asStringOrNull(m.value_kind),
      aggregatePublishable:
        typeof m.aggregate_publishable === 'boolean' ? m.aggregate_publishable : null,
      missingRequiredSignals: asStringArray(m.missing_required_signals),
      signalsAvailable: asStringArray(m.signals_available),
      signalsFresh: asStringArray(m.signals_fresh),
      signalsStale: asStringArray(m.signals_stale),
      signalAge: asRecord(m.signal_age),
      signalAgeLimit: asRecord(m.signal_age_limit),
      signalAgeUnit: asStringOrNull(m.signal_age_unit),
      confidence: asNumberOrNull(m.confidence),
    },
    governance: {
      decision: asStringOrNull(g.decision),
      decisionIsProvisional:
        typeof g.decision_is_provisional === 'boolean'
          ? g.decision_is_provisional
          : null,
    },
    advisory: null,
    enforcement: { applied: false, by: null },
    changed,
  };
}

/**
 * Faut-il cesser de lire sur ce signal ?
 *
 * 🔴 Lu sur `changed`, que le serveur publie -- jamais sur `decision`. Mesure
 * du 2026-12-02 : `decision` vaut `ALLOW` sur toutes les fenetres des quatre
 * scenarios, derive reelle comprise. Une condition posee sur lui ne se
 * produirait jamais.
 */
export function satisfiesStop(signal: RuntimeSignal, stopWhen: StopWhen): boolean {
  if (stopWhen === STOP_NEVER) return false;
  const changed = signal.changed;
  if (changed === null || changed.length === 0) return false;
  if (stopWhen === STOP_ON_ANY_SIGNAL) return true;
  return changed.includes(stopWhen);
}

/**
 * Decouper un tampon SSE en trames completes.
 *
 * Rend les trames entieres et ce qui reste -- une trame coupee par une
 * frontiere de lecture ne doit pas etre analysee a moitie.
 */
export function splitFrames(buffer: string): { frames: string[]; rest: string } {
  const normalised = buffer.replace(/\r\n/g, '\n');
  const parts = normalised.split('\n\n');
  const rest = parts.pop() ?? '';
  return { frames: parts.filter((p) => p.trim() !== ''), rest };
}

/** Lire une trame SSE : son nom d'evenement et sa charge decodee. */
export function parseFrame(frame: string): { event: string; data: unknown } | null {
  let event = 'message';
  const dataLines: string[] = [];
  for (const line of frame.split('\n')) {
    if (line.startsWith('event:')) event = line.slice(6).trim();
    else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim());
  }
  if (dataLines.length === 0) return null;
  try {
    return { event, data: JSON.parse(dataLines.join('\n')) };
  } catch {
    // 🔴 Une trame illisible n'est pas une trame vide : la signaler plutot que
    // l'avaler, sinon un flux corrompu ressemble a un flux sans signal.
    return { event, data: { __unparsable: dataLines.join('\n').slice(0, 200) } };
  }
}

/**
 * Ouvrir le flux gouverne, le lire, et rendre ce qu'on a vu.
 *
 * 🔴 La cle du fournisseur ne doit JAMAIS atteindre un message d'erreur, un
 * journal ou un element de workflow. Elle voyage dans le corps, et aucune
 * branche d'erreur ci-dessous ne recopie ce corps.
 */
export async function consumeStream(opts: {
  baseUrl: string;
  apiKey: string;
  request: StreamRequestBody;
  stopWhen?: StopWhen;
  timeoutMs?: number;
  fetchImpl?: StreamFetchLike;
  clock?: ClockLike;
}): Promise<StreamResult> {
  const base = opts.baseUrl.replace(/\/+$/, '');
  if (!/^https?:\/\//.test(base)) {
    throw new StreamError('baseUrl must start with http:// or https://');
  }
  const stopWhen: StopWhen = opts.stopWhen ?? STOP_NEVER;
  // 🔴 `fetch` est reference directement, PAS via `globalThis` : le scanner
  // communautaire interdit `globalThis` sans condition, et un nœud qui le
  // declenche ne peut pas etre verifie.
  const doFetch = opts.fetchImpl ?? (fetch as unknown as StreamFetchLike);
  if (!doFetch) throw new StreamError('no fetch implementation available');
  // 🔴 `AbortSignal.timeout` plutot qu'une paire de timers : le meme scanner
  // interdit `setTimeout` et `clearTimeout`, et cette primitive s'arme et se
  // desarme seule -- aucun descripteur a fuir.
  const signal = AbortSignal.timeout(opts.timeoutMs ?? 300_000);
  const clock: ClockLike = opts.clock ?? (() => Date.now());
  const t0 = clock();

  let res: Awaited<ReturnType<StreamFetchLike>>;
  try {
    res = await doFetch(`${base}${STREAM_PATH}`, {
      method: 'POST',
      headers: {
        'X-API-Key': opts.apiKey,
        'Content-Type': 'application/json',
        Accept: 'text/event-stream',
      },
      body: JSON.stringify(buildStreamBody(opts.request)),
      signal,
    });
  } catch (err) {
    throw new StreamError(
      `the measurement stream could not be opened: ${(err as Error).message}`,
    );
  }

  if (!res.ok) {
    // Le corps d'erreur est tronque et la cle n'y figure pas : le serveur ne
    // recopie pas la requete dans ses erreurs de validation de cle.
    let body = '';
    try {
      body = (await res.text()).slice(0, 400);
    } catch {
      body = '(unreadable)';
    }
    throw new StreamError(
      `the measurement stream answered HTTP ${res.status}: ${body}`,
      res.status,
    );
  }

  const reader = res.body?.getReader();
  if (!reader) {
    throw new StreamError(
      'the response carries no readable body: this host cannot stream, and a ' +
        'buffered response is not an intra-generation signal',
    );
  }

  const decoder = new TextDecoder();
  const signals: ReceivedSignal[] = [];
  let buffer = '';
  let done: Record<string, unknown> | null = null;
  let stoppedOn: ReceivedSignal | null = null;
  let chunksSeen = 0;
  let ending: StreamEnding = ENDED_WITHOUT_DONE;

  try {
    for (;;) {
      const read = await reader.read();
      if (read.done) break;
      buffer += decoder.decode(read.value ?? new Uint8Array(), { stream: true });
      const { frames, rest } = splitFrames(buffer);
      buffer = rest;

      for (const frame of frames) {
        const parsed = parseFrame(frame);
        if (parsed === null) continue;

        if (parsed.event === 'chunk') {
          chunksSeen += 1;
          continue;
        }
        if (parsed.event === 'done') {
          done = parsed.data as Record<string, unknown>;
          ending = ENDED_COMPLETED;
          continue;
        }
        if (parsed.event === SIGNAL_EVENT) {
          const received: ReceivedSignal = {
            signal: normaliseRuntimeSignal(parsed.data),
            receivedAfterMs: clock() - t0,
          };
          signals.push(received);
          if (stoppedOn === null && satisfiesStop(received.signal, stopWhen)) {
            // 🔴 La bifurcation du CONSOMMATEUR : on cesse de lire.
            //
            // ⚠ Et ce que cela coute, dit ici plutot que decouvert apres : la
            // generation est ABANDONNEE, donc il n y aura PAS d evenement
            // `done` et AUCUNE observation ne sera persistee pour ce tour. Un
            // bras experimental qui s arrete ainsi produit donc des tours SANS
            // mesure de cloture, et comparer ses moyennes a celles d un bras
            // complet comparerait deux populations differentes.
            stoppedOn = received;
            ending = ENDED_STOPPED_BY_WORKFLOW;
            break;
          }
        }
      }
      if (stoppedOn !== null) break;
    }
  } finally {
    // Fermer dans tous les cas : une lecture abandonnee sans `cancel` laisse
    // la connexion ouverte cote hote.
    try {
      await reader.cancel();
    } catch {
      /* une annulation qui echoue ne doit pas masquer le resultat */
    }
  }

  return {
    ending,
    signals,
    done,
    stoppedEarly: stoppedOn !== null,
    stoppedOn,
    chunksSeen,
    totalMs: clock() - t0,
    decision: recordDecision(stopWhen, signals, stoppedOn),
  };
}

/**
 * `RUNTIME-EXT-41` -- construire la trace de la decision deja prise.
 *
 * 🟢 CE QUE CETTE FONCTION NE FAIT PAS, ET C EST L ESSENTIEL
 *
 * Elle ne DECIDE rien. La decision appartient a `satisfiesStop`, qui existait
 * deja et n a pas bouge. Elle ne fait que RELEVER ce qui a ete decide, pour
 * qu un consommateur puisse router dessus et qu une qualification ulterieure
 * puisse s y joindre. Construire un second moteur de decision aurait cree deux
 * verites sur le meme fait.
 */
export function recordDecision(
  policy: StopWhen,
  signals: readonly ReceivedSignal[],
  stoppedOn: ReceivedSignal | null,
): ConsumerDecision {
  // 🔴 `never` EST l absence de politique, pas une politique qui echoue.
  // L auteur n a declare aucune condition : confondre les deux ferait lire
  // « rien n a atteint le seuil » la ou aucun seuil n existe.
  const declared = policy !== STOP_NEVER;
  const outcome: DecisionOutcome = !declared
    ? DECIDED_NO_POLICY
    : stoppedOn !== null
      ? DECIDED_SATISFIED
      : DECIDED_NOT_SATISFIED;

  return {
    decisionContract: DECISION_CONTRACT,
    policy,
    outcome,
    action: stoppedOn !== null ? 'stopped_reading' : 'kept_reading',
    satisfiedBy:
      stoppedOn === null
        ? null
        : {
            sequence: stoppedOn.signal.sequence,
            requestId: stoppedOn.signal.requestId,
            receivedAfterMs: stoppedOn.receivedAfterMs,
            atToken: stoppedOn.signal.atToken,
            changed: stoppedOn.signal.changed,
          },
    signalsConsidered: signals.length,
    neomundiApplied: false,
    neomundiAppliedMeans:
      'NeoMundi ne applique rien : il mesure et il emet. Tout arret vient du ' +
      'workflow, et le signal du serveur garde `enforcement.applied: false`.',
    effectMeasured: null,
    effectMeasuredMeans:
      'aucune efficacite ne est mesuree par cet enregistrement : il dit ce ' +
      'qui a ete DECIDE, jamais ce que la decision a PRODUIT. Mesurer un ' +
      'effet demande un bras de comparaison et un plancher de bruit declare.',
  };
}

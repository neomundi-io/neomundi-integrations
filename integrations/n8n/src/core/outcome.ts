/**
 * The outcome of one measurement attempt, and the closed set of reasons it
 * can refuse.
 *
 * The vocabulary is NOT invented here. Every status below already exists in
 * `otel-neomundi`, `litellm-neomundi` or `agent-framework-neomundi`. A third
 * vocabulary, after the server's and the library's, would be the worst
 * option -- so this file reuses names and adds none.
 */

/** Submitted: the observation reached the API and was persisted. */
export const SUBMITTED = 'submitted' as const;

/**
 * Refusals, each reused verbatim from a sibling integration.
 *
 * 🔴 `not_submitted_unverified_token_count` is `litellm-neomundi`'s name for
 * a count the provider did not publish. n8n's `tokenUsageEstimate` is exactly
 * that case, so it carries exactly that name.
 */
export const REFUSALS = {
  /** n8n recorded `tokenUsageEstimate`: ITS estimate, not the provider's count. */
  UNVERIFIED_TOKEN_COUNT: 'not_submitted_unverified_token_count',
  /** No count of any kind was found on the input. */
  NO_TOKEN_COUNT: 'not_submitted_no_token_count',
  /** A count was present but is not a usable positive integer (see n8n#43273). */
  INVALID_TOKEN_COUNT: 'not_submitted_invalid_token_count',
  /** No latency was observed or declared. */
  NO_LATENCY: 'not_submitted_no_latency',
  /** The input is not a model interaction. */
  NOT_A_MODEL_CALL: 'not_submitted_not_a_model_call',
  /** `submit` is off: nothing left this process, nothing was billed. */
  LOCAL_ONLY: 'not_submitted_local_only',
  /** The host workflow itself failed; there is no complete interaction. */
  APPLICATION_ERROR: 'not_submitted_application_error',
  /** The measurement API could not be reached. */
  TRANSPORT_ERROR: 'not_submitted_transport_error',
  /** A defect in this layer. Never silently swallowed. */
  INTERNAL_ERROR: 'not_submitted_internal_error',
} as const;

export type RefusalStatus = (typeof REFUSALS)[keyof typeof REFUSALS];
export type OutcomeStatus = typeof SUBMITTED | RefusalStatus;

/**
 * Where a token count came from. 🔴 This is the field that decides whether an
 * observation may be submitted at all, so it is never defaulted.
 */
export type TokenSource =
  /** The provider published it; n8n recorded it under `tokenUsage`. */
  | 'provider_published'
  /** n8n estimated it. Never submitted. */
  | 'n8n_estimate'
  /** The workflow author declared it explicitly. */
  | 'caller_declared';

/**
 * Where a measurement-context identifier came from.
 *
 * 🔴 `caller_declared` IS DELIBERATELY ABSENT, and that is the whole point.
 *
 * The API does not return the context in the body; it echoes it in the
 * `X-Measurement-Context` response header -- and it NORMALISES it on the way
 * (closed charset, and a hashed form beyond a length cap). The value the
 * author typed and the lane the observation actually landed in can therefore
 * differ. Echoing the author's own input back as if it were the lane would be
 * a name and its quantity divorcing, which is the defect this library spends
 * most of its comments preventing.
 *
 * So: the server's echo, or an explicit absence. Never a substitution.
 */
export type ContextSource = 'server_echo' | 'unavailable';

/**
 * What the API said about the interaction, handed back to the workflow.
 *
 * 🔴 WHY THIS EXISTS, MEASURED ON 2026-12-02
 *
 * `submit.ts` already PARSED `governance.decision` and `measurement.status`,
 * and this file already carried none of them: the node dropped both. A
 * workflow therefore learned THAT something was measured and never WHAT was
 * measured, so it could not branch on anything. The signal did not need to be
 * built -- it needed to be handed over.
 *
 * 🔴 THE FOUR LEVELS ARE KEPT APART BY STRUCTURE, NOT BY CONVENTION
 *
 * The mission requires measurement, decision, recommendation and action to
 * stay distinguishable. A flat bag of fields leaves that to the reader's
 * goodwill, so each level gets its own named slot -- including the two that
 * are EMPTY, because an empty named slot is a statement and an omission is
 * not.
 *
 * 🔴 AND NO POLICY IS IMPOSED. There is no `shouldStop`, no `intervene`, no
 * threshold and no severity ranking anywhere here. NeoMundi measures and
 * says so; the workflow decides what that is worth. A boolean named for an
 * action would be this library deciding in the client's place -- the exact
 * mistake `gov_runtime.py` was rewritten, the day it was written, to undo.
 */
export interface SurfacedSignal {
  /** MESURE — ce qui a été observé, et ce qui n'a pas pu l'être. */
  readonly measurement: {
    /** `measurement.status`. */
    readonly status: string | null;
    /** The signals that came back usable. */
    readonly measuredSignals: readonly string[] | null;
    /** The ones that did not, each with its cause. */
    readonly unmeasuredSignals: Readonly<Record<string, unknown>> | null;
    /**
     * `quality.stability_score`.
     *
     * 🔴 `null` is a MEANING here, not a missing value: the API withholds the
     * aggregate when a required input was not measured. A workflow that reads
     * `null` as `0` would read an outage as the worst possible quality.
     */
    readonly stabilityScore: number | null;
  };
  /** DÉCISION — ce que le moteur a conclu, et sur quelle base. */
  readonly governance: {
    /** `ALLOW` or `FLAG` in OBS mode. Never a recommendation. */
    readonly decision: string | null;
    /** Measured thresholds, or an incomplete measurement. */
    readonly decisionBasis: string | null;
    readonly reasons: readonly string[] | null;
  };
  /**
   * RECOMMANDATION — none, and said rather than omitted.
   *
   * ⚠ `POST /v1/govern` serves no advisory block. The RGC contract has
   * `governance.advisory`, this route does not, and a reader must be able to
   * tell "no recommendation was made" from "a recommendation exists
   * somewhere I did not look". Always `null` today.
   */
  readonly advisory: null;
  /**
   * ACTION — never, and the type itself forbids it.
   *
   * `applied` is typed as the literal `false`, so a future change that tried
   * to set it true would not compile. That is deliberate: NeoMundi provides
   * signals, the consuming system keeps authority over corrective action.
   */
  readonly enforcement: {
    readonly applied: false;
    readonly by: null;
  };
  /** The experimental arm this observation landed in. */
  readonly measurementContext: {
    readonly id: string | null;
    readonly source: ContextSource;
  };
}

export interface Outcome {
  readonly status: OutcomeStatus;
  readonly submitted: boolean;
  /** Present only when the API accepted and persisted the observation. */
  readonly requestId: string | null;
  /** 🔴 Omitted, never zero, when not measured. */
  readonly tokenCount?: number;
  readonly tokenSource?: TokenSource;
  readonly latencyMs?: number;
  readonly modelName?: string;
  readonly measurementVersion?: string | null;
  /** A human-readable reason. Always present on a refusal, null on success. */
  readonly reason: string | null;
  /**
   * What the API said, when it answered. Absent on every refusal.
   *
   * 🟢 ADDITIVE. A workflow that ignores this key behaves exactly as before,
   * and nothing that was already published changed name, type or meaning.
   * Absent rather than null-filled on a refusal: a refusal opened no socket,
   * so there is no measurement to report -- not a measurement reporting
   * nothing.
   */
  readonly signal?: SurfacedSignal;
}

export function submitted(fields: {
  requestId: string;
  tokenCount: number;
  tokenSource: TokenSource;
  latencyMs: number;
  modelName?: string;
  measurementVersion?: string | null;
  /**
   * What the API said. Optional so an existing caller compiles unchanged --
   * and when it is omitted the key is absent from the result, not null,
   * because "no signal was handed over" and "a signal that says nothing" are
   * different facts.
   */
  signal?: SurfacedSignal;
}): Outcome {
  return {
    status: SUBMITTED,
    submitted: true,
    requestId: fields.requestId,
    tokenCount: fields.tokenCount,
    tokenSource: fields.tokenSource,
    latencyMs: fields.latencyMs,
    ...(fields.modelName === undefined ? {} : { modelName: fields.modelName }),
    measurementVersion: fields.measurementVersion ?? null,
    reason: null,
    ...(fields.signal === undefined ? {} : { signal: fields.signal }),
  };
}

/**
 * A refusal. 🔴 `tokenCount` and `latencyMs` are OMITTED when not measured --
 * never set to zero. Zero is the most favourable value, and a measurement
 * that was never taken must not be able to look like a measurement of zero.
 */
export function refused(
  status: RefusalStatus,
  reason: string,
  measured: { tokenCount?: number; tokenSource?: TokenSource; latencyMs?: number; modelName?: string } = {},
): Outcome {
  const out: Record<string, unknown> = {
    status,
    submitted: false,
    requestId: null,
    reason,
  };
  if (typeof measured.tokenCount === 'number') out.tokenCount = measured.tokenCount;
  if (measured.tokenSource !== undefined) out.tokenSource = measured.tokenSource;
  if (typeof measured.latencyMs === 'number') out.latencyMs = measured.latencyMs;
  if (measured.modelName !== undefined) out.modelName = measured.modelName;
  return out as unknown as Outcome;
}

/**
 * Un signal INTRA-GENERATION, tel que l'evenement `governance_signal` le porte.
 *
 * 🔴 POURQUOI UN TYPE DISTINCT DE `SurfacedSignal`, ET NON UNE EXTENSION
 *
 * Le compilateur a refuse la premiere version, qui reutilisait
 * `SurfacedSignal` pour les deux surfaces -- et il avait raison. Les deux
 * signaux partagent la MEME DISCIPLINE a quatre niveaux nommes (mesure,
 * decision, recommandation, action) mais pas la meme disposition :
 *
 *   `POST /v1/govern`      agregat de CLOTURE. `quality.stability_score` est
 *                          publiable, `measured_signals` est au premier niveau.
 *   `governance_signal`    etat PROVISOIRE a mi-generation.
 *                          `measurement.stability_score` est etiquete
 *                          `value_kind`, il n est PAS comparable a l agregat
 *                          du `done`, et la fraicheur par signal n existe que
 *                          la.
 *
 * Les confondre dans un seul type laisserait un workflow comparer un nombre
 * provisoire a un nombre publie comme s ils etaient de la meme echelle. Deux
 * types, et le nom de chacun dit a quelle surface il appartient.
 *
 * ⚠ La convention de nommage, elle, est UNE SEULE : camelCase, comme partout
 * dans ce paquet. Le serveur sert du snake_case ; `normaliseRuntimeSignal` fait
 * la traduction, au meme endroit et avec les memes gardes que `submit.ts`.
 */
export interface RuntimeSignal {
  /** L'identifiant du contrat de signal, tel que le serveur le declare. */
  readonly signalContract: string | null;
  /**
   * 🔴 LA JOINTURE avec la preuve.
   *
   * C'est exactement le `request_id` sous lequel l'observation de ce tour sera
   * persistee et que l'evenement `done` publiera. Un signal intra-generation
   * nomme donc la meme observation que sa cloture -- sans lui, il ne nommerait
   * rien de verifiable.
   */
  readonly requestId: string | null;
  /** Monotone a partir de 1 : une perte ou un desordre se detecte sans horloge. */
  readonly sequence: number | null;
  /** Horodatage d'EMISSION, cote serveur. */
  readonly emittedAt: string | null;
  /** Ou l'on en etait dans la generation quand le signal a ete emis. */
  readonly atToken: number | null;
  readonly atTokenUnit: string | null;
  readonly measurementVersion: string | null;

  /** MESURE — l'etat observe, et ce qui n'a pas pu l'etre. */
  readonly measurement: {
    readonly status: string | null;
    /**
     * 🔴 PROVISOIRE, et il le dit lui-meme par `valueKind`. Ce nombre n'est
     * PAS comparable a `quality.stability_score` du `done` : il est calcule
     * sur une fenetre, pas sur la generation entiere.
     */
    readonly stabilityScore: number | null;
    readonly valueKind: string | null;
    readonly aggregatePublishable: boolean | null;
    readonly missingRequiredSignals: readonly string[] | null;
    readonly signalsAvailable: readonly string[] | null;
    /** 🟢 Ce que L2 a rendu lisible : quels signaux sont frais, lesquels perimes. */
    readonly signalsFresh: readonly string[] | null;
    readonly signalsStale: readonly string[] | null;
    readonly signalAge: Readonly<Record<string, unknown>> | null;
    readonly signalAgeLimit: Readonly<Record<string, unknown>> | null;
    readonly signalAgeUnit: string | null;
    readonly confidence: number | null;
  };

  /** DECISION — ce que le moteur conclut a cet instant, et qu'il est provisoire. */
  readonly governance: {
    /**
     * ⚠ Mesure du 2026-12-02 : vaut `ALLOW` sur TOUTES les fenetres des quatre
     * scenarios, derive reelle comprise. Une condition de workflow posee sur
     * lui ne se produirait jamais -- c'est pourquoi `satisfiesStop` lit
     * `changed` et jamais celui-ci.
     */
    readonly decision: string | null;
    readonly decisionIsProvisional: boolean | null;
  };

  /** RECOMMANDATION — aucune, et dit plutot qu'omis. */
  readonly advisory: null;

  /**
   * ACTION — jamais, et le type l'interdit.
   *
   * `applied` est le litteral `false` : un changement futur qui tenterait de le
   * mettre a vrai ne compilerait pas. NeoMundi fournit des signaux ; le systeme
   * consommateur garde l'autorite sur les actions correctives.
   */
  readonly enforcement: {
    readonly applied: false;
    readonly by: null;
  };

  /**
   * Ce qui a CHANGE depuis la derniere emission. Le vocabulaire du serveur,
   * repris tel quel -- c'est la seule base sur laquelle une bifurcation se
   * declenche utilement.
   */
  readonly changed: readonly string[] | null;
}

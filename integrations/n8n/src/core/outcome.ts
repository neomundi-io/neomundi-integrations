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
}

export function submitted(fields: {
  requestId: string;
  tokenCount: number;
  tokenSource: TokenSource;
  latencyMs: number;
  modelName?: string;
  measurementVersion?: string | null;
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

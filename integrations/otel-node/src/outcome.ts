/**
 * The outcome of one measurement attempt, and the closed set of reasons it
 * can refuse.
 *
 * The vocabulary is NOT invented here. Every status below already exists in
 * `otel-neomundi` (Python), `n8n-nodes-neomundi` and `litellm-neomundi`. A
 * third vocabulary, after the server's and the sibling libraries', would be
 * the worst option -- so this file reuses names and adds none.
 */

/** Submitted: the observation reached the API and was persisted. */
export const SUBMITTED = 'submitted' as const;
/** `sample_rate` excluded this interaction. No socket, nothing billed. */
export const SKIPPED_SAMPLING = 'skipped_sampling' as const;

export const REFUSALS = {
  /** `submit: false`. Everything was checked locally; nothing left the process. */
  LOCAL_ONLY: 'not_submitted_local_only',
  /** The caller declared no token count. A span's count is never a substitute. */
  NO_TOKEN_COUNT: 'not_submitted_no_token_count',
  /** The declared count is not a positive integer. */
  INVALID_TOKEN_COUNT: 'not_submitted_invalid_token_count',
  /** No GenAI span ended inside the interaction: nothing was observed. */
  NO_GENAI_SPAN: 'not_submitted_no_genai_span',
  /** Several measurable GenAI spans ended inside one interaction. */
  AMBIGUOUS_SPANS: 'not_submitted_ambiguous_spans',
  /** The GenAI span records an operation that is not one prompt and one completion. */
  UNSUPPORTED_OPERATION: 'not_submitted_unsupported_operation',
  /** The span carries no usable start and end time. */
  NO_LATENCY: 'not_submitted_no_latency',
  /** The application raised, or the model call itself failed (span status ERROR). */
  APPLICATION_ERROR: 'not_submitted_application_error',
  /** The measurement API could not be reached, or refused the submission. */
  TRANSPORT_ERROR: 'not_submitted_transport_error',
  /** A defect in this processor. Reported, never raised into the host. */
  INTERNAL_ERROR: 'not_submitted_internal_error',
} as const;

export type RefusalStatus = (typeof REFUSALS)[keyof typeof REFUSALS];
export type OutcomeStatus = typeof SUBMITTED | typeof SKIPPED_SAMPLING | RefusalStatus;

/** Always `'caller_declared'` when a count was used -- never read off a span. */
export type TokenSource = 'caller_declared';

/**
 * What the processor did about one interaction, and why.
 *
 * `submitted` is the only status under which `requestId` is set, and
 * `requestId` is the only reliable correlation key against the API. It is
 * also written into the trace, on the `neomundi.interaction` span.
 *
 * 🔴 Fields that were not measured are OMITTED, never defaulted -- the same
 * rule `otel-neomundi`'s `Outcome` dataclass and `n8n-nodes-neomundi`'s
 * `refused()` both hold. A measurement that was never taken must not be
 * able to look like a measurement of zero.
 */
export interface Outcome {
  readonly interactionId: string;
  readonly status: OutcomeStatus;
  readonly submitted: boolean;
  readonly requestId: string | null;
  /** `end - start` of the GenAI span, as the instrumentation observed it. */
  readonly latencyMs?: number;
  /** The count the caller declared. Never a span attribute. */
  readonly tokenCount?: number;
  readonly tokenSource?: TokenSource;
  /** The served model when the span says, else the requested one. */
  readonly modelName?: string;
  readonly provider?: string;
  readonly operation?: string;
  /** 32 and 16 hex digits: the trace and the GenAI span, for the backend. */
  readonly traceId?: string;
  readonly spanId?: string;
  /** The span carried `gen_ai.usage.*`. Reported, never submitted. */
  readonly spanReportedUsage?: boolean;
  readonly measurementVersion?: string | null;
  /** Human-readable reason, present on every non-`submitted` status. */
  readonly reason: string | null;
  /** Exception/error class name when one was caught. Never the message. */
  readonly errorType?: string;
}

export function outcome(
  fields: Omit<Outcome, 'submitted' | 'reason'> & { reason?: string | null },
): Outcome {
  return {
    ...fields,
    submitted: fields.status === SUBMITTED,
    reason: fields.reason ?? null,
  };
}

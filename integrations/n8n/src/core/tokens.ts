/**
 * Reading a token count out of n8n run data -- and refusing the ones n8n
 * did not get from the provider.
 *
 * 🔴 WHY THIS FILE IS THE WHOLE INTEGRATION
 *
 * n8n's `N8nLlmTracing` callback records a model call's usage under one of
 * TWO different field names, and the difference is the entire measurement
 * question:
 *
 *   - `tokenUsage`          -- the counts the PROVIDER returned
 *   - `tokenUsageEstimate`  -- n8n's OWN estimate, when the provider
 *                              returned none
 *
 * The names are n8n's, not ours, and they are machine-readable. So the
 * refusal is not a judgement: it is a field name. Only `tokenUsage` may be
 * submitted. `tokenUsageEstimate` is refused under the name
 * `litellm-neomundi` already uses for the same situation,
 * `not_submitted_unverified_token_count`.
 */

import { REFUSALS, type RefusalStatus, type TokenSource } from './outcome';

/** `totalTokens` was present and positive; used literally. */
export const TOKENS_PROVIDER_TOTAL = 'provider_total';
/** `promptTokens` and `completionTokens` were both positive; summed. */
export const TOKENS_PROVIDER_SUM = 'provider_sum';

export type CountBasis = typeof TOKENS_PROVIDER_TOTAL | typeof TOKENS_PROVIDER_SUM;

export interface CountFound {
  readonly ok: true;
  readonly tokenCount: number;
  readonly tokenSource: TokenSource;
  readonly basis: CountBasis;
}

export interface CountRefused {
  readonly ok: false;
  readonly status: RefusalStatus;
  readonly reason: string;
}

export type CountResult = CountFound | CountRefused;

/**
 * An integer that is really an integer and really positive.
 *
 * Mirrors `agent_framework_neomundi._positive_int` deliberately: in
 * JavaScript `true` is not a number, `1.5` is not a token count, and `NaN`
 * is not a quantity. None of them become a measurement.
 */
export function positiveInt(value: unknown): number | null {
  if (typeof value !== 'number') return null;
  if (!Number.isInteger(value)) return null;
  return value > 0 ? value : null;
}

/** The shape n8n writes. Every field is optional because n8n omits them. */
export interface N8nTokenUsage {
  promptTokens?: unknown;
  completionTokens?: unknown;
  totalTokens?: unknown;
}

/**
 * Decide a token count from the two fields n8n may have written.
 *
 * @param tokenUsage         n8n's `tokenUsage` -- the provider's counts.
 * @param tokenUsageEstimate n8n's `tokenUsageEstimate` -- n8n's own guess.
 *
 * The order of the checks is load-bearing and is documented inline.
 */
export function providerTokenCount(
  tokenUsage: N8nTokenUsage | null | undefined,
  tokenUsageEstimate: N8nTokenUsage | null | undefined,
): CountResult {
  // 1. No provider block at all. If n8n wrote an estimate, say so by name:
  //    the developer must know a count EXISTS and was refused, which is a
  //    different situation from no count at all.
  if (tokenUsage === null || tokenUsage === undefined) {
    if (tokenUsageEstimate !== null && tokenUsageEstimate !== undefined) {
      return {
        ok: false,
        status: REFUSALS.UNVERIFIED_TOKEN_COUNT,
        reason:
          'n8n recorded tokenUsageEstimate and no tokenUsage: the provider ' +
          'published no count and this number is n8n\'s own estimate. An ' +
          'estimate is never submitted as a measurement.',
      };
    }
    return {
      ok: false,
      status: REFUSALS.NO_TOKEN_COUNT,
      reason:
        'no tokenUsage and no tokenUsageEstimate were found on the input: ' +
        'there is no token count to trace to a provider response.',
    };
  }

  const prompt = positiveInt(tokenUsage.promptTokens);
  const completion = positiveInt(tokenUsage.completionTokens);

  // 2. 🔴 CHECKED BEFORE `totalTokens`, and that order is the point.
  //
  //    n8n#43273: with AWS Bedrock (and Claude extended thinking) n8n
  //    records a REAL `tokenUsage` whose `completionTokens` is 0. The
  //    `totalTokens` beside it is then prompt-only -- a positive number
  //    that UNDERSTATES the interaction.
  //
  //    If `totalTokens` were read first, that wrong count would be
  //    submitted and look perfectly well-formed. A response that reached
  //    the workflow is never zero completion tokens, so this signature is
  //    a defect, not a measurement.
  if (tokenUsage.completionTokens !== undefined && completion === null) {
    return {
      ok: false,
      status: REFUSALS.INVALID_TOKEN_COUNT,
      reason:
        'tokenUsage.completionTokens is present but not a positive integer ' +
        '(n8n#43273: some providers have their real usage dropped and ' +
        'completion recorded as 0). Any totalTokens beside it is ' +
        'prompt-only and would understate the interaction, so nothing is ' +
        'submitted.',
    };
  }

  // 3. The provider's own total, used literally.
  const total = positiveInt(tokenUsage.totalTokens);
  if (total !== null) {
    return {
      ok: true,
      tokenCount: total,
      tokenSource: 'provider_published',
      basis: TOKENS_PROVIDER_TOTAL,
    };
  }

  // 4. No total, but both halves published: add the provider's own two
  //    numbers. 🔴 This is the ONLY arithmetic in this file.
  if (prompt !== null && completion !== null) {
    return {
      ok: true,
      tokenCount: prompt + completion,
      tokenSource: 'provider_published',
      basis: TOKENS_PROVIDER_SUM,
    };
  }

  return {
    ok: false,
    status: REFUSALS.INVALID_TOKEN_COUNT,
    reason:
      'tokenUsage was present but carried no positive integer under ' +
      'totalTokens, nor under both promptTokens and completionTokens; ' +
      'nothing is reconstituted.',
  };
}

/**
 * The decision: given one n8n item, is there a measurable interaction here?
 *
 * 🔴 This function NEVER opens a socket and never bills anything. It is the
 * whole policy of the connector, kept pure so that the test suite can prove
 * the policy without n8n, without a key and without a provider -- the same
 * separation `crewai-neomundi` makes, where the host is not imported by the
 * suite at all.
 */

import { locateUsage, type UsagePath } from './locate';
import { providerTokenCount, positiveInt, type CountBasis } from './tokens';
import { REFUSALS, refused, type Outcome, type TokenSource } from './outcome';

export interface DecideInput {
  /** The item's JSON, as n8n hands it to the node. */
  json: unknown;
  /**
   * Latency in milliseconds. 🔴 Required, and never invented: n8n does not
   * publish a model call's duration on the item, so the workflow supplies
   * it (from the AI node's own timing, or a pair of Date nodes).
   */
  latencyMs?: unknown;
  modelName?: string;
  /**
   * `declaredTokenCount` is used only in `Declared` mode, where the author
   * points at the field holding the provider's count.
   */
  declaredTokenCount?: unknown;
  mode: 'auto' | 'declared';
  /** When false nothing leaves the process and nothing is billed. */
  submit: boolean;
}

export interface Decision {
  /** When `ok`, these are the metrics to submit. */
  readonly ok: boolean;
  readonly outcome?: Outcome;
  readonly tokenCount?: number;
  readonly tokenSource?: TokenSource;
  readonly latencyMs?: number;
  readonly basis?: CountBasis | 'declared';
  readonly usagePath?: UsagePath | null;
}

/**
 * Decide, without submitting.
 *
 * Returns either `{ok: true, ...}` with the metrics the caller may submit,
 * or `{ok: false, outcome}` carrying a refusal that is ready to be returned
 * to the workflow as-is.
 */
export function decide(input: DecideInput): Decision {
  // Latency first: it is required by the API and it is the one input this
  // layer cannot derive from anything. Checking it before the token count
  // means a workflow that forgot to wire it is told so, rather than being
  // told its tokens are fine and then failing.
  const latencyMs = toFiniteNonNegative(input.latencyMs);
  if (latencyMs === null) {
    return {
      ok: false,
      outcome: refused(
        REFUSALS.NO_LATENCY,
        'no latency was supplied. n8n does not publish a model call\'s ' +
          'duration on the item, so it must be wired from the workflow; it ' +
          'is never estimated here.',
      ),
    };
  }

  if (input.mode === 'declared') {
    const declared = positiveInt(input.declaredTokenCount);
    if (declared === null) {
      return {
        ok: false,
        outcome: refused(
          REFUSALS.INVALID_TOKEN_COUNT,
          'Declared mode was selected but the declared token count is not a ' +
            'positive integer. Nothing is substituted.',
          { latencyMs },
        ),
      };
    }
    return {
      ok: true,
      tokenCount: declared,
      // 🔴 Named for what it is. The author asserts this came from their
      // provider's response; this layer did not see the response and does
      // not pretend to have verified it.
      tokenSource: 'caller_declared',
      latencyMs,
      basis: 'declared',
      usagePath: null,
    };
  }

  const located = locateUsage(input.json);
  const count = providerTokenCount(located.usage, located.estimate);

  if (!count.ok) {
    // Keep the estimate's own number OUT of the outcome's `tokenCount`:
    // a refused estimate must not be readable as if it had been measured.
    return {
      ok: false,
      outcome: refused(count.status, enrich(count.reason, located.path), {
        latencyMs,
        ...(input.modelName === undefined ? {} : { modelName: input.modelName }),
        ...(count.status === REFUSALS.UNVERIFIED_TOKEN_COUNT
          ? { tokenSource: 'n8n_estimate' as TokenSource }
          : {}),
      }),
      usagePath: located.path,
    };
  }

  return {
    ok: true,
    tokenCount: count.tokenCount,
    tokenSource: count.tokenSource,
    latencyMs,
    basis: count.basis,
    usagePath: located.path,
  };
}

/**
 * Add the Agent-topology hint to a "nothing found" refusal.
 *
 * 🔴 A developer whose Agent node produced no count will otherwise think
 * they wired the node wrong. They did not: `n8n#26302` is closed as *not
 * planned*, so the count genuinely is not there to be read.
 */
function enrich(reason: string, path: UsagePath | null): string {
  if (path !== null) return reason;
  return (
    `${reason} If the upstream node is an AI Agent with a Chat Model ` +
    'sub-node, this is expected and not a wiring mistake: n8n#26302 ' +
    '(closed as not planned, 2026-03-19) means the sub-node\'s tokenUsage ' +
    'is never forwarded to the Agent\'s output. Measure the model call ' +
    'directly, or supply the count with Declared mode.'
  );
}

function toFiniteNonNegative(value: unknown): number | null {
  if (typeof value === 'string' && value.trim() !== '') {
    const parsed = Number(value);
    return Number.isFinite(parsed) && parsed >= 0 ? parsed : null;
  }
  if (typeof value !== 'number' || !Number.isFinite(value) || value < 0) return null;
  return value;
}

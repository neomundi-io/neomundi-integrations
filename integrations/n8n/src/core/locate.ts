/**
 * Finding the usage block on an n8n item -- and naming WHERE it was found.
 *
 * 🔴 WHY THE PATH IS PART OF THE MEASUREMENT
 *
 * In n8n the same interaction can carry its token counts in several
 * places, with different provenance, and they are not equivalent:
 *
 * | path on the item                  | who produced the numbers        |
 * |-----------------------------------|---------------------------------|
 * | `usage`                           | the PROVIDER, verbatim, in an   |
 * |                                   | OpenAI-compatible response body |
 * |                                   | (HTTP Request / OpenAI node)    |
 * | `response.tokenUsage`             | the provider, recorded by n8n's |
 * |                                   | `N8nLlmTracing` callback        |
 * | `tokenUsage`                      | likewise, on a chain's output   |
 * | `*.tokenUsageEstimate`            | 🔴 n8n ITSELF, by estimation    |
 *
 * The outcome reports the path, so a reader can tell a provider-published
 * count from an estimate without trusting this layer's word for it.
 *
 * 🔴 WHAT THIS FILE CANNOT DO, AND IT IS THE INTEGRATION'S MAIN LIMIT
 *
 * `n8n#26302` -- closed as *not planned* on 2026-03-19 -- establishes that
 * the AI **Agent** node does NOT forward its Chat Model sub-node's
 * `tokenUsage` to its own output. The maintainer's words: *"The tokenUsage
 * data is already being returned by the LangChain layer... but not
 * forwarded upstream."* So for the Agent-plus-sub-node topology there is
 * nothing on the item for this file to find, and no amount of searching
 * changes that. It is reported as a refusal that names the issue, never
 * worked around with an estimate.
 */

import type { N8nTokenUsage } from './tokens';

/** Where a usage block was found, verbatim. */
export type UsagePath =
  | 'usage'
  | 'response.tokenUsage'
  | 'tokenUsage'
  | 'response.tokenUsageEstimate'
  | 'tokenUsageEstimate';

export interface UsageLocated {
  /** Normalised to n8n's camelCase shape, whatever the source spelling. */
  usage: N8nTokenUsage | null;
  estimate: N8nTokenUsage | null;
  /** The path the returned block came from, for the record. */
  path: UsagePath | null;
}

function asRecord(v: unknown): Record<string, unknown> | null {
  return typeof v === 'object' && v !== null && !Array.isArray(v)
    ? (v as Record<string, unknown>)
    : null;
}

/**
 * Normalise a usage object to n8n's camelCase field names.
 *
 * Accepts the provider's snake_case spelling (`prompt_tokens`,
 * `completion_tokens`, `total_tokens` -- the OpenAI-compatible body that
 * reaches an n8n item through an HTTP Request or OpenAI node) and n8n's own
 * camelCase.
 *
 * 🔴 Renaming a key is NOT arithmetic: no value is combined, converted or
 * defaulted here. A key that is absent stays absent, so `tokens.ts` sees
 * exactly what the provider published and can refuse it on its own terms.
 */
export function normaliseUsage(raw: unknown): N8nTokenUsage | null {
  const r = asRecord(raw);
  if (!r) return null;
  const out: N8nTokenUsage = {};
  const prompt = 'promptTokens' in r ? r.promptTokens : r.prompt_tokens;
  const completion = 'completionTokens' in r ? r.completionTokens : r.completion_tokens;
  const total = 'totalTokens' in r ? r.totalTokens : r.total_tokens;
  if (prompt !== undefined) out.promptTokens = prompt;
  if (completion !== undefined) out.completionTokens = completion;
  if (total !== undefined) out.totalTokens = total;
  return Object.keys(out).length === 0 ? null : out;
}

/**
 * Search an item's JSON for a usage block, strongest provenance first.
 *
 * 🔴 The search is SHALLOW and the set of paths is CLOSED. A recursive hunt
 * through arbitrary JSON would eventually find a number called `totalTokens`
 * somewhere and submit it -- which is how a measurement stops meaning
 * anything. If a workflow keeps its counts elsewhere, the author points at
 * them explicitly with the node's `Declared` mode.
 */
export function locateUsage(json: unknown): UsageLocated {
  const root = asRecord(json);
  if (!root) return { usage: null, estimate: null, path: null };

  const response = asRecord(root.response);

  // Provider-verbatim first: an OpenAI-compatible `usage` body is the
  // provider's own payload, not a recording of it.
  const direct: Array<[UsagePath, unknown]> = [
    ['usage', root.usage],
    ['response.tokenUsage', response?.tokenUsage],
    ['tokenUsage', root.tokenUsage],
  ];
  for (const [path, candidate] of direct) {
    const usage = normaliseUsage(candidate);
    if (usage) return { usage, estimate: null, path };
  }

  // No provider block. Report an estimate if n8n wrote one, so the refusal
  // can say that a count exists and was refused -- not that none was found.
  const estimates: Array<[UsagePath, unknown]> = [
    ['response.tokenUsageEstimate', response?.tokenUsageEstimate],
    ['tokenUsageEstimate', root.tokenUsageEstimate],
  ];
  for (const [path, candidate] of estimates) {
    const estimate = normaliseUsage(candidate);
    if (estimate) return { usage: null, estimate, path };
  }

  return { usage: null, estimate: null, path: null };
}

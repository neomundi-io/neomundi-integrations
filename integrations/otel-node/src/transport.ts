/**
 * The transport. `POST /v1/govern`, over Node's built-in `fetch`.
 *
 * The wire contract is NOT reinvented here: it is taken field-for-field from
 * `n8n-nodes-neomundi`'s `submit.ts`, which itself mirrors
 * `neomundi-python-sdk-v2` (`client._build_request_body`). Three independent
 * implementations of the same contract is already one too many to improvise
 * a fourth from scratch.
 *
 * 🔴 A field whose value is unknown is OMITTED, never defaulted. The server
 * documents its own defaults; inventing one here would make this package
 * and its siblings disagree about what was measured.
 */

export const GOVERN_PATH = '/v1/govern';

export interface GovernMetrics {
  /** Required. The provider's count, declared by the caller. */
  tokenCount: number;
  /** Required. Milliseconds, observed from the GenAI span. */
  latencyMs: number;
  modelName?: string;
  promptLength?: number;
  responseLength?: number;
}

export interface GovernRequest {
  metrics: GovernMetrics;
  llmPrompt?: string;
  llmResponse?: string;
  metadata?: Record<string, unknown>;
  sourceType?: string;
  mode?: string;
}

export interface GovernResponse {
  requestId: string | null;
  measurementVersion: string | null;
  raw: unknown;
}

export class TransportError extends Error {
  constructor(
    message: string,
    readonly httpStatus: number | null = null,
  ) {
    super(message);
    this.name = 'TransportError';
  }
}

/** A seam for tests: the same signature as global `fetch`. */
export type FetchLike = (
  url: string,
  init: Record<string, unknown>,
) => Promise<{ ok: boolean; status: number; text: () => Promise<string> }>;

export function buildGovernBody(req: GovernRequest): Record<string, unknown> {
  const m = req.metrics;
  if (!Number.isInteger(m.tokenCount) || m.tokenCount <= 0) {
    throw new Error('tokenCount must be a positive integer');
  }
  if (typeof m.latencyMs !== 'number' || !Number.isFinite(m.latencyMs) || m.latencyMs < 0) {
    throw new Error('latencyMs must be a finite number >= 0');
  }

  const rawMetrics: Record<string, unknown> = {
    token_count: m.tokenCount,
    latency_ms: m.latencyMs,
  };
  if (typeof m.promptLength === 'number') rawMetrics.prompt_length = m.promptLength;
  if (typeof m.responseLength === 'number') rawMetrics.response_length = m.responseLength;
  if (m.modelName) rawMetrics.model_name = m.modelName;

  const body: Record<string, unknown> = {
    source_type: req.sourceType ?? 'llm',
    mode: req.mode ?? 'OBS',
    raw_metrics: rawMetrics,
  };
  if (typeof req.llmPrompt === 'string') body.llm_prompt = req.llmPrompt;
  if (typeof req.llmResponse === 'string') body.llm_response = req.llmResponse;
  if (req.metadata) body.metadata = req.metadata;
  return body;
}

/**
 * Submit one observation. 🔴 This is a BILLED call: it creates a
 * measurement. There is no trace-only route on the API.
 */
export async function submitObservation(opts: {
  baseUrl: string;
  apiKey: string;
  request: GovernRequest;
  timeoutMs?: number;
  fetchImpl?: FetchLike;
}): Promise<GovernResponse> {
  const base = opts.baseUrl.replace(/\/+$/, '');
  if (!/^https?:\/\//.test(base)) {
    throw new TransportError('baseUrl must start with http:// or https://');
  }
  const doFetch = opts.fetchImpl ?? (fetch as unknown as FetchLike);
  const body = buildGovernBody(opts.request);
  const signal = AbortSignal.timeout(opts.timeoutMs ?? 30_000);

  let res: Awaited<ReturnType<FetchLike>>;
  try {
    res = await doFetch(`${base}${GOVERN_PATH}`, {
      method: 'POST',
      headers: {
        'X-API-Key': opts.apiKey,
        'Content-Type': 'application/json',
        Accept: 'application/json',
      },
      body: JSON.stringify(body),
      signal,
    });
  } catch (err) {
    throw new TransportError(`the measurement API could not be reached: ${(err as Error).message}`);
  }

  const text = await res.text();
  if (!res.ok) {
    throw new TransportError(
      `the measurement API answered HTTP ${res.status}: ${truncate(text, 400)}`,
      res.status,
    );
  }

  let parsed: unknown;
  try {
    parsed = JSON.parse(text);
  } catch {
    throw new TransportError('the measurement API returned a non-JSON 2xx body');
  }

  const obj = (parsed ?? {}) as Record<string, unknown>;
  const audit = (obj.audit ?? {}) as Record<string, unknown>;
  return {
    requestId: typeof obj.request_id === 'string' ? obj.request_id : null,
    measurementVersion: typeof audit.measurement_version === 'string' ? audit.measurement_version : null,
    raw: parsed,
  };
}

function truncate(s: string, n: number): string {
  return s.length <= n ? s : `${s.slice(0, n)}…`;
}

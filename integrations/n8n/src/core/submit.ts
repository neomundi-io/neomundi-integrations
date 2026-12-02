/**
 * The transport. `POST /v1/govern`, over Node's built-in `fetch`.
 *
 * 🔴 ZERO RUNTIME DEPENDENCIES, AND IT IS NOT A STYLE CHOICE
 *
 * n8n's community-node verification guidelines forbid run-time
 * dependencies outright. A node that depends on an HTTP client, or on a
 * NeoMundi JavaScript SDK, is not eligible for verification -- and only
 * verified nodes can run on n8n Cloud. So this file speaks the documented
 * wire contract directly, and the contract is the thing we reuse, not a
 * package.
 *
 * The body shape is taken from `neomundi-python-sdk-v2`
 * (`client._build_request_body`) and mirrors it field for field, including
 * the rule that matters most:
 *
 * 🔴 **A field whose value is unknown is OMITTED, never defaulted.** The
 * server documents its own defaults; inventing one here would make the SDK
 * and this node disagree about what was measured.
 */

// 🔴 Un import de TYPE, et rien d autre. `import type` est EFFACE a la
// compilation : aucune dependance d execution n est ajoutee, et la regle
// que l en-tete de ce fichier declare reste tenue a la lettre.
import type { SurfacedSignal } from './outcome';

/** The documented route. The base URL is never guessed; the caller supplies it. */
export const GOVERN_PATH = '/v1/govern';
/** The public, keyless, unbilled verification route. */
export const VERIFY_PATH = '/v1/rgc/verify';

export interface GovernMetrics {
  /** Required. The provider's count. */
  tokenCount: number;
  /** Required. Milliseconds. */
  latencyMs: number;
  modelName?: string;
  /** Characters, per the server's field contract -- not tokens. */
  promptLength?: number;
  responseLength?: number;
  cost?: number;
}

export interface GovernRequest {
  metrics: GovernMetrics;
  llmPrompt?: string;
  llmResponse?: string;
  metadata?: Record<string, unknown>;
}

/** The response header the API echoes the measurement context in. */
export const CONTEXT_HEADER = 'X-Measurement-Context';

export interface GovernResponse {
  requestId: string | null;
  measurementVersion: string | null;
  decision: string | null;
  measurementStatus: string | null;
  /** The decoded body, so a workflow can read any field we do not name. */
  raw: unknown;
  /**
   * What the API said, assembled for the workflow.
   *
   * 🔴 Added because the two fields above were parsed and then DROPPED by the
   * node. They stay, unchanged, so nothing that read them breaks; this is the
   * shape a consumer is meant to hand over.
   */
  signal: SurfacedSignal;
}

/**
 * Assemble the `GovernRequest` body.
 *
 * Exported separately from the call so it can be asserted in tests without
 * a socket -- the same separation `neomundi-python-sdk-v2` makes between
 * `_build_request_body` and `_request`.
 */
export function buildGovernBody(req: GovernRequest): Record<string, unknown> {
  const m = req.metrics;

  if (!Number.isInteger(m.tokenCount) || m.tokenCount < 0) {
    throw new Error('tokenCount must be an integer >= 0');
  }
  if (typeof m.latencyMs !== 'number' || !Number.isFinite(m.latencyMs) || m.latencyMs < 0) {
    throw new Error('latencyMs must be a finite number >= 0');
  }

  const rawMetrics: Record<string, unknown> = {
    token_count: m.tokenCount,
    latency_ms: m.latencyMs,
  };
  // 🔴 Omitted when absent. The server applies its own documented default;
  // this layer does not decide that a missing cost is 0.
  if (typeof m.cost === 'number') rawMetrics.cost = m.cost;
  if (typeof m.promptLength === 'number') rawMetrics.prompt_length = m.promptLength;
  if (typeof m.responseLength === 'number') rawMetrics.response_length = m.responseLength;
  if (m.modelName) rawMetrics.model_name = m.modelName;

  const body: Record<string, unknown> = {
    source_type: 'llm',
    mode: 'OBS',
    raw_metrics: rawMetrics,
  };
  if (typeof req.llmPrompt === 'string') body.llm_prompt = req.llmPrompt;
  if (typeof req.llmResponse === 'string') body.llm_response = req.llmResponse;
  if (req.metadata) body.metadata = req.metadata;

  return body;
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

/**
 * A seam for tests: the same signature as global `fetch`.
 *
 * 🔴 `headers` IS OPTIONAL, AND THAT IS NOT A CONVENIENCE.
 *
 * The measurement context -- the lane an observation landed in, and therefore
 * the experimental arm -- is NOT in the response body. The API echoes it in
 * the `X-Measurement-Context` response header. So reading it requires this
 * seam to carry headers.
 *
 * Optional, because a test double written before this field exists must keep
 * compiling and must keep meaning what it meant: no headers available is
 * reported as `source: 'unavailable'`, never as a guessed value. Widening a
 * seam and making the widening mandatory are two different acts, and only the
 * first is backward compatible.
 */
export type FetchLike = (url: string, init: Record<string, unknown>) => Promise<{
  ok: boolean;
  status: number;
  text: () => Promise<string>;
  headers?: { get(name: string): string | null };
}>;

/**
 * Submit one observation. 🔴 This is a BILLED call: it creates a
 * measurement. There is no trace-only route on the API.
 */
export async function submitObservation(
  opts: {
    baseUrl: string;
    apiKey: string;
    request: GovernRequest;
    timeoutMs?: number;
    fetchImpl?: FetchLike;
  },
): Promise<GovernResponse> {
  const base = opts.baseUrl.replace(/\/+$/, '');
  if (!/^https?:\/\//.test(base)) {
    throw new TransportError('baseUrl must start with http:// or https://');
  }
  // 🔴 `fetch` is referenced directly, NOT through `globalThis`.
  //
  // n8n's community-node scanner forbids `globalThis` outright
  // (`@n8n/community-nodes/no-restricted-globals`), and a node that trips the
  // scanner cannot be verified -- which is the only route onto n8n Cloud.
  const doFetch = (opts.fetchImpl ?? (fetch as unknown as FetchLike));
  if (!doFetch) throw new TransportError('no fetch implementation available');

  const body = buildGovernBody(opts.request);

  // 🔴 `AbortSignal.timeout` rather than a `setTimeout`/`clearTimeout` pair.
  //
  // The same scanner forbids both timer globals and points at `sleep` /
  // `sleepWithAbort` from `n8n-workflow` -- which this module cannot import,
  // because it must stay dependency-free and testable without the host.
  // `AbortSignal.timeout` is the standard primitive that needs neither: it
  // arms and disarms itself, so there is no timer handle to leak either.
  const signal = AbortSignal.timeout(opts.timeoutMs ?? 30_000);

  let res: Awaited<ReturnType<FetchLike>>;
  try {
    res = await doFetch(`${base}${GOVERN_PATH}`, {
      method: 'POST',
      headers: {
        // The server's documented auth header. Never a query parameter:
        // query strings reach logs and proxies.
        'X-API-Key': opts.apiKey,
        'Content-Type': 'application/json',
        Accept: 'application/json',
      },
      body: JSON.stringify(body),
      signal,
    });
  } catch (err) {
    // A timeout surfaces here as an abort; it is a transport failure like
    // any other, and the key must not reach the message.
    throw new TransportError(
      `the measurement API could not be reached: ${(err as Error).message}`,
    );
  }

  const text = await res.text();
  if (!res.ok) {
    // 🔴 The key must never reach an error message, a log or a workflow item.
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
  const governance = (obj.governance ?? {}) as Record<string, unknown>;
  const measurement = (obj.measurement ?? {}) as Record<string, unknown>;
  const quality = (obj.quality ?? {}) as Record<string, unknown>;

  // 🔴 The context is read from the HEADER, and from nowhere else.
  //
  // The API normalises what the caller declared -- closed charset, hashed
  // form beyond a length cap -- so the typed value and the lane an
  // observation landed in can differ. Falling back to the caller's own
  // metadata would hand the workflow a lane identifier the server may never
  // have used. No headers available is reported as such.
  const echoed = res.headers?.get(CONTEXT_HEADER) ?? null;
  const contextId = typeof echoed === 'string' && echoed !== '' ? echoed : null;

  const surfaced: SurfacedSignal = {
    measurement: {
      status: typeof measurement.status === 'string' ? measurement.status : null,
      measuredSignals: asStringArray(obj.measured_signals),
      // Left as the API shaped it: a map of signal name to cause. Flattening
      // it would drop the causes, which are the half an operator acts on.
      unmeasuredSignals: asRecord(obj.unmeasured_signals),
      // 🔴 `asNumberOrNull`, not `Number(...)`: the API publishes `null` when
      // the aggregate is withheld, and `Number(null)` is `0` -- the most
      // favourable value on the scale. An outage must not read as a measured
      // worst case.
      stabilityScore: asNumberOrNull(quality.stability_score),
    },
    governance: {
      decision: typeof governance.decision === 'string' ? governance.decision : null,
      decisionBasis:
        typeof governance.decision_basis === 'string' ? governance.decision_basis : null,
      reasons: asStringArray(governance.reasons),
    },
    // No advisory block on this route. Stated, not omitted.
    advisory: null,
    enforcement: { applied: false, by: null },
    measurementContext: {
      id: contextId,
      source: contextId === null ? 'unavailable' : 'server_echo',
    },
  };

  return {
    requestId: typeof obj.request_id === 'string' ? obj.request_id : null,
    measurementVersion:
      typeof audit.measurement_version === 'string' ? audit.measurement_version : null,
    decision: surfaced.governance.decision,
    measurementStatus: surfaced.measurement.status,
    raw: parsed,
    signal: surfaced,
  };
}

/** A list of strings, or `null`. Never a partially coerced list. */
function asStringArray(value: unknown): readonly string[] | null {
  if (!Array.isArray(value)) return null;
  return value.every((v) => typeof v === 'string') ? (value as string[]) : null;
}

/** A plain object, or `null`. */
function asRecord(value: unknown): Readonly<Record<string, unknown>> | null {
  if (value === null || typeof value !== 'object' || Array.isArray(value)) return null;
  return value as Record<string, unknown>;
}

/**
 * A finite number, or `null`.
 *
 * 🔴 The guard that earns its keep: the API publishes `null` for a withheld
 * aggregate, and every loose coercion in JavaScript turns that into `0`.
 */
function asNumberOrNull(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

function truncate(s: string, n: number): string {
  return s.length <= n ? s : `${s.slice(0, n)}…`;
}

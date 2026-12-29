/**
 * OpenTelemetry span processor that measures traced model calls with
 * NeoMundi -- the Node port of `otel-neomundi` (Python).
 *
 * Design rules, inherited from the Python package and not negotiable here:
 *
 * 1. **Nothing is invented.** A token count read from a span is **never**
 *    submitted. `gen_ai.usage.*` is written by an instrumentation, not the
 *    provider, and a span cannot say where the number came from. The count
 *    is the one **the caller declares**, read from the provider's own
 *    response object (e.g. `result.usage.totalTokens` from `generateText`).
 * 2. **Nothing escapes.** No exception raised by this processor, the SDK or
 *    the network ever propagates where it did not originate. An exception
 *    the *application* raises inside an interaction is its own, and is
 *    re-thrown unchanged.
 * 3. **Nothing is silent.** Every interaction ends with an `Outcome` carrying
 *    an explicit status.
 *
 * 🔴 **Scope of this first release, stated rather than discovered later.**
 * This is a v0.1.0-equivalent port: the `interaction()` boundary, deterministic
 * trace-id sampling, and the full refusal vocabulary. It does NOT yet port
 * Python's 0.2.0 additions (`close_on_model_span` deferred close, the
 * `correlate`/`join` module, cross-thread concurrency locking) -- a host
 * that ends its GenAI span after the interaction block exits (the way
 * Google ADK does in Python) is not yet handled here.
 */

import { createHash } from 'node:crypto';
import { randomUUID } from 'node:crypto';
import {
  context,
  trace,
  SpanStatusCode,
  type Context,
  type HrTime,
  type TracerProvider,
} from '@opentelemetry/api';
import type { ReadableSpan, Span, SpanProcessor } from '@opentelemetry/sdk-trace-base';

import { outcome as makeOutcome, SUBMITTED, SKIPPED_SAMPLING, REFUSALS, type Outcome } from './outcome';
import { submitObservation, TransportError, type GovernRequest } from './transport';

export const INTERACTION_SPAN_NAME = 'neomundi.interaction';
const ATTR_INTERACTION = 'neomundi.interaction_id';

/** GenAI operations whose result is one prompt and one completion. */
export const MEASURED_OPERATIONS = new Set(['chat', 'text_completion', 'generate_content']);

/**
 * Read from the span, and nothing else. `gen_ai.system` is the deprecated
 * name of `gen_ai.provider.name` and is still written by instrumentations
 * in use.
 */
const OPERATION_ATTR = 'gen_ai.operation.name';
const REQUEST_MODEL_ATTR = 'gen_ai.request.model';
const RESPONSE_MODEL_ATTR = 'gen_ai.response.model';
const PROVIDER_ATTRS = ['gen_ai.provider.name', 'gen_ai.system'] as const;
const GENAI_MARKERS = [OPERATION_ATTR, ...PROVIDER_ATTRS] as const;
/** Usage keys seen in the wild, old and new. Only their *presence* is kept. */
const USAGE_PREFIXES = ['gen_ai.usage.', 'llm.usage.'] as const;

interface Observed {
  traceId: string;
  spanId: string;
  startNs: bigint | null;
  endNs: bigint | null;
  error: boolean;
  operation: string | null;
  cached: boolean;
  requestModel: string | null;
  responseModel: string | null;
  provider: string | null;
  reportedUsage: boolean;
}

function asStr(value: unknown): string | null {
  return typeof value === 'string' && value.length > 0 ? value : null;
}

function isGenAi(attributes: Readonly<Record<string, unknown>>): boolean {
  return GENAI_MARKERS.some((key) => key in attributes);
}

function hrTimeToNs(t: HrTime | undefined): bigint | null {
  if (!t) return null;
  const [seconds, nanos] = t;
  return BigInt(seconds) * 1_000_000_000n + BigInt(nanos);
}

function observe(span: ReadableSpan): Observed {
  const attributes = span.attributes ?? {};
  let provider: string | null = null;
  for (const key of PROVIDER_ATTRS) {
    provider = asStr(attributes[key]);
    if (provider) break;
  }
  return {
    traceId: span.spanContext().traceId,
    spanId: span.spanContext().spanId,
    startNs: hrTimeToNs(span.startTime),
    endNs: hrTimeToNs(span.endTime),
    error: span.status?.code === SpanStatusCode.ERROR,
    operation: asStr(attributes[OPERATION_ATTR]),
    cached: attributes["gen_ai.response.cached"] === true,
    requestModel: asStr(attributes[REQUEST_MODEL_ATTR]),
    responseModel: asStr(attributes[RESPONSE_MODEL_ATTR]),
    provider,
    reportedUsage: Object.keys(attributes).some((key) =>
      USAGE_PREFIXES.some((prefix) => key.startsWith(prefix)),
    ),
  };
}

function latencyMs(startNs: bigint | null, endNs: bigint | null): number | null {
  if (startNs === null || endNs === null) return null;
  const delta = endNs - startNs;
  if (delta < 0n) return null; // a wall-clock step; refused, not clamped
  return Number(delta) / 1e6;
}

function isValidCount(value: unknown): value is number {
  return typeof value === 'number' && Number.isInteger(value) && value > 0;
}

export interface DeclareFields {
  tokenCount?: number | null;
  prompt?: string;
  response?: string;
}

export class Interaction {
  readonly interactionId = randomUUID().replace(/-/g, '');
  /** @internal */ _observed: Observed[] = [];
  /** @internal */ _span: Span | null = null;
  /** @internal */ _declared = false;
  /** @internal */ _declaredCount: number | null | undefined;
  /** @internal */ _prompt: string | undefined;
  /** @internal */ _response: string | undefined;
  /** @internal */ _attached = false;
  /** @internal */ _enterError: string | undefined;

  constructor(private readonly metadata: Record<string, unknown>) {}

  /**
   * Declare what the provider published. Never throws.
   *
   * `tokenCount` must be the count **the provider** returned (for
   * `generateText`-shaped results, `result.usage.totalTokens`). Pass
   * `null`/`undefined` when it published none: the interaction is then
   * refused, which is the honest result.
   */
  declare(fields: DeclareFields): void {
    this._declared = true;
    this._declaredCount = fields.tokenCount ?? null;
    this._prompt = fields.prompt;
    this._response = fields.response;
  }

  /** @internal */ get metadataFields(): Record<string, unknown> {
    return this.metadata;
  }
}

export interface NeoMundiSpanProcessorOptions {
  apiKey?: string;
  baseUrl?: string;
  /** The provider this processor is added to. Defaults to the global one. */
  tracerProvider?: TracerProvider;
  /** `false` runs every check locally and opens no socket. */
  submit?: boolean;
  /** Fraction of interactions to submit, deterministic in the trace id. */
  sampleRate?: number;
  mode?: string;
  sourceType?: string;
  metadata?: Record<string, unknown>;
  onOutcome?: (outcome: Outcome) => void;
  maxOutcomes?: number;
}

/**
 * Measure traced model calls with NeoMundi, from inside a Node OTel pipeline.
 *
 * Add it to the tracer provider the application already uses -- it replaces
 * nothing:
 *
 * ```ts
 * const neomundi = new NeoMundiSpanProcessor({ apiKey, baseUrl });
 * const provider = new NodeTracerProvider({ spanProcessors: [neomundi] });
 * neomundi.tracerProvider = provider;
 * ```
 *
 * It does nothing on its own: a span's token count cannot be traced to the
 * provider, so no span is ever turned into a measurement by itself. An
 * interaction is measured when the application delimits it with
 * `interaction()` and declares the provider's count.
 *
 * ⚠ **Every submitted observation is a billed measurement.** There is no
 * trace-only route on the NeoMundi API. Start with `submit: false`, which
 * needs no key and opens no socket.
 */
export class NeoMundiSpanProcessor implements SpanProcessor {
  private readonly apiKey: string | undefined;
  private readonly baseUrl: string | undefined;
  /**
   * Mutable, not constructor-only: modern `@opentelemetry/sdk-trace`
   * provider constructors take their span processors as a fixed array
   * (there is no `addSpanProcessor()` anymore), so the natural order is
   * "construct this processor, pass it into the provider's
   * `spanProcessors`, then point it back at that provider" -- which needs
   * this to be settable after construction. Falls back to the global
   * provider when left unset, exactly like `otel-neomundi` (Python).
   */
  tracerProvider: TracerProvider | undefined;
  private readonly submit: boolean;
  private readonly sampleRateValue: number;
  private readonly mode: string;
  private readonly sourceType: string;
  private readonly metadata: Record<string, unknown>;
  private readonly onOutcomeCb: ((outcome: Outcome) => void) | undefined;
  private readonly maxOutcomes: number;

  private readonly expected = new Map<string, Interaction>();
  private readonly owners = new Map<string, Interaction>();
  private readonly outcomesList: Outcome[] = [];

  constructor(options: NeoMundiSpanProcessorOptions = {}) {
    const rate = options.sampleRate ?? 1.0;
    if (!Number.isFinite(rate) || rate < 0 || rate > 1) {
      throw new RangeError('sampleRate must be between 0.0 and 1.0');
    }
    this.submit = options.submit ?? true;
    if (this.submit && !(options.apiKey && options.baseUrl)) {
      throw new Error(
        'Pass both apiKey and baseUrl -- or submit: false to check everything locally without a key.',
      );
    }
    this.apiKey = options.apiKey;
    this.baseUrl = options.baseUrl;
    this.tracerProvider = options.tracerProvider;
    this.sampleRateValue = rate;
    this.mode = options.mode ?? 'OBS';
    this.sourceType = options.sourceType ?? 'llm';
    this.metadata = { ...(options.metadata ?? {}) };
    this.onOutcomeCb = options.onOutcome;
    this.maxOutcomes = Math.max(1, options.maxOutcomes ?? 256);
  }

  get outcomes(): readonly Outcome[] {
    return [...this.outcomesList];
  }

  get lastOutcome(): Outcome | null {
    return this.outcomesList.length ? this.outcomesList[this.outcomesList.length - 1] : null;
  }

  get submittedCount(): number {
    return this.outcomesList.filter((o) => o.submitted).length;
  }

  get sampleRate(): number {
    return this.sampleRateValue;
  }

  /**
   * Delimit one model call. The callback runs with the interaction span
   * active, so the instrumentation's GenAI span becomes its child -- which
   * is how the two are joined, by the trace itself, not by a guess.
   *
   * ```ts
   * const result = await processor.interaction(async (interaction) => {
   *   const r = await generateText({ model, prompt });
   *   interaction.declare({ tokenCount: r.usage.totalTokens });
   *   return r;
   * });
   * ```
   */
  async interaction<T>(
    fn: (interaction: Interaction) => Promise<T>,
    options: { metadata?: Record<string, unknown> } = {},
  ): Promise<T> {
    const i = new Interaction(options.metadata ?? {});
    const provider = this.tracerProvider ?? trace.getTracerProvider();
    const tracer = provider.getTracer('otel-neomundi');
    let span: Span | undefined;
    try {
      this.expected.set(i.interactionId, i);
      span = tracer.startSpan(INTERACTION_SPAN_NAME, {
        attributes: { [ATTR_INTERACTION]: i.interactionId },
      }) as unknown as Span;
      i._span = span;
      i._attached = this.owners.get(span.spanContext().spanId) === i;
    } catch (err) {
      i._enterError = (err as Error).name ?? 'Error';
    }

    const ctx: Context = span ? trace.setSpan(context.active(), span) : context.active();

    let result: T;
    let caught: unknown;
    try {
      result = await context.with(ctx, () => fn(i));
    } catch (err) {
      caught = err;
      result = undefined as unknown as T;
    }

    const outcome = await this.decide(i, caught);
    this.closeSpan(i, outcome);
    this.record(outcome);

    if (caught !== undefined) throw caught;
    return result;
  }

  // ----------------------------------------------------------- SpanProcessor

  onStart(span: Span, _parentContext: Context): void {
    try {
      const attrs = span.attributes ?? {};
      const interactionId = attrs[ATTR_INTERACTION];
      const spanId = span.spanContext().spanId;
      if (typeof interactionId === 'string' && this.expected.has(interactionId)) {
        const owner = this.expected.get(interactionId)!;
        this.expected.delete(interactionId);
        this.owners.set(spanId, owner);
        return;
      }
      const parentId = span.parentSpanContext?.spanId;
      if (!parentId) return;
      const owner = this.owners.get(parentId);
      if (owner) this.owners.set(spanId, owner);
    } catch {
      // rule 2: nothing escapes
    }
  }

  onEnd(span: ReadableSpan): void {
    try {
      const spanId = span.spanContext().spanId;
      const owner = this.owners.get(spanId);
      if (!owner) return;
      this.owners.delete(spanId);
      const isInteractionSpanItself = owner._span?.spanContext().spanId === spanId;
      if (isInteractionSpanItself) return;
      if (isGenAi(span.attributes ?? {})) {
        owner._observed.push(observe(span));
      }
    } catch {
      // rule 2
    }
  }

  async shutdown(): Promise<void> {
    // No deferred interactions in this release -- nothing pending by design.
  }

  async forceFlush(): Promise<void> {}

  // --------------------------------------------------------------- internals

  private shouldSample(traceId: string): boolean {
    const rate = this.sampleRateValue;
    if (rate >= 1.0) return true;
    if (rate <= 0.0) return false;
    const digest = createHash('sha256').update(traceId, 'ascii').digest();
    const first8 = digest.subarray(0, 8);
    const asNumber = first8.readBigUInt64BE();
    return Number(asNumber) / Number(1n << 64n) < rate;
  }

  private closeSpan(interaction: Interaction, outcome: Outcome): void {
    const span = interaction._span;
    if (!span) return;
    try {
      span.setAttribute('neomundi.status', outcome.status);
      if (outcome.requestId) span.setAttribute('neomundi.request_id', outcome.requestId);
      if (outcome.measurementVersion) {
        span.setAttribute('neomundi.measurement_version', outcome.measurementVersion);
      }
      span.end();
    } catch {
      // rule 2
    } finally {
      this.owners.delete(span.spanContext().spanId);
    }
  }

  private record(outcome: Outcome): void {
    this.outcomesList.push(outcome);
    if (this.outcomesList.length > this.maxOutcomes) {
      this.outcomesList.splice(0, this.outcomesList.length - this.maxOutcomes);
    }
    if (this.onOutcomeCb) {
      try {
        this.onOutcomeCb(outcome);
      } catch {
        // an observer's own defect must not reach the host either
      }
    }
  }

  private async decide(interaction: Interaction, caught: unknown): Promise<Outcome> {
    const base = { interactionId: interaction.interactionId };

    if (interaction._enterError) {
      return makeOutcome({
        ...base,
        status: REFUSALS.INTERNAL_ERROR,
        requestId: null,
        reason: 'the interaction span could not be opened; nothing was observed',
        errorType: interaction._enterError,
      });
    }
    if (caught !== undefined) {
      return makeOutcome({
        ...base,
        status: REFUSALS.APPLICATION_ERROR,
        requestId: null,
        reason:
          'the application threw inside the interaction; a partial measurement would be a fabricated observation',
        errorType: (caught as Error)?.name,
      });
    }
    if (!interaction._attached) {
      return makeOutcome({
        ...base,
        status: REFUSALS.NO_GENAI_SPAN,
        requestId: null,
        reason:
          "this processor never saw the interaction span start: either it is not attached to the " +
          'tracer provider the interaction used, or that provider dropped the trace',
      });
    }

    const observed = interaction._observed;
    if (observed.length === 0) {
      return makeOutcome({
        ...base,
        status: REFUSALS.NO_GENAI_SPAN,
        requestId: null,
        reason: 'no GenAI span ended inside the interaction: is the model client instrumented, on this tracer provider?',
      });
    }

    // An agent wrapper span (`invoke_agent`, `agent_step`) carries
    // gen_ai.operation.name too, without being a model call -- confirmed on
    // Vercel AI SDK's own generateText(), which wraps every call in an
    // `invoke_agent` span around the real `chat` span. Exactly one span with
    // a MEASURED_OPERATIONS operation is unambiguous, however many
    // non-measurable spans also ended inside the interaction -- the same fix
    // `otel-neomundi` (Python) needed for Pydantic AI's `invoke_agent` span.
    const measurable = observed.filter((s) => s.operation !== null && MEASURED_OPERATIONS.has(s.operation));
    let span: Observed;
    if (measurable.length === 1) {
      span = measurable[0];
    } else if (observed.length === 1) {
      span = observed[0];
    } else {
      return makeOutcome({
        ...base,
        status: REFUSALS.AMBIGUOUS_SPANS,
        requestId: null,
        reason: `${observed.length} GenAI spans ended inside one interaction (${measurable.length} with a measurable operation); which call the declared count belongs to is not guessed`,
      });
    }

    const enriched = {
      ...base,
      traceId: span.traceId,
      spanId: span.spanId,
      modelName: span.responseModel ?? (span.cached ? undefined : span.requestModel ?? undefined),
      provider: span.provider ?? undefined,
      operation: span.operation ?? undefined,
      spanReportedUsage: span.reportedUsage,
    };

    if (span.operation === null || !MEASURED_OPERATIONS.has(span.operation)) {
      return makeOutcome({
        ...enriched,
        status: REFUSALS.UNSUPPORTED_OPERATION,
        requestId: null,
        reason: `GenAI operation ${JSON.stringify(span.operation)} is not one prompt and one completion`,
      });
    }
    if (span.error) {
      return makeOutcome({
        ...enriched,
        status: REFUSALS.APPLICATION_ERROR,
        requestId: null,
        reason: 'the model call failed (span status ERROR); there is no complete interaction to measure',
      });
    }
    if (!this.shouldSample(span.traceId)) {
      return makeOutcome({
        ...enriched,
        status: SKIPPED_SAMPLING,
        requestId: null,
        reason: `excluded by sampleRate=${this.sampleRateValue}`,
      });
    }

    const latency = latencyMs(span.startNs, span.endNs);
    if (latency === null) {
      return makeOutcome({
        ...enriched,
        status: REFUSALS.NO_LATENCY,
        requestId: null,
        reason: 'the GenAI span has no usable start and end time; latency is observed or absent, never assumed',
      });
    }

    const count = interaction._declaredCount;
    if (count === null || count === undefined) {
      let reason = 'no token count was declared by the caller';
      if (span.reportedUsage) {
        reason +=
          '; the span carries gen_ai.usage.* but a span attribute cannot be traced to the ' +
          "provider, so it is never submitted -- declare the count the provider returned";
      }
      return makeOutcome({ ...enriched, status: REFUSALS.NO_TOKEN_COUNT, requestId: null, reason, latencyMs: latency });
    }
    if (!isValidCount(count)) {
      return makeOutcome({
        ...enriched,
        status: REFUSALS.INVALID_TOKEN_COUNT,
        requestId: null,
        reason: `the declared token count must be a positive integer, got ${typeof count}`,
        latencyMs: latency,
      });
    }

    const withCount = {
      ...enriched,
      latencyMs: latency,
      tokenCount: count,
      tokenSource: 'caller_declared' as const,
    };

    if (!this.submit) {
      return makeOutcome({
        ...withCount,
        status: REFUSALS.LOCAL_ONLY,
        requestId: null,
        reason: 'submit: false -- nothing left the process',
      });
    }

    // 🔴 Every submitted observation is a billed measurement. There is no
    // trace-only route on the NeoMundi API.
    const prompt = interaction._prompt;
    const response = interaction._response;
    const request: GovernRequest = {
      metrics: {
        tokenCount: count,
        latencyMs: latency,
        modelName: withCount.modelName,
        promptLength: prompt !== undefined ? prompt.length : undefined,
        responseLength: response !== undefined ? response.length : undefined,
      },
      llmPrompt: prompt,
      llmResponse: response,
      metadata: { ...this.metadata, ...interaction.metadataFields },
      sourceType: this.sourceType,
      mode: this.mode,
    };

    try {
      const res = await submitObservation({
        baseUrl: this.baseUrl!,
        apiKey: this.apiKey!,
        request,
      });
      return makeOutcome({
        ...withCount,
        status: SUBMITTED,
        requestId: res.requestId,
        measurementVersion: res.measurementVersion,
      });
    } catch (err) {
      return makeOutcome({
        ...withCount,
        status: REFUSALS.TRANSPORT_ERROR,
        requestId: null,
        reason:
          'the measurement API could not be reached or refused the submission; the host application was not affected',
        errorType: err instanceof TransportError ? 'TransportError' : (err as Error)?.name,
      });
    }
  }
}

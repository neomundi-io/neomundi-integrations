#!/usr/bin/env node
/**
 * E2 qualification for otel-node-neomundi (Vercel AI SDK).
 *
 * 🔴 WHY THIS IS A NODE SCRIPT AND NOT A `qualify.py`
 *
 * Same reason as `integrations/n8n/qualify.mjs`, whose shape this copies:
 * the code a developer runs is the compiled TypeScript in `dist/`, and its
 * transport is its own. Submitting through the Python SDK would prove the
 * Python SDK works, not this processor. So this harness drives a REAL
 * Vercel AI SDK `generateText()` call, traced by the SDK's own
 * `@ai-sdk/otel` instrumentation, and measured by the SAME
 * `NeoMundiSpanProcessor` the package exports -- nothing re-implemented
 * here. The evidence mirrors `tools/qualify_e2.py` field for field.
 *
 * The provider is local Ollama through Vercel's official
 * `@ai-sdk/openai-compatible`: the model calls cost nothing, so the only
 * money spent is the measurement itself (0.03 CHF per observation).
 *
 * `--provider mock` drives the same pipeline with `ai/test`'s
 * MockLanguageModelV4. It is accepted for `--dry-run` only: a mock model is
 * not a real execution and can never back an E2 claim.
 *
 * The service account guard is run before any billed submission, the way
 * `comparisons/llamaindex-support/run.py` does: the script named by
 * `--guard` must print JSON with `"autorise": true`, or nothing is sent.
 *
 *     export NEOMUNDI_VERIFICATION_KEY=...   # never argv
 *     npm run build
 *     node qualify.mjs --dry-run [--provider mock]
 *     node qualify.mjs --authorised-by "..." --budget-chf 0.1 --guard <path>
 */

import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { join, dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';
import process from 'node:process';

const HERE = dirname(fileURLToPath(import.meta.url));
const BASE_URL = 'https://api.neomundi.io';
const COST_PER_OBSERVATION_CHF = 0.03;
const OLLAMA = process.env.OLLAMA_HOST ?? 'http://127.0.0.1:11434';
const MODEL = process.env.NEOMUNDI_QUALIFY_MODEL ?? 'llama3.2:3b';

// ------------------------------------------------------------------- argv

const argv = process.argv.slice(2);
function flag(name, fallback = null) {
  const i = argv.indexOf(`--${name}`);
  return i >= 0 && argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[i + 1] : fallback;
}
const dryRun = argv.includes('--dry-run');
const providerKind = flag('provider', 'ollama');
const authorisedBy = flag('authorised-by');
const guardPath = flag('guard');
const budgetChf = Number(flag('budget-chf', '0'));
const maxBilled = Number(flag('max-billed', '3'));

function refuse(message) {
  console.error(`REFUSED: ${message}`);
  process.exit(2);
}

if (argv.includes('--key')) {
  refuse('the key never travels on the command line. Shell history, ps and CI logs keep arguments.');
}
if (!['ollama', 'mock'].includes(providerKind)) refuse(`unknown --provider ${providerKind}`);
if (!dryRun && providerKind === 'mock') refuse('a mock model is not a real execution; --provider mock is for --dry-run only.');
if (!dryRun && (!authorisedBy || !Number.isFinite(budgetChf) || budgetChf <= 0)) {
  refuse('--authorised-by and --budget-chf are required for a billed run.');
}
if (!dryRun && !guardPath) refuse('--guard is required for a billed run: the account guard runs before measuring, every time.');

const allowedByBudget = Math.floor(budgetChf / COST_PER_OBSERVATION_CHF);
const ceiling = dryRun ? maxBilled : Math.min(maxBilled, allowedByBudget);
if (!dryRun && ceiling < 1) {
  refuse(`${budgetChf} CHF allows ${allowedByBudget} observations at ${COST_PER_OBSERVATION_CHF} each.`);
}

// A dry run submits nothing and re-reads nothing, so it never loads a key.
const apiKey = dryRun ? '' : (process.env.NEOMUNDI_VERIFICATION_KEY ?? '').trim();
if (!dryRun && !apiKey) refuse('NEOMUNDI_VERIFICATION_KEY is not set.');

// --------------------------------------------------------- the account guard

if (!dryRun) {
  const guard = spawnSync('python3', ['-B', resolve(guardPath), '--json'], {
    encoding: 'utf8',
    timeout: 30_000,
  });
  let authorised = false;
  try {
    authorised = guard.status === 0 && JSON.parse(guard.stdout).autorise === true;
  } catch {
    authorised = false;
  }
  if (!authorised) refuse('the service account guard did not authorise measurement.');
}

// ------------------------------------------- the host, wired as a user would

const { NodeTracerProvider } = await import('@opentelemetry/sdk-trace-node');
const { AsyncLocalStorageContextManager } = await import('@opentelemetry/context-async-hooks');
const { context } = await import('@opentelemetry/api');
const { OpenTelemetry } = await import('@ai-sdk/otel');
const { generateText, registerTelemetry } = await import('ai');
const { NeoMundiSpanProcessor } = await import('./dist/index.js');

const METADATA = {
  role: 'devrel-verify',
  excluded_from: 'Study2_Stage1_Stage2_Stage3',
  integration: 'otel-node-neomundi',
  qualification: 'e2',
};

context.setGlobalContextManager(new AsyncLocalStorageContextManager().enable());
const neomundi = dryRun
  ? new NeoMundiSpanProcessor({ submit: false, metadata: METADATA })
  : new NeoMundiSpanProcessor({ apiKey, baseUrl: BASE_URL, metadata: METADATA });
const tracerProvider = new NodeTracerProvider({ spanProcessors: [neomundi] });
neomundi.tracerProvider = tracerProvider;
registerTelemetry(new OpenTelemetry({ tracer: tracerProvider.getTracer('ai') }));

async function realModel() {
  if (providerKind === 'mock') {
    const { MockLanguageModelV4 } = await import('ai/test');
    return new MockLanguageModelV4({
      doGenerate: async () => ({
        finishReason: { unified: 'stop', raw: undefined },
        usage: {
          inputTokens: { total: 12, noCache: undefined, cacheRead: undefined, cacheWrite: undefined },
          outputTokens: { total: 2, text: undefined, reasoning: undefined },
        },
        content: [{ type: 'text', text: 'Paris.' }],
        warnings: [],
      }),
    });
  }
  const { createOpenAICompatible } = await import('@ai-sdk/openai-compatible');
  return createOpenAICompatible({ name: 'ollama', baseURL: `${OLLAMA}/v1`, includeUsage: true })(MODEL);
}

const model = await realModel();
export const PROBE_NAME =
  `otel-node NeoMundiSpanProcessor <- @ai-sdk/otel <- generateText() -> ${providerKind === 'mock' ? 'MockLanguageModelV4' : `ollama /v1 ${MODEL}`}`;

// ------------------------------------------------------------ drive it

const PROMPTS = [
  'Name the capital of France in one word.',
  'In one short sentence, what is an AI SDK?',
  'Reply with exactly the word: measured.',
];

const records = [];
let attempted = 0;
const startedUtc = new Date().toISOString();
console.log(`[1/2] Driving the host  (${dryRun ? 'DRY RUN' : `billed, ceiling ${ceiling}`}, ${PROBE_NAME})`);

for (let i = 0; i < PROMPTS.length; i++) {
  const phase = `real_query_${i + 1}`;
  if (attempted >= ceiling) {
    records.push({ phase, submitted: false, request_id: null, status: 'not_submitted_ceiling_reached',
      reason: `the ceiling of ${ceiling} billed observations was reached` });
    continue;
  }
  attempted += 1;
  try {
    await neomundi.interaction(async (interaction) => {
      const result = await generateText({ model, prompt: PROMPTS[i] });
      interaction.declare({
        tokenCount: result.usage.totalTokens ?? undefined,
        prompt: PROMPTS[i],
        response: result.text,
      });
    });
  } catch (err) {
    // The application's own failure (e.g. the provider is unreachable):
    // the processor already recorded an application_error outcome.
    console.log(`      ${phase}: host call failed (${err?.name ?? 'Error'})`);
  }
  const o = neomundi.lastOutcome;
  records.push({
    phase,
    submitted: Boolean(o?.submitted && o?.requestId),
    request_id: o?.requestId ?? null,
    latency_ms: o?.latencyMs ?? null,
    token_count: o?.tokenCount ?? null,
    token_source: o?.tokenSource ?? null,
    model_name: o?.modelName ?? null,
    provider: o?.provider ?? null,
    operation: o?.operation ?? null,
    status: o?.status ?? null,
    measurement_version: o?.measurementVersion ?? null,
    reason: o?.reason ?? null,
  });
}

for (const r of records) {
  console.log(`      ${String(r.phase).padEnd(14)} ${String(r.status).padEnd(32)} ` +
    `tokens=${String(r.token_count).padStart(5)}  op=${r.operation}  request_id=${r.request_id}`);
}
await tracerProvider.shutdown();

// ------------------------------------------- re-read: persisted, or not E2

const readback = [];
console.log('\n[2/2] Reading the observations back from the API');
if (dryRun) {
  console.log('      skipped: a dry run submits nothing, so there is nothing to re-read');
} else {
  for (const r of records) {
    if (!r.submitted) continue;
    try {
      const res = await fetch(`${BASE_URL}/v1/govern/${r.request_id}`, {
        headers: { 'X-API-Key': apiKey, Accept: 'application/json' },
      });
      const ok = res.status === 200;
      const body = ok ? await res.json() : {};
      readback.push({ request_id: r.request_id, http_status: res.status, persisted: ok,
        measurement_version: body?.audit?.measurement_version ?? null });
      console.log(`      ${r.request_id}  HTTP ${res.status}  ${ok ? 'persisted' : 'NOT READABLE'}`);
    } catch (err) {
      readback.push({ request_id: r.request_id, persisted: false, error_type: err.name });
    }
    await new Promise((r2) => setTimeout(r2, 250));
  }
}

// ---------------------------------------------------------------- evidence

const billed = records.filter((r) => r.submitted).length;
const persisted = readback.filter((r) => r.persisted).length;
const versions = [...new Set(readback.map((r) => r.measurement_version).filter(Boolean))].sort();
const read = (p) => JSON.parse(readFileSync(join(HERE, p), 'utf8'));

const evidence = {
  proof: `otel-node-neomundi E2 qualification${dryRun ? ' -- DRY RUN, not a proof' : ''}`,
  dry_run: dryRun,
  started_utc: startedUtc,
  finished_utc: new Date().toISOString(),
  api_base_url: BASE_URL,
  probe: PROBE_NAME,
  authorisation: { authorised_by: authorisedBy, budget_chf: budgetChf || null, ceiling_observations: ceiling },
  account: { note: dryRun ? 'dry run: no key loaded, guard not run' : 'service verification account; guard authorised before this run' },
  versions: {
    node: process.version,
    connector: read('package.json').version,
    ai: read('node_modules/ai/package.json').version,
    provider: providerKind === 'mock' ? 'MockLanguageModelV4 (ai/test)' : `ollama ${MODEL}`,
  },
  metadata_applied: METADATA,
  billed_observations: billed,
  estimated_cost_chf: Number((billed * COST_PER_OBSERVATION_CHF).toFixed(3)),
  measurement_versions_served: versions,
  records,
  readback,
  note:
    'Prompts and responses are deliberately absent. Observations are marked role=devrel-verify ' +
    'and must be excluded from any analysis. Latency is the GenAI chat span duration, as traced by @ai-sdk/otel.',
};

const outDir = join(HERE, 'evidence');
mkdirSync(outDir, { recursive: true });
const stamp = startedUtc.replace(/[-:]/g, '').replace(/\..*/, 'Z');
const outPath = join(outDir, `${dryRun ? 'dry_run' : 'e2_qualification'}_${stamp}.json`);
writeFileSync(outPath, `${JSON.stringify(evidence, null, 2)}\n`, 'utf8');

console.log(`\n${'='.repeat(72)}`);
console.log(`  billed              : ${billed}  (~${(billed * COST_PER_OBSERVATION_CHF).toFixed(2)} CHF)`);
console.log(`  re-read as persisted: ${persisted}/${readback.length}`);
console.log(`  evidence            : ${outPath}`);
console.log('='.repeat(72));

if (dryRun && billed) {
  console.error(`\nDRY RUN DEFECT: the probe submitted ${billed} observation(s).`);
  process.exit(1);
}
if (!dryRun && persisted === 0) {
  console.error('\nE2 NOT established: nothing was re-read as persisted.');
  process.exit(1);
}

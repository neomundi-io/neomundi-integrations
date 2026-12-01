#!/usr/bin/env node
/**
 * E2 qualification for n8n-nodes-neomundi.
 *
 * 🔴 WHY THIS IS A NODE SCRIPT AND NOT A `qualify.py`
 *
 * Every sibling integration is driven by `tools/qualify_e2.py`, which
 * imports the integration and submits through the Python SDK. This
 * integration has no Python in it: the code a developer runs is the
 * TypeScript in `dist/`, and its transport is its own, written against the
 * documented wire contract because n8n forbids run-time dependencies.
 *
 * Submitting through the Python SDK here would prove the Python SDK works.
 * It would not prove the node works. So this harness drives the SAME
 * compiled modules the published node loads -- `dist/core/decide.js` and
 * `dist/core/submit.js` -- and the evidence it writes mirrors the shape
 * `tools/qualify_e2.py` produces, field for field, so the two can be read
 * side by side.
 *
 * 🔴 WHAT IT DOES NOT EXERCISE, AND IT IS NAMED HERE RATHER THAN IMPLIED
 *
 * n8n's own credential plumbing. The key is read from the environment and
 * handed to `submitObservation` in-process; it is never written to a file,
 * a credential import or n8n's database. So this run proves the
 * connector's decision and transport against production. It does NOT prove
 * that n8n's `getCredentials` hands the key over correctly -- that path is
 * exercised the first time a human enters the credential in the n8n UI,
 * which is part of the external pilot protocol.
 *
 * The provider is local Ollama: the model calls cost nothing, so the only
 * money spent is the measurement itself.
 *
 *     export NEOMUNDI_VERIFICATION_KEY=...   # USER scope, never argv
 *     node qualify.mjs --authorised-by "..." --budget-chf 0.2 [--dry-run]
 */

import { writeFileSync, mkdirSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import process from 'node:process';

const HERE = dirname(fileURLToPath(import.meta.url));
const BASE_URL = 'https://api.neomundi.io';
const COST_PER_OBSERVATION_CHF = 0.03;
const OLLAMA = process.env.OLLAMA_HOST ?? 'http://127.0.0.1:11434';
const MODEL = process.env.NEOMUNDI_QUALIFY_MODEL ?? 'llama3.2:3b';
export const PROBE_NAME =
	'n8n HTTP Request node shape -> ollama (provider publishes its own usage block)';

// ------------------------------------------------------------------- argv

const argv = process.argv.slice(2);
function flag(name, fallback = null) {
	const i = argv.indexOf(`--${name}`);
	return i >= 0 && argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[i + 1] : fallback;
}
const dryRun = argv.includes('--dry-run');
const authorisedBy = flag('authorised-by');
const budgetChf = Number(flag('budget-chf', '0'));
const maxBilled = Number(flag('max-billed', '10'));

if (argv.includes('--key')) {
	console.error(
		'REFUSED: the key never travels on the command line. Shell history, ps and CI logs keep arguments.',
	);
	process.exit(2);
}
if (!dryRun && (!authorisedBy || !Number.isFinite(budgetChf) || budgetChf <= 0)) {
	console.error('REFUSED: --authorised-by and --budget-chf are required for a billed run.');
	process.exit(2);
}

const allowedByBudget = Math.floor(budgetChf / COST_PER_OBSERVATION_CHF);
const ceiling = Math.min(maxBilled, dryRun ? maxBilled : allowedByBudget);
if (!dryRun && ceiling < 1) {
	console.error(
		`REFUSED: ${budgetChf} CHF allows ${allowedByBudget} observations at ${COST_PER_OBSERVATION_CHF} each.`,
	);
	process.exit(2);
}

// A dry run submits nothing and re-reads nothing, so it never loads a key.
const apiKey = dryRun ? '' : (process.env.NEOMUNDI_VERIFICATION_KEY ?? '').trim();
if (!dryRun && !apiKey) {
	console.error(
		'REFUSED: NEOMUNDI_VERIFICATION_KEY is not set.\n' +
			'It lives in the Windows USER scope, which a shell does not inherit.\n' +
			'Export it explicitly, and run the account guard before measuring.',
	);
	process.exit(2);
}

// --------------------------------------- the connector's own compiled code

const { decide } = await import('./dist/core/decide.js');
const { submitObservation } = await import('./dist/core/submit.js');

const METADATA = {
	role: 'devrel-verify-n8n',
	excluded_from: 'Study2_Stage1_Stage2_Stage3',
	integration: 'n8n-nodes-neomundi',
	qualification: 'e2',
};

// ---------------------------------------------------- drive the real model

/**
 * Call Ollama's OpenAI-compatible route and return the item an n8n HTTP
 * Request node would put on the wire, plus the bracketed latency.
 *
 * 🔴 The latency is measured around the HTTP call, exactly as a workflow's
 * own bracket would do, and it is not corrected or idealised afterwards.
 */
async function callModel(prompt) {
	const startedAt = Date.now();
	const res = await fetch(`${OLLAMA}/v1/chat/completions`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({
			model: MODEL,
			messages: [{ role: 'user', content: prompt }],
			stream: false,
		}),
	});
	const body = await res.json();
	return { json: body, latencyMs: Date.now() - startedAt, startedAt };
}

const records = [];
let billed = 0;

async function phase(name, expectation, build) {
	const { json, latencyMs, note } = await build();
	const decision = decide({ json, latencyMs, mode: 'auto', submit: !dryRun });

	const base = {
		phase: name,
		expectation,
		submitted: false,
		request_id: null,
		latency_ms: latencyMs ?? null,
		token_count: null,
		token_source: null,
		model_name: json?.model ?? null,
		measurement_version: null,
		status: null,
		reason: null,
		...(note ? { note } : {}),
	};

	if (!decision.ok) {
		records.push({
			...base,
			status: decision.outcome.status,
			// 🔴 Absent, not zero, when nothing was measured.
			token_count: decision.outcome.tokenCount ?? null,
			token_source: decision.outcome.tokenSource ?? null,
			reason: decision.outcome.reason,
		});
		return;
	}

	if (dryRun) {
		records.push({
			...base,
			status: 'not_submitted_local_only',
			token_count: decision.tokenCount,
			token_source: decision.tokenSource,
			reason: 'dry run: measurable, nothing sent, nothing billed',
		});
		return;
	}

	if (billed >= ceiling) {
		records.push({
			...base,
			status: 'not_submitted_ceiling_reached',
			token_count: decision.tokenCount,
			token_source: decision.tokenSource,
			reason: `the ceiling of ${ceiling} billed observations was reached`,
		});
		return;
	}

	const content = json?.choices?.[0]?.message?.content ?? '';
	const prompt = json?.__prompt ?? '';
	try {
		const res = await submitObservation({
			baseUrl: BASE_URL,
			apiKey,
			request: {
				metrics: {
					tokenCount: decision.tokenCount,
					latencyMs: decision.latencyMs,
					modelName: json?.model,
					promptLength: prompt.length,
					responseLength: content.length,
				},
				llmPrompt: prompt,
				llmResponse: content,
				metadata: METADATA,
			},
		});
		billed += 1;
		records.push({
			...base,
			status: res.requestId ? 'submitted' : 'not_submitted_transport_error',
			submitted: Boolean(res.requestId),
			request_id: res.requestId,
			token_count: decision.tokenCount,
			token_source: decision.tokenSource,
			measurement_version: res.measurementVersion,
			reason: res.requestId ? null : 'a 2xx without a request_id is not a persisted observation',
		});
	} catch (err) {
		records.push({
			...base,
			status: 'not_submitted_transport_error',
			token_count: decision.tokenCount,
			token_source: decision.tokenSource,
			reason: String(err.message).slice(0, 400),
		});
	}
}

const startedUtc = new Date().toISOString();

console.log(`[1/2] Driving the host  (${dryRun ? 'DRY RUN' : `billed, ceiling ${ceiling}`})`);

const PROMPTS = [
	'Name the capital of France in one word.',
	'In one short sentence, what is a workflow automation tool?',
	'Give one reason to measure an AI model call.',
	'Reply with exactly the word: measured.',
];

// The observations the E2 claim rests on: a real provider usage block.
for (let i = 0; i < PROMPTS.length; i++) {
	await phase(
		`provider usage ${i + 1}`,
		'submitted, count taken from the provider usage block',
		async () => {
			const r = await callModel(PROMPTS[i]);
			r.json.__prompt = PROMPTS[i];
			return r;
		},
	);
}

// 🔴 Refusals on REAL n8n shapes. None of these may bill anything.
await phase(
	'n8n tokenUsageEstimate',
	"refused: n8n's own estimate is not a provider count",
	async () => ({
		json: {
			response: { generations: [] },
			tokenUsageEstimate: { promptTokens: 18, completionTokens: 26, totalTokens: 44 },
		},
		latencyMs: 812,
		note: 'the exact shape N8nLlmTracing writes when the provider reported nothing',
	}),
);

await phase(
	'n8n tokenUsageEstimate zero-filled',
	'refused: a zero is not a measurement',
	async () => ({
		json: {
			response: { generations: [] },
			tokenUsageEstimate: { promptTokens: 0, completionTokens: 0, totalTokens: 0 },
		},
		latencyMs: 640,
		note: 'the hardcoded zero fill of N8nNonEstimatingTracing',
	}),
);

await phase(
	'AI Agent output (n8n#26302)',
	'refused: the sub-node count is never forwarded to the Agent output',
	async () => ({
		json: { output: 'Paris.', intermediateSteps: [] },
		latencyMs: 1503,
		note: 'n8n#26302, closed as not planned on 2026-03-19',
	}),
);

await phase('no latency wired', 'refused: latency is never estimated', async () => ({
	json: { usage: { prompt_tokens: 10, completion_tokens: 5, total_tokens: 15 } },
	latencyMs: undefined,
}));

for (const r of records) {
	console.log(
		`      ${String(r.phase).padEnd(34)} ${String(r.status).padEnd(38)} ` +
			`tokens=${String(r.token_count).padStart(6)}  request_id=${r.request_id}`,
	);
}

// ------------------------------------------- re-read: persisted, or not E2

const readback = [];
console.log('\n[2/2] Reading the observations back from the API');
if (dryRun) {
	console.log('      skipped: a dry run submits nothing, so there is nothing to re-read');
} else {
	for (const r of records) {
		if (!r.submitted || !r.request_id) continue;
		try {
			const res = await fetch(`${BASE_URL}/v1/govern/${r.request_id}`, {
				headers: { 'X-API-Key': apiKey, Accept: 'application/json' },
			});
			const ok = res.status === 200;
			const body = ok ? await res.json() : {};
			readback.push({
				request_id: r.request_id,
				http_status: res.status,
				persisted: ok,
				measurement_version: body?.audit?.measurement_version ?? null,
			});
			console.log(
				`      ${r.request_id}  HTTP ${res.status}  ${ok ? 'persisted' : 'NOT READABLE'}  ` +
					`mv=${body?.audit?.measurement_version ?? '-'}`,
			);
		} catch (err) {
			readback.push({ request_id: r.request_id, persisted: false, error_type: err.name });
			console.log(`      ${r.request_id}  readback failed: ${err.name}`);
		}
		await new Promise((r2) => setTimeout(r2, 250)); // stay well under 60 req/min
	}
}

// ---------------------------------------------------------------- evidence

const persisted = readback.filter((r) => r.persisted).length;
const versions = [...new Set(readback.map((r) => r.measurement_version).filter(Boolean))].sort();

const evidence = {
	proof: `n8n-nodes-neomundi E2 qualification${dryRun ? ' -- DRY RUN, not a proof' : ''}`,
	dry_run: dryRun,
	started_utc: startedUtc,
	finished_utc: new Date().toISOString(),
	api_base_url: BASE_URL,
	probe: PROBE_NAME,
	authorisation: {
		authorised_by: authorisedBy,
		budget_chf: budgetChf || null,
		ceiling_observations: ceiling,
	},
	account: {
		note: 'service verification account; guard authorised before this run',
	},
	versions: {
		node: process.version,
		connector: '0.1.0',
		provider: `ollama ${MODEL}`,
	},
	transport: {
		note:
			'submitted through the connector OWN compiled transport (dist/core/submit.js), ' +
			'not through the Python SDK. n8n credential plumbing is NOT exercised by this run.',
	},
	metadata_applied: METADATA,
	billed_observations: billed,
	estimated_cost_chf: Number((billed * COST_PER_OBSERVATION_CHF).toFixed(3)),
	measurement_versions_served: versions,
	records,
	readback,
	note:
		'Observations are marked role=devrel-verify-n8n and must be excluded from any analysis. ' +
		'Latency is a workflow-level bracket around the provider call, not a provider-reported duration.',
};

const outDir = join(HERE, 'evidence');
mkdirSync(outDir, { recursive: true });
const stamp = startedUtc.replace(/[-:]/g, '').replace(/\..*/, 'Z');
const prefix = dryRun ? 'dry_run' : 'e2_qualification';
const outPath = join(outDir, `${prefix}_${stamp}.json`);
writeFileSync(outPath, `${JSON.stringify(evidence, null, 2)}\n`, 'utf8');

console.log(`\n${'='.repeat(72)}`);
console.log(`  billed              : ${billed}  (~${(billed * COST_PER_OBSERVATION_CHF).toFixed(2)} CHF)`);
console.log(`  re-read as persisted: ${persisted}/${readback.length}`);
console.log(`  measurement version : ${versions.join(', ') || '-'}`);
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
if (!dryRun) {
	console.log('\nE2 established. Update INTEGRATION.yaml, then let the conformance');
	console.log('check verify the numbers rather than trusting them.');
}

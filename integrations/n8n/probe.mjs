#!/usr/bin/env node
/**
 * The n8n probe. Reads the SHIPPED n8n source and asserts the mechanism
 * this integration depends on -- then feeds n8n's own shapes to the
 * connector's decision function.
 *
 * 🔴 WHY A PROBE EXISTS AT ALL
 *
 * On 2026-11-29 a sibling mission concluded from a `grep` over package
 * metadata that CrewAI's OpenTelemetry dependency meant an application
 * received its spans. That was false, and it was caught only by executing.
 * The lesson was written down: **on instrumentation, a grep does not
 * conclude.** So this file does not read documentation or issues. It reads
 * the code that is installed, and it runs the decision against it.
 *
 * Costs nothing, opens no socket, needs no key.
 *
 *     node probe.mjs /path/to/a/tree/with/node_modules
 */

import { readFileSync, existsSync } from 'node:fs';
import { createRequire } from 'node:module';
import { join } from 'node:path';
import process from 'node:process';

const root = process.argv[2] ?? process.cwd();
const require = createRequire(join(root, 'noop.js'));

const findings = [];
function record(claim, verdict, detail) {
	findings.push({ claim, verdict, detail });
}

// ---------------------------------------------------------------- versions

let n8nVersion = null;
let aiUtilsVersion = null;
try {
	n8nVersion = require('n8n/package.json').version;
} catch {
	/* reported below */
}
try {
	aiUtilsVersion = require('@n8n/ai-utilities/package.json').version;
} catch {
	/* reported below */
}

if (!n8nVersion) {
	console.error(
		`no n8n found under ${root}. Install it there first:\n` +
			'  npm install n8n\n' +
			'This probe refuses to report on a host it cannot read.',
	);
	process.exit(2);
}

record('n8n is installed and readable', 'MEASURED', `n8n ${n8nVersion}`);
record(
	'@n8n/ai-utilities carries the LLM tracer',
	aiUtilsVersion ? 'MEASURED' : 'NOT FOUND',
	aiUtilsVersion ? `@n8n/ai-utilities ${aiUtilsVersion}` : 'package absent',
);

// ------------------------------------------------- the tracer, read on disk

const tracerPath = (() => {
	for (const rel of [
		'@n8n/ai-utilities/dist/cjs/utils/n8n-llm-tracing.js',
		'@n8n/ai-utilities/dist/esm/utils/n8n-llm-tracing.js',
	]) {
		const p = join(root, 'node_modules', rel);
		if (existsSync(p)) return p;
	}
	return null;
})();

let source = null;
if (tracerPath) {
	source = readFileSync(tracerPath, 'utf8');
	record('the LLM tracer source is readable', 'MEASURED', tracerPath.replace(root, '.'));
} else {
	record('the LLM tracer source is readable', 'NOT FOUND', 'n8n-llm-tracing.js not located');
}

if (source) {
	// 🔴 The discriminator this whole integration rests on.
	const discriminator = /isUsageReported\s*=\s*tokenUsage\.completionTokens\s*>\s*0/.test(source);
	record(
		'n8n decides "the provider reported usage" by `tokenUsage.completionTokens > 0`',
		discriminator ? 'CONFIRMED' : 'NOT CONFIRMED',
		discriminator
			? 'isUsageReported = tokenUsage.completionTokens > 0'
			: 'the discriminator was not found in this version -- the refusal rule must be re-read',
	);

	const writesReal = /response\.tokenUsage\s*=\s*tokenUsage/.test(source);
	const writesEstimate = /response\.tokenUsageEstimate\s*=\s*tokenUsageEstimate/.test(source);
	record(
		'the real counts are written to `response.tokenUsage`',
		writesReal ? 'CONFIRMED' : 'NOT CONFIRMED',
		writesReal ? 'response.tokenUsage = tokenUsage' : 'not found',
	);
	record(
		'the estimate is written to `response.tokenUsageEstimate`',
		writesEstimate ? 'CONFIRMED' : 'NOT CONFIRMED',
		writesEstimate ? 'response.tokenUsageEstimate = tokenUsageEstimate' : 'not found',
	);

	// Mutually exclusive: the estimate is the `else` of the real branch.
	const exclusive =
		/if\s*\(isUsageReported\)\s*\{[\s\S]{0,400}?response\.tokenUsage\s*=[\s\S]{0,400}?\}\s*else\s*\{[\s\S]{0,200}?response\.tokenUsageEstimate\s*=/.test(
			source,
		);
	record(
		'the two fields are MUTUALLY EXCLUSIVE (estimate is the else-branch)',
		exclusive ? 'CONFIRMED' : 'NOT CONFIRMED',
		exclusive
			? 'one interaction carries one field, never both'
			: 'the branch shape changed; locate.ts precedence must be re-read',
	);

	// The estimate is a real tiktoken estimate, not a zero fill.
	const tiktoken = /estimateTokensFromGeneration|token_estimator/.test(source);
	record(
		'the estimate is computed by a local tokeniser, not read from the provider',
		tiktoken ? 'CONFIRMED' : 'NOT CONFIRMED',
		tiktoken ? 'estimateTokensFromGeneration / token_estimator' : 'not found',
	);

	// 🟢 Credit where due: n8n does NOT put its estimate into GenAI metadata.
	const honestMetadata = /buildGenAiMetadata\([^)]*isUsageReported\s*\?\s*tokenUsage\s*:\s*undefined/.test(
		source,
	);
	record(
		'n8n keeps its estimate OUT of its own GenAI metadata',
		honestMetadata ? 'CONFIRMED' : 'NOT CONFIRMED',
		honestMetadata
			? 'buildGenAiMetadata(..., isUsageReported ? tokenUsage : undefined)'
			: 'not found',
	);
}

// --------------------------- the zero-filled variant, a second tracer class

const nonEstimatingPath = join(
	root,
	'node_modules/@n8n/n8n-nodes-langchain/dist/nodes/llms/N8nNonEstimatingTracing.js',
);
if (existsSync(nonEstimatingPath)) {
	const src = readFileSync(nonEstimatingPath, 'utf8');
	const zeroFill =
		/tokenUsageEstimate\s*=\s*\{\s*completionTokens:\s*0,\s*promptTokens:\s*0,\s*totalTokens:\s*0,?\s*\}/.test(
			src,
		);
	const neverReal = !/response\.tokenUsage\s*=/.test(src);
	record(
		'a second tracer (N8nNonEstimatingTracing) writes a ZERO-FILLED estimate',
		zeroFill ? 'CONFIRMED' : 'NOT CONFIRMED',
		zeroFill
			? 'completionTokens: 0, promptTokens: 0, totalTokens: 0 -- hardcoded'
			: 'not found',
	);
	record(
		'that second tracer NEVER writes a real tokenUsage',
		neverReal ? 'CONFIRMED' : 'NOT CONFIRMED',
		neverReal
			? 'no `response.tokenUsage =` in the file: a count read from it would be a zero'
			: 'it does write one -- re-read',
	);
}

// ------------------------- the decision, run against n8n's own exact shapes

const mod = await import('./dist/core/decide.js').catch(() => null);
const decide = mod ? (mod.decide ?? mod.default?.decide ?? null) : null;

const cases = [];
if (decide) {
	const LAT = 842;
	const run = (name, json, expect) => {
		const d = decide({ json, latencyMs: LAT, mode: 'auto', submit: false });
		const status = d.ok ? 'measurable' : d.outcome.status;
		cases.push({
			shape: name,
			decision: status,
			tokenCount: d.ok ? d.tokenCount : (d.outcome.tokenCount ?? null),
			as_expected: status === expect,
			expected: expect,
		});
	};

	// The shape N8nLlmTracing writes when the provider DID report.
	run(
		'response.tokenUsage (provider reported)',
		{ response: { generations: [] }, tokenUsage: { promptTokens: 18, completionTokens: 26, totalTokens: 44 } },
		'measurable',
	);
	// The shape it writes when the provider did NOT report.
	run(
		'tokenUsageEstimate (local tokeniser)',
		{ response: { generations: [] }, tokenUsageEstimate: { promptTokens: 18, completionTokens: 26, totalTokens: 44 } },
		'not_submitted_unverified_token_count',
	);
	// The zero fill of N8nNonEstimatingTracing.
	run(
		'tokenUsageEstimate zero-filled (N8nNonEstimatingTracing)',
		{ response: { generations: [] }, tokenUsageEstimate: { promptTokens: 0, completionTokens: 0, totalTokens: 0 } },
		'not_submitted_unverified_token_count',
	);
	// An AI Agent node's output -- n8n#26302, nothing to read.
	run('AI Agent output (n8n#26302)', { output: 'Paris.', intermediateSteps: [] }, 'not_submitted_no_token_count');
	// A provider body arriving through an HTTP Request / OpenAI node.
	run(
		'provider usage body (HTTP Request / OpenAI node)',
		{ usage: { prompt_tokens: 18, completion_tokens: 26, total_tokens: 44 } },
		'measurable',
	);
}

// ------------------------------------------------------------------ verdict

const out = {
	probe: 'n8n-nodes-neomundi -- host mechanism, read from the installed source',
	measured_at_utc: new Date().toISOString(),
	root,
	versions: { n8n: n8nVersion, '@n8n/ai-utilities': aiUtilsVersion },
	billed: 0,
	sockets_opened: 0,
	findings,
	decision_against_host_shapes: cases.length ? cases : 'dist not built; run `npm run build` first',
};

console.log(JSON.stringify(out, null, 2));

const unconfirmed = findings.filter((f) => f.verdict === 'NOT CONFIRMED');
const wrongCases = cases.filter((c) => !c.as_expected);
if (unconfirmed.length || wrongCases.length) {
	console.error(
		`\n🔴 ${unconfirmed.length} claim(s) NOT CONFIRMED and ${wrongCases.length} case(s) off expectation.`,
	);
	process.exit(1);
}

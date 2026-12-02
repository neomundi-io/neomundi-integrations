import type {
	IDataObject,
	IExecuteFunctions,
	INodeExecutionData,
	INodeType,
	INodeTypeDescription,
} from 'n8n-workflow';
import { NodeConnectionTypes } from 'n8n-workflow';

import { decide } from '../../core/decide';
import { REFUSALS, refused, submitted, type Outcome } from '../../core/outcome';
import { submitObservation, TransportError } from '../../core/submit';

/**
 * The NeoMundi node.
 *
 * 🔴 WHAT THIS NODE DOES NOT DO
 *
 * It does not instrument n8n. A community node is a node in a workflow; it
 * cannot wrap another node's model call, and nothing here pretends to. The
 * node reads the usage the upstream AI node already carries, decides
 * whether that count is traceable to the provider, and submits a
 * measurement only when it is.
 *
 * Every item produces an outcome. A refusal is a normal result, it is
 * reported by name, and it bills nothing.
 */
export class NeoMundi implements INodeType {
	description: INodeTypeDescription = {
		displayName: 'NeoMundi',
		name: 'neoMundi',
		icon: 'file:neomundi.svg',
		group: ['transform'],
		version: 1,
		subtitle: '={{$parameter["operation"]}}',
		description:
			'Signed, independently verifiable behavioural measurement of a model call -- refusing any count n8n estimated rather than read from the provider',
		defaults: { name: 'NeoMundi' },
		inputs: [NodeConnectionTypes.Main],
		outputs: [NodeConnectionTypes.Main],
		credentials: [
			{
				name: 'neoMundiApi',
				required: true,
				// Not required while only deciding: that path opens no socket.
				displayOptions: { show: { submit: [true] } },
			},
		],
		properties: [
			{
				displayName: 'Operation',
				name: 'operation',
				type: 'options',
				noDataExpression: true,
				options: [
					{
						name: 'Measure Model Interaction',
						value: 'measure',
						description:
							'Submit one observation for a model call the workflow already made',
						action: 'Measure a model interaction',
					},
				],
				default: 'measure',
			},
			{
				displayName: 'Token Count Source',
				name: 'mode',
				type: 'options',
				default: 'auto',
				description:
					'Where the token count comes from. An estimate is never submitted.',
				options: [
					{
						name: 'Automatic (Read Provider Usage)',
						value: 'auto',
						description:
							'Read usage, response.tokenUsage or tokenUsage from the input item. The tokenUsageEstimate n8n writes is refused.',
					},
					{
						name: 'Declared',
						value: 'declared',
						description:
							'Point at the field holding the provider own count. Recorded as caller-declared.',
					},
				],
			},
			{
				displayName: 'Token Count',
				name: 'declaredTokenCount',
				type: 'number',
				default: 0,
				displayOptions: { show: { mode: ['declared'] } },
				description:
					'The provider own token count for this interaction. Nothing is substituted if it is not a positive integer.',
			},
			{
				displayName: 'Latency (Ms)',
				name: 'latencyMs',
				type: 'number',
				default: 0,
				required: true,
				description:
					'Observed duration of the model call, in milliseconds. n8n does not publish this on the item, so it must be wired from the workflow; it is never estimated.',
			},
			{
				displayName: 'Model Name',
				name: 'modelName',
				type: 'string',
				default: '',
				description:
					'Identifier of the model the workflow called. Left out when empty.',
			},
			{
				displayName: 'Submit',
				name: 'submit',
				type: 'boolean',
				default: false,
				description:
					'Whether to send the observation. Each submission is a BILLED measurement. Off by default: it needs no key and opens no socket.',
			},
			{
				displayName: 'Additional Fields',
				name: 'additional',
				type: 'collection',
				placeholder: 'Add Field',
				default: {},
				options: [
					{
						displayName: 'Prompt',
						name: 'llmPrompt',
						type: 'string',
						default: '',
						description:
							'Prompt text, used for coherence and for the judge context',
					},
					{
						displayName: 'Response',
						name: 'llmResponse',
						type: 'string',
						default: '',
						description:
							'Response text. This is what triggers the server-side semantic checks; without it no signal is measured.',
					},
					{
						displayName: 'Metadata (JSON)',
						name: 'metadata',
						type: 'json',
						default: '',
						description: 'Opaque object forwarded for tracing',
					},
					{
						displayName: 'Measurement Context ID',
						name: 'measurementContextId',
						type: 'string',
						default: '',
						description:
							'Isolates this lane from the account default, so an A/B arm does not share a baseline with the rest. Written into metadata.measurement_context_id, which the API already honours; the API normalises it, and the lane it actually used comes back in signal.measurementContext.',
					},
				],
			},
		],
	};

	async execute(this: IExecuteFunctions): Promise<INodeExecutionData[][]> {
		const items = this.getInputData();
		const out: INodeExecutionData[] = [];

		for (let i = 0; i < items.length; i++) {
			let outcome: Outcome;
			try {
				outcome = await measureOne(this, items, i);
			} catch (err) {
				// 🔴 A defect here is reported as an outcome, by name, when the
				// workflow asked to continue -- never silently swallowed.
				if (!this.continueOnFail()) throw err;
				outcome = refused(
					REFUSALS.INTERNAL_ERROR,
					`a defect in the NeoMundi node: ${(err as Error).message}`,
				);
			}
			out.push({
				json: outcome as unknown as IDataObject,
				pairedItem: { item: i },
			});
		}

		return [out];
	}
}

async function measureOne(
	ctx: IExecuteFunctions,
	items: INodeExecutionData[],
	i: number,
): Promise<Outcome> {
	const mode = ctx.getNodeParameter('mode', i) as 'auto' | 'declared';
	const submit = ctx.getNodeParameter('submit', i) as boolean;
	const modelNameRaw = ctx.getNodeParameter('modelName', i, '') as string;
	const modelName = modelNameRaw.trim() === '' ? undefined : modelNameRaw.trim();
	const additional = ctx.getNodeParameter('additional', i, {}) as Record<string, unknown>;

	const decision = decide({
		json: items[i].json,
		latencyMs: ctx.getNodeParameter('latencyMs', i, undefined),
		modelName,
		declaredTokenCount:
			mode === 'declared'
				? ctx.getNodeParameter('declaredTokenCount', i, undefined)
				: undefined,
		mode,
		submit,
	});

	if (!decision.ok) return decision.outcome as Outcome;

	// Decided, measurable -- and still not submitted unless asked.
	if (!submit) {
		return refused(
			REFUSALS.LOCAL_ONLY,
			'submit is off: the interaction IS measurable and nothing was sent, ' +
				'so nothing was billed. Turn Submit on to record it.',
			{
				tokenCount: decision.tokenCount,
				tokenSource: decision.tokenSource,
				latencyMs: decision.latencyMs,
				...(modelName === undefined ? {} : { modelName }),
			},
		);
	}

	const creds = (await ctx.getCredentials('neoMundiApi')) as {
		apiKey: string;
		baseUrl: string;
	};

	const llmPrompt = asNonEmptyString(additional.llmPrompt);
	const llmResponse = asNonEmptyString(additional.llmResponse);
	const metadata = withMeasurementContext(
		parseMetadata(additional.metadata),
		asNonEmptyString(additional.measurementContextId),
	);

	try {
		const res = await submitObservation({
			baseUrl: creds.baseUrl,
			apiKey: creds.apiKey,
			request: {
				metrics: {
					tokenCount: decision.tokenCount as number,
					latencyMs: decision.latencyMs as number,
					...(modelName === undefined ? {} : { modelName }),
					// Characters, per the server field contract -- not tokens.
					...(llmPrompt === undefined ? {} : { promptLength: llmPrompt.length }),
					...(llmResponse === undefined
						? {}
						: { responseLength: llmResponse.length }),
				},
				...(llmPrompt === undefined ? {} : { llmPrompt }),
				...(llmResponse === undefined ? {} : { llmResponse }),
				...(metadata === undefined ? {} : { metadata }),
			},
		});

		if (!res.requestId) {
			// A 2xx without a request_id is not a persisted observation, and
			// must not be reported as one.
			return refused(
				REFUSALS.TRANSPORT_ERROR,
				'the measurement API answered without a request_id, so no persisted observation can be claimed',
				{
					tokenCount: decision.tokenCount,
					tokenSource: decision.tokenSource,
					latencyMs: decision.latencyMs,
				},
			);
		}

		return submitted({
			requestId: res.requestId,
			tokenCount: decision.tokenCount as number,
			tokenSource: decision.tokenSource!,
			latencyMs: decision.latencyMs as number,
			...(modelName === undefined ? {} : { modelName }),
			measurementVersion: res.measurementVersion,
			// 🔴 LA LIGNE QUI MANQUAIT.
			//
			// `submitObservation` analysait deja `governance.decision` et
			// `measurement.status` -- et cet appel les JETAIT. Un workflow
			// apprenait donc QU on avait mesure, jamais CE QU on avait
			// mesure, et ne pouvait brancher sur rien.
			//
			// ⚠ Et noter la collision de noms, qui a probablement nourri le
			// defaut : `decision` ci-dessus est la variable LOCALE de
			// `decide()`, l eligibilite du COMPTAGE DE JETONS. La decision de
			// GOUVERNANCE est `res.signal.governance.decision`. Les deux mots
			// sont les memes et les deux choses ne le sont pas.
			signal: res.signal,
		});
	} catch (err) {
		if (err instanceof TransportError) {
			return refused(REFUSALS.TRANSPORT_ERROR, err.message, {
				tokenCount: decision.tokenCount,
				tokenSource: decision.tokenSource,
				latencyMs: decision.latencyMs,
			});
		}
		throw err;
	}
}

function asNonEmptyString(v: unknown): string | undefined {
	return typeof v === 'string' && v !== '' ? v : undefined;
}

/**
 * Write the declared lane into the metadata the API already honours.
 *
 * 🔴 NO NEW TRANSPORT, AND NO NEW SERVER FIELD.
 *
 * `POST /v1/govern` resolves its measurement context from, in order, its own
 * dedicated field then `metadata.measurement_context_id` then
 * `metadata.campaign` -- the last two existing precisely "for integrations
 * that already tag their campaigns". This node already forwards `metadata`.
 * So an experimental arm needs one key written into an object that is already
 * on the wire, and nothing else.
 *
 * 🔴 THE AUTHOR'S METADATA IS NEVER DROPPED, AND NEVER SILENTLY OVERRIDDEN.
 *
 * A dedicated field is more explicit than a hand-rolled JSON key, so it wins
 * when both are set -- but only over that ONE key, and every other key the
 * author wrote survives untouched. Spreading the author's object FIRST is
 * what makes that true, and reversing the two lines would silently discard
 * the field the UI pushed the author to fill in.
 *
 * ⚠ The API NORMALISES what it receives (closed charset, hashed beyond a
 * length cap), so what goes out here is a request, not a fact. The lane
 * actually used comes back in `signal.measurementContext`, read from the
 * response header.
 */
function withMeasurementContext(
	metadata: Record<string, unknown> | undefined,
	contextId: string | undefined,
): Record<string, unknown> | undefined {
	if (contextId === undefined) return metadata;
	return { ...(metadata ?? {}), measurement_context_id: contextId };
}

function parseMetadata(v: unknown): Record<string, unknown> | undefined {
	if (v === undefined || v === null || v === '') return undefined;
	if (typeof v === 'object') return v as Record<string, unknown>;
	if (typeof v === 'string') {
		try {
			const parsed = JSON.parse(v);
			return typeof parsed === 'object' && parsed !== null
				? (parsed as Record<string, unknown>)
				: undefined;
		} catch {
			return undefined;
		}
	}
	return undefined;
}

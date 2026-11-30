import { env } from '$env/dynamic/private';
import { BigQuery } from '@google-cloud/bigquery';

let client: BigQuery | undefined;

function plain(value: unknown): unknown {
	if (value === null || value === undefined) return value;
	if (Array.isArray(value)) return value.map(plain);
	if (typeof value === 'object') {
		const item = value as { constructor?: { name?: string }; value?: unknown };
		if (
			['BigQueryTimestamp', 'BigQueryDate', 'BigQueryDatetime'].includes(
				item.constructor?.name || ''
			)
		)
			return item.value;
		if (item.constructor?.name === 'Big') return Number(String(value));
		return Object.fromEntries(Object.entries(value).map(([key, entry]) => [key, plain(entry)]));
	}
	return value;
}

export async function query<T extends Record<string, unknown>>(
	sql: string,
	params: unknown[] = []
): Promise<T[]> {
	const project = env.BIGQUERY_PROJECT_ID;
	const dataset = env.BIGQUERY_DATASET;
	if (project !== 'deng-pc-components' || !dataset || !/^[A-Za-z_][A-Za-z0-9_]*$/.test(dataset)) {
		throw new Error('BIGQUERY_PROJECT_ID=deng-pc-components und BIGQUERY_DATASET konfigurieren.');
	}
	client ??= new BigQuery({ projectId: project });
	const parameters = Object.fromEntries(params.map((value, index) => ['p' + (index + 1), value]));
	const types = Object.fromEntries(
		params.map((value, index) => [
			'p' + (index + 1),
			Array.isArray(value)
				? ['STRING']
				: value === null
					? 'FLOAT64'
					: typeof value === 'boolean'
						? 'BOOL'
						: typeof value === 'number'
							? Number.isInteger(value)
								? 'INT64'
								: 'FLOAT64'
							: 'STRING'
		])
	);
	const [rows] = await client.query({
		query: sql.replace(/\$(\d+)/g, '@p$1'),
		params: parameters,
		types,
		defaultDataset: { projectId: project, datasetId: dataset },
		location: 'EU',
		parseJSON: true,
		maximumBytesBilled: env.BIGQUERY_MAX_BYTES_BILLED || '1000000000'
	});
	return plain(rows) as T[];
}

export function serialize<T>(value: T): T {
	return JSON.parse(JSON.stringify(value));
}

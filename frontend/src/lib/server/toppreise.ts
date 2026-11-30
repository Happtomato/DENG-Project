import { query, serialize } from './db';
import type { ToppreiseData, ToppreiseOffer } from '$lib/toppreise';

export async function getToppreise(productId: string): Promise<ToppreiseData> {
	const [snapshots, attempts, points] = await Promise.all([
		query<{
			snapshot_id: string;
			collected_at: string;
			source_url: string;
			offers: ToppreiseOffer[];
		}>(
			`SELECT CAST(snapshot_id AS STRING) AS snapshot_id,collected_at,source_url,JSON_QUERY(document,'$.offers') AS offers
			 FROM toppreise_snapshot WHERE CAST(product_id AS STRING)=$1
			 ORDER BY collected_at DESC,snapshot_id DESC LIMIT 1`,
			[productId]
		),
		query<{ status: string; attempted_at: string }>(
			`SELECT status,attempted_at FROM toppreise_collection_attempt WHERE CAST(product_id AS STRING)=$1
			 ORDER BY attempted_at DESC,attempt_id DESC LIMIT 1`,
			[productId]
		),
		query<{
			series_index: number;
			observed_at: string;
			value: number | null;
			fetched_at: string;
		}>(
			`WITH latest AS (
				SELECT h.import_id,h.fetched_at FROM toppreise_history_import h
				JOIN toppreise_snapshot s USING(snapshot_id)
				WHERE CAST(s.product_id AS STRING)=$1 ORDER BY h.fetched_at DESC,h.import_id DESC LIMIT 1
			)
			SELECT p.series_index,p.observed_at,CAST(p.value AS FLOAT64),latest.fetched_at
			FROM latest JOIN toppreise_history_point p USING(import_id)
			ORDER BY p.series_index,p.observed_at`,
			[productId]
		)
	]);
	return serialize({
		snapshot: snapshots[0] ?? null,
		attempt: attempts[0] ?? null,
		history: points.map(({ series_index, observed_at, value }) => ({
			series_index,
			observed_at,
			value
		})),
		historyFetchedAt: points[0]?.fetched_at ?? null
	});
}

import { json } from '@sveltejs/kit';
import { listProducts, parseFilters } from '$lib/server/products';

export async function GET({ url }) {
	try {
		return json(await listProducts(parseFilters(url)));
	} catch (error) {
		console.error(
			'BigQuery product query failed',
			error instanceof Error ? error.message : 'Unknown error'
		);
		return json({ error: 'Datenbank momentan nicht erreichbar' }, { status: 503 });
	}
}

import { query } from './db';

type Candidate = {
	retailer_sku: string;
	title: string | null;
	category: string | null;
	status: string | null;
	reason: string | null;
	last_attempt_at: string | null;
};

export async function catalogSummary() {
	try {
		const items = await query<Candidate>(
			'SELECT * FROM discovery_catalog ORDER BY category,retailer_sku'
		);
		const counts: Record<string, number> = {};
		const categories: Record<string, number> = {};
		for (const item of items) {
			counts[item.status || 'unknown'] = (counts[item.status || 'unknown'] || 0) + 1;
			categories[item.category || 'unknown'] = (categories[item.category || 'unknown'] || 0) + 1;
		}
		return {
			available: true,
			total: items.length,
			counts,
			categories,
			items: items.slice(0, 100),
			error: null
		};
	} catch (error) {
		return {
			available: false,
			total: 0,
			counts: {} as Record<string, number>,
			categories: {} as Record<string, number>,
			items: [] as Candidate[],
			error: error instanceof Error ? error.message : 'Katalog nicht erreichbar'
		};
	}
}

export type ToppreiseOffer = {
	offer_id: string;
	dealer: string;
	title: string;
	offer_url: string;
	price_chf: string;
	total_chf: string | null;
	shipping_chf: string | null;
	availability: string | null;
	condition: 'new' | 'used' | 'unspecified';
};

export type ToppreiseData = {
	snapshot: {
		snapshot_id: string;
		collected_at: string;
		source_url: string;
		offers: ToppreiseOffer[];
	} | null;
	attempt: { status: string; attempted_at: string } | null;
	history: { series_index: number; observed_at: string; value: number | null }[];
	historyFetchedAt: string | null;
};

export function toppreiseSeries(points: ToppreiseData['history']) {
	const grouped = new Map<number, { x: number; y: number | null }[]>();
	for (const point of points) {
		const series = grouped.get(point.series_index) ?? [];
		series.push({ x: Date.parse(point.observed_at), y: point.value });
		grouped.set(point.series_index, series);
	}
	return [...grouped]
		.sort(([a], [b]) => a - b)
		.map(([index, data]) => ({
			index,
			data: data.sort((a, b) => a.x - b.x)
		}));
}

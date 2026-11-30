import type { PageServerLoad } from './$types';
import { featuredProduct, overview } from '$lib/server/products';
import { catalogSummary } from '$lib/server/catalog';
import { pipelineStatus } from '$lib/server/pipeline';

export const load: PageServerLoad = async () => {
	const [db, catalog, prefect, featured] = await Promise.allSettled([
		overview(),
		catalogSummary(),
		pipelineStatus(),
		featuredProduct()
	]);
	return {
		db: db.status === 'fulfilled' ? db.value : null,
		dbError: db.status === 'rejected' ? String(db.reason) : null,
		catalog: catalog.status === 'fulfilled' ? catalog.value : null,
		prefect: prefect.status === 'fulfilled' ? prefect.value : null,
		featured: featured.status === 'fulfilled' ? featured.value : null
	};
};

import type { PageServerLoad } from './$types';
import { pipelineStatus } from '$lib/server/pipeline';
import { catalogSummary } from '$lib/server/catalog';

export const load: PageServerLoad = async () => {
	const [prefect, catalog] = await Promise.all([pipelineStatus(), catalogSummary()]);
	return { prefect, catalog };
};

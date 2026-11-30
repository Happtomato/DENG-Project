import { json } from '@sveltejs/kit';
import { pipelineStatus } from '$lib/server/pipeline';

export async function GET() {
	const status = await pipelineStatus();
	return json(status, { status: status.available ? 200 : 503 });
}

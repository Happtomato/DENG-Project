import { env } from '$env/dynamic/private';
import { BigQuery } from '@google-cloud/bigquery';

const region = 'europe-west1';
const project = 'deng-pc-components';
const jobName = 'deng-mediamarkt-daily';
const schedulerName = 'deng-mediamarkt-0300';

type CloudJob = { name: string; uid?: string; terminalCondition?: { state: string } };
type CloudSchedule = { state: string; schedule: string; timeZone: string; scheduleTime?: string };
type Execution = {
	name: string;
	uid?: string;
	createTime?: string;
	startTime?: string;
	completionTime?: string;
	succeededCount?: number;
	failedCount?: number;
	conditions?: { type: string; state: string; message?: string }[];
};

export async function pipelineStatus() {
	const uiUrl = `https://console.cloud.google.com/run/jobs/details/${region}/${jobName}/executions?project=${project}`;
	try {
		const client = new BigQuery({
			projectId: env.BIGQUERY_PROJECT_ID || project,
			scopes: ['https://www.googleapis.com/auth/cloud-platform']
		});
		const auth = await client.authClient.getClient();
		const root = `https://run.googleapis.com/v2/projects/${project}/locations/${region}/jobs/${jobName}`;
		const [jobResponse, scheduleResponse, executionResponse] = await Promise.all([
			auth.request<CloudJob>({ url: root }),
			auth.request<CloudSchedule>({
				url: `https://cloudscheduler.googleapis.com/v1/projects/${project}/locations/${region}/jobs/${schedulerName}`
			}),
			auth.request<{ executions?: Execution[] }>({ url: root + '/executions?pageSize=8' })
		]);
		const job = jobResponse.data;
		const schedule = scheduleResponse.data;
		const runs = (executionResponse.data.executions || []).map((execution) => {
			const completed = execution.conditions?.find((condition) => condition.type === 'Completed');
			const failed = Boolean(execution.failedCount) || completed?.state === 'CONDITION_FAILED';
			const state = execution.completionTime ? (failed ? 'FAILED' : 'COMPLETED') : 'RUNNING';
			return {
				id: execution.uid || execution.name,
				name: execution.name.split('/').at(-1) || execution.name,
				state_type: state,
				state_name: state,
				start_time: execution.startTime || execution.createTime || null,
				end_time: execution.completionTime || null,
				total_run_time:
					execution.startTime && execution.completionTime
						? (Date.parse(execution.completionTime) - Date.parse(execution.startTime)) / 1000
						: null,
				parameters: { mode: 'transform' },
				state: { message: completed?.message || null }
			};
		});
		return {
			available: true,
			error: null,
			uiUrl,
			deployments: [
				{
					id: job.uid || job.name,
					name: jobName,
					paused: schedule.state !== 'ENABLED',
					status:
						job.terminalCondition?.state === 'CONDITION_SUCCEEDED'
							? 'READY'
							: job.terminalCondition?.state || 'UNKNOWN',
					schedules: [
						{
							active: schedule.state === 'ENABLED',
							schedule: { cron: schedule.schedule, timezone: schedule.timeZone }
						}
					]
				}
			],
			runs
		};
	} catch (error) {
		return {
			available: false,
			error: error instanceof Error ? error.message : 'Cloud Run nicht erreichbar',
			uiUrl,
			deployments: [],
			runs: []
		};
	}
}

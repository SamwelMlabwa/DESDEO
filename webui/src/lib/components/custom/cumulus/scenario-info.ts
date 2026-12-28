/** Readable scenario descriptions for CUMULUS (backend: GET /scenarios/descriptions/{problem_id}). */
import { customFetch } from '$lib/api/new-client';

export type ScenarioInfo = { code: string; description: string; probability: number | null };
export type ScenarioDescriptions = {
	problem_id: number;
	source_problem_id: number | null;
	scenarios: ScenarioInfo[];
	descriptions: Record<string, string>;
};

/** Descriptions of a problem's scenarios, or null if the problem has none (or the request fails). */
export async function loadScenarioInfo(problemId: number): Promise<ScenarioDescriptions | null> {
	try {
		const r = await customFetch<{ status: number; data: ScenarioDescriptions }>(
			`http://desdeo/scenarios/descriptions/${problemId}`,
			{ method: 'GET' }
		);
		if (r.status !== 200 || !r.data || r.data.scenarios.length === 0) return null;
		return r.data;
	} catch {
		return null;
	}
}

/**
 * Belief elicitation: types, API calls and the shared maths.
 *
 * The questions come from the problem's question spec (backend: /beliefs/templates).
 * Two kinds of question:
 *   - "which":  one of several outcomes; the decision maker places 10 tokens.
 *   - "yes_no": does it happen; the decision maker answers "in how many of 10 cases".
 * An answer of null means "not answered yet"; "I don't know" is stored as the string "idk".
 */
import { customFetch } from '$lib/api/new-client';

export type BeliefOutcome = { code: string; label: string; help?: string | null };
export type BeliefEvent = {
	id: string;
	type: 'which' | 'yes_no';
	question: string;
	help?: string | null;
	outcomes: BeliefOutcome[];
	yes_label: string;
	no_label: string;
};
export type BeliefSpec = { title: string; intro: string; unit: string; events: BeliefEvent[] };
export type BeliefTemplate = { problem_id: number; name: string; description?: string | null; spec: BeliefSpec };

/** Answer state in the page: token counts, a number 0..10, "idk" or null (not answered). */
export type Answer = number[] | number | 'idk' | null;

export type ScenarioChance = { labels: string[]; probability: number; codes: string[] };

/** The outcomes of an event (yes/no events get "yes" and "no"). */
export function outcomesOf(e: BeliefEvent): BeliefOutcome[] {
	if (e.type === 'yes_no' && (!e.outcomes || e.outcomes.length === 0)) {
		return [
			{ code: '1', label: e.yes_label },
			{ code: '0', label: e.no_label }
		];
	}
	return e.outcomes;
}

/** Is this question answered (or "I don't know")? */
export function isAnswered(e: BeliefEvent, a: Answer): boolean {
	if (a === 'idk') return true;
	if (e.type === 'which') return Array.isArray(a) && a.reduce((s, x) => s + x, 0) === 10;
	return typeof a === 'number';
}

/** Probability of each outcome; unanswered and "I don't know" give equal chances. */
export function outcomeProbabilities(e: BeliefEvent, a: Answer): number[] {
	const outs = outcomesOf(e);
	if (e.type === 'which') {
		const counts = Array.isArray(a) && a.reduce((s, x) => s + x, 0) > 0 ? a : outs.map(() => 1);
		const total = counts.reduce((s, x) => s + x, 0);
		return counts.map((c) => c / total);
	}
	const k = typeof a === 'number' ? a : 5;
	return [k / 10, 1 - k / 10];
}

/** Every combination of outcomes (= every scenario), most likely first. */
export function scenarioChances(spec: BeliefSpec, answers: Record<string, Answer>): ScenarioChance[] {
	let rows: ScenarioChance[] = [{ labels: [], codes: [], probability: 1 }];
	for (const e of spec.events) {
		const outs = outcomesOf(e);
		const ps = outcomeProbabilities(e, answers[e.id] ?? null);
		rows = rows.flatMap((r) =>
			outs.map((o, i) => ({
				labels: [...r.labels, o.label],
				codes: [...r.codes, o.code],
				probability: r.probability * ps[i]
			}))
		);
	}
	return rows;
}

/** The answers in the form the backend expects ("I don't know" -> null). */
export function toRequestAnswers(spec: BeliefSpec, answers: Record<string, Answer>) {
	const out: Record<string, number[] | number | null> = {};
	for (const e of spec.events) {
		const a = answers[e.id];
		out[e.id] = a === 'idk' || a === null || a === undefined ? null : a;
	}
	return out;
}

/** "3 out of 10" in words. */
export function inWords(k: number): string {
	return [
		'never',
		'about 1 in 10',
		'1 in 5',
		'about 1 in 3',
		'2 in 5',
		'1 in 2',
		'3 in 5',
		'about 2 in 3',
		'4 in 5',
		'9 in 10',
		'always'
	][Math.round(k)];
}

export const pct = (p: number) => (p > 0 && p < 0.1 ? (100 * p).toFixed(1) : Math.round(100 * p)) + ' %';

// ----------------------------------------------------------------------------- API

type ApiResult<T> = { status: number; data: T };
const url = (path: string) => `http://desdeo${path}`;

export async function getTemplates(fetchImpl?: typeof fetch): Promise<BeliefTemplate[]> {
	const r = await customFetch<ApiResult<BeliefTemplate[]>>(url('/beliefs/templates'), { method: 'GET', fetchImpl });
	if (r.status !== 200) throw new Error('Could not load the belief questions.');
	return r.data;
}

export async function createProblem(
	problem_id: number,
	answers: Record<string, number[] | number | null>
): Promise<{ problem_id: number; problem_name: string }> {
	const r = await customFetch<ApiResult<{ problem_id: number; problem_name: string; detail?: string }>>(
		url('/beliefs/create-problem'),
		{ method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ problem_id, answers }) }
	);
	if (r.status !== 200) throw new Error((r.data as { detail?: string })?.detail ?? 'Could not create the problem.');
	return r.data;
}

export type BeliefStatus = {
	problem_id: number;
	is_template: boolean;
	template_problem_id: number | null;
	answers: Record<string, number[] | number | null> | null;
};

/** Does this problem ask for beliefs (template), or was it made from a decision maker's answers? */
export async function getBeliefStatus(problemId: number): Promise<BeliefStatus | null> {
	try {
		const r = await customFetch<ApiResult<BeliefStatus>>(url(`/beliefs/status/${problemId}`), { method: 'GET' });
		return r.status === 200 ? r.data : null;
	} catch {
		return null;
	}
}

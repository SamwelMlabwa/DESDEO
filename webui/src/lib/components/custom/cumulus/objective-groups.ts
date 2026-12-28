/**
 * Grouping of the objectives of a (combined) scenario problem, for the "Choose objectives" dialog.
 *
 * A combined scenario problem has three kinds of objectives:
 *   - measures:  uncertainty measures added by CUMULUS, e.g. E_f_1, robust_f_3 (prefix rule as in the backend);
 *   - shared:    objectives that are the same in every scenario, e.g. f_2 (investment);
 *   - scenario:  one copy of an objective per scenario, e.g. N11_f_1 named "Electricity cost (N11)".
 * The decision maker usually wants the measures and shared objectives; the per-scenario copies are many
 * (objectives x scenarios), so they are hidden by default and grouped by objective.
 */

export const MEASURE_PREFIXES: Record<string, string> = {
	E_: 'Expected value',
	robust_: 'Worst case',
	CVAR_: 'CVaR',
	weighted_: 'Weighted'
};

export type ObjectiveLike = { symbol: string; name: string; maximize?: boolean };
export type ObjectiveKind = 'measure' | 'shared' | 'scenario';
export type ClassifiedObjective = ObjectiveLike & { kind: ObjectiveKind; scenario?: string; baseName?: string };

/** Which kind an objective is. Per-scenario copies are named "<name> (<scenario>)" with symbol "<scenario>_<sym>". */
export function classify(o: ObjectiveLike): ClassifiedObjective {
	if (Object.keys(MEASURE_PREFIXES).some((p) => o.symbol.startsWith(p))) return { ...o, kind: 'measure' };
	const m = o.name.match(/^(.*) \(([^()]+)\)$/);
	if (m && o.symbol.startsWith(`${m[2]}_`)) return { ...o, kind: 'scenario', scenario: m[2], baseName: m[1] };
	return { ...o, kind: 'shared' };
}

/** Is this a combined scenario problem (it has measures or per-scenario copies)? */
export function isScenarioProblem(objectives: ObjectiveLike[]): boolean {
	return objectives.map(classify).some((o) => o.kind !== 'shared');
}

/**
 * The objectives shown by default: for a scenario problem the measures and the shared objectives;
 * otherwise all of them. Never empty.
 */
export function defaultActiveSymbols(objectives: ObjectiveLike[]): Set<string> {
	const all = objectives.map((o) => o.symbol);
	if (!isScenarioProblem(objectives)) return new Set(all);
	const picked = objectives.map(classify).filter((o) => o.kind !== 'scenario').map((o) => o.symbol);
	return new Set(picked.length > 0 ? picked : all);
}

/** Per-scenario objectives grouped by the objective they copy, in problem order. */
export function scenarioGroups(objectives: ObjectiveLike[]): { name: string; items: ClassifiedObjective[] }[] {
	const groups = new Map<string, ClassifiedObjective[]>();
	for (const o of objectives.map(classify)) {
		if (o.kind !== 'scenario') continue;
		const key = o.baseName ?? o.name;
		if (!groups.has(key)) groups.set(key, []);
		groups.get(key)!.push(o);
	}
	return [...groups.entries()].map(([name, items]) => ({ name, items }));
}

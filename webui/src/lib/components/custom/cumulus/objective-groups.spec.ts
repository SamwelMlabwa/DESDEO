import { describe, expect, it } from 'vitest';
import { classify, defaultActiveSymbols, isScenarioProblem, scenarioGroups } from './objective-groups';

const combined = [
	{ symbol: 'E_f_1', name: 'Expected Electricity cost' },
	{ symbol: 'robust_f_3', name: 'Worst-case Hours without power' },
	{ symbol: 'f_2', name: 'Investment cost' },
	{ symbol: 'N11_f_1', name: 'Electricity cost (N11)' },
	{ symbol: 'C10_f_1', name: 'Electricity cost (C10)' },
	{ symbol: 'N11_f_3', name: 'Hours without power (N11)' }
];

describe('objective groups', () => {
	it('classifies measures, shared and per-scenario objectives', () => {
		expect(classify(combined[0]).kind).toBe('measure');
		expect(classify(combined[2]).kind).toBe('shared');
		expect(classify(combined[3])).toMatchObject({ kind: 'scenario', scenario: 'N11', baseName: 'Electricity cost' });
	});
	it('does not treat a plain name with brackets as a scenario copy', () => {
		expect(classify({ symbol: 'f_1', name: 'Cost (EUR)' }).kind).toBe('shared');
	});
	it('shows measures and shared objectives by default for scenario problems', () => {
		expect([...defaultActiveSymbols(combined)].sort()).toEqual(['E_f_1', 'f_2', 'robust_f_3']);
	});
	it('shows everything for ordinary problems', () => {
		const plain = [{ symbol: 'f_1', name: 'Cost' }, { symbol: 'f_2', name: 'CO2' }];
		expect(isScenarioProblem(plain)).toBe(false);
		expect(defaultActiveSymbols(plain).size).toBe(2);
	});
	it('groups per-scenario copies by objective', () => {
		const g = scenarioGroups(combined);
		expect(g.map((x) => x.name)).toEqual(['Electricity cost', 'Hours without power']);
		expect(g[0].items.map((x) => x.scenario)).toEqual(['N11', 'C10']);
	});
});

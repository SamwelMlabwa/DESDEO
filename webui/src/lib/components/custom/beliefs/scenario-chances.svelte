<script lang="ts">
	/**
	 * Live view of what the answers mean: the chance of every scenario, grouped by the first
	 * question's outcome, plus a few facts in plain words.
	 */
	import type { Answer, BeliefSpec } from './beliefs';
	import { outcomeProbabilities, outcomesOf, pct, scenarioChances } from './beliefs';

	let { spec, answers }: { spec: BeliefSpec; answers: Record<string, Answer> } = $props();
	const COLORS = ['#2E6DB4', '#5F6F86', '#C8651B', '#1E7A5A', '#7A3E9D'];

	let rows = $derived(scenarioChances(spec, answers));
	let maxP = $derived(Math.max(...rows.map((r) => r.probability), 1e-9));
	let first = $derived(spec.events[0]);
	let groups = $derived(
		outcomesOf(first).map((o, i) => ({
			label: o.label,
			color: COLORS[i % COLORS.length],
			p: rows.filter((r) => r.codes[0] === o.code).reduce((s, r) => s + r.probability, 0),
			rows: rows.filter((r) => r.codes[0] === o.code)
		}))
	);
	let top = $derived(rows.reduce((a, b) => (b.probability > a.probability ? b : a)));
	let yesNo = $derived(spec.events.filter((e) => e.type === 'yes_no'));
	let atLeastOne = $derived(
		1 - yesNo.reduce((s, e) => s * (1 - outcomeProbabilities(e, answers[e.id] ?? null)[0]), 1)
	);
</script>

<div class="flex flex-col gap-4">
	<div class="rounded-xl border bg-white p-5 shadow-sm">
		<div class="flex items-baseline justify-between">
			<span class="font-semibold text-slate-900">Your {rows.length} scenarios</span>
			<span class="text-xs text-slate-500">updates as you answer</span>
		</div>
		{#each groups as g}
			<div class="mt-3">
				<div class="flex justify-between text-xs font-semibold" style="color: {g.color}">
					<span>{g.label}</span><span>{pct(g.p)}</span>
				</div>
				{#each g.rows as r}
					<div class="mt-1 flex items-center gap-2 text-xs text-slate-700">
						<span class="w-44 shrink-0 truncate" title={r.labels.join(', ')}>{r.labels.slice(1).join(', ')}</span>
						<div class="h-3 flex-1 rounded bg-slate-100">
							<div class="h-3 rounded" style="width: {(100 * r.probability) / maxP}%; background: {g.color}"></div>
						</div>
						<span class="w-12 text-right">{pct(r.probability)}</span>
					</div>
				{/each}
			</div>
		{/each}
	</div>

	<div class="rounded-xl bg-slate-900 p-5 text-sm leading-relaxed text-slate-200">
		<p class="mb-2 font-semibold text-white">What your answers mean</p>
		{#each yesNo as e}
			<p>Chance of <b class="text-white">{e.yes_label}</b>: <b class="text-orange-300">{pct(outcomeProbabilities(e, answers[e.id] ?? null)[0])}</b></p>
		{/each}
		{#if yesNo.length > 1}
			<p>Chance of <b class="text-white">at least one</b> of these: <b class="text-orange-300">{pct(atLeastOne)}</b></p>
		{/if}
		<p>Most likely: <b class="text-white">{top.labels.join(', ')}</b> ({pct(top.probability)})</p>
	</div>
</div>

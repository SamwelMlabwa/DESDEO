<script lang="ts">
	/**
	 * "Which one?" question: the decision maker places 10 tokens on the outcomes.
	 * value: token counts (one per outcome), "idk", or null before the first token.
	 */
	import type { Answer, BeliefEvent } from './beliefs';
	import { inWords, outcomesOf } from './beliefs';

	let { event, number, unit, value = $bindable() }: { event: BeliefEvent; number: number; unit: string; value: Answer } =
		$props();

	const COLORS = ['#2E6DB4', '#5F6F86', '#C8651B', '#1E7A5A', '#7A3E9D'];
	let outcomes = $derived(outcomesOf(event));
	let counts = $derived(Array.isArray(value) ? value : outcomes.map(() => 0));
	let left = $derived(10 - counts.reduce((s, x) => s + x, 0));

	function change(i: number, d: number) {
		const c = [...counts];
		if (d > 0 && left === 0) return;
		if (d < 0 && c[i] === 0) return;
		c[i] += d;
		value = c;
	}
</script>

<div class="rounded-xl border bg-white p-5 shadow-sm" data-testid="token-card">
	<div class="flex items-start justify-between gap-3">
		<p class="text-base font-semibold text-slate-900">{number}. {event.question}</p>
		<span class="shrink-0 rounded-full bg-blue-50 px-2 py-0.5 text-xs font-semibold text-blue-800">10 tokens</span>
	</div>
	{#if event.help}<p class="mt-1 text-sm text-slate-600">{event.help}</p>{/if}

	<div class="mt-4 grid gap-3" style="grid-template-columns: repeat({outcomes.length}, minmax(0, 1fr));">
		{#each outcomes as o, i}
			<div class="flex flex-col gap-2 rounded-lg border p-3" class:opacity-60={value === 'idk'}>
				<div class="flex items-center justify-between">
					<span class="text-sm font-semibold text-slate-900" title={o.help ?? ''}>{o.label}</span>
					<span class="text-2xl font-bold" style="color: {COLORS[i % COLORS.length]}">{counts[i]}</span>
				</div>
				<div class="flex min-h-3.5 flex-wrap gap-1" aria-hidden="true">
					{#each Array(counts[i]) as _}
						<span class="h-3.5 w-3.5 rounded-full" style="background: {COLORS[i % COLORS.length]}"></span>
					{/each}
				</div>
				<div class="flex items-center gap-2">
					<button
						type="button"
						class="h-9 w-9 rounded-md border text-lg hover:bg-slate-100 disabled:opacity-40"
						aria-label="Remove a token from {o.label}"
						disabled={counts[i] === 0}
						onclick={() => change(i, -1)}>−</button
					>
					<button
						type="button"
						class="h-9 w-9 rounded-md border text-lg hover:bg-slate-100 disabled:opacity-40"
						aria-label="Add a token to {o.label}"
						disabled={left === 0}
						onclick={() => change(i, 1)}>+</button
					>
					<span class="text-xs text-slate-600">{counts[i] > 0 ? inWords(counts[i]) : ''}</span>
				</div>
			</div>
		{/each}
	</div>

	<div class="mt-3 flex items-center justify-between text-sm">
		{#if value === 'idk'}
			<span class="font-semibold text-slate-600">“I don’t know”: all outcomes equally likely</span>
		{:else if left === 0}
			<span class="font-semibold text-green-700">All 10 tokens placed</span>
		{:else}
			<span class="font-semibold text-orange-700">{left} token{left > 1 ? 's' : ''} left to place (out of 10 {unit})</span>
		{/if}
		<button type="button" class="text-blue-700 underline" onclick={() => (value = value === 'idk' ? null : 'idk')}>
			{value === 'idk' ? 'Answer after all' : 'I don’t know'}
		</button>
	</div>
</div>

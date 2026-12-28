<script lang="ts">
	/**
	 * "Choose objectives" for CUMULUS, made for many objectives:
	 * groups (measures / same in every scenario / per scenario), a search box, select-all and clear per
	 * group, a "Recommended" button, and a list that scrolls inside the dialog.
	 * At least one objective always stays selected.
	 *
	 * Optional `scenarioDescriptions` (code -> words, e.g. "N11" -> "Normal summer, cut in July, cut in August")
	 * are shown next to per-scenario objectives when given.
	 */
	import Checkbox from '$lib/components/ui/checkbox/checkbox.svelte';
	import Button from '$lib/components/ui/button/button.svelte';
	import { classify, defaultActiveSymbols, scenarioGroups, type ObjectiveLike } from './objective-groups';

	let {
		objectives,
		active = $bindable(),
		scenarioDescriptions = {}
	}: { objectives: ObjectiveLike[]; active: Set<string>; scenarioDescriptions?: Record<string, string> } = $props();

	let query = $state('');
	let classified = $derived(objectives.map(classify));
	let q = $derived(query.trim().toLowerCase());
	const matches = (o: { symbol: string; name: string; scenario?: string }) =>
		!q ||
		o.name.toLowerCase().includes(q) ||
		o.symbol.toLowerCase().includes(q) ||
		(o.scenario ? (scenarioDescriptions[o.scenario] ?? '').toLowerCase().includes(q) : false);

	let measures = $derived(classified.filter((o) => o.kind === 'measure' && matches(o)));
	let shared = $derived(classified.filter((o) => o.kind === 'shared' && matches(o)));
	let groups = $derived(
		scenarioGroups(objectives)
			.map((g) => ({ ...g, items: g.items.filter(matches) }))
			.filter((g) => g.items.length > 0)
	);
	let hasScenarioParts = $derived(classified.some((o) => o.kind !== 'shared'));

	function setMany(symbols: string[], on: boolean) {
		const next = new Set(active);
		for (const s of symbols) (on ? next.add(s) : next.delete(s));
		if (next.size === 0) return; // keep at least one
		active = next;
	}
	function toggle(symbol: string, on: boolean) {
		setMany([symbol], on);
	}
	const countOn = (items: { symbol: string }[]) => items.filter((o) => active.has(o.symbol)).length;
</script>

{#snippet row(o: { symbol: string; name: string; maximize?: boolean; scenario?: string }, label: string)}
	{@const id = `obj-pick-${o.symbol}`}
	{@const on = active.has(o.symbol)}
	{@const isLast = active.size === 1 && on}
	<div class="flex items-start gap-3 py-1">
		<Checkbox {id} checked={on} disabled={isLast} onCheckedChange={(c) => toggle(o.symbol, c === true)} />
		<label for={id} class="cursor-pointer text-sm leading-tight {isLast ? 'text-gray-400' : ''}">
			{label}
			<span class="text-gray-500">({o.maximize ? 'max' : 'min'})</span>
			{#if o.scenario && scenarioDescriptions[o.scenario]}
				<span class="block text-xs text-gray-500">{scenarioDescriptions[o.scenario]}</span>
			{/if}
		</label>
	</div>
{/snippet}

{#snippet groupHeader(title: string, items: { symbol: string }[], hint?: string)}
	<div class="flex items-center justify-between gap-2 border-b pb-1">
		<div>
			<span class="text-sm font-semibold">{title}</span>
			<span class="ml-1 text-xs text-gray-500">{countOn(items)} of {items.length} shown</span>
			{#if hint}<p class="text-xs text-gray-500">{hint}</p>{/if}
		</div>
		<div class="flex shrink-0 gap-2 text-xs">
			<button type="button" class="text-blue-700 underline" onclick={(e) => { e.preventDefault(); e.stopPropagation(); setMany(items.map((o) => o.symbol), true); }}>All</button>
			<button type="button" class="text-blue-700 underline" onclick={(e) => { e.preventDefault(); e.stopPropagation(); setMany(items.map((o) => o.symbol), false); }}>None</button>
		</div>
	</div>
{/snippet}

<div class="flex flex-col gap-3">
	<div class="flex flex-wrap items-center gap-2">
		<input
			type="search"
			placeholder="Search objectives or scenarios…"
			aria-label="Search objectives"
			class="min-w-0 flex-1 rounded border px-2 py-1.5 text-sm"
			bind:value={query}
		/>
		{#if hasScenarioParts}
			<Button variant="outline" size="sm" onclick={() => (active = defaultActiveSymbols(objectives))}>Recommended</Button>
		{/if}
		<Button variant="outline" size="sm" onclick={() => setMany(objectives.map((o) => o.symbol), true)}>All</Button>
	</div>
	<p class="text-xs text-gray-600">{active.size} of {objectives.length} objectives shown. At least one must stay selected.</p>

	<div class="max-h-[60vh] space-y-4 overflow-y-auto pr-2" data-testid="objective-picker-list">
		{#if measures.length > 0}
			<div>
				{@render groupHeader('Uncertainty measures', measures, 'Recommended: they summarise all scenarios.')}
				{#each measures as o (o.symbol)}{@render row(o, o.name)}{/each}
			</div>
		{/if}
		{#if shared.length > 0}
			<div>
				{@render groupHeader(hasScenarioParts ? 'Same in every scenario' : 'Objectives', shared)}
				{#each shared as o (o.symbol)}{@render row(o, o.name)}{/each}
			</div>
		{/if}
		{#each groups as g (g.name)}
			<details class="rounded border px-3 py-2" open={q.length > 0}>
				<summary class="cursor-pointer list-none">
					{@render groupHeader(`${g.name}: per scenario`, g.items, 'Click to open the scenarios.')}
				</summary>
				<div class="pt-1">
					{#each g.items as o (o.symbol)}{@render row(o, o.scenario ?? o.name)}{/each}
				</div>
			</details>
		{/each}
		{#if measures.length + shared.length + groups.length === 0}
			<p class="text-sm text-gray-500">No objective matches “{query}”.</p>
		{/if}
	</div>
</div>

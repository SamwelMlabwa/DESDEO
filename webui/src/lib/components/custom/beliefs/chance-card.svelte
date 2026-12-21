<script lang="ts">
	/**
	 * "Will it happen?" question: in how many of 10 cases does it happen.
	 * value: a number 0..10, "idk", or null before the slider is moved (neutral start).
	 */
	import type { Answer, BeliefEvent } from './beliefs';
	import { inWords } from './beliefs';

	let { event, number, value = $bindable() }: { event: BeliefEvent; number: number; value: Answer } = $props();
	let k = $derived(typeof value === 'number' ? value : 5);
	let answered = $derived(typeof value === 'number');
</script>

<div class="rounded-xl border bg-white p-5 shadow-sm" data-testid="chance-card">
	<div class="flex items-start justify-between gap-3">
		<p class="text-base font-semibold text-slate-900">{number}. {event.question}</p>
		<span class="shrink-0 rounded-full bg-blue-50 px-2 py-0.5 text-xs font-semibold text-blue-800">out of 10</span>
	</div>
	{#if event.help}<p class="mt-1 text-sm text-slate-600">{event.help}</p>{/if}

	<input
		class="mt-4 w-full"
		style="accent-color: {answered ? '#1F5FA8' : '#B8C2CF'}"
		type="range"
		min="0"
		max="10"
		step="1"
		value={k}
		aria-label={event.question}
		disabled={value === 'idk'}
		oninput={(e) => (value = Number((e.target as HTMLInputElement).value))}
	/>
	<div class="mt-1 flex justify-between text-xs text-slate-500" aria-hidden="true">
		{#each Array(11) as _, i}<span>{i}</span>{/each}
	</div>

	<div class="mt-2 flex items-baseline justify-between">
		{#if value === 'idk'}
			<span class="text-sm font-semibold text-slate-600">“I don’t know”: counted as 5 out of 10</span>
		{:else if answered}
			<span class="text-2xl font-bold text-blue-800">{k} / 10 <span class="text-sm font-normal text-slate-600">· {inWords(k)}</span></span>
		{:else}
			<span class="text-sm font-semibold text-orange-700">Move the slider to answer</span>
		{/if}
		<button type="button" class="text-sm text-blue-700 underline" onclick={() => (value = value === 'idk' ? null : 'idk')}>
			{value === 'idk' ? 'Answer after all' : 'I don’t know'}
		</button>
	</div>
</div>

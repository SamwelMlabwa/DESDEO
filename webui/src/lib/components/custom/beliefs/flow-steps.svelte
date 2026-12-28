<script lang="ts">
	/**
	 * Where the decision maker is: Problem -> Your beliefs -> Method -> Solve.
	 * `current` is the index of the step being done now; steps before it are shown as done.
	 */
	let { current }: { current: number } = $props();
	const STEPS = ['Problem', 'Your beliefs', 'Method', 'Solve'];
</script>

<ol class="flex flex-wrap items-center gap-2 text-sm" aria-label="Steps">
	{#each STEPS as step, i}
		<li class="flex items-center gap-2" aria-current={i === current ? 'step' : undefined}>
			<span
				class="flex h-6 w-6 items-center justify-center rounded-full text-xs font-bold
				{i < current ? 'bg-green-700 text-white' : i === current ? 'bg-blue-800 text-white' : 'bg-slate-200 text-slate-600'}"
			>
				{i < current ? '✓' : i + 1}
			</span>
			<span class={i === current ? 'font-semibold text-slate-900' : 'text-slate-600'}>{step}</span>
			{#if i < STEPS.length - 1}<span class="mx-1 text-slate-400" aria-hidden="true">→</span>{/if}
		</li>
	{/each}
</ol>

<script lang="ts">
	/**
	 * "Your beliefs": the decision maker answers a few short questions, sees what the answers mean,
	 * and gets their own copy of the problem with these scenario probabilities, opened in CUMULUS.
	 * The questions come from the problem's question spec, so the same page works for any problem.
	 */
	import { goto } from '$app/navigation';
	import { onMount } from 'svelte';
	import { methodSelection } from '../../stores/methodSelection';
	import TokenCard from '$lib/components/custom/beliefs/token-card.svelte';
	import ChanceCard from '$lib/components/custom/beliefs/chance-card.svelte';
	import ScenarioChances from '$lib/components/custom/beliefs/scenario-chances.svelte';
	import {
		createProblem,
		getTemplates,
		isAnswered,
		toRequestAnswers,
		type Answer,
		type BeliefTemplate
	} from '$lib/components/custom/beliefs/beliefs';

	let templates: BeliefTemplate[] = $state([]);
	let loading = $state(true);
	onMount(async () => {
		try {
			templates = await getTemplates();
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			loading = false;
		}
	});
	let selectedId: number | null = $state(null);
	let template = $derived(templates.find((t) => t.problem_id === selectedId) ?? templates[0] ?? null);
	let answers: Record<string, Answer> = $state({});
	let saving = $state(false);
	let error: string | null = $state(null);

	let answeredCount = $derived(template ? template.spec.events.filter((e) => isAnswered(e, answers[e.id] ?? null)).length : 0);
	let total = $derived(template?.spec.events.length ?? 0);
	let allAnswered = $derived(total > 0 && answeredCount === total);

	function pick(id: number) {
		selectedId = id;
		answers = {};
	}

	async function save() {
		if (!template) return;
		saving = true;
		error = null;
		try {
			const res = await createProblem(template.problem_id, toRequestAnswers(template.spec, answers));
			methodSelection.set(res.problem_id, 'CUMULUS');
			await goto('/interactive_methods/CUMULUS');
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			saving = false;
		}
	}
</script>

<div class="min-h-[calc(100vh-3rem)] bg-slate-50 px-6 py-6 md:px-8">
	{#if loading}
		<p class="text-sm text-slate-600">Loading the questions…</p>
	{:else if !template}
		<div class="mx-auto max-w-xl rounded-xl border bg-white p-6">
			<h1 class="text-xl font-semibold">No problems with belief questions</h1>
			<p class="mt-2 text-sm text-slate-600">
				An analyst adds belief questions to a scenario problem (e.g. with db_init_extended_cabin.py).
			</p>
			{#if error}<p class="mt-2 text-sm text-red-800">{error}</p>{/if}
		</div>
	{:else}
		<div class="mx-auto flex max-w-7xl flex-col gap-5">
			<div class="flex flex-wrap items-end justify-between gap-4">
				<div>
					<p class="text-xs font-semibold uppercase tracking-wider text-orange-700">Step 1 of 2 · Your beliefs → CUMULUS</p>
					<h1 class="mt-1 text-3xl font-bold text-slate-900">{template.spec.title}</h1>
					<p class="mt-1 text-sm text-slate-600">{template.spec.intro}</p>
				</div>
				{#if templates.length > 1}
					<label class="flex items-center gap-2 text-sm text-slate-700">
						Problem
						<select
							class="rounded-md border bg-white px-2 py-1.5"
							value={template.problem_id}
							onchange={(e) => pick(Number((e.target as HTMLSelectElement).value))}
						>
							{#each templates as t}<option value={t.problem_id}>{t.name}</option>{/each}
						</select>
					</label>
				{:else}
					<span class="text-sm text-slate-600">Problem: <b>{template.name}</b></span>
				{/if}
			</div>

			<div class="flex flex-col gap-5 lg:flex-row">
				<div class="flex min-w-0 flex-1 flex-col gap-4">
					<div class="flex items-center gap-3">
						<div class="h-2 flex-1 rounded-full bg-slate-200">
							<div class="h-2 rounded-full bg-blue-700 transition-all" style="width: {(100 * answeredCount) / total}%"></div>
						</div>
						<span class="text-sm text-slate-600">{answeredCount} of {total} answered · about 2 minutes</span>
					</div>
					{#each template.spec.events as e, i (template.problem_id + e.id)}
						{#if e.type === 'which'}
							<TokenCard event={e} number={i + 1} unit={template.spec.unit} bind:value={answers[e.id]} />
						{:else}
							<ChanceCard event={e} number={i + 1} bind:value={answers[e.id]} />
						{/if}
					{/each}
				</div>

				<div class="flex w-full shrink-0 flex-col gap-4 lg:w-[440px]">
					<ScenarioChances spec={template.spec} {answers} />
					{#if error}<p class="rounded-md bg-red-50 p-3 text-sm text-red-800">{error}</p>{/if}
					<button
						type="button"
						class="rounded-lg bg-orange-700 px-5 py-3 text-sm font-semibold text-white hover:bg-orange-800 disabled:cursor-not-allowed disabled:bg-slate-400"
						disabled={!allAnswered || saving}
						onclick={save}
					>
						{saving ? 'Creating your problem…' : 'Save my beliefs and open CUMULUS'}
					</button>
					<p class="text-xs text-slate-500">
						{allAnswered
							? 'Creates your own copy of the problem with these chances. You can come back and answer again at any time.'
							: 'Answer every question (or choose “I don’t know”) to continue.'}
					</p>
				</div>
			</div>
		</div>
	{/if}
</div>

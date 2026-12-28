<script lang="ts">
	/**
	 * "Your beliefs": the decision maker answers a few short questions, sees what the answers mean,
	 * and gets their own copy of the problem with these scenario probabilities, opened in CUMULUS.
	 * The questions come from the problem's question spec, so the same page works for any problem.
	 */
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import FlowSteps from '$lib/components/custom/beliefs/flow-steps.svelte';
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
	// The questions belong to the problem chosen in the previous step (?problem=ID, or the selected problem).
	let problemId = $derived(Number(page.url.searchParams.get('problem') ?? $methodSelection.selectedProblemId ?? NaN));
	let template = $derived(templates.find((t) => t.problem_id === problemId) ?? null);
	let answers: Record<string, Answer> = $state({});
	let saving = $state(false);
	let error: string | null = $state(null);

	let answeredCount = $derived(template ? template.spec.events.filter((e) => isAnswered(e, answers[e.id] ?? null)).length : 0);
	let total = $derived(template?.spec.events.length ?? 0);
	let allAnswered = $derived(total > 0 && answeredCount === total);


	async function save() {
		if (!template) return;
		saving = true;
		error = null;
		try {
			const res = await createProblem(template.problem_id, toRequestAnswers(template.spec, answers));
			methodSelection.setProblem(res.problem_id);
			await goto('/methods/initialize');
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
		<div class="mx-auto flex max-w-xl flex-col gap-3 rounded-xl border bg-white p-6">
			<FlowSteps current={0} />
			<h1 class="text-xl font-semibold">Choose a problem first</h1>
			<p class="text-sm text-slate-600">
				The belief questions belong to a problem. Choose a problem that asks for your beliefs, and the
				questions open here.
			</p>
			<a class="self-start rounded-md bg-blue-800 px-4 py-2 text-sm font-semibold text-white" href="/problems">Choose a problem</a>
			{#if error}<p class="mt-2 text-sm text-red-800">{error}</p>{/if}
		</div>
	{:else}
		<div class="mx-auto flex max-w-7xl flex-col gap-5">
			<FlowSteps current={1} />
			<div class="flex flex-wrap items-end justify-between gap-4">
				<div>
					<h1 class="text-3xl font-bold text-slate-900">{template.spec.title}</h1>
					<p class="mt-1 text-sm text-slate-600">{template.spec.intro}</p>
				</div>
				<span class="text-sm text-slate-600">Problem: <b>{template.name}</b></span>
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
						{saving ? 'Creating your problem…' : 'Save my beliefs and continue'}
					</button>
					<p class="text-xs text-slate-500">
						{allAnswered
							? 'Creates your own copy of the problem with these chances. Next you choose the method (e.g. CUMULUS).'
							: 'Answer every question (or choose “I don’t know”) to continue.'}
					</p>
					<a class="text-xs text-slate-500 underline" href={`/methods/initialize?skipBeliefs=1`}>
						Skip the questions and use equal chances
					</a>
				</div>
			</div>
		</div>
	{/if}
</div>

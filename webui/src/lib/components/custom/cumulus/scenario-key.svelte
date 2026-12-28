<script lang="ts">
	/**
	 * "What do the scenarios mean?": every scenario code with its description and its chance
	 * (from the decision maker's beliefs, or equal chances if none were given).
	 */
	import type { ScenarioInfo } from './scenario-info';

	let { scenarios }: { scenarios: ScenarioInfo[] } = $props();
	let maxP = $derived(Math.max(...scenarios.map((s) => s.probability ?? 0), 1e-9));
	const pct = (p: number | null) =>
		p === null ? '–' : (p > 0 && p < 0.1 ? (100 * p).toFixed(1) : Math.round(100 * p)) + ' %';
</script>

<div class="max-h-[60vh] overflow-y-auto pr-1">
	<table class="w-full border-separate border-spacing-0 text-sm" data-testid="scenario-key">
		<thead>
			<tr>
				<th scope="col" class="sticky top-0 border-b bg-white py-1.5 pr-3 text-left text-xs font-semibold text-gray-600" style="width:14%">Code</th>
				<th scope="col" class="sticky top-0 border-b bg-white py-1.5 pr-3 text-left text-xs font-semibold text-gray-600" style="width:58%">What happens</th>
				<th scope="col" class="sticky top-0 border-b bg-white py-1.5 text-left text-xs font-semibold text-gray-600" style="width:28%">Chance</th>
			</tr>
		</thead>
		<tbody>
			{#each scenarios as s (s.code)}
				<tr>
					<th scope="row" class="border-b py-1.5 pr-3 text-left font-mono text-xs font-semibold">{s.code}</th>
					<td class="border-b py-1.5 pr-3">{s.description}</td>
					<td class="border-b py-1.5">
						<div class="flex items-center gap-2">
							<div class="h-2.5 flex-1 rounded bg-gray-100">
								<div class="h-2.5 rounded bg-blue-700" style="width: {(100 * (s.probability ?? 0)) / maxP}%"></div>
							</div>
							<span class="w-11 text-right text-xs">{pct(s.probability)}</span>
						</div>
					</td>
				</tr>
			{/each}
		</tbody>
	</table>
</div>

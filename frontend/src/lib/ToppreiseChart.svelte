<script lang="ts">
	import { onMount } from 'svelte';
	import type { Chart as ChartType } from 'chart.js';
	import { dateTime, money, shortDate } from '$lib/format';
	import { usePreferences } from '$lib/preferences.svelte';
	import { toppreiseSeries, type ToppreiseData } from '$lib/toppreise';

	let { points }: { points: ToppreiseData['history'] } = $props();
	const prefs = usePreferences();
	let canvas = $state<HTMLCanvasElement>();
	let ChartConstructor = $state<typeof import('chart.js/auto').default>();
	let chart: ChartType | undefined;

	onMount(async () => {
		ChartConstructor = (await import('chart.js/auto')).default;
	});
	$effect(() => {
		const light = prefs.resolved === 'light';
		const lang = prefs.lang;
		if (!ChartConstructor || !canvas || !points.length) return;
		const palette = light ? ['#6e58ba', '#187e87'] : ['#ab9afa', '#6bd6d7'];
		chart = new ChartConstructor(canvas, {
			type: 'line',
			data: {
				datasets: toppreiseSeries(points).map(({ index, data }) => ({
					label: `Toppreise · ${lang === 'de' ? 'Reihe' : 'Series'} ${index + 1}`,
					data,
					borderColor: palette[index % palette.length],
					backgroundColor: palette[index % palette.length],
					borderWidth: 2,
					pointRadius: data.length === 1 ? 4 : 0,
					pointHoverRadius: 4,
					spanGaps: false
				}))
			},
			options: {
				responsive: true,
				maintainAspectRatio: false,
				animation: false,
				interaction: { mode: 'nearest', intersect: false },
				plugins: {
					legend: { position: 'bottom', labels: { color: light ? '#565751' : '#adb3be' } },
					tooltip: {
						callbacks: {
							title: (items) => dateTime(new Date(items[0].parsed.x ?? 0).toISOString(), lang),
							label: (item) => `${item.dataset.label}: ${money(item.parsed.y, lang)}`
						}
					}
				},
				scales: {
					x: {
						type: 'linear',
						grid: { color: light ? '#e8e4dc' : '#292c34' },
						ticks: {
							maxTicksLimit: 6,
							color: light ? '#686963' : '#858b96',
							callback: (value) => shortDate(new Date(Number(value)).toISOString(), lang)
						}
					},
					y: {
						grid: { color: light ? '#e8e4dc' : '#292c34' },
						ticks: {
							color: light ? '#686963' : '#858b96',
							callback: (value) => money(Number(value), lang)
						}
					}
				}
			}
		});
		return () => {
			chart?.destroy();
			chart = undefined;
		};
	});
</script>

<div class="toppreise-chart">
	<canvas
		bind:this={canvas}
		aria-label={prefs.lang === 'de'
			? 'Historischer Toppreise-Marktverlauf'
			: 'Historical Toppreise market prices'}
	></canvas>
</div>

<style>
	.toppreise-chart {
		position: relative;
		height: 300px;
	}
</style>

<script lang="ts">
	import { ExternalLink } from '@lucide/svelte';
	import { dateTime, money } from '$lib/format';
	import { usePreferences } from '$lib/preferences.svelte';
	import type { ToppreiseData } from '$lib/toppreise';
	import ToppreiseChart from './ToppreiseChart.svelte';

	let { data, mpn }: { data: ToppreiseData; mpn: string | null } = $props();
	const prefs = usePreferences();
	const text = (de: string, en: string) => (prefs.lang === 'de' ? de : en);
	let searchUrl = $derived(
		mpn ? `https://www.toppreise.ch/produktsuche?q=${encodeURIComponent(mpn)}` : null
	);
	let newOffers = $derived(
		data.snapshot?.offers.filter((offer) => offer.condition !== 'used') ?? []
	);
	let usedOffers = $derived(
		data.snapshot?.offers.filter((offer) => offer.condition === 'used') ?? []
	);
	const messages: Record<string, [string, string]> = {
		blocked: [
			'Toppreise verlangt eine Browserprüfung. Der automatische Abruf wurde angehalten.',
			'Toppreise requires browser verification. Automatic collection was stopped.'
		],
		not_found: [
			'Kein eindeutiger Treffer für Hersteller und MPN.',
			'No exact manufacturer and MPN match.'
		],
		ambiguous: [
			'Mehrere passende Produkte gefunden. Eine Zuordnung muss geprüft werden.',
			'Multiple matching products found. A match needs review.'
		],
		upstream_error: [
			'Toppreise konnte beim letzten Versuch nicht abgerufen werden.',
			'The last Toppreise request failed.'
		]
	};
	let message = $derived(messages[data.attempt?.status ?? '']);
</script>

<section class="panel toppreise-panel" aria-labelledby="toppreise-title">
	<div class="panel-head">
		<div>
			<p class="section-kicker">TOPPREISE.CH</p>
			<h2 id="toppreise-title">
				{text('Marktangebote & Preisverlauf', 'Market offers & price history')}
			</h2>
			{#if data.snapshot}
				<p>{text('Abgerufen', 'Collected')} {dateTime(data.snapshot.collected_at, prefs.lang)}</p>
			{/if}
		</div>
		{#if data.snapshot || searchUrl}
			<a
				class="source-link"
				href={data.snapshot?.source_url ?? searchUrl!}
				target="_blank"
				rel="noreferrer"
			>
				{text('Auf Toppreise öffnen', 'Open on Toppreise')}
				<ExternalLink size={14} />
			</a>
		{/if}
	</div>
	{#if message}
		<p class="notice" role="status">{message[prefs.lang === 'de' ? 0 : 1]}</p>
	{/if}
	{#if data.snapshot}
		<div class="table-wrap">
			<table class="data-table">
				<thead>
					<tr>
						<th>{text('HÄNDLER', 'RETAILER')}</th>
						<th>{text('ZUSTAND', 'CONDITION')}</th>
						<th>{text('VERFÜGBARKEIT', 'AVAILABILITY')}</th>
						<th>{text('PRODUKTPREIS', 'ITEM PRICE')}</th>
						<th>{text('VERSAND', 'SHIPPING')}</th>
						<th>{text('GESAMT', 'TOTAL')}</th>
					</tr>
				</thead>
				<tbody>
					{#each [...newOffers, ...usedOffers] as offer (offer.offer_id)}
						<tr>
							<td>
								<a href={offer.offer_url} target="_blank" rel="noreferrer">{offer.dealer} ↗</a>
							</td>
							<td>
								{offer.condition === 'used'
									? text('Occasion', 'Used')
									: offer.condition === 'new'
										? text('Neu', 'New')
										: '—'}
							</td>
							<td class="muted">{offer.availability || '—'}</td>
							<td class="price">{money(offer.price_chf, prefs.lang)}</td>
							<td>{money(offer.shipping_chf, prefs.lang)}</td>
							<td class="price">{money(offer.total_chf, prefs.lang)}</td>
						</tr>
					{:else}
						<tr>
							<td colspan="6" class="empty">
								{text(
									'Keine Händlerangebote auf der gespeicherten Seite.',
									'No retailer offers on the saved page.'
								)}
							</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
	{:else}
		<p class="notice">
			{!mpn
				? text(
						'Für dieses Produkt fehlt die Hersteller-MPN.',
						'This product has no manufacturer MPN.'
					)
				: text(
						'Noch keine verifizierten Toppreise-Angebote gespeichert.',
						'No verified Toppreise offers saved yet.'
					)}
		</p>
	{/if}
	{#if data.history.length}
		<div class="history">
			<h3>{text('Historischer Marktverlauf', 'Historical market prices')}</h3>
			<p class="hint">
				{text(
					'Die Reihenbezeichnungen Produktpreis / inklusive Versand sind noch zu bestätigen.',
					'The series labels for item price / including shipping still need confirmation.'
				)}
			</p>
			<ToppreiseChart points={data.history} />
			<p class="hint">
				{text('Historie abgerufen', 'History collected')}
				{dateTime(data.historyFetchedAt, prefs.lang)}
			</p>
		</div>
	{:else}
		<p class="notice">
			{text(
				'Noch keine Toppreise-Preishistorie importiert.',
				'No Toppreise price history imported yet.'
			)}
		</p>
	{/if}
	{#if data.attempt}
		<p class="last-attempt hint">
			{text('Letzter Abrufversuch', 'Last collection attempt')}: {dateTime(
				data.attempt.attempted_at,
				prefs.lang
			)}
		</p>
	{/if}
</section>

<style>
	.toppreise-panel {
		margin-bottom: 15px;
	}
	.source-link {
		display: inline-flex;
		align-items: center;
		gap: 7px;
		color: var(--violet);
		font-size: 11px;
	}
	.notice,
	.last-attempt {
		margin: 0;
		padding: 0 23px 18px;
		font-size: 12px;
		color: var(--muted-high);
	}
	.history {
		padding: 5px 23px 20px;
	}
	.history h3 {
		margin: 10px 0;
	}
	.history .hint {
		display: block;
		margin: 8px 0;
	}
	@media (max-width: 590px) {
		.panel-head {
			flex-wrap: wrap;
			gap: 14px;
		}
	}
</style>

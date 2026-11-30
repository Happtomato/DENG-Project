<script lang="ts">
	import { project } from '$lib/identity';
	import { tx } from '$lib/i18n';
	import { usePreferences } from '$lib/preferences.svelte';
	const prefs = usePreferences();
	const sections = [
		{
			title: 'Unser Ziel',
			body: 'Im HSLU-Modul Data Engineering entwickeln wir eine automatisierte, nachvollziehbare Datenpipeline. Unser Anwendungsfall ist die Preisentwicklung von GPUs, Desktop-RAM und internen NVMe-SSDs in Schweizer Shops.'
		},
		{
			title: 'Was wir gebaut haben',
			body: 'MediaMarkt-Produktseiten werden automatisch abgerufen und als Rohdaten in Google Cloud Storage gespeichert. Cloud Run prüft und transformiert die Daten für BigQuery. Dieses Frontend zeigt Produkte, Preisverläufe und Datenqualität. Terraform beschreibt die Cloud-Infrastruktur.'
		},
		{
			title: 'Was schwierig war',
			body: 'Der Datenzugriff war die grösste Hürde: SwissHardware meldete zeitweise Sperren, und Digitec blockierte den automatisierten Test trotz schriftlicher Erlaubnis. Auch direkte MediaMarkt-Abrufe aus Cloud Run erhielten HTTP 403. Deshalb läuft die Erfassung lokal im Docker-Container, die Verarbeitung in der Cloud.'
		},
		{
			title: 'Produkte richtig zuordnen',
			body: 'Fehlende Hersteller-MPNs, uneinheitliche Angaben und widersprüchliche Kapazitäten erschweren die Zuordnung. Für das tägliche Tracking verwenden wir bestätigte Hersteller-MPNs. Frühere Messungen und historische Preiswechsel bleiben getrennt; Datenlücken werden sichtbar gelassen.'
		},
		{
			title: 'Was wir gelernt haben',
			body: 'Verlässliche Daten brauchen mehr als einen funktionierenden Scraper: Herkunft, Qualitätsprüfungen und wiederholbare Läufe sind entscheidend. Die aktuelle Auswahl ist eine kleine Projektstichprobe. Als Nächstes wollen wir mehr eindeutig identifizierte Produkte je Kategorie aufnehmen und weitere erlaubte Quellen ergänzen.'
		}
	];
</script>

<svelte:head><title>{tx('Projektbericht', prefs.lang)} · {project.name}</title></svelte:head>
<div class="page-heading">
	<div>
		<p class="eyebrow">{project.credit}</p>
		<h1>{tx('Warum PC Price Lab?', prefs.lang)}</h1>
		<p>
			{tx(
				'Ein Projekt im Modul Data Engineering an der Hochschule Luzern, Herbstsemester 2026.',
				prefs.lang
			)}
		</p>
	</div>
</div>
<article class="report panel">
	{#each sections as section (section.title)}
		<section>
			<h2>{tx(section.title, prefs.lang)}</h2>
			<p>{tx(section.body, prefs.lang)}</p>
		</section>
	{/each}
</article>

<style>
	.report {
		max-width: 880px;
		padding: clamp(24px, 4vw, 44px);
	}
	section + section {
		margin-top: 28px;
	}
	h2 {
		margin: 0 0 10px;
		font-size: 1.1rem;
	}
	.report p {
		margin: 0;
		line-height: 1.75;
		color: var(--muted);
	}
</style>

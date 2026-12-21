import { useState } from "react";

import { useUser } from "../app/auth";
import { useFilters, useReference } from "../app/data";
import { Link } from "../app/router";
import { OutcomeBars } from "../components/charts/OutcomeBars";
import { RateLines } from "../components/charts/RateLines";
import { DataTable, type Column } from "../components/DataTable";
import { Icon } from "../components/Icon";
import { KpiBand, type KpiItem } from "../components/KpiBand";
import { Callout, EmptyState, ErrorState, LinkButton, PageHeader, Panel, RagChip, SkeletonLines } from "../components/ui";
import { downloadHref, useApi } from "../lib/api";
import { compare, fmtDate, fmtHours, fmtInt, fmtMad, fmtMadRound, fmtPct } from "../lib/format";
import type { Alerts, Overview, Performance, PerformanceRow, Timeseries } from "../lib/types";

function kpiItems(data: Overview, finance: boolean): KpiItem[] {
  const k = data.kpis;
  const p = data.previous_kpis;
  const items: KpiItem[] = [
    { label: "Colis pris en charge", value: fmtInt(k.volume), delta: compare(k.volume, p.volume, true) },
    { label: "Taux de livraison", value: fmtPct(k.delivery_rate), status: <RagChip rag={k.delivery_rag} />, delta: compare(k.delivery_rate, p.delivery_rate, true, "points") },
    { label: "Taux de retour", value: fmtPct(k.return_rate), status: <RagChip rag={k.return_rag} />, delta: compare(k.return_rate, p.return_rate, false, "points") },
    { label: "Encore en cours", value: fmtPct(k.open_rate), note: `${fmtInt(k.open)} colis` },
  ];
  if (finance && data.finance && data.previous_finance) {
    const f = data.finance;
    const pf = data.previous_finance;
    items.push(
      { label: "Coût par colis livré", value: fmtMad(f.cost_per_delivery_cents), delta: compare(f.cost_per_delivery_cents, pf.cost_per_delivery_cents, false) },
      { label: "Marge", value: fmtPct(f.margin), delta: compare(f.margin, pf.margin, true, "points"), note: `résultat ${fmtMadRound(f.profit_cents)}` },
    );
  } else {
    items.push(
      { label: "Délai moyen de livraison", value: fmtHours(k.avg_delivery_hours), delta: compare(k.avg_delivery_hours, p.avg_delivery_hours, false) },
      { label: "Livrés au 1er passage", value: fmtPct(k.first_attempt_rate), delta: compare(k.first_attempt_rate, p.first_attempt_rate, true, "points") },
    );
  }
  return items;
}

const ALERTS_SHOWN = 5;

function AlertsPanel() {
  const { query } = useFilters();
  const { data, error, reload } = useApi<Alerts>("/analytics/alerts", query);
  const [expanded, setExpanded] = useState(false);
  const visible = data ? (expanded ? data.alerts : data.alerts.slice(0, ALERTS_SHOWN)) : [];
  return (
    <Panel title="Alertes" description="Ce qui demande une action aujourd'hui." flush>
      {error ? <ErrorState error={error} onRetry={reload} /> : null}
      {!data && !error ? <div className="panel-body"><SkeletonLines /></div> : null}
      {data && data.alerts.length === 0 ? <EmptyState title="Aucune alerte" icon="good">Tous les indicateurs suivis sont dans les seuils.</EmptyState> : null}
      {data && data.alerts.length > 0 ? (
        <ul className="alert-list">
          {visible.map((alert) => (
            <li key={`${alert.type}-${alert.title}`} className="alert-item">
              <span className={`alert-icon tone-${alert.severity === "critical" ? "crit" : "warn"}`}>
                <Icon name={alert.severity === "critical" ? "critical" : "alert"} size={16} title={alert.severity === "critical" ? "Critique" : "À surveiller"} />
              </span>
              <div>
                <Link to={alert.link}>{alert.title}</Link>
                <p>{alert.detail}</p>
              </div>
            </li>
          ))}
        </ul>
      ) : null}
      {data && data.alerts.length > ALERTS_SHOWN ? (
        <div className="panel-more">
          <button type="button" className="link-btn" aria-expanded={expanded} onClick={() => setExpanded((v) => !v)}>
            {expanded ? "Afficher moins d'alertes" : `Afficher les ${data.alerts.length} alertes`}
          </button>
        </div>
      ) : null}
    </Panel>
  );
}

function WatchList() {
  const { query } = useFilters();
  const { data, error, reload } = useApi<Performance>("/analytics/performance", { ...query, dimension: "courier", min_volume: 20 });
  const rows = data?.rows.filter((r) => r.return_rag === "RED" || r.delivery_rag === "RED").sort((a, b) => (b.return_rate ?? 0) - (a.return_rate ?? 0)).slice(0, 5);
  return (
    <Panel title="Livreurs à surveiller" description="Seuil rouge dépassé sur la période." flush>
      {error ? <ErrorState error={error} onRetry={reload} /> : null}
      {!data && !error ? <div className="panel-body"><SkeletonLines /></div> : null}
      {rows && rows.length === 0 ? <EmptyState title="Aucun livreur en rouge" icon="good" /> : null}
      {rows && rows.length > 0 ? (
        <ul className="alert-list">
          {rows.map((r) => (
            <li key={String(r.id)} className="alert-item">
              <div className="grow">
                <div className="spread">
                  <Link to={`/analyse-retours?courier=${r.id}`}>{r.label}</Link>
                  <RagChip rag={r.return_rag} />
                </div>
                <p>
                  {fmtPct(r.return_rate)} de retours sur {fmtInt(r.volume)} colis{r.agency_name ? ` — ${r.agency_name}` : ""}. Est-ce le livreur ou ses colis ? <Link to={`/analyse-retours?courier=${r.id}`}>Analyser</Link>
                </p>
              </div>
            </li>
          ))}
        </ul>
      ) : null}
    </Panel>
  );
}

function AgencyComparison() {
  const { query } = useFilters();
  const user = useUser();
  const { data, error, loading, reload } = useApi<Performance>("/analytics/performance", { ...query, dimension: "agency" });
  const columns: Column<PerformanceRow>[] = [
    { key: "label", header: "Agence", render: (r) => <span className="cell-title">{r.label}</span> },
    { key: "volume", header: "Colis", numeric: true, render: (r) => fmtInt(r.volume) },
    { key: "delivery", header: "Livraison", numeric: true, render: (r) => <span className="rate-cell"><span>{fmtPct(r.delivery_rate)}</span><span className="rate-chip"><RagChip rag={r.delivery_rag} /></span></span> },
    { key: "return", header: "Retour", numeric: true, render: (r) => <span className="rate-cell"><span>{fmtPct(r.return_rate)}</span><span className="rate-chip"><RagChip rag={r.return_rag} /></span></span> },
  ];
  if (user.can_see_finance) {
    columns.push(
      { key: "revenue", header: "Chiffre d'affaires", numeric: true, render: (r) => fmtMad(r.revenue_cents) },
      { key: "margin", header: "Marge", numeric: true, render: (r) => fmtPct(r.margin) },
    );
  }
  return (
    <Panel title="Comparaison des agences" description="Même période, mêmes définitions." flush>
      <DataTable caption="Comparaison des agences" columns={columns} rows={data?.rows} rowKey={(r) => String(r.id)} loading={loading} error={error} onRetry={reload} />
    </Panel>
  );
}

export function DashboardPage() {
  const user = useUser();
  const reference = useReference();
  const { query, range, agencyId } = useFilters();
  const overview = useApi<Overview>("/analytics/overview", query);
  const granularity = overview.data && overview.data.period.days > 120 ? "month" : "day";
  const series = useApi<Timeseries>("/analytics/timeseries", { ...query, granularity });
  const scope = agencyId ? reference.agencies.find((a) => a.id === agencyId)?.name : user.agency_name ?? "Réseau complet";
  const openShare = overview.data?.kpis.open_rate ?? 0;

  return (
    <>
      <PageHeader
        title="Tableau de bord"
        description={`${scope ?? "Réseau complet"} — colis pris en charge du ${fmtDate(range.from)} au ${fmtDate(range.to)}, comparés à la période précédente.`}
        actions={<LinkButton href={downloadHref("/exports/report.pdf", query)} icon="file" download>Rapport PDF</LinkButton>}
      />
      {overview.error ? <ErrorState error={overview.error} onRetry={overview.reload} /> : null}
      {overview.data ? (
        <KpiBand label="Indicateurs clés de la période" items={kpiItems(overview.data, user.can_see_finance)} />
      ) : !overview.error ? (
        <div className="waybill" style={{ padding: 16 }}><SkeletonLines lines={3} /></div>
      ) : null}
      {openShare > 0.1 ? (
        <Callout tone="neutral" icon="clock">
          {fmtPct(openShare)} des colis de la période sont encore en cours : les taux des derniers jours ne sont pas définitifs.
        </Callout>
      ) : null}
      <div className="grid-3-1 dash-grid">
        <div className="column">
          <Panel title="Résultat des colis par jour de prise en charge" description="Livrés, retournés et encore en cours.">
            {series.error ? <ErrorState error={series.error} onRetry={series.reload} /> : null}
            {series.data ? <OutcomeBars points={series.data.points} granularity={series.data.granularity} /> : !series.error ? <SkeletonLines lines={6} /> : null}
          </Panel>
          <Panel title="Taux de livraison et de retour" description="Par jour de prise en charge, avec les seuils de pilotage.">
            {series.data ? <RateLines points={series.data.points} granularity={series.data.granularity} thresholds={reference.thresholds} /> : <SkeletonLines lines={6} />}
          </Panel>
        </div>
        <div className="column">
          <AlertsPanel />
          <WatchList />
        </div>
      </div>
      {user.role === "ADMIN" && agencyId === null ? <AgencyComparison /> : null}
    </>
  );
}

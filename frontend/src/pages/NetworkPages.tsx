// Couriers, sellers and agencies: the same performance table with the dimension's own context.
import { useMemo, useState } from "react";

import { useUser } from "../app/auth";
import { useFilters, useReference } from "../app/data";
import { Link, useSearchParam } from "../app/router";
import { PerformanceTable } from "../components/PerformanceTable";
import { Button, Callout, EmptyState, Field, LinkButton, PageHeader, Panel, Tabs } from "../components/ui";
import { downloadHref, useApi } from "../lib/api";
import { fmtDate, fmtPct } from "../lib/format";
import type { Performance } from "../lib/types";

function PeriodNote() {
  const { range } = useFilters();
  return <>{`Colis pris en charge du ${fmtDate(range.from)} au ${fmtDate(range.to)}. Moins de 20 colis : pas de couleur, l'échantillon est trop petit pour conclure.`}</>;
}

function ExportButton({ dimension }: { dimension: string }) {
  const { query } = useFilters();
  return <LinkButton href={downloadHref("/exports/performance.xlsx", { ...query, dimension })} icon="download" download>Exporter (Excel)</LinkButton>;
}

export function CouriersPage() {
  const { query } = useFilters();
  const reference = useReference();
  const { data, error, loading, reload } = useApi<Performance>("/analytics/performance", { ...query, dimension: "courier" });
  const vehicles = useMemo(() => new Map(reference.couriers.map((c) => [c.id, c.vehicle_label])), [reference.couriers]);
  return (
    <>
      <PageHeader title="Livreurs" description={<PeriodNote />} actions={<ExportButton dimension="courier" />} />
      <Callout icon="info">
        Un taux de retour élevé ne suffit pas à mettre en cause un livreur : ses secteurs, ses vendeurs et ses catégories de colis peuvent l'expliquer. Utilisez « Analyser » pour le vérifier.
      </Callout>
      <Panel flush>
        <PerformanceTable
          caption="Performance des livreurs"
          labelHeader="Livreur"
          rows={data?.rows}
          loading={loading}
          error={error}
          onRetry={reload}
          showAgency
          initialSort={{ key: "return", order: "desc" }}
          renderLabel={(r) => (
            <>
              {r.label}
              <span className="cell-sub" style={{ display: "block", fontWeight: 400 }}>{vehicles.get(Number(r.id)) ?? ""}</span>
            </>
          )}
          actions={(r) => <Link to={`/analyse-retours?courier=${r.id}`}>Analyser</Link>}
        />
      </Panel>
    </>
  );
}

export function SellersPage() {
  const user = useUser();
  const { query } = useFilters();
  const [sellerParam, setSellerParam] = useSearchParam("seller");
  const [search, setSearch] = useState("");
  const { data, error, loading, reload } = useApi<Performance>("/analytics/performance", { ...query, dimension: "seller" });
  const rows = useMemo(() => {
    if (!data) return undefined;
    if (sellerParam) return data.rows.filter((r) => String(r.id) === sellerParam);
    const q = search.trim().toLowerCase();
    return q ? data.rows.filter((r) => r.label.toLowerCase().includes(q)) : data.rows;
  }, [data, sellerParam, search]);
  const worstMargins = useMemo(
    () =>
      (data?.rows ?? [])
        .filter((r) => r.margin !== null && r.margin !== undefined && r.volume >= 20)
        .sort((a, b) => (a.margin ?? 0) - (b.margin ?? 0))
        .slice(0, 6),
    [data],
  );
  return (
    <>
      <PageHeader title="Vendeurs" description={<PeriodNote />} actions={<ExportButton dimension="seller" />} />
      {user.can_see_finance ? (
        <div className="grid-3-1">
          <Panel title="Comment lire la rentabilité" description="Un retour coûte autant de manutention qu'une livraison, mais ne rapporte que les frais de retour.">
            <ul className="small" style={{ margin: 0, paddingLeft: 18, display: "grid", gap: 6 }}>
              <li>Chiffre d'affaires : frais de livraison des colis livrés + frais de retour des colis retournés.</li>
              <li>Coût alloué : colis traités (livrés + retours) × coût moyen de traitement d'un colis dans l'agence sur la période.</li>
              <li>Résultat = chiffre d'affaires − coût alloué ; marge = résultat ÷ chiffre d'affaires.</li>
            </ul>
          </Panel>
          <Panel title="Marges les plus faibles" description="Vendeurs avec au moins 20 colis.">
            {worstMargins.length ? (
              <ul className="contributors">
                {worstMargins.map((r) => (
                  <li key={String(r.id)}>
                    <Link to={`/vendeurs?seller=${r.id}`}>{r.label}</Link>
                    <span className="num">{`marge ${fmtPct(r.margin)} · retours ${fmtPct(r.return_rate)}`}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyState title="Pas assez de données" icon="seller" />
            )}
          </Panel>
        </div>
      ) : null}
      <Panel flush>
        <div className="filters">
          {sellerParam ? (
            <div className="row">
              <span className="small">Filtré sur un vendeur signalé par une alerte.</span>
              <Button size="sm" onClick={() => setSellerParam(null)}>Voir tous les vendeurs</Button>
            </div>
          ) : (
            <Field label="Rechercher un vendeur" className="wide">
              {(p) => <input {...p} className="input input-compact" type="search" value={search} onChange={(e) => setSearch(e.target.value)} />}
            </Field>
          )}
        </div>
        <PerformanceTable
          caption="Performance et rentabilité des vendeurs"
          labelHeader="Vendeur"
          rows={rows}
          loading={loading}
          error={error}
          onRetry={reload}
          finance={user.can_see_finance}
          compact={user.can_see_finance}
          initialSort={{ key: user.can_see_finance ? "margin" : "return", order: user.can_see_finance ? "asc" : "desc" }}
        />
      </Panel>
    </>
  );
}

export function AgenciesPage() {
  const user = useUser();
  const reference = useReference();
  const { query } = useFilters();
  const [tab, setTab] = useState<"agencies" | "sectors">(user.role === "ADMIN" ? "agencies" : "sectors");
  const dimension = tab === "agencies" ? "agency" : "sector";
  const { data, error, loading, reload } = useApi<Performance>("/analytics/performance", { ...query, dimension });
  const sectorsByAgency = useMemo(
    () => reference.agencies.map((a) => ({ agency: a, sectors: reference.sectors.filter((s) => s.agency_id === a.id) })).filter((g) => g.sectors.length),
    [reference],
  );
  return (
    <>
      <PageHeader title="Agences et secteurs" description={<PeriodNote />} actions={<ExportButton dimension={dimension} />} />
      <Panel flush>
        <Tabs
          label="Niveau d'analyse"
          tabs={[
            { id: "agencies", label: "Agences" },
            { id: "sectors", label: "Secteurs" },
          ]}
          value={tab}
          onChange={setTab}
        />
        <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
          <PerformanceTable
            caption={tab === "agencies" ? "Performance des agences" : "Performance des secteurs"}
            labelHeader={tab === "agencies" ? "Agence" : "Secteur"}
            rows={data?.rows}
            loading={loading}
            error={error}
            onRetry={reload}
            showAgency={tab === "sectors"}
            finance={tab === "agencies" && user.can_see_finance}
            compact={tab === "agencies" && user.can_see_finance}
            initialSort={{ key: "return", order: "desc" }}
          />
        </div>
      </Panel>
      <Panel title="Découpage du réseau" description="Secteurs de livraison rattachés à chaque agence.">
        <div className="sector-list">
          {sectorsByAgency.map(({ agency, sectors }) => (
            <div key={agency.id}>
              <h3>{`${agency.name} (${agency.city})`}</h3>
              <p className="small muted">{sectors.map((s) => s.name).join(", ")}</p>
            </div>
          ))}
        </div>
      </Panel>
    </>
  );
}

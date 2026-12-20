// Is a courier's high return rate down to the courier, or to the parcels he is given?
// Observed returns are compared with the returns expected from the same districts and sellers
// handled by the other couriers of the agency (indirect standardisation). Association, not cause.
import { useMemo, useState } from "react";

import { useFilters, useReference } from "../app/data";
import { useSearchParam } from "../app/router";
import { SegmentDots } from "../components/charts/SegmentDots";
import { PerformanceTable } from "../components/PerformanceTable";
import { Icon, type IconName } from "../components/Icon";
import { Callout, EmptyState, ErrorState, Field, PageHeader, Panel, SkeletonLines, Tabs } from "../components/ui";
import { useApi } from "../lib/api";
import { fmtDecimal, fmtInt, fmtPct } from "../lib/format";
import type { Attribution, Performance } from "../lib/types";

const VERDICT_STYLE: Record<Attribution["verdict"]["severity"], { tone: string; icon: IconName }> = {
  critical: { tone: "tone-crit", icon: "critical" },
  warning: { tone: "tone-warn", icon: "alert" },
  good: { tone: "tone-good", icon: "good" },
  neutral: { tone: "tone-neutral", icon: "neutral" },
};

function ratio(value: number): string {
  return value.toFixed(2).replace(".", ",");
}

function pValue(p: number): string {
  return p < 0.001 ? "p < 0,001" : `p = ${p.toFixed(3).replace(".", ",")}`;
}

function CompareRows({ data }: { data: Attribution }) {
  const rows = [
    {
      label: "Taux observé",
      value: data.return_rate,
      cls: "compare-bar",
      detail: data.return_rate_ci ? `IC 95 % : ${fmtPct(data.return_rate_ci[0])} – ${fmtPct(data.return_rate_ci[1])}` : null,
    },
    {
      label: "Attendu vu ses colis",
      value: data.adjusted?.expected_rate ?? null,
      cls: "compare-bar expected",
      detail: "mêmes secteurs et vendeurs, autres livreurs",
    },
    { label: "Autres livreurs de l'agence", value: data.fleet.return_rate, cls: "compare-bar fleet", detail: `${fmtInt(data.fleet.finalized)} colis finalisés` },
  ];
  const max = Math.max(0.01, ...rows.map((r) => r.value ?? 0));
  return (
    <div className="compare" role="table" aria-label="Taux de retour comparés">
      {rows.map((r) => (
        <div key={r.label} role="row" style={{ display: "contents" }}>
          <span role="rowheader" className="small">
            {r.label}
            {r.detail ? <span className="tiny" style={{ display: "block" }}>{r.detail}</span> : null}
          </span>
          <span role="cell" aria-hidden="true">
            <span className={r.cls} style={{ display: "block", width: `${((r.value ?? 0) / max) * 100}%` }} />
          </span>
          <span role="cell" className="num"><strong>{fmtPct(r.value)}</strong></span>
        </div>
      ))}
    </div>
  );
}

function Result({ data }: { data: Attribution }) {
  const [dimension, setDimension] = useState<"sector" | "seller" | "category">("sector");
  const style = VERDICT_STYLE[data.verdict.severity];
  const current = data.dimensions.find((d) => d.dimension === dimension) ?? data.dimensions[0];
  const name = data.courier_name ?? "Ce livreur";
  const adj = data.adjusted;

  return (
    <>
      <section className={`verdict ${style.tone}`} aria-labelledby="verdict-title">
        <span className={`alert-icon ${style.tone}`} style={{ width: 40, height: 40 }}>
          <Icon name={style.icon} size={22} />
        </span>
        <div className="stack" style={{ gap: 6 }}>
          <h2 id="verdict-title">{data.verdict.title}</h2>
          <p>{data.verdict.text}</p>
        </div>
      </section>

      <div className="grid-2">
        <Panel title="Observé, attendu et référence" description={`${fmtInt(data.finalized)} colis finalisés (livrés ou retournés) de ${name} sur la période.`}>
          <div className="stack">
            <CompareRows data={data} />
            <dl className="kv">
              <dt>Retours observés</dt>
              <dd>{fmtInt(data.returns)}</dd>
              {adj ? (
                <>
                  <dt>Retours attendus</dt>
                  <dd>{fmtDecimal(adj.expected_returns)}</dd>
                  <dt>Excédent</dt>
                  <dd>{`${adj.excess_returns >= 0 ? "+" : "−"}${fmtDecimal(Math.abs(adj.excess_returns))} retours`}</dd>
                  <dt>Ratio observé / attendu</dt>
                  <dd>{adj.srr === null ? "—" : `${ratio(adj.srr)}${adj.srr_ci ? ` (IC 95 % : ${ratio(adj.srr_ci[0])} – ${ratio(adj.srr_ci[1])})` : ""}`}</dd>
                  <dt>Test de l'excédent</dt>
                  <dd>{`z = ${fmtDecimal(adj.z)}, ${pValue(adj.p_value)}`}</dd>
                  {adj.explained_share !== null ? (
                    <>
                      <dt>Écart expliqué par le portefeuille</dt>
                      <dd>{fmtPct(adj.explained_share)}</dd>
                    </>
                  ) : null}
                </>
              ) : null}
              {data.raw_test ? (
                <>
                  <dt>Écart brut avec la référence</dt>
                  <dd>{`${data.raw_test.difference >= 0 ? "+" : "−"}${fmtDecimal(Math.abs(data.raw_test.difference) * 100)} pt, ${pValue(data.raw_test.p_value)}`}</dd>
                </>
              ) : null}
            </dl>
          </div>
        </Panel>
        <Panel title="Où se concentre l'excédent" description="Segments où le livreur fait plus de retours que les autres livreurs sur les mêmes colis.">
          {data.contributors.length ? (
            <ul className="contributors">
              {data.contributors.slice(0, 6).map((c) => (
                <li key={`${c.dimension}-${c.key}`}>
                  <span>
                    <span className="tiny" style={{ display: "block" }}>{c.dimension_title}</span>
                    {c.label}
                  </span>
                  <span className="num">
                    <strong>{`+${fmtDecimal(c.excess_returns)} retours`}</strong>
                    <span className="tiny" style={{ display: "block" }}>{`${fmtPct(c.return_rate)} contre ${fmtPct(c.benchmark_rate)} (${fmtInt(c.parcels)} colis)`}</span>
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState title="Aucun segment ne ressort" icon="good">Les retours du livreur ne dépassent les autres livreurs sur aucun segment notable.</EmptyState>
          )}
        </Panel>
      </div>

      {current ? (
        <Panel title="Comparaison segment par segment" flush>
          <Tabs
            label="Dimension"
            tabs={data.dimensions.map((d) => ({ id: d.dimension, label: d.title }))}
            value={current.dimension}
            onChange={setDimension}
          />
          <div role="tabpanel" id={`panel-${current.dimension}`} aria-labelledby={`tab-${current.dimension}`} className="panel-body stack">
            <p className="small muted">{current.test.note}</p>
            {current.segments.length ? (
              <SegmentDots segments={current.segments} title={current.title} courierName={name} />
            ) : (
              <EmptyState title="Pas de segment exploitable" icon="neutral" />
            )}
          </div>
        </Panel>
      ) : null}

      <Panel title="Méthode et limites">
        <div className="prose small">
          <p>
            {`Pour chaque colis finalisé du livreur, on retient le taux de retour des autres livreurs de l'agence sur le même secteur et le même vendeur. Si ce groupe compte moins de ${data.method.min_benchmark} colis, on élargit au secteur, puis au vendeur, puis à l'agence entière. La somme donne le nombre de retours attendu : c'est ce que ferait un livreur « moyen » avec exactement le même portefeuille.`}
          </p>
          <p>
            {`L'excédent (observé − attendu) est testé au seuil de ${fmtInt(data.method.alpha * 100)} % en tenant compte de l'incertitude de la référence. Sous ${data.method.min_finalized} colis finalisés, aucune conclusion n'est tirée. Les colis encore en cours sont exclus.`}
          </p>
          <Callout icon="info" title="Corrélation, pas causalité">{data.caveat}</Callout>
        </div>
      </Panel>
    </>
  );
}

export function ReturnAnalysisPage() {
  const reference = useReference();
  const { query, agencyId } = useFilters();
  const [courierParam, setCourierParam] = useSearchParam("courier");
  const courierId = courierParam && /^\d+$/.test(courierParam) ? Number(courierParam) : null;
  const couriers = useMemo(
    () => reference.couriers.filter((c) => agencyId === null || c.agency_id === agencyId).sort((a, b) => a.display_name.localeCompare(b.display_name, "fr")),
    [reference.couriers, agencyId],
  );
  const attribution = useApi<Attribution>(courierId ? "/analytics/return-attribution" : null, { from: query.from, to: query.to, courier_id: courierId });
  const ranking = useApi<Performance>(courierId ? null : "/analytics/performance", { ...query, dimension: "courier" });

  return (
    <>
      <PageHeader
        title="Analyse des retours"
        description="Un livreur a beaucoup de retours : est-ce lui, ou les secteurs, vendeurs et produits qu'on lui confie ? Comparaison avec les autres livreurs, à portefeuille identique."
        actions={
          <Field label="Livreur">
            {(p) => (
              <select {...p} className="select select-compact" style={{ minWidth: 220 }} value={courierId ?? ""} onChange={(e) => setCourierParam(e.target.value || null)}>
                <option value="">Choisir un livreur…</option>
                {couriers.map((c) => (
                  <option key={c.id} value={c.id}>{`${c.display_name} — ${c.agency_name}`}</option>
                ))}
              </select>
            )}
          </Field>
        }
      />
      {courierId === null ? (
        <Panel title="Taux de retour par livreur" description="Choisissez un livreur dans la liste ou cliquez sur « Analyser »." flush>
          <PerformanceTable
            caption="Taux de retour par livreur"
            labelHeader="Livreur"
            rows={ranking.data?.rows}
            loading={ranking.loading}
            error={ranking.error}
            onRetry={ranking.reload}
            showAgency
            initialSort={{ key: "return", order: "desc" }}
            actions={(r) => (
              <button type="button" className="link-btn" onClick={() => setCourierParam(String(r.id))}>
                Analyser
              </button>
            )}
          />
        </Panel>
      ) : attribution.error ? (
        <ErrorState error={attribution.error} onRetry={attribution.reload} />
      ) : !attribution.data || attribution.loading ? (
        <Panel><SkeletonLines lines={8} /></Panel>
      ) : (
        <Result data={attribution.data} />
      )}
    </>
  );
}

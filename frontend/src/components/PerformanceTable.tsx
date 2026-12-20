// Shared performance table (couriers, sellers, agencies, districts): same KPI definitions everywhere.
import type { ReactNode } from "react";

import { fmtHours, fmtInt, fmtMad, fmtPct } from "../lib/format";
import type { PerformanceRow } from "../lib/types";
import { DataTable, useClientSort, type Column, type SortState } from "./DataTable";
import { RagChip } from "./ui";

interface Props {
  caption: string;
  rows: PerformanceRow[] | undefined;
  loading: boolean;
  error: unknown;
  onRetry: () => void;
  labelHeader: string;
  showAgency?: boolean;
  finance?: boolean;
  initialSort?: SortState;
  renderLabel?: (row: PerformanceRow) => ReactNode;
  /** Keep only volume, rates and money (drops open share, first attempt and delay). */
  compact?: boolean;
  actions?: (row: PerformanceRow) => ReactNode;
  empty?: ReactNode;
}

function rate(value: number | null, rag: PerformanceRow["delivery_rag"]) {
  return (
    <span className="rate-cell">
      <span>{fmtPct(value)}</span>
      <span className="rate-chip"><RagChip rag={rag} /></span>
    </span>
  );
}

export function PerformanceTable({ caption, rows, loading, error, onRetry, labelHeader, showAgency, finance, initialSort, renderLabel, compact, actions, empty }: Props) {
  const columns: Column<PerformanceRow>[] = [
    {
      key: "label",
      header: labelHeader,
      sortValue: (r) => r.label.toLowerCase(),
      render: (r) => (
        <>
          <div className="cell-title">{renderLabel ? renderLabel(r) : r.label}</div>
          {showAgency && r.agency_name ? <div className="cell-sub">{r.agency_name}</div> : null}
        </>
      ),
    },
    { key: "volume", header: "Colis", numeric: true, sortValue: (r) => r.volume, render: (r) => fmtInt(r.volume) },
    { key: "delivery", header: "Livraison", numeric: true, sortValue: (r) => r.delivery_rate, render: (r) => rate(r.delivery_rate, r.delivery_rag) },
    { key: "return", header: "Retour", numeric: true, sortValue: (r) => r.return_rate, render: (r) => rate(r.return_rate, r.return_rag) },
  ];
  if (!compact) {
    columns.push(
      { key: "open", header: "En cours", numeric: true, sortValue: (r) => r.open_rate, render: (r) => fmtPct(r.open_rate) },
      { key: "first", header: "1er passage", numeric: true, sortValue: (r) => r.first_attempt_rate, render: (r) => fmtPct(r.first_attempt_rate) },
      { key: "delay", header: "Délai moyen", numeric: true, sortValue: (r) => r.avg_delivery_hours, render: (r) => fmtHours(r.avg_delivery_hours) },
    );
  }
  if (finance) {
    columns.push(
      { key: "revenue", header: "Chiffre d'affaires", numeric: true, sortValue: (r) => r.revenue_cents, render: (r) => fmtMad(r.revenue_cents) },
      { key: "cost", header: "Coût alloué", numeric: true, sortValue: (r) => r.cost_cents, render: (r) => fmtMad(r.cost_cents) },
      { key: "profit", header: "Résultat", numeric: true, sortValue: (r) => r.profit_cents, render: (r) => <span className={(r.profit_cents ?? 0) < 0 ? "neg" : undefined}>{fmtMad(r.profit_cents)}</span> },
      { key: "margin", header: "Marge", numeric: true, sortValue: (r) => r.margin, render: (r) => fmtPct(r.margin) },
    );
  }
  if (actions) columns.push({ key: "actions", header: "Actions", render: actions });
  const { sorted, sort, setSort } = useClientSort(rows, columns, initialSort ?? { key: "volume", order: "desc" });
  return (
    <DataTable
      caption={caption}
      columns={columns}
      rows={sorted}
      rowKey={(r) => String(r.id)}
      loading={loading}
      error={error}
      onRetry={onRetry}
      sort={sort}
      onSort={setSort}
      empty={empty}
    />
  );
}

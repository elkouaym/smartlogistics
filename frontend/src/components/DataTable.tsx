// Accessible data table: sortable headers (aria-sort), keyboard-activable rows, loading/empty/error states.
import { useMemo, useState, type KeyboardEvent, type ReactNode } from "react";

import { Icon } from "./Icon";
import { EmptyState, ErrorState, cx } from "./ui";

export interface Column<T> {
  key: string;
  header: string;
  render: (row: T) => ReactNode;
  sortValue?: (row: T) => number | string | null | undefined;
  sortKey?: string;
  numeric?: boolean;
  hideBelow?: number;
}

export interface SortState {
  key: string;
  order: "asc" | "desc";
}

interface DataTableProps<T> {
  caption: string;
  columns: Column<T>[];
  rows: T[] | undefined;
  rowKey: (row: T) => string | number;
  loading?: boolean;
  error?: unknown;
  onRetry?: () => void;
  empty?: ReactNode;
  sort?: SortState;
  onSort?: (sort: SortState) => void;
  onRowClick?: (row: T) => void;
  rowLabel?: (row: T) => string;
}

export function DataTable<T>({ caption, columns, rows, rowKey, loading, error, onRetry, empty, sort, onSort, onRowClick, rowLabel }: DataTableProps<T>) {
  if (error) return <ErrorState error={error} onRetry={onRetry} />;
  const showSkeleton = loading && !rows;
  const onKey = (event: KeyboardEvent<HTMLTableRowElement>, row: T) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      onRowClick?.(row);
    }
  };
  return (
    <div className="table-wrap" aria-busy={loading || undefined}>
      <table className="table">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr>
            {columns.map((column) => {
              const key = column.sortKey ?? column.key;
              const sortable = Boolean(onSort && (column.sortKey || column.sortValue));
              const active = sort?.key === key;
              const ariaSort = active ? (sort?.order === "asc" ? "ascending" : "descending") : sortable ? "none" : undefined;
              return (
                <th key={column.key} scope="col" className={cx(column.numeric && "num")} aria-sort={ariaSort}>
                  {sortable ? (
                    <button
                      type="button"
                      className="sort-btn"
                      onClick={() => onSort?.({ key, order: active && sort?.order === "desc" ? "asc" : "desc" })}
                    >
                      {column.header}
                      <Icon name={active ? (sort?.order === "asc" ? "sortAsc" : "sortDesc") : "sortNone"} size={14} />
                    </button>
                  ) : (
                    column.header
                  )}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {showSkeleton
            ? Array.from({ length: 6 }, (_, i) => (
                <tr key={`s${i}`}>
                  {columns.map((column) => (
                    <td key={column.key}>
                      <span className="skeleton" />
                    </td>
                  ))}
                </tr>
              ))
            : rows?.map((row) => (
                <tr
                  key={rowKey(row)}
                  className={cx(onRowClick && "clickable")}
                  tabIndex={onRowClick ? 0 : undefined}
                  aria-label={onRowClick && rowLabel ? rowLabel(row) : undefined}
                  onClick={onRowClick ? () => onRowClick(row) : undefined}
                  onKeyDown={onRowClick ? (event) => onKey(event, row) : undefined}
                >
                  {columns.map((column) => (
                    <td key={column.key} className={cx(column.numeric && "num")}>
                      {column.render(row)}
                    </td>
                  ))}
                </tr>
              ))}
        </tbody>
      </table>
      {!showSkeleton && rows && rows.length === 0 ? empty ?? <EmptyState title="Aucun résultat" icon="search">Modifiez les filtres pour élargir la recherche.</EmptyState> : null}
    </div>
  );
}

/** Client-side sorting for tables whose rows are all loaded (performance tables). */
export function useClientSort<T>(rows: T[] | undefined, columns: Column<T>[], initial: SortState): { sorted: T[] | undefined; sort: SortState; setSort: (s: SortState) => void } {
  const [sort, setSort] = useState<SortState>(initial);
  const sorted = useMemo(() => {
    if (!rows) return rows;
    const column = columns.find((c) => (c.sortKey ?? c.key) === sort.key);
    if (!column?.sortValue) return rows;
    const value = column.sortValue;
    const direction = sort.order === "asc" ? 1 : -1;
    return [...rows].sort((a, b) => {
      const va = value(a);
      const vb = value(b);
      if (va === vb) return 0;
      if (va === null || va === undefined) return 1;
      if (vb === null || vb === undefined) return -1;
      return (va < vb ? -1 : 1) * direction;
    });
  }, [rows, columns, sort]);
  return { sorted, sort, setSort };
}

// Shared chart helpers: container width, linear scales, nice ticks, frame with legend and table view.
import { useEffect, useRef, useState, type ReactNode, type RefObject } from "react";

export function useWidth<T extends HTMLElement>(fallback = 640): [RefObject<T | null>, number] {
  const ref = useRef<T>(null);
  const [width, setWidth] = useState(fallback);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    setWidth(el.clientWidth || fallback);
    const observer = new ResizeObserver((entries) => {
      const w = entries[0]?.contentRect.width;
      if (w) setWidth(Math.round(w));
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, [fallback]);
  return [ref, width];
}

export function linear(domain: [number, number], range: [number, number]): (v: number) => number {
  const [d0, d1] = domain;
  const [r0, r1] = range;
  const span = d1 - d0 || 1;
  return (v: number) => r0 + ((v - d0) / span) * (r1 - r0);
}

export function niceTicks(max: number, count = 4): number[] {
  if (max <= 0) return [0];
  const raw = max / count;
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((s) => s >= raw) ?? raw;
  const ticks: number[] = [];
  for (let v = 0; v <= max + step * 0.001; v += step) ticks.push(Number(v.toFixed(10)));
  if ((ticks[ticks.length - 1] ?? 0) < max) ticks.push((ticks[ticks.length - 1] ?? 0) + step);
  return ticks;
}

/** Rectangle with rounded top corners (the data end of a bar anchored on the baseline). */
export function topRounded(x: number, y: number, w: number, h: number, r = 4): string {
  const radius = Math.max(0, Math.min(r, w / 2, h));
  return `M${x},${y + h}V${y + radius}Q${x},${y} ${x + radius},${y}H${x + w - radius}Q${x + w},${y} ${x + w},${y + radius}V${y + h}Z`;
}

export interface LegendItem {
  label: string;
  className: string;
  kind?: "swatch" | "line" | "dash";
}

export function Legend({ items }: { items: LegendItem[] }) {
  return (
    <div className="chart-legend">
      {items.map((item) => (
        <span key={item.label} className="legend-key">
          {item.kind === "dash" ? (
            <span className="legend-dash" aria-hidden="true" />
          ) : (
            <svg width={item.kind === "line" ? 16 : 10} height={10} aria-hidden="true">
              {item.kind === "line" ? (
                <line x1={0} x2={16} y1={5} y2={5} className={item.className} />
              ) : (
                <rect width={10} height={10} rx={2} className={item.className} />
              )}
            </svg>
          )}
          {item.label}
        </span>
      ))}
    </div>
  );
}

export interface TableView {
  caption: string;
  headers: string[];
  rows: (string | number)[][];
}

/** Every chart can switch to an equivalent table (accessibility and exact values). */
export function ChartFrame({ legend, table, children, summary }: { legend?: LegendItem[]; table: TableView; children: ReactNode; summary: string }) {
  const [asTable, setAsTable] = useState(false);
  return (
    <div className="stack" style={{ gap: 12 }}>
      <div className="spread">
        {legend ? <Legend items={legend} /> : <span />}
        <button type="button" className="chart-toggle" onClick={() => setAsTable((v) => !v)} aria-pressed={asTable}>
          {asTable ? "Afficher le graphique" : "Afficher le tableau"}
        </button>
      </div>
      {asTable ? (
        <div className="table-wrap">
          <table className="table">
            <caption className="sr-only">{table.caption}</caption>
            <thead>
              <tr>
                {table.headers.map((h, i) => (
                  <th key={h} scope="col" className={i > 0 ? "num" : undefined}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {table.rows.map((row, r) => (
                <tr key={r}>
                  {row.map((cell, c) => (
                    <td key={c} className={c > 0 ? "num" : undefined}>{cell}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div role="img" aria-label={summary}>
          {children}
        </div>
      )}
    </div>
  );
}

export function Tooltip({ x, y, width, children }: { x: number; y: number; width: number; children: ReactNode }) {
  const left = Math.min(Math.max(8, x + 12), Math.max(8, width - 190));
  return (
    <div className="tooltip" style={{ left, top: Math.max(0, y - 10) }}>
      {children}
    </div>
  );
}

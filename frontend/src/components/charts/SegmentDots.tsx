// Dot plot for return attribution: per segment, the courier's return rate (with its 95 % interval)
// against the rate of the other couriers on the same segment. Rows sorted by excess returns.
import { useState } from "react";

import { fmtDecimal, fmtInt, fmtPct } from "../../lib/format";
import type { Segment } from "../../lib/types";
import { ChartFrame, Tooltip, linear, niceTicks, useWidth } from "./core";

const ROW = 34;
const M = { top: 28, right: 72, bottom: 8 };

export function SegmentDots({ segments, title, courierName }: { segments: Segment[]; title: string; courierName: string }) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const rows = segments.filter((s) => s.parcels >= 5).slice(0, 12);
  const labelW = Math.min(190, Math.max(110, width * 0.3));
  const innerW = Math.max(40, width - labelW - M.right);
  const highest = Math.min(1, Math.max(0.3, ...rows.map((s) => Math.max(s.ci_high ?? s.return_rate, s.benchmark_rate))));
  const ticks = niceTicks(highest * 100, 4).map((t) => t / 100);
  const max = Math.min(1, ticks[ticks.length - 1] ?? 1);
  const x = linear([0, max], [0, innerW]);
  const height = M.top + rows.length * ROW + M.bottom;
  const hovered = hover !== null ? rows[hover] : undefined;

  return (
    <ChartFrame
      legend={[
        { label: courierName, className: "dot-courier" },
        { label: "Autres livreurs, même segment", className: "dot-bench" },
      ]}
      summary={`${title} : taux de retour de ${courierName} comparé aux autres livreurs pour ${rows.length} segments.`}
      table={{
        caption: `${title} — comparaison par segment`,
        headers: [title, "Colis", "Retours", "Taux du livreur", "Taux des autres", "Retours attendus", "Excédent"],
        rows: rows.map((s) => [s.label, fmtInt(s.parcels), fmtInt(s.returns), fmtPct(s.return_rate), fmtPct(s.benchmark_rate), fmtDecimal(s.expected_returns), fmtDecimal(s.excess_returns)]),
      }}
    >
      <div className="chart" ref={ref}>
        <svg width={width} height={height}>
          <g transform={`translate(${labelW},${M.top})`}>
            {ticks.map((t) => (
              <g key={t} className="tick" transform={`translate(${x(t)},0)`}>
                <line y1={-6} y2={rows.length * ROW} className="gridline" />
                <text y={-10} textAnchor={t === 0 ? "start" : t >= max ? "end" : "middle"}>{`${Math.round(t * 100)} %`}</text>
              </g>
            ))}
            {rows.map((s, i) => {
              const cy = i * ROW + ROW / 2;
              return (
                <g key={String(s.key)} onPointerEnter={() => setHover(i)} onPointerLeave={() => setHover(null)}>
                  <rect x={-labelW} y={i * ROW} width={labelW + innerW + M.right} height={ROW} className={hover === i ? "hover-band" : undefined} fill={hover === i ? undefined : "transparent"} />
                  <text className="row-label" x={-12} y={cy} dy="0.32em" textAnchor="end">
                    {s.label.length > 24 ? `${s.label.slice(0, 23)}…` : s.label}
                  </text>
                  <line className="link-line" x1={x(s.benchmark_rate)} x2={x(s.return_rate)} y1={cy} y2={cy} />
                  {s.ci_low !== null && s.ci_high !== null ? (
                    <line className="ci-line" x1={x(s.ci_low)} x2={x(s.ci_high)} y1={cy} y2={cy} />
                  ) : null}
                  <circle className="dot-bench" cx={x(s.benchmark_rate)} cy={cy} r={5} />
                  <circle className="dot-courier" cx={x(s.return_rate)} cy={cy} r={6} />
                  <text className="row-value" x={innerW + 10} y={cy} dy="0.32em">
                    {`${s.excess_returns >= 0 ? "+" : "−"}${fmtDecimal(Math.abs(s.excess_returns))}`}
                  </text>
                </g>
              );
            })}
            <text className="ref-label" x={innerW + M.right - 4} y={-10} textAnchor="end">excédent</text>
          </g>
        </svg>
        {hovered && hover !== null ? (
          <Tooltip x={labelW + x(hovered.return_rate)} y={M.top + hover * ROW + ROW} width={width}>
            <div className="tooltip-title">{hovered.label}</div>
            <div className="tooltip-row"><span>{courierName}</span><span>{fmtPct(hovered.return_rate)} ({fmtInt(hovered.returns)}/{fmtInt(hovered.parcels)})</span></div>
            <div className="tooltip-row"><span>Intervalle 95 %</span><span>{fmtPct(hovered.ci_low)} – {fmtPct(hovered.ci_high)}</span></div>
            <div className="tooltip-row"><span>Autres livreurs</span><span>{fmtPct(hovered.benchmark_rate)}{hovered.benchmark_reliable ? "" : " *"}</span></div>
            <div className="tooltip-row"><span>Retours attendus</span><span>{fmtDecimal(hovered.expected_returns)}</span></div>
            {!hovered.benchmark_reliable ? <div className="tiny">* référence trop petite : taux de la flotte utilisé</div> : null}
          </Tooltip>
        ) : null}
      </div>
    </ChartFrame>
  );
}

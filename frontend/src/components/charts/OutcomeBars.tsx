// Stacked bars per day (or month): delivered, returns, still open. Hover a column for exact values.
import { useState, type PointerEvent } from "react";

import { fmtDayLong, fmtDayShort, fmtInt, fmtMonth, fmtPct } from "../../lib/format";
import type { TimePoint } from "../../lib/types";
import { ChartFrame, Tooltip, linear, niceTicks, topRounded, useWidth } from "./core";

const HEIGHT = 240;
const M = { top: 12, right: 8, bottom: 28, left: 44 };

export function OutcomeBars({ points, granularity }: { points: TimePoint[]; granularity: "day" | "month" }) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const label = granularity === "day" ? fmtDayShort : fmtMonth;
  const innerW = Math.max(10, width - M.left - M.right);
  const innerH = HEIGHT - M.top - M.bottom;
  const max = Math.max(1, ...points.map((p) => p.volume));
  const ticks = niceTicks(max, 4);
  const top = ticks[ticks.length - 1] ?? max;
  const y = linear([0, top], [innerH, 0]);
  const band = innerW / Math.max(1, points.length);
  const barW = Math.max(2, Math.min(28, band * 0.72));
  const labelEvery = Math.max(1, Math.ceil(points.length / Math.max(2, Math.floor(innerW / 70))));

  const onMove = (event: PointerEvent<SVGRectElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    const index = Math.floor(((event.clientX - box.left) / box.width) * points.length);
    setHover(Math.max(0, Math.min(points.length - 1, index)));
  };

  const totals = points.reduce((acc, p) => ({ v: acc.v + p.volume, d: acc.d + p.delivered, r: acc.r + p.returns }), { v: 0, d: 0, r: 0 });
  const hovered = hover !== null ? points[hover] : undefined;

  return (
    <ChartFrame
      legend={[
        { label: "Livrés", className: "s-delivered" },
        { label: "Retours", className: "s-return" },
        { label: "En cours", className: "s-open" },
      ]}
      summary={`Colis pris en charge par ${granularity === "day" ? "jour" : "mois"} : ${fmtInt(totals.v)} au total, dont ${fmtInt(totals.d)} livrés et ${fmtInt(totals.r)} retours.`}
      table={{
        caption: "Colis par période",
        headers: [granularity === "day" ? "Jour" : "Mois", "Pris en charge", "Livrés", "Retours", "En cours", "Taux de retour"],
        rows: points.map((p) => [label(p.date), fmtInt(p.volume), fmtInt(p.delivered), fmtInt(p.returns), fmtInt(p.open), fmtPct(p.return_rate)]),
      }}
    >
      <div className="chart" ref={ref}>
        <svg width={width} height={HEIGHT}>
          <g transform={`translate(${M.left},${M.top})`}>
            {ticks.map((t) => (
              <g key={t} className="tick" transform={`translate(0,${y(t)})`}>
                <line x1={0} x2={innerW} className={t === 0 ? "baseline" : "gridline"} />
                <text x={-8} dy="0.32em" textAnchor="end">{fmtInt(t)}</text>
              </g>
            ))}
            {hover !== null ? <rect className="hover-band" x={hover * band} y={0} width={band} height={innerH} /> : null}
            {points.map((p, i) => {
              const x = i * band + (band - barW) / 2;
              const segments = [
                { value: p.delivered, cls: "s-delivered" },
                { value: p.returns, cls: "s-return" },
                { value: p.open, cls: "s-open" },
              ].filter((s) => s.value > 0);
              let base = innerH;
              return (
                <g key={p.date}>
                  {segments.map((s, k) => {
                    const h = innerH - y(s.value);
                    const yTop = base - h;
                    const gap = k > 0 ? 2 : 0;
                    const shape =
                      k === segments.length - 1 ? (
                        <path key={s.cls} className={s.cls} d={topRounded(x, yTop, barW, Math.max(0, h - gap), 4)} />
                      ) : (
                        <rect key={s.cls} className={s.cls} x={x} y={yTop} width={barW} height={Math.max(0, h - gap)} />
                      );
                    base = yTop;
                    return shape;
                  })}
                  {i % labelEvery === 0 ? (
                    <text className="tick" x={i * band + band / 2} y={innerH + 18} textAnchor="middle">
                      {label(p.date)}
                    </text>
                  ) : null}
                </g>
              );
            })}
            <rect
              x={0}
              y={0}
              width={innerW}
              height={innerH}
              fill="transparent"
              onPointerMove={onMove}
              onPointerLeave={() => setHover(null)}
            />
          </g>
        </svg>
        {hovered && hover !== null ? (
          <Tooltip x={M.left + hover * band + band / 2} y={M.top} width={width}>
            <div className="tooltip-title">{granularity === "day" ? fmtDayLong(hovered.date) : fmtMonth(hovered.date)}</div>
            <div className="tooltip-row"><span>Pris en charge</span><span>{fmtInt(hovered.volume)}</span></div>
            <div className="tooltip-row"><span>Livrés</span><span>{fmtInt(hovered.delivered)}</span></div>
            <div className="tooltip-row"><span>Retours</span><span>{fmtInt(hovered.returns)} ({fmtPct(hovered.return_rate)})</span></div>
            <div className="tooltip-row"><span>En cours</span><span>{fmtInt(hovered.open)}</span></div>
          </Tooltip>
        ) : null}
      </div>
    </ChartFrame>
  );
}

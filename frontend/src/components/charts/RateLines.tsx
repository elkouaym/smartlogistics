// Delivery and return rates on one percentage axis, with the two thresholds that matter:
// the 75 % delivery target and the 20 % return red line. Recent days whose parcels are still
// open are shaded: their rates are not final yet.
import { useState, type PointerEvent } from "react";

import { fmtDayLong, fmtDayShort, fmtMonth, fmtPct } from "../../lib/format";
import type { Thresholds, TimePoint } from "../../lib/types";
import { ChartFrame, Tooltip, linear, useWidth } from "./core";

const HEIGHT = 220;
const M = { top: 14, right: 92, bottom: 28, left: 44 };
const UNSETTLED_OPEN_SHARE = 0.15;
// Above this share of open parcels a day's rates mean little: the line stops there.
const HIDDEN_OPEN_SHARE = 0.5;

export function RateLines({ points, granularity, thresholds }: { points: TimePoint[]; granularity: "day" | "month"; thresholds: Thresholds }) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const label = granularity === "day" ? fmtDayShort : fmtMonth;
  const innerW = Math.max(10, width - M.left - M.right);
  const innerH = HEIGHT - M.top - M.bottom;
  const x = linear([0, Math.max(1, points.length - 1)], [0, innerW]);
  const y = linear([0, 1], [innerH, 0]);
  const ticks = [0, 0.25, 0.5, 0.75, 1];
  const labelEvery = Math.max(1, Math.ceil(points.length / Math.max(2, Math.floor(innerW / 70))));

  const path = (key: "delivery_rate" | "return_rate") => {
    let d = "";
    let pen = false;
    points.forEach((p, i) => {
      const v = p[key];
      if (v === null || p.volume === 0 || p.open / p.volume > HIDDEN_OPEN_SHARE) {
        pen = false;
        return;
      }
      d += `${pen ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`;
      pen = true;
    });
    return d;
  };

  const firstUnsettled = points.findIndex((p) => p.volume > 0 && p.open / p.volume > UNSETTLED_OPEN_SHARE);
  const deliveryTarget = thresholds.delivery.green_above / 100;
  const returnRed = thresholds.return.red_above / 100;

  const onMove = (event: PointerEvent<SVGRectElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    const index = Math.round(((event.clientX - box.left) / box.width) * (points.length - 1));
    setHover(Math.max(0, Math.min(points.length - 1, index)));
  };
  const hovered = hover !== null ? points[hover] : undefined;

  return (
    <ChartFrame
      legend={[
        { label: "Taux de livraison", className: "l-delivered", kind: "line" },
        { label: "Taux de retour", className: "l-return", kind: "line" },
        { label: "Seuils", className: "ref-line", kind: "dash" },
      ]}
      summary={`Taux de livraison et de retour par ${granularity === "day" ? "jour" : "mois"}, avec l'objectif de livraison à ${thresholds.delivery.green_above} % et le seuil de retours à ${thresholds.return.red_above} %.`}
      table={{
        caption: "Taux par période",
        headers: [granularity === "day" ? "Jour" : "Mois", "Taux de livraison", "Taux de retour", "Part en cours"],
        rows: points.map((p) => [label(p.date), fmtPct(p.delivery_rate), fmtPct(p.return_rate), fmtPct(p.volume ? p.open / p.volume : null)]),
      }}
    >
      <div className="chart" ref={ref}>
        <svg width={width} height={HEIGHT}>
          <g transform={`translate(${M.left},${M.top})`}>
            {firstUnsettled >= 0 ? (
              <g>
                <rect className="unsettled" x={Math.max(0, x(firstUnsettled) - 4)} y={0} width={innerW - Math.max(0, x(firstUnsettled) - 4)} height={innerH} />
                <text className="ref-label" x={innerW - 4} y={innerH - 6} textAnchor="end">non finalisé</text>
              </g>
            ) : null}
            {ticks.map((t) => (
              <g key={t} className="tick" transform={`translate(0,${y(t)})`}>
                <line x1={0} x2={innerW} className={t === 0 ? "baseline" : "gridline"} />
                <text x={-8} dy="0.32em" textAnchor="end">{`${Math.round(t * 100)} %`}</text>
              </g>
            ))}
            <line className="ref-line" x1={0} x2={innerW} y1={y(deliveryTarget)} y2={y(deliveryTarget)} />
            <text className="ref-label" x={innerW + 8} y={y(deliveryTarget)} dy="0.32em">{`objectif ${thresholds.delivery.green_above} %`}</text>
            <line className="ref-line" x1={0} x2={innerW} y1={y(returnRed)} y2={y(returnRed)} />
            <text className="ref-label" x={innerW + 8} y={y(returnRed)} dy="0.32em">{`alerte ${thresholds.return.red_above} %`}</text>
            <path className="l-delivered" d={path("delivery_rate")} />
            <path className="l-return" d={path("return_rate")} />
            {points.map((p, i) =>
              i % labelEvery === 0 ? (
                <text key={p.date} className="tick" x={x(i)} y={innerH + 18} textAnchor="middle">
                  {label(p.date)}
                </text>
              ) : null,
            )}
            {hovered && hover !== null ? (
              <g>
                <line className="crosshair" x1={x(hover)} x2={x(hover)} y1={0} y2={innerH} />
                {hovered.delivery_rate !== null ? <circle className="m-delivered" cx={x(hover)} cy={y(hovered.delivery_rate)} r={4.5} /> : null}
                {hovered.return_rate !== null ? <circle className="m-return" cx={x(hover)} cy={y(hovered.return_rate)} r={4.5} /> : null}
              </g>
            ) : null}
            <rect x={-6} y={0} width={innerW + 12} height={innerH} fill="transparent" onPointerMove={onMove} onPointerLeave={() => setHover(null)} />
          </g>
        </svg>
        {hovered && hover !== null ? (
          <Tooltip x={M.left + x(hover)} y={M.top} width={width}>
            <div className="tooltip-title">{granularity === "day" ? fmtDayLong(hovered.date) : fmtMonth(hovered.date)}</div>
            <div className="tooltip-row"><span>Livraison</span><span>{fmtPct(hovered.delivery_rate)}</span></div>
            <div className="tooltip-row"><span>Retour</span><span>{fmtPct(hovered.return_rate)}</span></div>
            <div className="tooltip-row"><span>En cours</span><span>{fmtPct(hovered.volume ? hovered.open / hovered.volume : null)}</span></div>
          </Tooltip>
        ) : null}
      </div>
    </ChartFrame>
  );
}

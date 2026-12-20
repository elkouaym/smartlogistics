// Ranked horizontal bars (one series): label on the left, bar, value on the right.
import { ChartFrame, linear, useWidth } from "./core";

export interface BarItem {
  key: string;
  label: string;
  value: number;
  display: string;
}

const ROW = 30;

export function BarList({ items, caption, valueHeader }: { items: BarItem[]; caption: string; valueHeader: string }) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const longest = Math.max(4, ...items.map((i) => i.label.length));
  const labelW = Math.min(width * 0.45, Math.max(72, longest * 7.2 + 14));
  const valueW = 96;
  const innerW = Math.max(30, width - labelW - valueW);
  const max = Math.max(1, ...items.map((i) => i.value));
  const x = linear([0, max], [0, innerW]);
  return (
    <ChartFrame
      summary={`${caption} : ${items.map((i) => `${i.label} ${i.display}`).join(", ")}.`}
      table={{ caption, headers: ["Libellé", valueHeader], rows: items.map((i) => [i.label, i.display]) }}
    >
      <div className="chart" ref={ref}>
        <svg width={width} height={items.length * ROW}>
          {items.map((item, i) => (
            <g key={item.key} transform={`translate(0,${i * ROW})`}>
              <text className="row-label" x={labelW - 12} y={ROW / 2} dy="0.32em" textAnchor="end">{item.label}</text>
              <rect className="bar-track" x={labelW} y={ROW / 2 - 6} width={innerW} height={12} rx={3} />
              <rect className="s-brand" x={labelW} y={ROW / 2 - 6} width={Math.max(2, x(item.value))} height={12} rx={3} />
              <text className="row-value" x={labelW + innerW + 10} y={ROW / 2} dy="0.32em">{item.display}</text>
            </g>
          ))}
        </svg>
      </div>
    </ChartFrame>
  );
}

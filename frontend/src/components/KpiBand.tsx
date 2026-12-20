// The waybill: one ruled strip of key figures, heavy ink rule on top like a shipping label.
import type { CSSProperties, ReactNode } from "react";

import type { Trend } from "../lib/format";
import { Icon } from "./Icon";

export interface KpiItem {
  label: string;
  value: string;
  status?: ReactNode;
  delta?: { text: string; trend: Trend } | null;
  note?: string;
}

export function KpiBand({ items, label }: { items: KpiItem[]; label: string }) {
  return (
    <section className="waybill" aria-label={label} style={{ "--cells": items.length } as CSSProperties}>
      {items.map((item) => (
        <div key={item.label} className="waybill-cell">
          <span className="waybill-label">{item.label}</span>
          <span className="waybill-value">{item.value}</span>
          <span className="waybill-sub">
            {item.status}
            {item.delta ? (
              <span className={`delta delta-${item.delta.trend}`} title="Évolution par rapport à la période précédente">
                {item.delta.trend !== "flat" ? (
                  <Icon name={item.delta.text.startsWith("+") ? "arrowUp" : "arrowDown"} size={14} />
                ) : null}
                {item.delta.text}
              </span>
            ) : null}
            {item.note ? <span>{item.note}</span> : null}
          </span>
        </div>
      ))}
    </section>
  );
}

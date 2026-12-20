// Period presets for the global filter. Pure functions (unit-tested).
import { addDays, parseLocal } from "./format";

export type PresetId = "7d" | "30d" | "90d" | "mtd" | "custom";

export interface Range {
  preset: PresetId;
  from: string;
  to: string;
}

export const PRESETS: { id: Exclude<PresetId, "custom">; label: string }[] = [
  { id: "7d", label: "7 derniers jours" },
  { id: "30d", label: "30 derniers jours" },
  { id: "90d", label: "90 derniers jours" },
  { id: "mtd", label: "Mois en cours" },
];

/** Last day with data, never after today (demo data can stop before today). */
export function anchorDay(today: string, lastDataDay: string | null): string {
  if (!lastDataDay) return today;
  return lastDataDay < today ? lastDataDay : today;
}

export function presetRange(preset: Exclude<PresetId, "custom">, anchor: string): Range {
  switch (preset) {
    case "7d":
      return { preset, from: addDays(anchor, -6), to: anchor };
    case "30d":
      return { preset, from: addDays(anchor, -29), to: anchor };
    case "90d":
      return { preset, from: addDays(anchor, -89), to: anchor };
    case "mtd": {
      const d = parseLocal(anchor);
      const first = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-01`;
      return { preset, from: first, to: anchor };
    }
  }
}

export function validRange(from: string, to: string): string | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(from) || !/^\d{4}-\d{2}-\d{2}$/.test(to)) return "Dates incomplètes.";
  if (from > to) return "La date de début doit précéder la date de fin.";
  const days = Math.round((parseLocal(to).getTime() - parseLocal(from).getTime()) / 86_400_000) + 1;
  if (days > 366) return "La période est limitée à 366 jours.";
  return null;
}

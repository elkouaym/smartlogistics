// French formatting for numbers, money (centimes → dirhams), dates and deltas.

const integer = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 0 });
const decimal1 = new Intl.NumberFormat("fr-FR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const money = new Intl.NumberFormat("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const percent = new Intl.NumberFormat("fr-FR", { style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1 });

const MONTHS_SHORT = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];
const MONTHS_LONG = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"];

export const DASH = "—";

export function fmtInt(value: number | null | undefined): string {
  return value === null || value === undefined ? DASH : integer.format(value);
}

export function fmtDecimal(value: number | null | undefined): string {
  return value === null || value === undefined ? DASH : decimal1.format(value);
}

export function fmtPct(value: number | null | undefined): string {
  return value === null || value === undefined ? DASH : percent.format(value);
}

export function fmtMad(cents: number | null | undefined): string {
  return cents === null || cents === undefined ? DASH : `${money.format(cents / 100)} DH`;
}

export function fmtMadRound(cents: number | null | undefined): string {
  return cents === null || cents === undefined ? DASH : `${integer.format(Math.round(cents / 100))} DH`;
}

export function fmtHours(hours: number | null | undefined): string {
  return hours === null || hours === undefined ? DASH : `${decimal1.format(hours)} h`;
}

/** Parse 'YYYY-MM-DD' or 'YYYY-MM-DD HH:MM:SS' as local time (no timezone shift). */
export function parseLocal(value: string): Date {
  const [datePart = "", timePart = "00:00:00"] = value.split(/[ T]/);
  const [y = 1970, m = 1, d = 1] = datePart.split("-").map(Number);
  const [hh = 0, mm = 0, ss = 0] = timePart.split(":").map(Number);
  return new Date(y, m - 1, d, hh, mm, ss);
}

const pad = (n: number): string => String(n).padStart(2, "0");

export function fmtDate(value: string | null | undefined): string {
  if (!value) return DASH;
  const d = parseLocal(value);
  return `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()}`;
}

export function fmtDateTime(value: string | null | undefined): string {
  if (!value) return DASH;
  const d = parseLocal(value);
  return `${fmtDate(value)} à ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function fmtDayShort(value: string): string {
  const d = parseLocal(value);
  return `${d.getDate()} ${MONTHS_SHORT[d.getMonth()]}`;
}

export function fmtMonth(value: string): string {
  const [y = "", m = "1"] = value.split("-");
  return `${MONTHS_LONG[Number(m) - 1]} ${y}`;
}

export function fmtDayLong(value: string): string {
  const d = parseLocal(value);
  const weekday = ["dimanche", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi"][d.getDay()];
  return `${weekday} ${d.getDate()} ${MONTHS_LONG[d.getMonth()]} ${d.getFullYear()}`;
}

export function isoDate(d: Date): string {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

export function addDays(iso: string, days: number): string {
  const d = parseLocal(iso);
  d.setDate(d.getDate() + days);
  return isoDate(d);
}

export type Trend = "better" | "worse" | "flat";

/** Relative change and whether it is good news, given which direction is desirable. */
export function compare(
  current: number | null | undefined,
  previous: number | null | undefined,
  higherIsBetter: boolean,
  mode: "relative" | "points" = "relative",
): { text: string; trend: Trend } | null {
  if (current === null || current === undefined || previous === null || previous === undefined) return null;
  const diff = current - previous;
  if (mode === "points") {
    const pts = diff * 100;
    if (Math.abs(pts) < 0.05) return { text: "stable", trend: "flat" };
    const text = `${pts > 0 ? "+" : "−"}${decimal1.format(Math.abs(pts))} pt`;
    return { text, trend: (pts > 0) === higherIsBetter ? "better" : "worse" };
  }
  if (previous === 0) return null;
  const rel = diff / Math.abs(previous);
  if (Math.abs(rel) < 0.0005) return { text: "stable", trend: "flat" };
  const text = `${rel > 0 ? "+" : "−"}${decimal1.format(Math.abs(rel) * 100)} %`;
  return { text, trend: (rel > 0) === higherIsBetter ? "better" : "worse" };
}

export function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}

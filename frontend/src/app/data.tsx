// Reference lists (loaded once after sign-in) and the global filters (period + agency).
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";

import { useApi, type Query } from "../lib/api";
import { anchorDay, presetRange, type PresetId, type Range } from "../lib/period";
import type { Reference } from "../lib/types";
import { ErrorState, SkeletonLines } from "../components/ui";
import { useUser } from "./auth";

const ReferenceContext = createContext<Reference | null>(null);

export function ReferenceProvider({ children }: { children: ReactNode }) {
  const { data, error, reload } = useApi<Reference>("/reference");
  if (error) {
    return (
      <main className="login-main">
        <ErrorState error={error} onRetry={reload} />
      </main>
    );
  }
  if (!data) {
    return (
      <main className="login-main" aria-label="Chargement">
        <div style={{ width: "min(420px, 90vw)" }}>
          <SkeletonLines lines={5} />
        </div>
      </main>
    );
  }
  return <ReferenceContext.Provider value={data}>{children}</ReferenceContext.Provider>;
}

export function useReference(): Reference {
  const value = useContext(ReferenceContext);
  if (!value) throw new Error("useReference outside ReferenceProvider");
  return value;
}

interface FiltersValue {
  range: Range;
  anchor: string;
  agencyId: number | null;
  setPreset: (preset: Exclude<PresetId, "custom">) => void;
  setCustom: (from: string, to: string) => void;
  setAgencyId: (id: number | null) => void;
  /** Query parameters understood by every analytics endpoint. */
  query: Query;
}

const FiltersContext = createContext<FiltersValue | null>(null);
const STORAGE_KEY = "sl-filters";

function load(): { range?: Range; agencyId?: number | null } {
  try {
    return JSON.parse(window.sessionStorage.getItem(STORAGE_KEY) ?? "{}") as { range?: Range; agencyId?: number | null };
  } catch {
    return {};
  }
}

export function FiltersProvider({ children }: { children: ReactNode }) {
  const reference = useReference();
  const user = useUser();
  const anchor = anchorDay(reference.today, reference.data_range.last_date);
  const saved = load();
  const [range, setRange] = useState<Range>(() =>
    saved.range && saved.range.preset !== "custom" ? presetRange(saved.range.preset, anchor) : saved.range ?? presetRange("30d", anchor),
  );
  const [agencyId, setAgency] = useState<number | null>(() => (user.role === "ADMIN" ? saved.agencyId ?? null : user.agency_id));

  const persist = useCallback((next: { range: Range; agencyId: number | null }) => {
    try {
      window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      /* ignore */
    }
  }, []);

  const setPreset = useCallback(
    (preset: Exclude<PresetId, "custom">) => {
      const next = presetRange(preset, anchor);
      setRange(next);
      persist({ range: next, agencyId });
    },
    [anchor, agencyId, persist],
  );

  const setCustom = useCallback(
    (from: string, to: string) => {
      const next: Range = { preset: "custom", from, to };
      setRange(next);
      persist({ range: next, agencyId });
    },
    [agencyId, persist],
  );

  const setAgencyId = useCallback(
    (id: number | null) => {
      if (user.role !== "ADMIN") return;
      setAgency(id);
      persist({ range, agencyId: id });
    },
    [user.role, range, persist],
  );

  const value = useMemo<FiltersValue>(
    () => ({
      range,
      anchor,
      agencyId,
      setPreset,
      setCustom,
      setAgencyId,
      query: { from: range.from, to: range.to, agency_id: agencyId },
    }),
    [range, anchor, agencyId, setPreset, setCustom, setAgencyId],
  );
  return <FiltersContext.Provider value={value}>{children}</FiltersContext.Provider>;
}

export function useFilters(): FiltersValue {
  const value = useContext(FiltersContext);
  if (!value) throw new Error("useFilters outside FiltersProvider");
  return value;
}

// Helpers for quarter trends.
import type { PenetrationRow } from "../api/types";

/** Quarters with fewer postings than this are flagged as too small to read. */
export const MIN_QUARTER_POSTINGS = 30;

export function quarters(rows: { quarter: string }[]): string[] {
  return [...new Set(rows.map((r) => r.quarter))].sort();
}

/** Share per quarter for one series; null where the quarter has no postings. */
export function seriesByQuarter(
  rows: PenetrationRow[],
  axis: string[],
  useExclGenai: boolean,
): (number | null)[] {
  const byQuarter = new Map(rows.map((r) => [r.quarter, r]));
  return axis.map((q) => {
    const row = byQuarter.get(q);
    if (!row) return null;
    const value = useExclGenai ? row.share_excl_genai_query : row.share;
    return value === null ? null : Number((value * 100).toFixed(1));
  });
}

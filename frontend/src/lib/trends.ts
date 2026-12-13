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

/** Tooltip explanations for the "(few)" and "(searched)" axis flags. */
export function fewNote(postings: number): string {
  return `(few) only ${postings} postings this quarter, below ${MIN_QUARTER_POSTINGS}: read with care`;
}
export const SEARCHED_NOTE =
  "(searched) most postings this quarter came from our own targeted search queries, so role shares are biased";

type AxisParam = { marker: string; seriesName: string; value: number | null; dataIndex: number };

/** Axis tooltip: quarter, one line per series, then an optional flag note. */
export function axisTooltip(
  axis: string[],
  note: (quarter: string) => string | null,
  fmt: (v: number | null) => string = (v) => (v === null ? "–" : `${v}%`),
) {
  return (ps: AxisParam[]) => {
    const quarter = axis[ps[0].dataIndex];
    // A series drawn in two parts (solid + faded sparse) appears twice: keep one value.
    const bySeries = new Map<string, AxisParam>();
    for (const p of ps) {
      const seen = bySeries.get(p.seriesName);
      if (!seen || (seen.value === null && p.value !== null)) bySeries.set(p.seriesName, p);
    }
    const lines = [...bySeries.values()].map(
      (p) => `${p.marker}${p.seriesName} <b>${fmt(p.value)}</b>`,
    );
    const flag = note(quarter);
    const footer = flag ? `<br/><span style="color:#b54708">${flag}</span>` : "";
    return `${quarter}<br/>${lines.join("<br/>")}${footer}`;
  };
}

/**
 * One line series drawn in two parts: solid where the quarter has enough postings, and a
 * faded dashed segment into and out of each sparse ("few") quarter, so sparse points do
 * not read as normal ones. Both parts share the series name, so the legend toggles both.
 */
export function lineWithSparse(
  base: Record<string, unknown> & { lineStyle?: Record<string, unknown> },
  values: (number | null)[],
  sparse: boolean[],
): Record<string, unknown>[] {
  const solid = values.map((v, i) => (sparse[i] ? null : v));
  const faded = values.map((v, i) => (sparse[i] || sparse[i - 1] || sparse[i + 1] ? v : null));
  return [
    { ...base, type: "line", data: solid, connectNulls: false },
    {
      ...base,
      type: "line",
      data: faded,
      connectNulls: false,
      symbol: "emptyCircle",
      lineStyle: { ...(base.lineStyle ?? {}), type: "dashed", opacity: 0.4 },
      itemStyle: { opacity: 0.4 },
      z: 1,
    },
  ];
}

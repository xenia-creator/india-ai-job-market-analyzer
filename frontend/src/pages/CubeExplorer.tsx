import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { Dimension, Measure, OlapQuery, OlapResult, PivotResult } from "../api/types";
import { axisStyle, Chart, CHART } from "../components/Chart";
import { Icon } from "../components/Icon";
import {
  Callout,
  Card,
  Chip,
  Empty,
  ErrorState,
  Loading,
  PageHeader,
  SegmentedControl,
  Select,
  Tip,
  Toggle,
} from "../components/ui";
import { fmtInt, fmtLakh, fmtNum, titleCase } from "../lib/format";

// Concept hierarchies, coarse to fine (same as backend/app/services/olap.py).
const HIERARCHY: Record<Dimension, string[]> = {
  location: ["region", "state", "city"],
  date: ["year", "quarter", "month"],
  role: ["role_family", "role"],
  experience: ["experience"],
  skill: ["skill_category", "skill"],
};
const DIMENSIONS = Object.keys(HIERARCHY) as Dimension[];
const LEVEL_LABEL: Record<string, string> = {
  region: "Region",
  state: "State",
  city: "City",
  year: "Year",
  quarter: "Quarter",
  month: "Month",
  role_family: "Role family",
  role: "Role",
  experience: "Experience",
  skill_category: "Skill category",
  skill: "Skill",
};
const MEASURE_LABEL: Record<string, string> = {
  postings: "Postings",
  salary_postings: "With salary",
  avg_salary: "Avg salary / yr",
  rated_postings: "Rated",
  avg_rating: "Avg rating",
  skill_links: "Skill mentions",
};
const MEASURES = Object.keys(MEASURE_LABEL);
const START: OlapQuery = { levels: { location: "region" }, filters: {}, exclude_agencies: false };
const MAX_TABLE_ROWS = 200;

function dimensionOf(level: string): Dimension {
  return DIMENSIONS.find((d) => HIERARCHY[d].includes(level))!;
}

function formatCell(column: string, value: unknown): string {
  if (value === null || value === undefined) return "–";
  if (column === "avg_salary") return fmtLakh(Number(value));
  if (column === "avg_rating") return fmtNum(Number(value), 2);
  if (MEASURES.includes(column)) return fmtInt(Number(value));
  return String(value);
}

/** Label of a result row: the finest shown level of each dimension. */
function rowLabel(row: Record<string, unknown>, query: OlapQuery): string {
  return DIMENSIONS.filter((d) => query.levels[d])
    .map((d) => String(row[query.levels[d]!]))
    .join(" · ");
}

// ------------------------------------------------------------------ dimension controls

function DimensionPanel({
  query,
  busy,
  onRollUp,
  onDrillDown,
}: {
  query: OlapQuery;
  busy: boolean;
  onRollUp: (d: Dimension) => void;
  onDrillDown: (d: Dimension) => void;
}) {
  const usesSkill = Boolean(query.levels.skill);
  return (
    <Card title="Dimensions" subtitle="Climb or descend each concept hierarchy">
      <div className="stack" style={{ gap: 0 }}>
        {DIMENSIONS.map((d, i) => {
          const level = query.levels[d];
          const order = d === "date" && usesSkill ? ["year", "quarter"] : HIERARCHY[d];
          const index = level ? order.indexOf(level) : -1;
          const sliced = Object.keys(query.filters).some((f) => dimensionOf(f) === d);
          const unavailable = usesSkill && (d === "location" || d === "experience");
          return (
            <div key={d}>
              {i > 0 && <hr className="divider" style={{ margin: "10px 0" }} />}
              <div className="spread">
                <div>
                  <div className="small" style={{ fontWeight: 500 }}>
                    {titleCase(d)}
                  </div>
                  <div className="xs muted">
                    {["All", ...order.map((l) => LEVEL_LABEL[l])].map((name, j) => (
                      <span
                        key={name}
                        style={{
                          color: j === index + 1 ? "var(--color-accent)" : undefined,
                          fontWeight: j === index + 1 ? 500 : undefined,
                        }}
                      >
                        {j > 0 && " › "}
                        {name}
                      </span>
                    ))}
                  </div>
                </div>
                <div className="row" style={{ flexWrap: "nowrap" }}>
                  <button
                    type="button"
                    className="btn sm"
                    disabled={busy || !level || sliced}
                    title={sliced ? "Remove this dimension's filter to roll it up" : "Roll up"}
                    onClick={() => onRollUp(d)}
                  >
                    <Icon name="up" size={12} /> Roll up
                  </button>
                  <button
                    type="button"
                    className="btn sm"
                    disabled={busy || index === order.length - 1 || unavailable}
                    title={
                      unavailable ? "Not in the skill cube" : "Drill down to the next finer level"
                    }
                    onClick={() => onDrillDown(d)}
                  >
                    <Icon name="down" size={12} /> Drill down
                  </button>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </Card>
  );
}

// ------------------------------------------------------------------ slice / dice

function FilterPanel({
  query,
  busy,
  onApply,
  onRemove,
}: {
  query: OlapQuery;
  busy: boolean;
  onApply: (level: string, values: string[]) => void;
  onRemove: (level: string) => void;
}) {
  const [level, setLevel] = useState("state");
  const [values, setValues] = useState<string[] | null>(null);
  const [picked, setPicked] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setValues(null);
    setPicked([]);
    setError(null);
    const dimension = dimensionOf(level);
    api
      .query({ levels: { [dimension]: level }, filters: {}, exclude_agencies: false })
      .then((r) => {
        if (!cancelled) setValues(r.rows.map((row) => String(row[level])).slice(0, 60));
      })
      .catch((e: Error) => !cancelled && setError(e.message));
    return () => {
      cancelled = true;
    };
  }, [level]);

  const toggle = (v: string) =>
    setPicked((p) => (p.includes(v) ? p.filter((x) => x !== v) : [...p, v]));

  const filters = Object.entries(query.filters);
  return (
    <Card title="Slice and dice" subtitle="One value is a slice, several values are a dice">
      <div className="stack">
        <Select
          label="Level"
          value={level}
          onChange={setLevel}
          options={Object.keys(LEVEL_LABEL).map((l) => ({ value: l, label: LEVEL_LABEL[l] }))}
        />
        <div
          style={{
            maxHeight: 180,
            overflowY: "auto",
            border: "var(--border)",
            borderRadius: "var(--radius-sm)",
            padding: "var(--space-2)",
          }}
        >
          {error && <div className="xs" style={{ color: "var(--color-danger)" }}>{error}</div>}
          {!error && values === null && <Loading rows={4} height={12} />}
          {values?.length === 0 && <div className="xs muted">No values</div>}
          {values?.map((v) => (
            <label key={v} className="row small" style={{ padding: "2px 0", cursor: "pointer" }}>
              <input type="checkbox" checked={picked.includes(v)} onChange={() => toggle(v)} />
              {v}
            </label>
          ))}
        </div>
        <button
          type="button"
          className="btn primary"
          disabled={busy || picked.length === 0}
          onClick={() => {
            onApply(level, picked);
            setPicked([]);
          }}
        >
          {picked.length > 1 ? `Dice on ${picked.length} values` : "Slice"}
        </button>
        {filters.length > 0 && (
          <div className="stack" style={{ gap: "var(--space-2)" }}>
            <div className="section-label">Active filters</div>
            <div className="row">
              {filters.map(([lvl, vals]) => (
                <Chip key={lvl} accent meta={vals.length > 1 ? "dice" : "slice"} onRemove={() => onRemove(lvl)}>
                  {LEVEL_LABEL[lvl]}: {vals.join(", ")}
                </Chip>
              ))}
            </div>
          </div>
        )}
      </div>
    </Card>
  );
}

// ------------------------------------------------------------------ results

function ResultView({ result }: { result: OlapResult }) {
  if (result.rows.length === 0) {
    return <Empty>No cells match these filters. Remove a filter or roll up.</Empty>;
  }
  const levelColumns = result.columns.filter((c) => !MEASURES.includes(c));
  const measureColumns = result.columns.filter((c) => MEASURES.includes(c));
  const top = result.rows.slice(0, 15);
  const option = {
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    grid: { left: 8, right: 24, top: 8, bottom: 8, containLabel: true },
    xAxis: { type: "value", ...axisStyle },
    yAxis: {
      type: "category",
      inverse: true,
      data: top.map((r) => rowLabel(r, result.query) || "All"),
      ...axisStyle,
      axisLabel: { ...axisStyle.axisLabel, width: 180, overflow: "truncate" },
      splitLine: { show: false },
    },
    series: [
      {
        type: "bar",
        name: "Postings",
        data: top.map((r) => Number(r.postings)),
        barMaxWidth: 16,
        color: CHART.accent,
        itemStyle: { borderRadius: [0, 3, 3, 0] },
      },
    ],
  };
  return (
    <div className="stack" style={{ gap: "var(--space-4)" }}>
      {result.rows.length > 1 && (
        <div style={{ padding: "0 var(--space-4)" }}>
          <Chart option={option} height={Math.max(160, top.length * 26 + 24)} ariaLabel="Postings per cell" />
        </div>
      )}
      <div className="table-wrap">
        <table className="data">
          <thead>
            <tr>
              {levelColumns.map((c) => (
                <th key={c}>{LEVEL_LABEL[c] ?? c}</th>
              ))}
              {measureColumns.map((c) => (
                <th key={c} className="right">
                  {MEASURE_LABEL[c]}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {result.rows.slice(0, MAX_TABLE_ROWS).map((row, i) => (
              <tr key={i}>
                {levelColumns.map((c) => (
                  <td key={c}>{formatCell(c, row[c])}</td>
                ))}
                {measureColumns.map((c) => (
                  <td key={c} className="right">
                    {formatCell(c, row[c])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {result.rows.length > MAX_TABLE_ROWS && (
        <div className="xs muted" style={{ padding: "0 var(--space-4) var(--space-4)" }}>
          Showing the {MAX_TABLE_ROWS} largest of {fmtInt(result.rows.length)} cells. Slice or roll
          up to narrow it.
        </div>
      )}
    </div>
  );
}

function PivotView({ pivot }: { pivot: PivotResult }) {
  const values = pivot.cells.flat().filter((v): v is number => v !== null);
  const max = Math.max(...values, 1);
  const shade = (v: number | null) =>
    v === null ? "transparent" : `rgba(47, 91, 234, ${(0.06 + 0.5 * (v / max)).toFixed(2)})`;
  return (
    <div className="table-wrap">
      <table className="data">
        <thead>
          <tr>
            <th>
              {LEVEL_LABEL[pivot.row_level]} \ {LEVEL_LABEL[pivot.column_level]}
            </th>
            {pivot.column_headers.map((h) => (
              <th key={h} className="right">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {pivot.row_headers.map((rh, i) => (
            <tr key={rh}>
              <td>{rh}</td>
              {pivot.cells[i].map((v, j) => (
                <td key={j} className="right" style={{ background: shade(v) }}>
                  {formatCell(pivot.measure, v)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// ------------------------------------------------------------------ page

export function CubeExplorerPage() {
  const [query, setQuery] = useState<OlapQuery>(START);
  const [result, setResult] = useState<OlapResult | null>(null);
  const [pivot, setPivot] = useState<PivotResult | null>(null);
  const [view, setView] = useState<"cells" | "pivot">("cells");
  const [pivotRows, setPivotRows] = useState<Dimension>("location");
  const [pivotCols, setPivotCols] = useState<Dimension>("date");
  const [measure, setMeasure] = useState<Measure>("postings");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [log, setLog] = useState<string[]>([]);

  async function run(label: string, call: () => Promise<OlapResult>) {
    setBusy(true);
    setError(null);
    try {
      const next = await call();
      setResult(next);
      setQuery(next.query);
      setPivot(null); // a pivot belongs to the previous view
      setView("cells");
      setLog((l) => [label, ...l].slice(0, 6));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function runPivot() {
    setBusy(true);
    setError(null);
    try {
      const p = await api.pivot(query, pivotRows, pivotCols, measure);
      setPivot(p);
      setView("pivot");
      setLog((l) => [`pivot ${pivotRows} × ${pivotCols} (${MEASURE_LABEL[measure]})`, ...l].slice(0, 6));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    run("start: postings by region", () => api.query(START));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const removeFilter = (level: string) => {
    const filters = { ...query.filters };
    delete filters[level];
    run(`remove filter on ${LEVEL_LABEL[level]}`, () => api.query({ ...query, filters }));
  };

  const dimOptions = DIMENSIONS.map((d) => ({ value: d, label: titleCase(d) }));

  return (
    <>
      <PageHeader
        title="Cube Explorer"
        subtitle="Every answer is one cell set (cuboid) of a precomputed materialized view. Postings are counted once even when a job is listed in several cities."
        actions={
          <Toggle
            checked={query.exclude_agencies}
            onChange={(on) =>
              run(on ? "exclude staffing agencies" : "include staffing agencies", () =>
                api.query({ ...query, exclude_agencies: on }),
              )
            }
            label="Exclude staffing agencies"
          />
        }
      />
      <div className="grid" style={{ gridTemplateColumns: "320px minmax(0, 1fr)", alignItems: "start" }}>
        <div className="stack" style={{ gap: "var(--space-4)" }}>
          <DimensionPanel
            query={query}
            busy={busy}
            onRollUp={(d) => run(`roll up ${d}`, () => api.rollUp(query, d))}
            onDrillDown={(d) => run(`drill down ${d}`, () => api.drillDown(query, d))}
          />
          <FilterPanel
            query={query}
            busy={busy}
            onApply={(level, values) =>
              values.length === 1
                ? run(`slice ${LEVEL_LABEL[level]} = ${values[0]}`, () =>
                    api.slice(query, level, values[0]),
                  )
                : run(`dice ${LEVEL_LABEL[level]} in ${values.length} values`, () =>
                    api.dice(query, { [level]: values }),
                  )
            }
            onRemove={removeFilter}
          />
          <Card title="Pivot" subtitle="Rotate the view into a table: one dimension per axis">
            <div className="stack">
              <div className="grid grid-2" style={{ gap: "var(--space-2)" }}>
                <Select label="Rows" value={pivotRows} options={dimOptions} onChange={setPivotRows} />
                <Select label="Columns" value={pivotCols} options={dimOptions} onChange={setPivotCols} />
              </div>
              <Select
                label="Measure"
                value={measure}
                onChange={setMeasure}
                options={MEASURES.map((m) => ({ value: m as Measure, label: MEASURE_LABEL[m] }))}
              />
              <button type="button" className="btn" disabled={busy || pivotRows === pivotCols} onClick={runPivot}>
                Pivot
              </button>
              <div className="xs muted">
                Other dimensions must be rolled up or sliced to one value.
              </div>
            </div>
          </Card>
        </div>

        <div className="stack" style={{ gap: "var(--space-4)" }}>
          {error && <Callout>{error}</Callout>}
          <Card
            title={
              view === "pivot" ? "Pivot table" : (
                <span>
                  {result ? `${fmtInt(result.rows.length)} cells` : "Result"}
                </span>
              )
            }
            subtitle={
              result && (
                <span className="row" style={{ gap: "var(--space-2)" }}>
                  <Tip tip="The materialized view this answer was read from (warehouse/sql/011_hierarchy_cubes.sql)">
                    <code className="xs">{(view === "pivot" ? pivot?.cube : result.cube) ?? ""}</code>
                  </Tip>
                  {query.exclude_agencies && <span className="badge accent">direct employers only</span>}
                </span>
              )
            }
            actions={
              pivot && (
                <SegmentedControl
                  label="View"
                  value={view}
                  onChange={setView}
                  options={[
                    { value: "cells", label: "Cells" },
                    { value: "pivot", label: "Pivot" },
                  ]}
                />
              )
            }
            flush
          >
            <div style={{ opacity: busy ? 0.5 : 1, transition: "opacity 0.15s" }}>
              {!result && !error && (
                <div className="card-body">
                  <Loading rows={6} />
                </div>
              )}
              {!result && error && <ErrorState message={error} onRetry={() => run("start", () => api.query(START))} />}
              {result && view === "cells" && <ResultView result={result} />}
              {pivot && view === "pivot" && <PivotView pivot={pivot} />}
            </div>
          </Card>
          {log.length > 0 && (
            <Card title="Operations">
              <ol className="small secondary" style={{ margin: 0, paddingLeft: 18, lineHeight: 1.8 }}>
                {log.map((entry, i) => (
                  <li key={i} style={{ color: i === 0 ? "var(--color-text)" : undefined }}>
                    {entry}
                  </li>
                ))}
              </ol>
            </Card>
          )}
        </div>
      </div>
    </>
  );
}

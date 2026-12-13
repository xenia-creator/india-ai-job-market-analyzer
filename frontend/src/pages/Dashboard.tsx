import { api } from "../api/client";
import type { PenetrationRow } from "../api/types";
import { axisStyle, Chart, CHART } from "../components/Chart";
import {
  Async,
  Callout,
  Card,
  Chip,
  Empty,
  ErrorState,
  KpiCard,
  Loading,
  PageHeader,
} from "../components/ui";
import { useApi } from "../hooks/useApi";
import { fmtInt, fmtLakh, fmtNum, fmtPct } from "../lib/format";
import {
  axisTooltip,
  fewNote,
  lineWithSparse,
  MIN_QUARTER_POSTINGS,
  quarters,
  seriesByQuarter,
} from "../lib/trends";

const GENAI = "generative ai";
const SERIES = [
  { role: "ml", label: "ML roles" },
  { role: "data science", label: "Data science roles" },
  { role: "ALL", label: "All roles" },
];

function KpiRow() {
  const pipeline = useApi(api.pipeline, []);
  const apex = useApi(() => api.query({ levels: {}, filters: {}, exclude_agencies: false }), []);
  const families = useApi(
    () => api.query({ levels: { role: "role_family" }, filters: {}, exclude_agencies: false }),
    [],
  );

  const failed = [pipeline, apex, families].find((st) => st.error);
  if (failed?.error) return <ErrorState message={failed.error} onRetry={failed.reload} />;
  if (!pipeline.data || !apex.data || !families.data) {
    return (
      <div className="grid grid-4">
        {[0, 1, 2, 3].map((i) => (
          <div className="card" key={i}>
            <div className="card-body">
              <Loading rows={2} height={20} />
            </div>
          </div>
        ))}
      </div>
    );
  }
  if (apex.data.rows.length === 0) {
    return (
      <Card>
        <Empty>No postings in the warehouse yet. Run python -m etl.load to load them.</Empty>
      </Card>
    );
  }
  const w = pipeline.data.warehouse;
  const total = Number(apex.data.rows[0].postings);
  const aiMl = Number(families.data.rows.find((r) => r.role_family === "AI & ML")?.postings ?? 0);
  return (
    <div className="grid grid-4">
      <KpiCard
        label="Job postings"
        value={fmtInt(total)}
        split={aiMl / total}
        note={`AI & ML ${fmtInt(aiMl)} · Data ${fmtInt(total - aiMl)}`}
      />
      <KpiCard
        label="Companies"
        value={fmtInt(w.dim_company)}
        split={1 - w.staffing_agencies / w.dim_company}
        note={`${fmtInt(w.staffing_agencies)} are staffing agencies`}
      />
      <KpiCard
        label="Average advertised salary"
        value={fmtLakh(Number(apex.data.rows[0].avg_salary))}
        note={`per year, from ${fmtInt(w.postings_with_salary)} postings that state a salary`}
      />
      <KpiCard
        label="Distinct skills"
        value={fmtInt(w.dim_skill)}
        note="canonical skills after alias and noise cleaning, all 3 sources"
      />
    </div>
  );
}

function GenAiTrend() {
  const state = useApi(
    () => Promise.all(SERIES.map((s) => api.skillPenetration(s.role, GENAI, false))),
    [],
  );
  return (
    <Card
      title="Generative AI skills in job postings"
      subtitle="Share of each role's postings that ask for at least one generative AI skill, per quarter"
    >
      <Async
        state={state}
        rows={6}
        isEmpty={(results) => results.every((r) => r.rows.length === 0)}
        empty="No data yet: run python -m etl.load to fill the warehouse."
      >
        {(results) => {
          const all: PenetrationRow[] = results.flatMap((r) => r.rows);
          const axis = quarters(all);
          const totals = new Map(results[2].rows.map((r) => [r.quarter, r.postings]));
          const small = axis.filter((q) => (totals.get(q) ?? 0) < MIN_QUARTER_POSTINGS);
          const option = {
            tooltip: {
              trigger: "axis",
              formatter: axisTooltip(axis, (q) =>
                small.includes(q) ? fewNote(totals.get(q) ?? 0) : null,
              ),
            },
            legend: { data: SERIES.map((s) => s.label) },
            xAxis: {
              type: "category",
              data: axis,
              ...axisStyle,
              splitLine: { show: false },
              axisLabel: {
                ...axisStyle.axisLabel,
                formatter: (q: string) => (small.includes(q) ? `${q}\n(few)` : q),
              },
            },
            yAxis: {
              type: "value",
              ...axisStyle,
              axisLabel: { ...axisStyle.axisLabel, formatter: "{value}%" },
            },
            series: SERIES.flatMap((s, i) =>
              lineWithSparse(
                {
                  name: s.label,
                  symbolSize: 6,
                  lineStyle: { width: i === 2 ? 1.5 : 2, type: i === 2 ? "dashed" : "solid" },
                  color: [CHART.accent, CHART.accent2, CHART.muted][i],
                },
                seriesByQuarter(results[i].rows, axis, false),
                axis.map((q) => small.includes(q)),
              ),
            ),
          };
          return (
            <div className="stack">
              <Callout>
                <strong>Read with care.</strong> Each quarter comes almost entirely from one source,
                and most were collected with role-targeted searches (2024: one Naukri search for
                "data scientist"; 2026: our six Adzuna queries, one of them "generative ai"). Compare
                shares within a role, not raw counts. Quarters marked "few" have
                fewer than {MIN_QUARTER_POSTINGS} postings in total and are drawn faded and dashed.
              </Callout>
              <Chart option={option} height={280} ariaLabel="Generative AI skill share by quarter" />
            </div>
          );
        }}
      </Async>
    </Card>
  );
}

function SourceMix() {
  const state = useApi(api.pipeline, []);
  return (
    <Card title="Postings by source" subtitle="After cleaning and selection">
      <Async state={state} isEmpty={(d) => d.sources.length === 0} empty="No data yet: run python -m etl.load to fill the warehouse.">
        {(data) => {
          const total = data.sources.reduce((sum, s) => sum + s.postings, 0);
          return (
            <div className="stack">
              {data.sources.map((s) => (
                <div key={s.source} className="stack" style={{ gap: "var(--space-1)" }}>
                  <div className="spread small">
                    <span>{s.source}</span>
                    <span className="num secondary">
                      {fmtInt(s.postings)} · {fmtPct(s.postings / total, 0)}
                    </span>
                  </div>
                  <div className="progress">
                    <span style={{ width: `${(s.postings / total) * 100}%` }} />
                  </div>
                  <div className="xs muted">
                    {s.source_type} · {s.licence}
                  </div>
                </div>
              ))}
            </div>
          );
        }}
      </Async>
    </Card>
  );
}

function TopRules() {
  const state = useApi(() => api.rules("ALL", null, 1.5, 5), []);
  return (
    <Card
      title="Strongest skill associations"
      subtitle="All postings, sorted by lift"
      actions={
        <a className="btn sm" href="#/patterns">
          All rules
        </a>
      }
      flush
    >
      <Async state={state} isEmpty={(d) => d.rules.length === 0} empty="No mining results yet: run python -m mining.run.">
        {(data) => (
          <div className="table-wrap">
            <table className="data">
              <thead>
                <tr>
                  <th>If a posting asks for</th>
                  <th>it also asks for</th>
                  <th className="right">Confidence</th>
                  <th className="right">Lift</th>
                </tr>
              </thead>
              <tbody>
                {data.rules.map((r) => (
                  <tr key={r.antecedent.join() + r.consequent.join()}>
                    <td>
                      <div className="row">
                        {r.antecedent.map((s) => (
                          <Chip key={s}>{s}</Chip>
                        ))}
                      </div>
                    </td>
                    <td>
                      <div className="row">
                        {r.consequent.map((s) => (
                          <Chip key={s} accent>
                            {s}
                          </Chip>
                        ))}
                      </div>
                    </td>
                    <td className="right">{fmtPct(r.confidence, 0)}</td>
                    <td className="right">{fmtNum(r.lift, 1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Async>
    </Card>
  );
}

export function DashboardPage() {
  return (
    <>
      <PageHeader
        title="AI/ML job market in India"
        subtitle="Job postings from three sources, cleaned into a star-schema warehouse, summarised with OLAP cubes and mined for skill patterns."
      />
      <KpiRow />
      <div className="grid grid-main-side">
        <GenAiTrend />
        <SourceMix />
      </div>
      <TopRules />
    </>
  );
}

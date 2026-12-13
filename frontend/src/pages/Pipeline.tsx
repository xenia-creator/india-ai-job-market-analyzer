import { useState } from "react";
import { api } from "../api/client";
import type { PipelineStep } from "../api/types";
import { axisStyle, Chart, CHART } from "../components/Chart";
import { Async, Card, PageHeader, SegmentedControl } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { fmtInt, fmtPct } from "../lib/format";

const STAGES = [
  { name: "Integration", text: "Three sources landed raw in staging tables" },
  { name: "Selection", text: "Posting window, recency, in-scope roles" },
  { name: "Cleaning", text: "Locations, experience, skills, salary, duplicates" },
  { name: "Transformation", text: "Skills from tags and text, roles, salary text" },
  { name: "Warehouse", text: "Star schema with bridges and surrogate keys" },
  { name: "Data cubes", text: "Full, iceberg and ROLLUP cubes as materialized views" },
  { name: "Mining", text: "Apriori, association rules, k-means" },
  { name: "Evaluation", text: "Lift, silhouette, bias flags, holdout test" },
];

function StepsTable({ steps }: { steps: PipelineStep[] }) {
  return (
    <div className="table-wrap">
      <table className="data">
        <thead>
          <tr>
            <th style={{ width: 36 }}>#</th>
            <th>Step</th>
            <th>KDD stage</th>
            <th className="right">Rows in</th>
            <th className="right">Rows out</th>
            <th className="right">Kept</th>
            <th>What changed</th>
          </tr>
        </thead>
        <tbody>
          {steps.map((s) => {
            const dropped = s.rows_in - s.rows_out;
            return (
              <tr key={s.step_order}>
                <td className="muted num">{s.step_order}</td>
                <td>
                  <code className="small">{s.step}</code>
                </td>
                <td>
                  <span className={s.stage === "selection" ? "badge accent" : "badge"}>{s.stage}</span>
                </td>
                <td className="right">{fmtInt(s.rows_in)}</td>
                <td className="right">{fmtInt(s.rows_out)}</td>
                <td className="right" style={{ color: dropped > 0 ? "var(--color-text)" : "var(--color-text-muted)" }}>
                  {dropped > 0 ? `−${fmtInt(dropped)}` : "all"}
                </td>
                <td className="xs secondary" style={{ maxWidth: 380 }}>
                  {s.details || "–"}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function PipelinePage() {
  const state = useApi(api.pipeline, []);
  const cubes = useApi(api.cubes, []);
  const [source, setSource] = useState("naukri_hf");

  return (
    <>
      <PageHeader
        title="KDD Pipeline"
        subtitle="From raw job postings to patterns: each preprocessing step is a separate, logged function, and its row counts are recorded on every load."
      />
      <div className="grid grid-4">
        {STAGES.map((s, i) => (
          <div className="card" key={s.name}>
            <div className="card-body" style={{ padding: "var(--space-3) var(--space-4)" }}>
              <div className="xs muted num">Step {i + 1}</div>
              <div className="small" style={{ fontWeight: 600, marginTop: 2 }}>
                {s.name}
              </div>
              <div className="xs secondary" style={{ marginTop: 2, lineHeight: 1.4 }}>
                {s.text}
              </div>
            </div>
          </div>
        ))}
      </div>

      <Async state={state} rows={8}>
        {(data) => {
          const sources = [...new Set(data.steps.map((s) => s.source))];
          const active = sources.includes(source) ? source : sources[0];
          const steps = data.steps.filter((s) => s.source === active);
          const first = steps[0];
          const last = steps[steps.length - 1];
          const option = {
            tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
            grid: { left: 8, right: 16, top: 16, bottom: 8, containLabel: true },
            xAxis: {
              type: "category",
              data: ["staging", ...steps.map((s) => s.step)],
              ...axisStyle,
              axisLabel: { ...axisStyle.axisLabel, rotate: 30, fontSize: 10 },
              splitLine: { show: false },
            },
            yAxis: { type: "value", ...axisStyle },
            series: [
              {
                type: "bar",
                name: "Rows",
                barMaxWidth: 28,
                data: [first?.rows_in ?? 0, ...steps.map((s) => s.rows_out)].map((v, i, arr) => ({
                  value: v,
                  itemStyle: { color: i > 0 && v < arr[i - 1] ? CHART.accent : CHART.accent3 },
                })),
              },
            ],
          };
          return (
            <>
              <Card
                title="Preprocessing, step by step"
                subtitle={
                  first &&
                  `${active}: ${fmtInt(first.rows_in)} staging rows → ${fmtInt(last.rows_out)} clean postings (${fmtPct(last.rows_out / first.rows_in, 0)} kept). Dark bars are steps that removed rows.`
                }
                actions={
                  <SegmentedControl
                    label="Source"
                    value={active}
                    onChange={setSource}
                    options={sources.map((s) => ({ value: s, label: s }))}
                  />
                }
                flush
              >
                <div style={{ padding: "0 var(--space-4) var(--space-3)" }}>
                  <Chart option={option} height={240} ariaLabel={`Rows after each step for ${active}`} />
                </div>
                <StepsTable steps={steps} />
              </Card>

              <div className="grid grid-3" style={{ alignItems: "start" }}>
                <Card title="Warehouse" subtitle="Star schema after loading">
                  <dl className="dl">
                    {[
                      ["fact_job_posting", "Fact: job postings"],
                      ["dim_company", "Companies"],
                      ["dim_skill", "Skills"],
                      ["dim_location", "Locations"],
                      ["dim_role", "Roles"],
                      ["dim_date", "Calendar days"],
                      ["bridge_job_skill", "Job–skill links"],
                      ["bridge_job_location", "Job–location links"],
                    ].map(([key, label]) => (
                      <div key={key} style={{ display: "contents" }}>
                        <dt>{label}</dt>
                        <dd>{fmtInt(data.warehouse[key])}</dd>
                      </div>
                    ))}
                  </dl>
                </Card>
                <Card title="Data cubes" subtitle="Materialized views" flush>
                  <Async state={cubes} rows={5}>
                    {(list) => (
                      <table className="data">
                        <thead>
                          <tr>
                            <th>View</th>
                            <th className="right">Cuboids</th>
                            <th className="right">Cells</th>
                          </tr>
                        </thead>
                        <tbody>
                          {list.map((c) => (
                            <tr key={c.name} title={c.description}>
                              <td>
                                <code className="xs">{c.name}</code>
                              </td>
                              <td className="right">{fmtInt(c.cuboids)}</td>
                              <td className="right">{fmtInt(c.cells)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    )}
                  </Async>
                </Card>
                <Card title="Mining" subtitle="Stored results">
                  <dl className="dl">
                    <dt>Frequent itemsets</dt>
                    <dd>{fmtInt(data.mining.itemsets)}</dd>
                    <dt>Association rules</dt>
                    <dd>{fmtInt(data.mining.rules)}</dd>
                    <dt>Role clusters</dt>
                    <dd>{fmtInt(data.mining.clusters)}</dd>
                  </dl>
                  <div className="xs muted" style={{ marginTop: "var(--space-3)" }}>
                    Itemsets and rules are counted over three scopes: all postings, AI &amp; ML, Data.
                  </div>
                </Card>
              </div>
            </>
          );
        }}
      </Async>
    </>
  );
}

import { useMemo, useState } from "react";
import { api } from "../api/client";
import { axisStyle, Chart, CHART } from "../components/Chart";
import { Async, Callout, Card, Empty, PageHeader, Select, Toggle } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { fmtInt, titleCase } from "../lib/format";
import {
  axisTooltip,
  fewNote,
  lineWithSparse,
  MIN_QUARTER_POSTINGS,
  quarters,
  SEARCHED_NOTE,
  seriesByQuarter,
} from "../lib/trends";

const ROLE_OPTIONS = [
  { value: "ALL", label: "All roles" },
  { value: "AI & ML", label: "AI & ML family" },
  { value: "Data", label: "Data family" },
  { value: "ml", label: "ML" },
  { value: "data science", label: "Data science" },
  { value: "data engineering", label: "Data engineering" },
  { value: "data analytics", label: "Data analytics" },
  { value: "generative ai", label: "Generative AI" },
  { value: "ai engineering", label: "AI engineering" },
  { value: "computer vision", label: "Computer vision" },
  { value: "nlp", label: "NLP" },
];

function Penetration() {
  const [role, setRole] = useState("ALL");
  const [excludeAgencies, setExcludeAgencies] = useState(false);
  const [exclGenai, setExclGenai] = useState(false);
  const [category, setCategory] = useState("generative ai");
  const state = useApi(
    () => api.skillPenetration(role, null, excludeAgencies),
    [role, excludeAgencies],
  );

  const categoryOptions = [
    ...new Set((state.data?.rows ?? []).map((r) => r.skill_category).concat(category)),
  ]
    .filter((c) => c !== "other")
    .sort()
    .map((c) => ({ value: c, label: titleCase(c) }));

  const controls = (
    <div className="row" style={{ gap: "var(--space-4)", alignItems: "flex-end" }}>
      <Select label="Role" value={role} options={ROLE_OPTIONS} onChange={setRole} />
      <Toggle
        checked={excludeAgencies}
        onChange={setExcludeAgencies}
        label="Exclude staffing agencies"
      />
      <Toggle
        checked={exclGenai}
        onChange={setExclGenai}
        label='Exclude postings from the "generative ai" query'
      />
    </div>
  );

  return (
    <>
      <Card
        title="Skill penetration by quarter"
        subtitle="Share of the role's postings that ask for at least one skill in each category. Darker = more common."
      >
        <div className="stack" style={{ gap: "var(--space-4)" }}>
          {controls}
          <Async state={state} rows={8}>
            {(data) => {
              if (data.rows.length === 0) return <Empty>No postings for this selection.</Empty>;
              const axis = quarters(data.rows);
              const categories = [...new Set(data.rows.map((r) => r.skill_category))]
                .filter((c) => c !== "other")
                .sort();
              const totals = new Map(data.rows.map((r) => [r.quarter, r.postings]));
              const values = data.rows
                .filter((r) => r.skill_category !== "other")
                .map((r) => {
                  const share = exclGenai ? r.share_excl_genai_query : r.share;
                  return [
                    axis.indexOf(r.quarter),
                    categories.indexOf(r.skill_category),
                    share === null ? null : Number((share * 100).toFixed(1)),
                  ];
                });
              const shown = values.map((v) => v[2]).filter((v): v is number => v !== null);
              const maxShare = Math.ceil(Math.max(0, ...shown));
              const option = {
                tooltip: {
                  formatter: (p: { value: [number, number, number | null] }) => {
                    const [x, y, v] = p.value;
                    const n = totals.get(axis[x]) ?? 0;
                    const few = n < MIN_QUARTER_POSTINGS ? `<br/><span style="color:#b54708">${fewNote(n)}</span>` : "";
                    return `${categories[y]}<br/>${axis[x]}: <b>${v ?? "–"}%</b> of ${fmtInt(n)} postings${few}`;
                  },
                },
                grid: { left: 8, right: 16, top: 8, bottom: 56, containLabel: true },
                xAxis: {
                  type: "category",
                  data: axis.map((q) =>
                    (totals.get(q) ?? 0) < MIN_QUARTER_POSTINGS ? `${q}\n(few)` : q,
                  ),
                  ...axisStyle,
                  splitLine: { show: false },
                },
                yAxis: {
                  type: "category",
                  data: categories,
                  ...axisStyle,
                  splitLine: { show: false },
                },
                visualMap: {
                  min: 0,
                  max: maxShare,
                  calculable: false,
                  hoverLink: false,
                  orient: "horizontal",
                  left: "center",
                  bottom: 0,
                  itemWidth: 10,
                  itemHeight: 160,
                  text: [`${maxShare}%`, "0%"],
                  textStyle: { color: CHART.textSecondary, fontSize: 11 },
                  inRange: { color: ["#f5f7ff", CHART.accent3, CHART.accent] },
                },
                series: [
                  {
                    type: "heatmap",
                    data: values,
                    label: { show: true, fontSize: 10, color: CHART.text },
                    itemStyle: { borderColor: "#fff", borderWidth: 2 },
                  },
                ],
              };
              return (
                <Chart
                  option={option}
                  height={Math.max(300, categories.length * 34 + 90)}
                  ariaLabel="Skill category share by quarter"
                />
              );
            }}
          </Async>
        </div>
      </Card>

      <Card
        title="One category over time"
        subtitle="Same metric as a line, with the postings behind each point in the tooltip"
        actions={
          <Select
            label="Category"
            value={category}
            onChange={setCategory}
            options={categoryOptions}
          />
        }
      >
        <Async state={state} rows={5}>
          {(data) => {
            const rows = data.rows.filter((r) => r.skill_category === category);
            if (rows.length === 0) return <Empty>No postings for this selection.</Empty>;
            const axis = quarters(rows);
            const sparse = axis.map(
              (q) => (rows.find((r) => r.quarter === q)?.postings ?? 0) < MIN_QUARTER_POSTINGS,
            );
            const option = {
              tooltip: {
                trigger: "axis",
                formatter: (ps: { dataIndex: number; value: number | null }[]) => {
                  const row = rows.find((r) => r.quarter === axis[ps[0].dataIndex])!;
                  const value = ps.find((p) => p.value !== null)?.value ?? null;
                  const few = sparse[ps[0].dataIndex]
                    ? `<br/><span style="color:#b54708">${fewNote(row.postings)}</span>`
                    : "";
                  return `${row.quarter}<br/><b>${value ?? "–"}%</b> · ${fmtInt(row.mentioning)} of ${fmtInt(row.postings)} postings<br/>source: ${row.dominant_source}${row.is_query_biased ? " (targeted searches)" : ""}${few}`;
                },
              },
              grid: { left: 8, right: 16, top: 16, bottom: 8, containLabel: true },
              xAxis: {
                type: "category",
                data: axis.map((q, i) => (sparse[i] ? `${q}\n(few)` : q)),
                ...axisStyle,
                splitLine: { show: false },
              },
              yAxis: {
                type: "value",
                ...axisStyle,
                axisLabel: { ...axisStyle.axisLabel, formatter: "{value}%" },
              },
              series: lineWithSparse(
                { name: titleCase(category), symbolSize: 6, lineStyle: { width: 2 } },
                seriesByQuarter(rows, axis, exclGenai),
                sparse,
              ),
            };
            return <Chart option={option} height={260} ariaLabel={`${category} share by quarter`} />;
          }}
        </Async>
      </Card>
    </>
  );
}

function RoleShare() {
  const [excludeAgencies, setExcludeAgencies] = useState(false);
  const state = useApi(() => api.roleShare(excludeAgencies), [excludeAgencies]);
  const caveat = useMemo(
    () => (
      <Callout>
        <strong>Role share mostly shows how the data was collected.</strong> Quarters marked
        "searched" came mainly from role-targeted searches, so the role mix follows our queries. Use
        skill penetration above for trends.
      </Callout>
    ),
    [],
  );
  return (
    <Card
      title="Role share per quarter"
      subtitle="Share of each quarter's postings by role (biased by search queries)"
      actions={
        <Toggle
          checked={excludeAgencies}
          onChange={setExcludeAgencies}
          label="Exclude staffing agencies"
        />
      }
    >
      <Async state={state} isEmpty={(d) => d.rows.length === 0} empty="No postings for this selection." rows={6}>
        {(data) => {
          const axis = quarters(data.rows);
          const roles = [...new Set(data.rows.map((r) => r.role))].sort();
          const biased = new Map(data.rows.map((r) => [r.quarter, r.is_query_biased]));
          const palette = [
            CHART.accent,
            CHART.accent2,
            CHART.accent3,
            "#1d3a9c",
            "#98a2b3",
            "#d0d5dd",
            "#667085",
            "#e4e7ec",
          ];
          // Shares rounded to 0.1 can add up to 100.2; the last role takes the remainder so
          // each stack ends exactly at 100% and stays inside the plot area.
          const shares = roles.map((role) =>
            axis.map((q) => {
              const row = data.rows.find((r) => r.quarter === q && r.role === role);
              return row ? Number((row.share * 100).toFixed(1)) : 0;
            }),
          );
          axis.forEach((_, qi) => {
            const column = shares.map((col) => col[qi]);
            const last = column.length - 1 - [...column].reverse().findIndex((v) => v > 0);
            if (last >= column.length) return;
            const others = shares.reduce((sum, col, ri) => (ri === last ? sum : sum + col[qi]), 0);
            shares[last][qi] = Number(Math.max(0, 100 - others).toFixed(1));
          });
          const option = {
            tooltip: {
              trigger: "axis",
              axisPointer: { type: "shadow" },
              formatter: axisTooltip(axis, (q) => (biased.get(q) ? SEARCHED_NOTE : null)),
            },
            legend: { data: roles.map(titleCase), type: "scroll" },
            grid: { left: 8, right: 16, top: 36, bottom: 8, containLabel: true },
            xAxis: {
              type: "category",
              data: axis.map((q) => (biased.get(q) ? `${q}\n(searched)` : q)),
              ...axisStyle,
              splitLine: { show: false },
            },
            yAxis: {
              type: "value",
              max: 100,
              ...axisStyle,
              axisLabel: { ...axisStyle.axisLabel, formatter: "{value}%" },
            },
            series: roles.map((role, i) => ({
              name: titleCase(role),
              type: "bar",
              stack: "share",
              barWidth: "55%",
              color: palette[i % palette.length],
              data: axis.map((_, qi) => shares[i][qi]),
            })),
          };
          return (
            <div className="stack">
              <Chart option={option} height={300} ariaLabel="Role share by quarter" />
              {caveat}
            </div>
          );
        }}
      </Async>
    </Card>
  );
}

export function TrendsPage() {
  return (
    <>
      <PageHeader
        title="Trends"
        subtitle="Quarter trends as shares, not counts: sources differ in size from quarter to quarter, so raw counts mostly show which source was active."
      />
      <Penetration />
      <RoleShare />
    </>
  );
}

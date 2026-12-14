// Statistics (DAV add-on): distributions, comparisons, relationships, hypothesis tests and
// salary outliers. Every number comes from GET /stats, which serves the JSON saved by
// analysis/dav_analysis.ipynb; nothing is recomputed here except chart layout.
import { type ReactNode, useMemo, useState } from "react";
import { api } from "../api/client";
import type { BoxStats, HistBin, StatsResult, TestBase } from "../api/types";
import { axisStyle, Chart, CHART } from "../components/Chart";
import { Async, Callout, Card, KpiCard, PageHeader, Select } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { fmtInt, titleCase } from "../lib/format";

const ALL = "ALL";
const FEW = 30; // groups smaller than this are flagged "(few)"
const DANGER = "#b42318";

/** Salary in lakh per year: 15 -> "₹15.0 L". */
const lpa = (v: number | null | undefined) =>
  v === null || v === undefined ? "–" : `₹${v.toFixed(1)} L`;

function PValue({ p }: { p: number }) {
  if (p >= 0.001) return <>{p.toFixed(3)}</>;
  const [mantissa, exp] = p.toExponential(1).split("e");
  return (
    <>
      {mantissa} × 10<sup>{String(Number(exp)).replace("-", "−")}</sup>
    </>
  );
}

const salaryNote = (n: number) => `Salary from ${fmtInt(n)} postings`;
const sumCounts = (bins: HistBin[]) => bins.reduce((s, b) => s + b.count, 0);

function Section({ n, title, text }: { n: number; title: string; text: string }) {
  return (
    <div style={{ marginTop: "var(--space-3)" }}>
      <div className="section-label">
        {n}. {title}
      </div>
      <div className="small secondary" style={{ marginTop: 2 }}>
        {text}
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ chart options

function histogramOption(bins: HistBin[], unit: string) {
  return {
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow" },
      formatter: (ps: { dataIndex: number }[]) => {
        const b = bins[ps[0].dataIndex];
        return `${b.label} ${unit}<br/><b>${fmtInt(b.count)}</b> postings`;
      },
    },
    grid: { left: 8, right: 16, top: 16, bottom: 24, containLabel: true },
    xAxis: {
      type: "category",
      data: bins.map((b) => b.label),
      name: unit,
      nameLocation: "middle",
      nameGap: 28,
      nameTextStyle: { color: CHART.muted, fontSize: 11 },
      ...axisStyle,
      splitLine: { show: false },
    },
    yAxis: { type: "value", name: "Postings", nameTextStyle: { color: CHART.muted }, ...axisStyle },
    series: [{ type: "bar", data: bins.map((b) => b.count), barCategoryGap: "8%", color: CHART.accent }],
  };
}

/** Box (whiskers at the last value inside 1.5 IQR) plus red dots for IQR outliers. */
function boxplotOption(groups: BoxStats[], highlight: string | null, label: (g: string) => string) {
  const names = groups.map((g) => `${label(g.group)}\n(n=${g.n}${g.n < FEW ? ", few" : ""})`);
  return {
    tooltip: {
      trigger: "item",
      formatter: (p: { seriesType: string; dataIndex: number; value: number[] }) => {
        if (p.seriesType === "scatter") {
          return `${label(groups[p.value[0]].group)}<br/>IQR outlier: <b>${lpa(p.value[1])}</b>`;
        }
        const g = groups[p.dataIndex];
        return [
          `<b>${label(g.group)}</b> · ${salaryNote(g.n)}`,
          `Median ${lpa(g.median)} · mean ${lpa(g.mean)}`,
          `Q1 ${lpa(g.q1)} · Q3 ${lpa(g.q3)} · IQR ${lpa(g.iqr)}`,
          `Whiskers ${lpa(g.whisker_low)} to ${lpa(g.whisker_high)}`,
          `${g.outliers.length} IQR outliers`,
        ].join("<br/>");
      },
    },
    grid: { left: 8, right: 16, top: 16, bottom: 8, containLabel: true },
    xAxis: { type: "category", data: names, ...axisStyle, splitLine: { show: false } },
    yAxis: { type: "value", name: "LPA", nameTextStyle: { color: CHART.muted }, ...axisStyle },
    series: [
      {
        type: "boxplot",
        data: groups.map((g) => ({
          value: [g.whisker_low, g.q1, g.median, g.q3, g.whisker_high],
          itemStyle: {
            color: highlight && g.group !== highlight ? "#f2f4f7" : "#dfe6fc",
            borderColor: highlight && g.group !== highlight ? CHART.muted : CHART.accent,
          },
        })),
        boxWidth: ["20%", "50%"],
      },
      {
        type: "scatter",
        symbolSize: 5,
        itemStyle: { color: DANGER, opacity: 0.7 },
        data: groups.flatMap((g, i) => g.outliers.map((v) => [i, v])),
      },
    ],
  };
}

function horizontalBarOption(
  rows: { name: string; value: number }[],
  highlight: string | null,
  tooltip: (name: string, value: number) => string,
) {
  return {
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow" },
      formatter: (ps: { dataIndex: number }[]) =>
        tooltip(rows[ps[0].dataIndex].name, rows[ps[0].dataIndex].value),
    },
    grid: { left: 8, right: 48, top: 8, bottom: 8, containLabel: true },
    yAxis: {
      type: "category",
      inverse: true,
      data: rows.map((r) => titleCase(r.name)),
      ...axisStyle,
      splitLine: { show: false },
    },
    xAxis: { type: "value", ...axisStyle },
    series: [
      {
        type: "bar",
        barWidth: "60%",
        data: rows.map((r) => ({
          value: r.value,
          itemStyle: {
            color: highlight && r.name !== highlight ? CHART.grey : CHART.accent,
            borderRadius: [0, 3, 3, 0],
          },
        })),
        label: {
          show: true,
          position: "right",
          color: CHART.textSecondary,
          fontSize: 11,
          formatter: (p: { value: number }) => fmtInt(p.value),
        },
      },
    ],
  };
}

// ------------------------------------------------------------------ sections

function Distributions({ data, role }: { data: StatsResult; role: string }) {
  const salaryBins = data.salary_histogram[role];
  const expBins = data.experience_histogram[role];
  const salaryN = sumCounts(salaryBins);
  const roleRows = data.descriptive.postings_by_role.map((r) => ({ name: r.name, value: r.postings }));
  const total = data.descriptive.postings_total;
  return (
    <>
      <Section
        n={1}
        title="Distributions"
        text="How salaries and asked experience are spread, and how many postings each role has."
      />
      <div className="grid grid-2">
        <Card title="Salary" subtitle={`${salaryNote(salaryN)} · 2.5 LPA bins, 60+ in the last bin`}>
          {salaryN === 0 ? (
            <div className="state">No salaried postings for this role.</div>
          ) : (
            <Chart option={histogramOption(salaryBins, "LPA")} height={260} ariaLabel="Salary histogram" />
          )}
        </Card>
        <Card
          title="Minimum experience"
          subtitle={`${fmtInt(sumCounts(expBins))} postings that state experience · 15+ in the last bar`}
        >
          <Chart option={histogramOption(expBins, "years")} height={260} ariaLabel="Minimum experience histogram" />
        </Card>
      </div>
      <Card title="Postings per role" subtitle={`${fmtInt(total)} postings; the role filter highlights one role`}>
        <Chart
          option={horizontalBarOption(roleRows, role === ALL ? null : role, (name, v) =>
            `${titleCase(name)}<br/><b>${fmtInt(v)}</b> postings (${((100 * v) / total).toFixed(1)}%)`,
          )}
          height={240}
          ariaLabel="Postings per role"
        />
      </Card>
    </>
  );
}

function Comparisons({ data, role }: { data: StatsResult; role: string }) {
  const byRole = data.salary_box_by_role;
  const byRegion = data.salary_box_by_region;
  const bands = data.median_salary_by_band[role];
  const bandN = bands.reduce((s, b) => s + b.n, 0);
  const sumN = (g: BoxStats[]) => g.reduce((s, x) => s + x.n, 0);
  const bandOption = {
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow" },
      formatter: (ps: { dataIndex: number }[]) => {
        const b = bands[ps[0].dataIndex];
        return `Min experience ${b.band} years<br/>Median <b>${lpa(b.median)}</b><br/>${salaryNote(b.n)}`;
      },
    },
    grid: { left: 8, right: 16, top: 24, bottom: 24, containLabel: true },
    xAxis: {
      type: "category",
      data: bands.map((b) => `${b.band} yrs`),
      ...axisStyle,
      splitLine: { show: false },
    },
    yAxis: { type: "value", name: "Median LPA", nameTextStyle: { color: CHART.muted }, ...axisStyle },
    series: [
      {
        type: "bar",
        barWidth: "50%",
        data: bands.map((b) => ({
          value: b.median,
          itemStyle: { color: b.n < 10 ? CHART.accent3 : CHART.accent, borderRadius: [3, 3, 0, 0] },
        })),
        label: {
          show: true,
          position: "top",
          fontSize: 11,
          color: CHART.textSecondary,
          formatter: (p: { dataIndex: number }) =>
            bands[p.dataIndex].median === null ? "" : `${lpa(bands[p.dataIndex].median)}  n=${bands[p.dataIndex].n}`,
        },
      },
    ],
  };
  return (
    <>
      <Section
        n={2}
        title="Comparisons"
        text="Salary across roles, regions and experience bands. Boxes show Q1 to Q3 with the median; red dots are IQR outliers within each group."
      />
      <Card title="Salary by role" subtitle={salaryNote(sumN(byRole))}>
        <Chart
          option={boxplotOption(byRole, role === ALL ? null : role, titleCase)}
          height={320}
          ariaLabel="Salary boxplot by role"
        />
      </Card>
      <div className="grid grid-2">
        <Card
          title="Salary by region"
          subtitle={`${salaryNote(sumN(byRegion))} with a known city · Multi-region = cities in several regions`}
        >
          <Chart option={boxplotOption(byRegion, null, (g) => g)} height={300} ariaLabel="Salary boxplot by region" />
        </Card>
        <Card
          title="Median salary by experience band"
          subtitle={`${salaryNote(bandN)} that also state experience · light bars: fewer than 10`}
        >
          {bandN === 0 ? (
            <div className="state">No salaried postings with experience for this role.</div>
          ) : (
            <Chart option={bandOption} height={300} ariaLabel="Median salary by experience band" />
          )}
        </Card>
      </div>
    </>
  );
}

/** Small deterministic jitter so points on whole years do not hide each other. */
const jitter = (i: number) => (((i * 9301 + 49297) % 233280) / 233280 - 0.5) * 0.4;

function Relationships({ data, role }: { data: StatsResult; role: string }) {
  // Per-role least-squares line; roles with too few salaries fall back to the all-roles line.
  const roleLine = data.trend_lines[role];
  const useRoleLine = role !== ALL && roleLine && !roleLine.too_few && roleLine.slope !== null;
  const line = useRoleLine ? roleLine : data.trend_lines[ALL];
  const trend = { slope: line.slope ?? 0, intercept: line.intercept ?? 0 };
  const trendName =
    role === ALL
      ? "All roles trend"
      : useRoleLine
        ? `${titleCase(role)} trend`
        : "All roles trend (too few salaries for this role)";
  const points = data.scatter;
  const inRole = points.filter((p) => role === ALL || p[2] === role).length;
  const maxX = Math.max(...points.map((p) => p[0]));
  const toPoint = (p: [number, number, string], i: number) => [p[0] + jitter(i), p[1], p[2], p[0]];
  const scatterOption = {
    tooltip: {
      trigger: "item",
      formatter: (p: { seriesName: string; value: (number | string)[] }) =>
        p.seriesName === trendName
          ? `${trendName}<br/>${trend.intercept.toFixed(1)} + ${trend.slope.toFixed(2)} × years LPA · fitted on ${fmtInt(line.n)} postings`
          : `${titleCase(String(p.value[2]))}<br/>${p.value[3]} yrs min experience · <b>${lpa(Number(p.value[1]))}</b>`,
    },
    legend: { data: role === ALL ? ["postings", trendName] : [titleCase(role), "other roles", trendName] },
    grid: { left: 8, right: 16, top: 32, bottom: 24, containLabel: true },
    xAxis: {
      type: "value",
      name: "Minimum experience (years)",
      nameLocation: "middle",
      nameGap: 28,
      nameTextStyle: { color: CHART.muted, fontSize: 11 },
      min: -0.5,
      ...axisStyle,
    },
    yAxis: { type: "value", name: "LPA", nameTextStyle: { color: CHART.muted }, ...axisStyle },
    series: [
      ...(role === ALL
        ? [
            {
              name: "postings",
              type: "scatter",
              symbolSize: 5,
              itemStyle: { color: CHART.accent, opacity: 0.35 },
              data: points.map(toPoint),
            },
          ]
        : [
            {
              name: "other roles",
              type: "scatter",
              symbolSize: 4,
              itemStyle: { color: CHART.grey, opacity: 0.5 },
              data: points.map(toPoint).filter((p) => p[2] !== role),
            },
            {
              name: titleCase(role),
              type: "scatter",
              symbolSize: 6,
              itemStyle: { color: CHART.accent, opacity: 0.75 },
              data: points.map(toPoint).filter((p) => p[2] === role),
            },
          ]),
      {
        name: trendName,
        type: "line",
        symbol: "none",
        color: DANGER,
        lineStyle: { width: 2 },
        data: [
          [0, trend.intercept],
          [maxX, trend.intercept + trend.slope * maxX],
        ],
      },
    ],
  };

  const heat = data.skill_category_heatmap;
  const heatOption = {
    tooltip: {
      trigger: "item",
      formatter: (p: { value: [number, number, number] }) =>
        `${titleCase(heat.roles[p.value[1]])} · ${heat.categories[p.value[0]]}<br/><b>${p.value[2]}%</b> of the role's postings name a skill in this category`,
    },
    grid: { left: 8, right: 16, top: 8, bottom: 56, containLabel: true },
    xAxis: {
      type: "category",
      data: heat.categories,
      ...axisStyle,
      axisLabel: { ...axisStyle.axisLabel, rotate: 30, interval: 0 },
      splitArea: { show: false },
    },
    yAxis: {
      type: "category",
      data: heat.roles.map(titleCase),
      inverse: true,
      ...axisStyle,
    },
    visualMap: {
      min: 0,
      max: 100,
      calculable: false,
      orient: "horizontal",
      left: "center",
      bottom: 0,
      itemHeight: 160,
      text: ["100%", "0%"],
      textStyle: { color: CHART.textSecondary, fontSize: 11 },
      inRange: { color: ["#f5f7fe", CHART.accent3, CHART.accent2, CHART.accent, "#1b3a9e"] },
    },
    series: [
      {
        type: "heatmap",
        data: heat.cells,
        label: {
          show: true,
          fontSize: 10,
          formatter: (p: { value: [number, number, number] }) => Math.round(p.value[2]),
          color: CHART.text,
        },
        itemStyle: { borderColor: "#ffffff", borderWidth: 1 },
        emphasis: { itemStyle: { borderColor: CHART.text, borderWidth: 1 } },
      },
    ],
  };

  const cities = data.top_cities[role].map((c) => ({ name: c.name, value: c.postings }));
  return (
    <>
      <Section
        n={3}
        title="Relationships"
        text="How salary moves with experience, which skill families each role asks for, and where the jobs are."
      />
      <div className="grid grid-2">
        <Card
          title="Salary vs minimum experience"
          subtitle={`${salaryNote(inRole)} that also state experience · least-squares trend line${useRoleLine ? ` for ${titleCase(role)}` : role === ALL ? "" : ` over all roles (needs ${data.min_trend_n}+ for a role line)`}`}
        >
          <Chart option={scatterOption} height={320} ariaLabel="Salary vs minimum experience scatter" />
        </Card>
        <Card
          title={role === ALL ? "Top 15 cities" : `Top 15 cities · ${titleCase(role)}`}
          subtitle="Postings per city; a job listed in 3 cities counts once in each"
        >
          {cities.length === 0 ? (
            <div className="state">No postings with a city for this role.</div>
          ) : (
            <Chart
              option={horizontalBarOption(cities, null, (name, v) => `${name}<br/><b>${fmtInt(v)}</b> postings`)}
              height={320}
              ariaLabel="Top 15 cities"
            />
          )}
        </Card>
      </div>
      <Card
        title="Skill category × role"
        subtitle="% of each role's postings that name at least one skill of the category ('other' category left out)"
      >
        <Chart option={heatOption} height={360} ariaLabel="Skill category by role heatmap" />
      </Card>
    </>
  );
}

function TestCard({
  result,
  extra,
  chartTitle,
  chart,
  actions,
}: {
  result: TestBase;
  extra: { label: string; value: ReactNode }[];
  chartTitle: string;
  chart: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <Card title={result.test} subtitle={`n = ${fmtInt(result.n)} · significance level 0.05`} actions={actions}>
      <div className="grid grid-2" style={{ alignItems: "start" }}>
        <div className="stack">
          <dl className="dl">
            <dt>H0</dt>
            <dd>{result.h0}</dd>
            <dt>H1</dt>
            <dd>{result.h1}</dd>
            <dt>Statistic</dt>
            <dd className="num">
              {result.statistic_name === "chi2" ? "χ²" : result.statistic_name === "rho" ? "ρ" : result.statistic_name}{" "}
              = {result.statistic}
            </dd>
            <dt>p-value</dt>
            <dd className="num">
              <PValue p={result.p_value} />
            </dd>
            {extra.map((e) => (
              <div key={e.label} style={{ display: "contents" }}>
                <dt>{e.label}</dt>
                <dd className="num">{e.value}</dd>
              </div>
            ))}
          </dl>
          <div>
            <span className={result.reject_h0 ? "badge accent" : "badge"}>
              {result.reject_h0 ? "Reject H0" : "Do not reject H0"}
            </span>
          </div>
          <div className="small" style={{ fontWeight: 600 }}>
            {result.conclusion}
          </div>
          <div className="xs muted">{result.excluded_note}</div>
        </div>
        <div>
          <div className="xs secondary" style={{ marginBottom: 4 }}>
            {chartTitle}
          </div>
          {chart}
        </div>
      </div>
    </Card>
  );
}

function HypothesisTests({ data }: { data: StatsResult }) {
  const { spearman, kruskal, chi_square: chi } = data.tests;
  const [chiRole, setChiRole] = useState(chi.roles[0]);
  const bands = data.median_salary_by_band[ALL];

  const spearmanChart = {
    tooltip: {
      trigger: "axis",
      formatter: (ps: { dataIndex: number }[]) => {
        const b = bands[ps[0].dataIndex];
        return `${b.band} years<br/>Median <b>${lpa(b.median)}</b> · ${salaryNote(b.n)}`;
      },
    },
    grid: { left: 8, right: 16, top: 16, bottom: 8, containLabel: true },
    xAxis: { type: "category", data: bands.map((b) => `${b.band} yrs`), ...axisStyle, splitLine: { show: false } },
    yAxis: { type: "value", name: "Median LPA", nameTextStyle: { color: CHART.muted }, ...axisStyle },
    series: [{ type: "line", data: bands.map((b) => b.median), symbolSize: 8, color: CHART.accent }],
  };

  const medians = kruskal.medians;
  const kruskalChart = {
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow" },
      formatter: (ps: { dataIndex: number }[]) => {
        const m = medians[ps[0].dataIndex];
        return `${titleCase(m.role)}<br/>Median <b>${lpa(m.median)}</b> · ${salaryNote(m.n)}`;
      },
    },
    grid: { left: 8, right: 40, top: 8, bottom: 8, containLabel: true },
    yAxis: {
      type: "category",
      inverse: true,
      data: medians.map((m) => titleCase(m.role)),
      ...axisStyle,
      splitLine: { show: false },
    },
    xAxis: { type: "value", name: "LPA", nameTextStyle: { color: CHART.muted }, ...axisStyle },
    series: [
      {
        type: "bar",
        barWidth: "60%",
        data: medians.map((m) => m.median),
        color: CHART.accent,
        label: { show: true, position: "right", fontSize: 11, color: CHART.textSecondary },
      },
    ],
  };

  const ri = chi.roles.indexOf(chiRole);
  const chiChart = {
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow" },
      formatter: (ps: { dataIndex: number }[]) => {
        const j = ps[0].dataIndex;
        const o = chi.observed[ri][j];
        const e = chi.expected[ri][j];
        return `${titleCase(chiRole)} · ${chi.regions[j]}<br/>Observed <b>${fmtInt(o)}</b><br/>Expected if independent <b>${e.toFixed(1)}</b><br/>Observed − expected: ${(o - e).toFixed(1)}`;
      },
    },
    legend: { data: ["observed", "expected"] },
    grid: { left: 8, right: 16, top: 32, bottom: 8, containLabel: true },
    xAxis: { type: "category", data: chi.regions, ...axisStyle, splitLine: { show: false } },
    yAxis: { type: "value", name: "Postings", nameTextStyle: { color: CHART.muted }, ...axisStyle },
    series: [
      { name: "observed", type: "bar", data: chi.observed[ri], color: CHART.accent },
      { name: "expected", type: "bar", data: chi.expected[ri], color: CHART.grey },
    ],
  };

  return (
    <>
      <Section
        n={4}
        title="Hypothesis tests"
        text="Salaries are right-skewed (mean above median), so the salary tests are rank based: Spearman instead of Pearson, Kruskal-Wallis instead of one-way ANOVA."
      />
      <TestCard
        result={spearman}
        extra={[{ label: "Trend line", value: `${spearman.trend_line.intercept.toFixed(1)} + ${spearman.trend_line.slope.toFixed(2)} × years LPA` }]}
        chartTitle={`Median salary by minimum experience · ${salaryNote(bands.reduce((s, b) => s + b.n, 0))}`}
        chart={<Chart option={spearmanChart} height={220} ariaLabel="Median salary by experience band" />}
      />
      <TestCard
        result={kruskal}
        extra={[
          { label: "df", value: kruskal.df },
          { label: "Effect size ε²", value: kruskal.effect_size_epsilon2.toFixed(2) },
        ]}
        chartTitle={`Median salary per role · ${salaryNote(kruskal.n)}`}
        chart={<Chart option={kruskalChart} height={220} ariaLabel="Median salary per role" />}
      />
      <TestCard
        result={chi}
        extra={[
          { label: "df", value: chi.df },
          { label: "Cramér's V", value: chi.cramers_v.toFixed(2) },
          { label: "Expected < 5", value: `${chi.cells_expected_below_5} of ${chi.cells_total} cells` },
        ]}
        chartTitle={`Observed vs expected postings by region · ${titleCase(chiRole)}`}
        actions={
          <Select
            label="Role"
            value={chiRole}
            options={chi.roles.map((r) => ({ value: r, label: titleCase(r) }))}
            onChange={setChiRole}
          />
        }
        chart={<Chart option={chiChart} height={220} ariaLabel="Chi-square observed vs expected counts" />}
      />
    </>
  );
}

function Outliers({ data }: { data: StatsResult }) {
  const o = data.outliers;
  const byRole = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const x of o.outliers) counts[x.role] = (counts[x.role] ?? 0) + 1;
    return Object.entries(counts).sort((a, b) => b[1] - a[1]);
  }, [o.outliers]);
  const option = {
    tooltip: {
      trigger: "item",
      formatter: (p: { seriesType: string; dataIndex: number }) => {
        if (p.seriesType === "boxplot") {
          return `All salaried postings · ${salaryNote(o.n)}<br/>Median ${lpa(o.median)} · Q1 ${lpa(o.q1)} · Q3 ${lpa(o.q3)}<br/>Upper fence Q3 + 1.5 IQR = ${lpa(o.upper_fence)}`;
        }
        const x = o.outliers[p.dataIndex];
        return `IQR outlier: <b>${lpa(x.salary_lpa)}</b><br/>${titleCase(x.role)} · ${x.source}`;
      },
    },
    grid: { left: 8, right: 24, top: 16, bottom: 32, containLabel: true },
    yAxis: { type: "category", data: [""], ...axisStyle, axisLine: { show: false } },
    xAxis: {
      type: "value",
      name: "Salary (LPA)",
      nameLocation: "middle",
      nameGap: 26,
      nameTextStyle: { color: CHART.muted, fontSize: 11 },
      ...axisStyle,
    },
    series: [
      {
        type: "boxplot",
        data: [[o.whisker_low, o.q1, o.median, o.q3, o.whisker_high]],
        itemStyle: { color: "#dfe6fc", borderColor: CHART.accent },
        boxWidth: [30, 60],
        markLine: {
          symbol: "none",
          silent: true,
          lineStyle: { color: DANGER, type: "dashed" },
          label: { formatter: `upper fence ${lpa(o.upper_fence)}`, color: DANGER, fontSize: 11 },
          data: [{ xAxis: o.upper_fence }],
        },
      },
      {
        type: "scatter",
        symbolSize: 8,
        itemStyle: { color: DANGER, opacity: 0.75 },
        data: o.outliers.map((x) => [x.salary_lpa, 0]),
      },
    ],
  };
  return (
    <>
      <Section
        n={5}
        title="Salary outliers"
        text="Tukey's IQR rule: a salary is an outlier if it is below Q1 − 1.5 IQR or above Q3 + 1.5 IQR, computed over all salaried postings."
      />
      <div className="grid grid-main-side" style={{ alignItems: "start" }}>
        <Card title="Salary boxplot with IQR outliers" subtitle={salaryNote(o.n)}>
          <Chart option={option} height={200} ariaLabel="Salary boxplot with IQR outliers highlighted" />
        </Card>
        <Card title={`${o.n_outliers} outliers`} subtitle={`${((100 * o.n_outliers) / o.n).toFixed(1)}% of ${fmtInt(o.n)} salaried postings`}>
          <dl className="dl">
            <dt>Q1 / Q3</dt>
            <dd className="num">
              {lpa(o.q1)} / {lpa(o.q3)}
            </dd>
            <dt>IQR</dt>
            <dd className="num">{lpa(o.iqr)}</dd>
            <dt>Fences</dt>
            <dd className="num">
              {o.lower_fence < 0 ? "below 0 (none possible)" : lpa(o.lower_fence)} · {lpa(o.upper_fence)}
            </dd>
            <dt>Low / high</dt>
            <dd className="num">
              {o.n_low} / {o.n_high}
            </dd>
            <dt>By role</dt>
            <dd>{byRole.map(([r, c]) => `${titleCase(r)} ${c}`).join(" · ")}</dd>
          </dl>
        </Card>
      </div>
    </>
  );
}

// ------------------------------------------------------------------ page

export function StatisticsPage() {
  const state = useApi(api.stats, []);
  const [role, setRole] = useState(ALL);

  return (
    <>
      <PageHeader
        title="Statistics"
        subtitle="Descriptive statistics, hypothesis tests and outliers on the cleaned warehouse (DAV analysis). Numbers are computed once by the analysis notebook and served as saved."
        actions={
          state.data && (
            <Select
              label="Role filter"
              value={role}
              options={[
                { value: ALL, label: "All roles" },
                ...state.data.roles.map((r) => ({ value: r, label: titleCase(r) })),
              ]}
              onChange={setRole}
            />
          )
        }
      />
      <Async
        state={state}
        rows={8}
        isEmpty={(d) => d.descriptive.postings_total === 0}
        empty="No postings in the warehouse yet: run python -m etl.load, then the analysis notebook."
      >
        {(data) => {
          const s = data.descriptive.salary_overall;
          return (
            <>
              <div className="grid grid-4">
                <KpiCard label="Postings" value={fmtInt(data.descriptive.postings_total)} note="cleaned, 3 sources" />
                <KpiCard
                  label="Postings with salary"
                  value={fmtInt(data.salary_n)}
                  split={data.salary_n / data.descriptive.postings_total}
                  note={`${((100 * data.salary_n) / data.descriptive.postings_total).toFixed(1)}% advertise a salary`}
                />
                <KpiCard
                  label="Median salary"
                  value={lpa(s.median)}
                  note={`IQR ${lpa(s.q1)} to ${lpa(s.q3)} · ${salaryNote(data.salary_n)}`}
                />
                <KpiCard
                  label="Salary outliers (IQR)"
                  value={fmtInt(data.outliers.n_outliers)}
                  note={`all above ${lpa(data.outliers.upper_fence)}`}
                />
              </div>
              <Callout tone="info">
                Salary is advertised in only {fmtInt(data.salary_n)} of{" "}
                {fmtInt(data.descriptive.postings_total)} postings (Naukri HF and Adzuna; the
                Naukri seed file has none), so every salary chart says how many postings it uses.
                Salary is the midpoint of the advertised range in lakh INR per year (LPA). The role
                filter applies to the histograms, experience bands, scatter and cities, and
                highlights the role in the bar and box charts.
              </Callout>
              <Distributions data={data} role={role} />
              <Comparisons data={data} role={role} />
              <Relationships data={data} role={role} />
              <HypothesisTests data={data} />
              <Outliers data={data} />
              <div className="xs muted">
                Computed {new Date(data.generated_at).toLocaleString("en-IN")} by
                analysis/dav_analysis.ipynb (rebuild: python -m analysis.dav_stats).
              </div>
            </>
          );
        }}
      </Async>
    </>
  );
}

import { api } from "../api/client";
import { axisStyle, Chart, CHART } from "../components/Chart";
import { Async, Callout, Card, Chip, KpiCard, PageHeader, ProgressBar } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { fmtInt, fmtNum, fmtPct, titleCase } from "../lib/format";

export function ClustersPage() {
  const state = useApi(api.clusters, []);
  return (
    <>
      <PageHeader
        title="Role Clusters"
        subtitle="K-means on TF-IDF of each posting's title and skills. Clusters are found without our role labels; purity shows how far they agree."
      />
      <Async
        state={state}
        rows={8}
        isEmpty={(d) => d.clusters.length === 0 || d.k_selection.length === 0}
        empty="No mining results yet: run python -m mining.run."
      >
        {(data) => {
          const total = data.clusters.reduce((sum, c) => sum + c.size, 0);
          const sil = data.k_selection.map((s) => s.silhouette);
          const bestAri = data.k_selection.reduce((a, b) => (b.ari_vs_role > a.ari_vs_role ? b : a));
          const bestSil = data.k_selection.reduce((a, b) => (b.silhouette > a.silhouette ? b : a));
          const aris = [...data.k_selection].sort((a, b) => b.ari_vs_role - a.ari_vs_role);
          const chosenRank = aris.findIndex((s) => s.k === data.k) + 1;
          const ks = data.k_selection.map((s) => String(s.k));
          const option = {
            tooltip: { trigger: "axis" },
            legend: { data: ["Silhouette (cosine)", "Agreement with role labels (ARI)"] },
            grid: { left: 8, right: 8, top: 36, bottom: 8, containLabel: true },
            xAxis: {
              type: "category",
              data: ks,
              name: "k",
              nameLocation: "middle",
              nameGap: 24,
              ...axisStyle,
              splitLine: { show: false },
            },
            yAxis: [
              { type: "value", ...axisStyle, scale: true },
              { type: "value", ...axisStyle, scale: true, splitLine: { show: false } },
            ],
            series: [
              {
                name: "Silhouette (cosine)",
                type: "line",
                data: data.k_selection.map((s) => s.silhouette),
                color: CHART.accent,
                symbolSize: 6,
                markLine: {
                  silent: true,
                  symbol: "none",
                  lineStyle: { color: CHART.muted, type: "dashed" },
                  label: { formatter: `chosen k = ${data.k}`, color: CHART.textSecondary, fontSize: 11 },
                  data: [{ xAxis: String(data.k) }],
                },
              },
              {
                name: "Agreement with role labels (ARI)",
                type: "line",
                yAxisIndex: 1,
                data: data.k_selection.map((s) => s.ari_vs_role),
                color: CHART.grey,
                lineStyle: { type: "dashed" },
                symbolSize: 5,
              },
            ],
          };
          return (
            <>
              <div className="grid grid-4">
                <KpiCard label="Clusters (k)" value={data.k} note="fixed choice, see below" />
                <KpiCard label="Postings clustered" value={fmtInt(total)} note="postings with skills" />
                <KpiCard label="Silhouette at k" value={fmtNum(data.silhouette, 3)} note="−1 to 1, higher = better separated" />
                <KpiCard label="Agreement with roles (ARI)" value={fmtNum(data.ari_vs_role, 2)} note="0 = random, 1 = identical" />
              </div>
              <div className="grid grid-main-side" style={{ alignItems: "start" }}>
                <Card title="Choosing k" subtitle="Silhouette and ARI for k = 4 to 12">
                  <Chart option={option} height={260} ariaLabel="Silhouette and ARI by k" />
                </Card>
                <Callout tone="info">
                  <strong>Why k = {data.k}.</strong> Silhouette is low and almost flat on text data (
                  {fmtNum(Math.min(...sil), 3)} to {fmtNum(Math.max(...sil), 3)}) and rises slightly
                  with k, highest at k = {bestSil.k}, so silhouette alone does not pick a k.
                  Agreement with our role labels (ARI) is highest at k = {bestAri.k} (
                  {fmtNum(bestAri.ari_vs_role, 2)});{" "}
                  {bestAri.k === data.k
                    ? "that is our k."
                    : `k = ${data.k} is ${chosenRank === 2 ? "second" : `number ${chosenRank}`} (${fmtNum(data.ari_vs_role, 2)}).`}{" "}
                  We keep k = {data.k}, fixed before this run: it gives separate clusters for vision,
                  NLP and GenAI, and splits data engineering by tech stack, which the role rules do
                  not.
                </Callout>
              </div>
              <div className="grid grid-3">
                {data.clusters.map((c) => (
                  <Card
                    key={c.cluster_id}
                    title={
                      titleCase(c.dominant_role) +
                      (c.name_terms.length ? ` · ${c.name_terms.join(", ")}` : "")
                    }
                    subtitle={`${fmtInt(c.size)} postings · ${fmtPct(c.size / total, 0)} of all`}
                  >
                    <div className="stack">
                      <div className="stack" style={{ gap: "var(--space-1)" }}>
                        <div className="spread small">
                          <span className="secondary">
                            Mostly <strong style={{ color: "var(--color-text)" }}>{titleCase(c.dominant_role)}</strong>
                          </span>
                          <span className="num">{fmtPct(c.role_purity, 0)}</span>
                        </div>
                        <ProgressBar value={c.role_purity} label={`${titleCase(c.dominant_role)} purity`} />
                      </div>
                      <div className="stack" style={{ gap: "var(--space-2)" }}>
                        <span className="small secondary">
                          Most distinctive skills (share in this cluster vs other postings)
                        </span>
                        <div className="row">
                          {c.distinctive_terms.map((t) => (
                            <Chip
                              key={t.skill}
                              meta={`${fmtPct(t.share_in, 0)} vs ${fmtPct(t.share_out, 0)}`}
                            >
                              {t.skill}
                            </Chip>
                          ))}
                        </div>
                      </div>
                    </div>
                  </Card>
                ))}
              </div>
            </>
          );
        }}
      </Async>
    </>
  );
}

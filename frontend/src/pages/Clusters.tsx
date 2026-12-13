import { api } from "../api/client";
import { axisStyle, Chart, CHART, errorBarSeries } from "../components/Chart";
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
          const ksel = data.k_selection;
          const nSeeds = ksel[0]?.n_seeds ?? 1;
          const sil = ksel.map((s) => s.silhouette);
          const bestAri = ksel.reduce((a, b) => (b.ari_vs_role > a.ari_vs_role ? b : a));
          const bestSil = ksel.reduce((a, b) => (b.silhouette > a.silhouette ? b : a));
          const chosen = ksel.find((s) => s.k === data.k)!;
          const preferred = ksel.find((s) => s.k === data.preferred_k);
          const tol = data.ari_tolerance ?? 0;
          const ks = ksel.map((s) => String(s.k));
          const pm = (mean: number, std: number, digits: number) =>
            `${fmtNum(mean, digits)} ± ${fmtNum(std, digits)}`;
          const option = {
            tooltip: {
              trigger: "axis",
              formatter: (ps: { dataIndex: number }[]) => {
                const s = ksel[ps[0].dataIndex];
                return `k = ${s.k} (mean ± std over ${s.n_seeds} seeds)<br/>Silhouette <b>${pm(s.silhouette, s.silhouette_std, 3)}</b><br/>ARI <b>${pm(s.ari_vs_role, s.ari_std, 2)}</b>`;
              },
            },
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
              { type: "value", ...axisStyle, scale: true, name: "Silhouette", nameTextStyle: { color: CHART.textSecondary, fontSize: 11 } },
              { type: "value", ...axisStyle, scale: true, splitLine: { show: false }, name: "ARI", nameTextStyle: { color: CHART.textSecondary, fontSize: 11 } },
            ],
            series: [
              {
                name: "Silhouette (cosine)",
                type: "line",
                data: sil,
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
              errorBarSeries(
                ksel.map((s, i) => [i, s.silhouette - s.silhouette_std, s.silhouette + s.silhouette_std]),
                CHART.accent,
              ),
              {
                name: "Agreement with role labels (ARI)",
                type: "line",
                yAxisIndex: 1,
                data: ksel.map((s) => s.ari_vs_role),
                color: CHART.muted,
                lineStyle: { type: "dashed" },
                symbolSize: 5,
              },
              errorBarSeries(
                ksel.map((s, i) => [i, s.ari_vs_role - s.ari_std, s.ari_vs_role + s.ari_std]),
                CHART.muted,
                1,
              ),
            ],
          };
          const keptPreferred = data.preferred_k === data.k;
          return (
            <>
              <div className="grid grid-4">
                <KpiCard label="Clusters (k)" value={data.k} note={`chosen by mean ARI over ${nSeeds} seeds`} />
                <KpiCard label="Postings clustered" value={fmtInt(total)} note="postings with skills" />
                <KpiCard
                  label="Silhouette at k"
                  value={fmtNum(data.silhouette, 3)}
                  note={`final model (random_state ${data.random_state}); −1 to 1`}
                />
                <KpiCard
                  label="Agreement with roles (ARI)"
                  value={fmtNum(data.ari_vs_role, 2)}
                  note="final model; 0 = random, 1 = identical"
                />
              </div>
              <div className="grid grid-main-side" style={{ alignItems: "start" }}>
                <Card
                  title="Choosing k"
                  subtitle={`Mean of ${nSeeds} k-means runs (random_state ${data.seeds.join(", ")}) for k = 4 to 12; bars show ± 1 std`}
                >
                  <Chart option={option} height={280} ariaLabel="Silhouette and ARI by k, mean and std over seeds" />
                </Card>
                <Callout tone="info">
                  <strong>Why k = {data.k}.</strong> k-means depends on its random start, so every k
                  was run with {nSeeds} seeds. Silhouette is low and almost flat (
                  {fmtNum(Math.min(...sil), 3)} to {fmtNum(Math.max(...sil), 3)}) and rises slightly
                  with k, highest at k = {bestSil.k}, so it does not pick a k. Mean agreement with
                  our role labels (ARI) is highest at k = {bestAri.k} (
                  {pm(bestAri.ari_vs_role, bestAri.ari_std, 2)}).{" "}
                  {preferred &&
                    (keptPreferred
                      ? `Rule: keep k = ${preferred.k} while its mean ARI is within ${tol} of the best; it is (${pm(preferred.ari_vs_role, preferred.ari_std, 2)}), so we keep it for its readable split.`
                      : `Rule: keep the more readable k = ${preferred.k} only if its mean ARI is within ${tol} of the best. It is ${pm(preferred.ari_vs_role, preferred.ari_std, 2)}, ${fmtNum(chosen.ari_vs_role - preferred.ari_vs_role, 2)} lower, so we use k = ${data.k}.`)}{" "}
                  The final model uses random_state {data.random_state}, the run with the median ARI
                  at k = {data.k}.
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

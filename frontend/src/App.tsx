import { useEffect, useState } from "react";
import { api } from "./api/client";
import { PageBoundary } from "./components/PageBoundary";
import { Sidebar } from "./components/Sidebar";
import { ClustersPage } from "./pages/Clusters";
import { CubeExplorerPage } from "./pages/CubeExplorer";
import { DashboardPage } from "./pages/Dashboard";
import { PatternsPage } from "./pages/Patterns";
import { PipelinePage } from "./pages/Pipeline";
import { ResumePage } from "./pages/Resume";
import { StatisticsPage } from "./pages/Statistics";
import { TrendsPage } from "./pages/Trends";
import { useApi } from "./hooks/useApi";
import { fmtInt } from "./lib/format";
import { ROUTES } from "./routes";

const PAGES: Record<string, () => React.JSX.Element> = {
  dashboard: DashboardPage,
  trends: TrendsPage,
  cube: CubeExplorerPage,
  patterns: PatternsPage,
  clusters: ClustersPage,
  statistics: StatisticsPage,
  resume: ResumePage,
  pipeline: PipelinePage,
};

function currentPath(): string {
  const path = window.location.hash.replace(/^#\/?/, "");
  return PAGES[path] ? path : "dashboard";
}

export function App() {
  const [path, setPath] = useState(currentPath);

  useEffect(() => {
    const onHash = () => {
      setPath(currentPath());
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  const stamp = useApi(api.pipeline, []);
  const route = ROUTES.find((r) => r.path === path)!;
  const Page = PAGES[path];

  useEffect(() => {
    document.title = `${route.label} · JobMarket Lab`;
  }, [route]);

  return (
    <div className="app">
      <Sidebar current={path} />
      <div className="main">
        <div className="topbar">
          <div className="breadcrumb">
            {route.group} / <strong>{route.label}</strong>
          </div>
          {stamp.data && (
            <div className="xs muted num">
              {fmtInt(stamp.data.warehouse.fact_job_posting)} postings ·{" "}
              {stamp.data.sources.length} sources
            </div>
          )}
        </div>
        <main className="content">
          <PageBoundary key={path}>
            <Page />
          </PageBoundary>
        </main>
      </div>
    </div>
  );
}

// Pages, grouped as in the sidebar. The hash (#/cube) selects the page.

export interface Route {
  path: string;
  label: string;
  icon: string;
  group: string;
}

export const ROUTES: Route[] = [
  { path: "dashboard", label: "Dashboard", icon: "dashboard", group: "Overview" },
  { path: "trends", label: "Trends", icon: "trends", group: "Overview" },
  { path: "cube", label: "Cube Explorer", icon: "cube", group: "Analysis" },
  { path: "patterns", label: "Skill Patterns", icon: "patterns", group: "Analysis" },
  { path: "clusters", label: "Role Clusters", icon: "clusters", group: "Analysis" },
  { path: "statistics", label: "Statistics", icon: "statistics", group: "Analysis" },
  { path: "resume", label: "Resume Check", icon: "resume", group: "Tools" },
  { path: "pipeline", label: "KDD Pipeline", icon: "pipeline", group: "About" },
];

export const GROUPS = ["Overview", "Analysis", "Tools", "About"];

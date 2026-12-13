import { GROUPS, ROUTES } from "../routes";
import { Icon } from "./Icon";

export function Sidebar({ current }: { current: string }) {
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-mark" aria-hidden="true">
          JM
        </div>
        <div>
          <div className="brand-name">JobMarket Lab</div>
          <div className="brand-sub">AI/ML jobs · India</div>
        </div>
      </div>
      <nav aria-label="Main">
        <div className="stack" style={{ gap: "var(--space-5)" }}>
          {GROUPS.map((group) => (
            <div className="nav-group" key={group}>
              <div className="nav-group-label">{group}</div>
              {ROUTES.filter((r) => r.group === group).map((r) => (
                <a
                  key={r.path}
                  href={`#/${r.path}`}
                  className={r.path === current ? "nav-item active" : "nav-item"}
                  aria-current={r.path === current ? "page" : undefined}
                >
                  <Icon name={r.icon} />
                  {r.label}
                </a>
              ))}
            </div>
          ))}
        </div>
      </nav>
      <div className="sidebar-foot">
        KDD course project, BMSCE
        <br />
        Naukri seed · Adzuna API · Naukri HF dataset
      </div>
    </aside>
  );
}

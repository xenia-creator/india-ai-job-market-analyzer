// Small presentational components shared by all pages.
import type { ReactNode } from "react";
import { Icon } from "./Icon";

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: string;
  subtitle?: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <header className="page-header">
      <div>
        <h1 className="page-title">{title}</h1>
        {subtitle && <p className="page-subtitle">{subtitle}</p>}
      </div>
      {actions && <div className="row">{actions}</div>}
    </header>
  );
}

export function Card({
  title,
  subtitle,
  actions,
  children,
  flush = false,
}: {
  title?: ReactNode;
  subtitle?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  flush?: boolean;
}) {
  return (
    <section className="card">
      {(title || actions) && (
        <div className="card-header">
          <div>
            {title && <h2 className="card-title">{title}</h2>}
            {subtitle && <p className="card-subtitle">{subtitle}</p>}
          </div>
          {actions && <div className="row">{actions}</div>}
        </div>
      )}
      <div className={flush ? "card-body flush" : "card-body"}>{children}</div>
    </section>
  );
}

export function KpiCard({
  label,
  value,
  note,
  split,
}: {
  label: string;
  value: ReactNode;
  note?: ReactNode;
  split?: number; // 0..1, share drawn in the accent colour
}) {
  return (
    <section className="card">
      <div className="card-body">
        <div className="kpi-label">{label}</div>
        <div className="kpi-value">{value}</div>
        {split !== undefined && (
          <div className="split-bar" aria-hidden="true">
            <span style={{ flex: split }} />
            <span style={{ flex: 1 - split }} />
          </div>
        )}
        {note && <div className="kpi-note">{note}</div>}
      </div>
    </section>
  );
}

export function Chip({
  children,
  meta,
  accent = false,
  onRemove,
}: {
  children: ReactNode;
  meta?: ReactNode;
  accent?: boolean;
  onRemove?: () => void;
}) {
  return (
    <span className={accent ? "chip accent" : "chip"}>
      {children}
      {meta !== undefined && <span className="chip-meta">{meta}</span>}
      {onRemove && (
        <button type="button" onClick={onRemove} aria-label="Remove">
          <Icon name="close" size={12} />
        </button>
      )}
    </span>
  );
}

export function ProgressBar({ value, label }: { value: number; label: string }) {
  const pct = Math.max(0, Math.min(1, value)) * 100;
  return (
    <div
      className="progress"
      role="progressbar"
      aria-label={label}
      aria-valuenow={Math.round(pct)}
      aria-valuemin={0}
      aria-valuemax={100}
    >
      <span style={{ width: `${pct}%` }} />
    </div>
  );
}

export function SegmentedControl<T extends string>({
  options,
  value,
  onChange,
  label,
}: {
  options: { value: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
  label: string;
}) {
  return (
    <div className="segmented" role="radiogroup" aria-label={label}>
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={o.value === value}
          className={o.value === value ? "active" : ""}
          onClick={() => onChange(o.value)}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function Toggle({
  checked,
  onChange,
  label,
}: {
  checked: boolean;
  onChange: (checked: boolean) => void;
  label: string;
}) {
  return (
    <label className="toggle-row">
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        className={checked ? "toggle on" : "toggle"}
        onClick={() => onChange(!checked)}
      >
        <span />
      </button>
      {label}
    </label>
  );
}

export function Select<T extends string>({
  label,
  value,
  options,
  onChange,
  disabled,
}: {
  label: string;
  value: T;
  options: { value: T; label: string }[];
  onChange: (value: T) => void;
  disabled?: boolean;
}) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      <select
        className="select"
        value={value}
        disabled={disabled}
        onChange={(e) => onChange(e.target.value as T)}
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </label>
  );
}

export function Callout({
  children,
  tone = "warning",
}: {
  children: ReactNode;
  tone?: "warning" | "info";
}) {
  return (
    <div className={tone === "info" ? "callout info" : "callout"} role="note">
      <Icon name={tone === "info" ? "info" : "alert"} />
      <div>{children}</div>
    </div>
  );
}

export function Tip({ children, tip }: { children: ReactNode; tip: ReactNode }) {
  return (
    <span className="has-tip" tabIndex={0}>
      {children}
      <span className="tip" role="tooltip">
        {tip}
      </span>
    </span>
  );
}

export function Loading({ rows = 3, height = 16 }: { rows?: number; height?: number }) {
  return (
    <div className="stack" aria-busy="true" aria-label="Loading">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="skeleton" style={{ height, width: `${100 - i * 12}%` }} />
      ))}
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="state">{children}</div>;
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="state error" role="alert">
      <Icon name="alert" size={20} />
      <div>{message}</div>
      {onRetry && (
        <button type="button" className="btn sm" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

/** Render loading / error / content for one API state. */
/** Loading, error, empty and loaded states for one API call, the same on every page. */
export function Async<T>({
  state,
  children,
  rows,
  isEmpty,
  empty = "Nothing to show yet.",
}: {
  state: { data: T | null; error: string | null; loading: boolean; reload: () => void };
  children: (data: T) => ReactNode;
  rows?: number;
  isEmpty?: (data: T) => boolean;
  empty?: ReactNode;
}) {
  if (state.error) return <ErrorState message={state.error} onRetry={state.reload} />;
  if (state.loading || state.data === null) return <Loading rows={rows} />;
  if (isEmpty?.(state.data)) return <Empty>{empty}</Empty>;
  return <>{children(state.data)}</>;
}

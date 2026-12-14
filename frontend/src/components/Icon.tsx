// Simple 1.5px line icons drawn as inline SVG (no icon library, no emoji).

const PATHS: Record<string, string> = {
  dashboard: "M4 4h7v7H4zM13 4h7v4h-7zM13 10h7v10h-7zM4 13h7v7H4z",
  trends: "M3 17l6-6 4 4 8-8M15 7h6v6",
  cube: "M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3zM12 12l8-4.5M12 12v9M12 12L4 7.5",
  patterns:
    "M6 5a2 2 0 1 0 0 .01M18 5a2 2 0 1 0 0 .01M12 19a2 2 0 1 0 0 .01M8 5h8M7 7l4 10M17 7l-4 10",
  clusters:
    "M7 8a3 3 0 1 0 0-.01M17 7a2 2 0 1 0 0-.01M16 17a3 3 0 1 0 0-.01M7 17a2 2 0 1 0 0-.01",
  resume: "M14 3H6v18h12V7l-4-4zM14 3v4h4M9 12h6M9 16h6",
  pipeline: "M4 6h16M7 12h10M10 18h4",
  statistics: "M4 20h16M6 16v-4M10 16V8M14 16v-6M18 16V5",
  info: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 11v5M12 8h.01",
  alert: "M12 3l9.5 17h-19L12 3zM12 10v4M12 17h.01",
  upload: "M12 16V4M7 9l5-5 5 5M4 16v4h16v-4",
  close: "M6 6l12 12M18 6L6 18",
  up: "M12 19V5M5 12l7-7 7 7",
  down: "M12 5v14M19 12l-7 7-7-7",
  arrow: "M5 12h14M13 6l6 6-6 6",
  check: "M5 12l5 5 9-10",
  file: "M14 3H6v18h12V7l-4-4zM14 3v4h4",
};

export function Icon({ name, size = 16 }: { name: keyof typeof PATHS | string; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.5}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={PATHS[name] ?? PATHS.info} />
    </svg>
  );
}

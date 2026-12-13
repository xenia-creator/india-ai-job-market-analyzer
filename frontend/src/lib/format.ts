// Number formatting (Indian grouping: 9,453 / 1,23,456).

const integer = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });

export function fmtInt(value: number | null | undefined): string {
  return value === null || value === undefined ? "–" : integer.format(value);
}

export function fmtPct(value: number | null | undefined, digits = 1): string {
  return value === null || value === undefined ? "–" : `${(value * 100).toFixed(digits)}%`;
}

/** Yearly INR salary as lakhs: 1734461 -> "₹17.3 L". */
export function fmtLakh(value: number | null | undefined): string {
  return value === null || value === undefined ? "–" : `₹${(value / 100_000).toFixed(1)} L`;
}

export function fmtNum(value: number | null | undefined, digits = 2): string {
  return value === null || value === undefined ? "–" : value.toFixed(digits);
}

export function titleCase(text: string): string {
  const keep: Record<string, string> = {
    ml: "ML",
    nlp: "NLP",
    ai: "AI",
    "ai engineering": "AI engineering",
    "generative ai": "Generative AI",
    ALL: "All",
  };
  if (keep[text]) return keep[text];
  return text.charAt(0).toUpperCase() + text.slice(1);
}

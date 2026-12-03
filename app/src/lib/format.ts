/** Compact scientific number formatting for tables and readouts. */
export function fmt(v: unknown, digits = 4): string {
  if (v === null || v === undefined) return "—";
  if (typeof v === "string") return v;
  if (typeof v === "boolean") return v ? "yes" : "no";
  if (typeof v !== "number") return JSON.stringify(v);
  if (!Number.isFinite(v)) return Number.isNaN(v) ? "—" : v > 0 ? "∞" : "−∞";
  if (v === 0) return "0";
  const a = Math.abs(v);
  if (Number.isInteger(v) && a < 1e7) return String(v);
  if (a >= 1e5 || a < 1e-3) return v.toExponential(digits - 1).replace("e", "×10^").replace("+", "");
  return Number(v.toPrecision(digits)).toString();
}

export function fmtP(p: unknown): string {
  if (typeof p !== "number" || !Number.isFinite(p)) return "—";
  return p < 1e-4 ? "< 0.0001" : p.toFixed(4);
}

export function fmtCI(lo: unknown, hi: unknown, digits = 4): string {
  return lo === null || lo === undefined ? "—" : `[${fmt(lo, digits)}, ${fmt(hi, digits)}]`;
}

export function timestamp(d = new Date()): string {
  return d.toTimeString().slice(0, 8);
}

export function slug(s: string): string {
  return s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60) || "experiment";
}

// Small statistics used for drawing (the analysis workspace uses SciPy in the engine).

// Two-sided 95 % Student t quantiles for 1–30 degrees of freedom (standard tables).
const T95 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.16, 2.145, 2.131,
  2.12, 2.11, 2.101, 2.093, 2.086, 2.08, 2.074, 2.069, 2.064, 2.06, 2.056, 2.052, 2.048, 2.045, 2.042];

/** t quantile for a two-sided 95 % interval with `df` degrees of freedom. */
export function t95(df: number): number {
  if (df < 1) return NaN;
  if (df <= 30) return T95[Math.round(df) - 1];
  const z = 1.959963984540054, v = df; // Cornish–Fisher expansion, error < 1e-4 for df > 30
  return z + (z ** 3 + z) / (4 * v) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * v * v)
    + (3 * z ** 7 + 19 * z ** 5 + 17 * z ** 3 - 15 * z) / (384 * v ** 3);
}

/** Mean, 95 % t-interval of the mean and n over the non-NaN entries of `values`. */
export function meanCI(values: ArrayLike<number>): { mean: number; lo: number; hi: number; n: number; sd: number } {
  let n = 0, s = 0;
  for (let i = 0; i < values.length; i++) { const x = values[i]; if (!Number.isNaN(x)) { n++; s += x; } }
  if (n === 0) return { mean: NaN, lo: NaN, hi: NaN, n, sd: NaN };
  const m = s / n;
  if (n === 1) return { mean: m, lo: NaN, hi: NaN, n, sd: NaN };
  let ss = 0;
  for (let i = 0; i < values.length; i++) { const x = values[i]; if (!Number.isNaN(x)) ss += (x - m) ** 2; }
  const sd = Math.sqrt(ss / (n - 1));
  const h = t95(n - 1) * sd / Math.sqrt(n);
  return { mean: m, lo: m - h, hi: m + h, n, sd };
}

/** Flat component indices selected by `sel` (per-dimension index or "all") for dimension sizes `sizes`. */
export function componentIndices(sizes: number[], sel: (number | "all")[]): number[][] {
  let out: number[][] = [[]];
  sizes.forEach((n, d) => {
    const s = sel[d] ?? 0;
    const idx = s === "all" ? Array.from({ length: n }, (_, i) => i) : [Math.min(s, n - 1)];
    out = out.flatMap((prefix) => idx.map((i) => [...prefix, i]));
  });
  return out;
}

export function flatIndex(sizes: number[], ix: number[]): number {
  return ix.reduce((acc, i, d) => acc * sizes[d] + i, 0);
}

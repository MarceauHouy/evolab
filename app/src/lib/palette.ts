// Okabe–Ito colour-blind-safe palette: colours identify experimental groups, never decorate.
const GROUP = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#000000", "#F0E442"];
const GROUP_DARK = ["#56B4E9", "#E69F00", "#2EC4A0", "#E39AC7", "#F5C242", "#9AD3F5", "#E0E0E0", "#F0E442"];

export function groupColor(i: number, dark = false): string {
  const p = dark ? GROUP_DARK : GROUP;
  return p[i % p.length];
}

export function withAlpha(hex: string, a: number): string {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
}

/** Component colours when several components of one observable are shown for a single group. */
export function componentColor(i: number, dark = false): string {
  return groupColor(i + 1, dark);
}

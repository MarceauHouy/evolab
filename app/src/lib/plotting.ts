// Builds Plotly figures from run data. Visual grammar (kept identical in every view):
//   observed replicates   thin, translucent solid lines
//   estimate (mean ± CI)  thick solid line with a shaded 95 % confidence band
//   theory                dashed (deterministic) or dotted (expected value / ±2 SD) line
import type { ModelInfo, ObservableMeta, TheorySeries } from "../engine/types";
import type { RunData } from "../run";
import type { PlotSpec } from "../store";
import { groupColor, withAlpha } from "./palette";
import { componentIndices, flatIndex, meanCI } from "./stats";

export const MAX_REPLICATE_LINES = 40;

export interface Figure { data: any[]; layout: any; note: string; empty?: string }

export interface LegendInfo { series: { name: string; color: string }[]; styles: { kind: string; label: string; detail: string }[] }

// The on-screen key names each line style once; the full trace descriptions go into its tooltip.
const STYLE_LABEL: Record<string, string> = {
  rep: "replicates (observed)", mean: "mean ± 95% CI (estimate)", dash: "theory: deterministic", dot: "theory: expected value under drift",
};

const solid = (c: string) => {
  const m = /^rgba\((\d+),(\d+),(\d+),[\d.]+\)$/.exec(c ?? "");
  return m ? `rgb(${m[1]},${m[2]},${m[3]})` : c;
};

/** Compact legend for the plot header: one swatch per series and a key of the line styles present. */
export function legendOf(fig: Figure): LegendInfo {
  const series = new Map<string, string>();
  const styles = new Map<string, Set<string>>();
  for (const tr of fig.data) {
    if (!tr.name || tr.type === "heatmap") continue;
    const [name, kind] = tr.name.includes(" — ") ? tr.name.split(" — ") : ["", tr.name];
    const color = solid(tr.line?.color ?? tr.marker?.color);
    if (name && !series.has(name)) series.set(name, color);
    const k = kind.startsWith("replicates") ? "rep" : kind.startsWith("mean") ? "mean" : kind.startsWith("theory") ? (tr.line?.dash === "dot" ? "dot" : "dash")
      : tr.type === "histogram" ? "hist" : tr.mode === "markers" ? "marker" : "line";
    const key = STYLE_LABEL[k] ? k : `${k}:${kind}`;
    if (!styles.has(key)) styles.set(key, new Set());
    styles.get(key)!.add(kind);
  }
  return {
    series: [...series].map(([name, color]) => ({ name, color })),
    styles: [...styles].map(([key, kinds]) => {
      const kind = key.split(":")[0];
      return { kind, label: STYLE_LABEL[kind] ?? [...kinds][0], detail: [...kinds].join("\n") };
    }),
  };
}

interface Ctx { d: RunData; model: ModelInfo; dark: boolean }

function axisTitle(o: ObservableMeta) {
  return o.unit ? `${o.label} (${o.unit})` : o.label;
}

function themeLayout(dark: boolean) {
  const fg = dark ? "#d8d8d8" : "#222", grid = dark ? "#3a3c40" : "#e6e6e6", line = dark ? "#777" : "#444";
  const axis = () => ({ gridcolor: grid, zerolinecolor: grid, linecolor: line, mirror: true, showline: true, ticks: "outside", tickcolor: line,
    automargin: true, title: { text: "", font: { size: 12 } } });
  return {
    paper_bgcolor: dark ? "#26282b" : "#ffffff", plot_bgcolor: dark ? "#26282b" : "#ffffff",
    font: { family: "system-ui, -apple-system, Segoe UI, Noto Sans, DejaVu Sans, sans-serif", size: 11.5, color: fg },
    margin: { l: 56, r: 12, t: 22, b: 42 }, xaxis: axis(), yaxis: axis(), showlegend: false,
    legend: { orientation: "h", x: 0, y: -0.18, yanchor: "top", font: { size: 10.5 }, bgcolor: "rgba(0,0,0,0)" },
    hovermode: "closest", hoverlabel: { font: { family: "ui-monospace, monospace", size: 11 } },
  };
}

interface Series { gid: string; glabel: string; gi: number; comp: number; clabel: string }

function selectedSeries(ctx: Ctx, spec: PlotSpec, o: ObservableMeta, sel = spec.comps): Series[] {
  const groups = ctx.d.meta.groups.map((g, gi) => ({ ...g, gi })).filter((g) => !spec.group || g.id === spec.group);
  const out: Series[] = [];
  for (const g of groups) {
    const labels = g.dim_labels;
    const sizes = o.dims.map((dim) => labels[dim]?.length ?? 1);
    for (const ix of componentIndices(sizes, o.dims.map((dim) => sel[dim] ?? 0))) {
      const clabel = ix.map((i, k) => (sizes[k] > 1 ? labels[o.dims[k]]?.[i] ?? "" : "")).filter(Boolean).join(", ");
      out.push({ gid: g.id, glabel: g.label, gi: g.gi, comp: flatIndex(sizes, ix), clabel });
    }
  }
  return out;
}

function seriesColor(ctx: Ctx, all: Series[], s: Series, k: number) {
  const nGroups = new Set(all.map((x) => x.gid)).size;
  const nComps = all.length / Math.max(nGroups, 1);
  if (nGroups > 1 && nComps === 1) return groupColor(s.gi, ctx.dark);
  return groupColor(k, ctx.dark);
}

function seriesName(all: Series[], s: Series) {
  const nGroups = new Set(all.map((x) => x.gid)).size;
  return [nGroups > 1 || !s.clabel ? s.glabel : "", s.clabel].filter(Boolean).join(" · ");
}

function theoryFor(ctx: Ctx, gid: string, obs: string): TheorySeries[] {
  return ctx.d.theory?.[gid]?.series.filter((t) => t.observable === obs) ?? [];
}

function theoryComp(t: TheorySeries, comp: number, gen: number): number {
  const per = t.shape.slice(1).reduce((a, b) => a * b, 1);
  const v = t.data[gen * per + comp];
  return v === null || v === undefined ? NaN : v;
}

const nanToNull = (a: number[]) => a.map((v) => (Number.isFinite(v) ? v : null));

// ---------------------------------------------------------------------------------------------
function timeFigure(ctx: Ctx, spec: PlotSpec, o: ObservableMeta): Figure {
  const { d } = ctx;
  const T = d.generation;
  const R = d.R;
  const all = selectedSeries(ctx, spec, o);
  const data: any[] = [];
  const nRep = Math.min(R, MAX_REPLICATE_LINES);
  const showRep = spec.display !== "mean" && R > 0;
  const showMean = spec.display !== "replicates" && R > 1;
  // Long runs: draw at most ~1500 generations per line (statistics still use every generation).
  const stride = Math.max(1, Math.ceil((T + 1) / 1500));
  const gens: number[] = [];
  for (let t = 0; t <= T; t += stride) gens.push(t);
  if (gens[gens.length - 1] !== T) gens.push(T);
  all.forEach((s, k) => {
    const col = seriesColor(ctx, all, s, k);
    const name = seriesName(all, s);
    if (showRep) {
      const xs: (number | null)[] = [], ys: (number | null)[] = [];
      for (let r = 0; r < nRep; r++) {
        for (const t of gens) { xs.push(t); const v = d.value(s.gid, o.id, r, t, s.comp); ys.push(Number.isFinite(v) ? v : null); }
        xs.push(null); ys.push(null);
      }
      data.push({ type: "scatter", mode: "lines", x: xs, y: ys, name: `${name}${name ? " — " : ""}replicates (observed)`,
        legendgroup: `${k}`, line: { color: withAlpha(col, R === 1 ? 1 : nRep > 10 ? 0.28 : 0.45), width: R === 1 ? 1.8 : 1 },
        hovertemplate: `${name}<br>gen %{x}<br>${o.label} = %{y:.4g}<extra>replicate</extra>`, connectgaps: false });
    }
    if (showMean) {
      const m: number[] = [], lo: number[] = [], hi: number[] = [];
      const col_ = new Float64Array(R);
      for (const t of gens) {
        for (let r = 0; r < R; r++) col_[r] = d.value(s.gid, o.id, r, t, s.comp);
        const c = meanCI(col_);
        m.push(c.mean); lo.push(c.lo); hi.push(c.hi);
      }
      data.push({ type: "scatter", mode: "lines", x: [...gens, ...gens.slice().reverse()], y: nanToNull([...hi, ...lo.slice().reverse()]),
        fill: "toself", fillcolor: withAlpha(col, 0.16), line: { width: 0 }, hoverinfo: "skip", showlegend: false, legendgroup: `${k}` });
      data.push({ type: "scatter", mode: "lines", x: gens, y: nanToNull(m), name: `${name}${name ? " — " : ""}mean ± 95% CI (estimate)`,
        legendgroup: `${k}`, line: { color: col, width: 2.2 },
        customdata: gens.map((_, i) => [lo[i], hi[i]]),
        hovertemplate: `${name}<br>gen %{x}<br>mean = %{y:.4g}<br>95% CI [%{customdata[0]:.4g}, %{customdata[1]:.4g}]<extra>estimate</extra>` });
    }
    if (spec.theory) {
      const ths = theoryFor(ctx, s.gid, o.id);
      const exp = ths.find((t) => t.kind === "expectation");
      for (const th of ths) {
        const n = th.shape[0];
        const tg: number[] = [];
        for (let t = 0; t < n; t += stride) tg.push(t);
        if (tg[tg.length - 1] !== n - 1) tg.push(n - 1);
        if (th.kind === "variance") {
          if (!exp) continue;
          // Frequencies are bounded: the ±2 SD envelope is truncated to [0, 1].
          const bounded = o.unit === "" && /frequency/i.test(o.label);
          const clip = (v: number) => (bounded ? Math.min(1, Math.max(0, v)) : v);
          const up = tg.map((t) => clip(theoryComp(exp, s.comp, t) + 2 * Math.sqrt(theoryComp(th, s.comp, t))));
          const dn = tg.map((t) => clip(theoryComp(exp, s.comp, t) - 2 * Math.sqrt(theoryComp(th, s.comp, t))));
          data.push({ type: "scatter", mode: "lines", x: [...tg, null, ...tg], y: nanToNull([...up, NaN, ...dn]),
            name: `${name}${name ? " — " : ""}theory: expected ± 2 SD between replicates${bounded ? " (truncated to [0, 1])" : ""}`, legendgroup: `${k}`,
            line: { color: col, width: 1.2, dash: "dot" }, hoverinfo: "skip" });
          continue;
        }
        data.push({ type: "scatter", mode: "lines", x: tg, y: nanToNull(tg.map((t) => theoryComp(th, s.comp, t))),
          name: `${name}${name ? " — " : ""}theory: ${th.label}`, legendgroup: `${k}`,
          line: { color: col, width: 1.6, dash: th.kind === "expectation" ? "dot" : "dash" },
          hovertemplate: `${name}<br>gen %{x}<br>theory = %{y:.4g}<extra>${th.exact ? "exact" : "approximation"}</extra>` });
      }
    }
  });
  // Scheduled and live interventions as vertical markers.
  const shapes = interventionShapes(ctx);
  const layout: any = themeLayout(ctx.dark);
  layout.xaxis.title.text = "Generation";
  layout.xaxis.range = [0, d.G];
  layout.yaxis.title.text = axisTitle(o);
  if (spec.logY) layout.yaxis.type = "log";
  layout.shapes = shapes;
  const note = [
    showRep && R > nRep ? `Showing ${nRep} of ${R} replicate lines; the mean and CI use all ${R}.` : "",
    stride > 1 ? `Every ${stride}th generation drawn.` : "",
    showMean ? "Band: 95% t-interval of the mean over replicates." : "",
    spec.theory && all.some((s) => theoryFor(ctx, s.gid, o.id).length === 0) ? "No theoretical curve for this quantity." : "",
  ].filter(Boolean).join(" ");
  return { data, layout, note };
}

function interventionShapes(ctx: Ctx) {
  const ivs = [...ctx.d.meta.protocol.interventions, ...ctx.d.live];
  return ivs.map((iv) => ({ type: "line", xref: "x", yref: "paper", x0: iv.generation + 0.5, x1: iv.generation + 0.5, y0: 0, y1: 1,
    line: { color: ctx.dark ? "#999" : "#777", width: 1, dash: "dashdot" } }));
}

// ---------------------------------------------------------------------------------------------
function profileFigure(ctx: Ctx, spec: PlotSpec, o: ObservableMeta): Figure {
  const { d } = ctx;
  const t = Math.min(spec.gen ?? d.generation, d.generation);
  const dim = o.dims[0];
  const groups = d.meta.groups.map((g, gi) => ({ ...g, gi })).filter((g) => !spec.group || g.id === spec.group);
  const data: any[] = [];
  const R = d.R, nRep = Math.min(R, MAX_REPLICATE_LINES);
  for (const g of groups) {
    const labels = g.dim_labels[dim] ?? [];
    const C = labels.length;
    const x = labels.map((_, i) => i + 1);
    const col = groupColor(g.gi, ctx.dark);
    if (spec.display !== "mean") {
      const xs: (number | null)[] = [], ys: (number | null)[] = [];
      for (let r = 0; r < nRep; r++) {
        for (let c = 0; c < C; c++) { xs.push(c + 1); const v = d.value(g.id, o.id, r, t, c); ys.push(Number.isFinite(v) ? v : null); }
        xs.push(null); ys.push(null);
      }
      data.push({ type: "scatter", mode: "lines", x: xs, y: ys, name: `${g.label} — replicates (observed)`, legendgroup: g.id,
        line: { color: withAlpha(col, R === 1 ? 1 : 0.35), width: 1 }, hovertemplate: `${g.label}<br>${dim} %{x}<br>%{y:.4g}<extra>replicate</extra>` });
    }
    if (spec.display !== "replicates" && R > 1) {
      const st = x.map((_, c) => meanCI(Array.from({ length: R }, (_, r) => d.value(g.id, o.id, r, t, c))));
      data.push({ type: "scatter", mode: "lines", x: [...x, ...x.slice().reverse()], y: nanToNull([...st.map((s) => s.hi), ...st.map((s) => s.lo).reverse()]),
        fill: "toself", fillcolor: withAlpha(col, 0.16), line: { width: 0 }, hoverinfo: "skip", showlegend: false, legendgroup: g.id });
      data.push({ type: "scatter", mode: "lines+markers", x, y: nanToNull(st.map((s) => s.mean)), name: `${g.label} — mean ± 95% CI (estimate)`,
        legendgroup: g.id, line: { color: col, width: 2.2 }, marker: { size: 4 } });
    }
    if (spec.theory) {
      for (const th of theoryFor(ctx, g.id, o.id)) {
        if (th.kind !== "deterministic") continue;
        const tt = Math.min(t, th.shape[0] - 1);
        data.push({ type: "scatter", mode: "lines", x, y: nanToNull(x.map((_, c) => theoryComp(th, c, tt))),
          name: `${g.label} — theory: ${th.label}`, legendgroup: g.id, line: { color: col, width: 1.6, dash: "dash" } });
      }
    }
  }
  const layout: any = themeLayout(ctx.dark);
  layout.xaxis.title.text = dim === "column" ? "Column (distance along the x axis, cells)" : dim;
  layout.yaxis.title.text = axisTitle(o);
  if (spec.logY) layout.yaxis.type = "log";
  return { data, layout, note: `Generation ${t}.${R > nRep && spec.display !== "mean" ? ` Showing ${nRep} of ${R} replicate profiles.` : ""}` };
}

// ---------------------------------------------------------------------------------------------
function snapshotAt(ctx: Ctx, gid: string, obs: string, replicate: number, gen: number | null) {
  const list = (ctx.d.snaps[gid]?.[obs] ?? []).filter((s) => s.replicate === replicate);
  if (!list.length) return null;
  const target = gen ?? Infinity;
  let best = list[0];
  for (const s of list) if (s.generation <= target && s.generation >= best.generation) best = s;
  return best;
}

export function snapshotGenerations(d: RunData, gid: string, obs: string): number[] {
  return [...new Set((d.snaps[gid]?.[obs] ?? []).map((s) => s.generation))].sort((a, b) => a - b);
}

function mapFigure(ctx: Ctx, spec: PlotSpec, o: ObservableMeta): Figure {
  const gid = spec.group ?? ctx.d.meta.groups[0].id;
  const s = snapshotAt(ctx, gid, o.id, spec.replicate, spec.gen);
  const layout: any = themeLayout(ctx.dark);
  if (!s) return { data: [], layout, note: "", empty: "No snapshot recorded yet." };
  const [H, W] = s.shape;
  const z = Array.from({ length: H }, (_, y) => Array.from(s.data.subarray(y * W, (y + 1) * W), (v) => (Number.isFinite(v) ? v : null)));
  const isFreq = o.unit === "" && o.id.startsWith("p");
  const data = [{ type: "heatmap", z, x: Array.from({ length: W }, (_, i) => i + 1), y: Array.from({ length: H }, (_, i) => i + 1),
    colorscale: isFreq ? "RdBu" : "Viridis", reversescale: false, zmin: isFreq ? 0 : undefined, zmax: isFreq ? 1 : undefined,
    colorbar: { title: { text: axisTitle(o), side: "right" }, thickness: 12, outlinewidth: 0 },
    hovertemplate: `x %{x}, y %{y}<br>${o.label} = %{z:.4g}<extra></extra>`, hoverongaps: false }];
  layout.xaxis.title.text = "x (cells)";
  layout.yaxis.title.text = "y (cells)";
  layout.yaxis.scaleanchor = "x";
  layout.yaxis.autorange = "reversed";
  layout.xaxis.constrain = layout.yaxis.constrain = "domain";
  layout.xaxis.showgrid = layout.yaxis.showgrid = false;
  layout.xaxis.mirror = layout.yaxis.mirror = false;
  const glabel = ctx.d.meta.groups.find((g) => g.id === gid)?.label;
  return { data, layout, note: `${glabel}, replicate ${spec.replicate + 1}, generation ${s.generation}.${isFreq ? " Blank cells are unoccupied (frequency undefined)." : ""}` };
}

function distFigure(ctx: Ctx, spec: PlotSpec, o: ObservableMeta): Figure {
  const groups = ctx.d.meta.groups.map((g, gi) => ({ ...g, gi })).filter((g) => !spec.group || g.id === spec.group);
  const data: any[] = [];
  let gen = -1;
  for (const g of groups) {
    const s = snapshotAt(ctx, g.id, o.id, spec.replicate, spec.gen);
    if (!s) continue;
    gen = s.generation;
    data.push({ type: "histogram", x: Array.from(s.data), name: `${g.label} (observed, n = ${s.data.length})`, opacity: groups.length > 1 ? 0.55 : 0.85,
      marker: { color: groupColor(g.gi, ctx.dark), line: { color: ctx.dark ? "#26282b" : "#fff", width: 0.5 } }, nbinsx: 40 });
  }
  const layout: any = themeLayout(ctx.dark);
  if (!data.length) return { data, layout, note: "", empty: "No snapshot recorded yet (extinct populations have none)." };
  layout.barmode = "overlay";
  layout.xaxis.title.text = axisTitle(o);
  layout.yaxis.title.text = "Number of individuals";
  return { data, layout, note: `Replicate ${spec.replicate + 1}, generation ${gen}.` };
}

function phaseFigure(ctx: Ctx, spec: PlotSpec, ox: ObservableMeta, oy: ObservableMeta): Figure {
  const { d } = ctx;
  const T = d.generation;
  const xs = selectedSeries(ctx, spec, ox), ys = selectedSeries(ctx, spec, oy, spec.compsY ?? {});
  const data: any[] = [];
  const nRep = Math.min(d.R, MAX_REPLICATE_LINES);
  xs.forEach((sx, k) => {
    const sy = ys.find((s) => s.gid === sx.gid) ?? ys[k];
    if (!sy) return;
    const col = groupColor(new Set(xs.map((s) => s.gid)).size > 1 ? sx.gi : k, ctx.dark);
    const X: (number | null)[] = [], Y: (number | null)[] = [];
    for (let r = 0; r < nRep; r++) {
      for (let t = 0; t <= T; t++) {
        const a = d.value(sx.gid, ox.id, r, t, sx.comp), b = d.value(sy.gid, oy.id, r, t, sy.comp);
        X.push(Number.isFinite(a) ? a : null); Y.push(Number.isFinite(b) ? b : null);
      }
      X.push(null); Y.push(null);
    }
    data.push({ type: "scatter", mode: "lines", x: X, y: Y, name: `${sx.glabel} — replicates (observed)`, line: { color: withAlpha(col, 0.5), width: 1 } });
    const end = Array.from({ length: nRep }, (_, r) => [d.value(sx.gid, ox.id, r, T, sx.comp), d.value(sy.gid, oy.id, r, T, sy.comp)]);
    data.push({ type: "scatter", mode: "markers", x: end.map((e) => e[0]), y: end.map((e) => e[1]), name: `${sx.glabel} — generation ${T}`,
      marker: { color: col, size: 6, symbol: "circle" } });
    if (spec.theory) {
      const tx = theoryFor(ctx, sx.gid, ox.id).find((t) => t.kind === "deterministic");
      const ty = theoryFor(ctx, sy.gid, oy.id).find((t) => t.kind === "deterministic");
      if (tx && ty) {
        const n = Math.min(tx.shape[0], ty.shape[0]);
        const tg = Array.from({ length: n }, (_, t) => t);
        data.push({ type: "scatter", mode: "lines", x: nanToNull(tg.map((t) => theoryComp(tx, sx.comp, t))), y: nanToNull(tg.map((t) => theoryComp(ty, sy.comp, t))),
          name: `${sx.glabel} — theory: deterministic trajectory`, line: { color: col, width: 1.6, dash: "dash" } });
      }
    }
  });
  // Kirkpatrick (1982): the line of equilibria in the (p, t) plane.
  if (spec.theory && ctx.model.id === "sexual_selection") {
    const gid = xs[0]?.gid;
    const vals = Object.fromEntries((d.theory?.[gid ?? ""]?.values ?? []).map((v) => [v.id, v.value]));
    if (typeof vals.p_low === "number" && typeof vals.p_high === "number") {
      const pt = { p: [vals.p_low, vals.p_high], t: [0, 1] } as Record<string, number[]>;
      if (pt[ox.id] && pt[oy.id]) data.push({ type: "scatter", mode: "lines", x: pt[ox.id], y: pt[oy.id], name: "theory: line of equilibria (Kirkpatrick 1982)",
        line: { color: ctx.dark ? "#ddd" : "#111", width: 1.6, dash: "dash" } });
    }
  }
  const layout: any = themeLayout(ctx.dark);
  layout.xaxis.title.text = axisTitle(ox);
  layout.yaxis.title.text = axisTitle(oy);
  return { data, layout, note: d.R > nRep ? `Showing ${nRep} of ${d.R} replicate trajectories.` : "" };
}

export function buildFigure(d: RunData, model: ModelInfo, spec: PlotSpec, dark: boolean): Figure {
  const ctx = { d, model, dark };
  const o = model.observables.find((x) => x.id === spec.obs);
  const layout: any = themeLayout(dark);
  if (!o) return { data: [], layout, note: "", empty: "Choose a quantity to plot." };
  switch (spec.view) {
    case "profile": return o.dims.length ? profileFigure(ctx, spec, o) : timeFigure(ctx, spec, o);
    case "map": return mapFigure(ctx, spec, o);
    case "dist": return distFigure(ctx, spec, o);
    case "phase": {
      const oy = model.observables.find((x) => x.id === spec.obsY) ?? o;
      return phaseFigure(ctx, spec, o, oy);
    }
    default: return timeFigure(ctx, spec, o);
  }
}

/** The plotted numbers in long format, for "export plotted data". `segment` numbers the replicate lines within a trace. */
export function figureCsv(fig: Figure): string {
  const esc = (s: string) => (/[",\n]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s);
  const rows = ["trace,segment,x,y,z"];
  for (const tr of fig.data) {
    if (tr.showlegend === false) continue; // confidence-band polygons duplicate the CI shown in hover
    if (tr.type === "heatmap") {
      tr.z.forEach((row: (number | null)[], y: number) => row.forEach((v, x) => rows.push(`heatmap,0,${x + 1},${y + 1},${v ?? ""}`)));
      continue;
    }
    const xs = tr.x ?? [], ys = tr.y ?? [];
    let seg = 0;
    for (let i = 0; i < Math.max(xs.length, ys.length); i++) {
      if (xs[i] === null && ys[i] === null) { seg++; continue; }
      rows.push(`${esc(tr.name ?? "")},${seg},${xs[i] ?? ""},${ys[i] ?? ""},`);
    }
  }
  return rows.join("\n");
}

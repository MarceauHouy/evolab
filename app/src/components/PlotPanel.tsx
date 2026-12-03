// One plot cell: quantity / component / display controls, a Plotly chart and export buttons.
import { useEffect, useMemo, useRef, useState } from "react";
import Plotly from "plotly.js-dist-min";
import { app, log, plotFor, type PlotSpec, type View } from "../store";
import { run } from "../run";
import { buildFigure, figureCsv, legendOf, snapshotGenerations, type LegendInfo } from "../lib/plotting";
import { dataUrlToBytes, saveFile } from "../lib/files";
import { slug } from "../lib/format";
import { Icon } from "./Icons";
import type { ModelInfo } from "../engine/types";

const VIEW_LABEL: Record<View, string> = { time: "Over time", profile: "Spatial profile", map: "Map", dist: "Distribution", phase: "Phase plane" };

export function PlotPanel({ index, model }: { index: number; model: ModelInfo }) {
  const spec = app.use((s) => s.plots[index]);
  const theme = app.use((s) => s.theme);
  const version = run.use((s) => s.version);
  const status = run.use((s) => s.status);
  const d = run.use((s) => s.data);
  const div = useRef<HTMLDivElement>(null);
  const [note, setNote] = useState("");
  const [legend, setLegend] = useState<LegendInfo | null>(null);
  const [empty, setEmpty] = useState<string | null>(null);
  const lastDraw = useRef(0);
  const drawCost = useRef(0);
  const pending = useRef<number | null>(null);

  const set = (patch: Partial<PlotSpec>) => app.set((s) => ({ plots: s.plots.map((p, i) => (i === index ? { ...p, ...patch } : p)) }));
  const o = model.observables.find((x) => x.id === spec?.obs);

  useEffect(() => {
    const el = div.current;
    if (!el || !spec) return;
    const draw = () => {
      pending.current = null;
      lastDraw.current = performance.now();
      if (!d) { Plotly.purge(el); setLegend(null); setEmpty("Run the experiment to see results (Simulation › Run, F5)."); setNote(""); return; }
      const fig = buildFigure(d, model, spec, theme === "dark");
      setEmpty(fig.empty ?? null);
      setNote(fig.note);
      setLegend(legendOf(fig));
      const t0 = performance.now();
      Plotly.react(el, fig.data, { ...fig.layout, uirevision: `${spec.obs}|${spec.view}|${spec.obsY}|${spec.logY}` },
        { responsive: true, displaylogo: false, modeBarButtonsToRemove: ["select2d", "lasso2d", "toImage"], doubleClick: "reset" });
      drawCost.current = performance.now() - t0;
    };
    // While running, redraw at most ~6 times per second and spend at most ~1/4 of the time drawing.
    const minGap = status === "running" ? Math.max(160, 4 * drawCost.current) : 0;
    const wait = Math.max(0, lastDraw.current + minGap - performance.now());
    if (pending.current !== null) clearTimeout(pending.current);
    pending.current = window.setTimeout(draw, wait);
    return () => { if (pending.current !== null) clearTimeout(pending.current); };
  }, [spec, version, theme, d, model, status]);

  useEffect(() => {
    const el = div.current;
    if (!el) return;
    const ro = new ResizeObserver(() => { if ((el as any).data) Plotly.Plots.resize(el); });
    ro.observe(el);
    return () => { ro.disconnect(); Plotly.purge(el); };
  }, []);

  const snapGens = useMemo(() => (d && o?.kind === "snapshot" ? snapshotGenerations(d, spec.group ?? d.meta.groups[0].id, o.id) : []), [d, o, spec?.group, version]); // eslint-disable-line
  if (!spec) return null;

  const exportImage = async (format: "png" | "svg") => {
    const el = div.current;
    if (!el || !(el as any).data) return log("warn", "Nothing to export yet.");
    // Exported figures carry the full Plotly legend (the on-screen legend is HTML).
    const fig = buildFigure(d!, model, spec, theme === "dark");
    const o2 = model.observables.find((x) => x.id === spec.obs);
    const layout = { ...fig.layout, showlegend: true, margin: { ...fig.layout.margin, b: 150, t: 40 },
      title: { text: `${d!.meta.protocol.title} — ${o2?.label ?? spec.obs}`, font: { size: 13 }, x: 0.01 } };
    const url = await Plotly.toImage({ data: fig.data, layout }, { format, width: 1200, height: 800, scale: format === "png" ? 2 : 1 });
    const name = `${slug(d?.meta.protocol.title ?? "plot")}-${spec.obs}.${format}`;
    const path = await saveFile(name, format === "svg" ? decodeURIComponent(url.split(",")[1]) : dataUrlToBytes(url), [{ name: format.toUpperCase(), extensions: [format] }]);
    if (path) log("info", `Figure exported: ${path}`);
  };
  const exportData = async () => {
    if (!d) return;
    const csv = figureCsv(buildFigure(d, model, spec, theme === "dark"));
    const path = await saveFile(`${slug(d.meta.protocol.title)}-${spec.obs}-plotted.csv`, csv, [{ name: "CSV", extensions: ["csv"] }]);
    if (path) log("info", `Plotted data exported: ${path}`);
  };

  const series = model.observables.filter((x) => x.kind === "series");
  const groupsMeta = d?.meta.groups ?? [];
  const dimLabels = groupsMeta.find((g) => g.id === (spec.group ?? groupsMeta[0]?.id))?.dim_labels ?? {};
  const views: View[] = o?.kind === "snapshot" ? [o.id.endsWith("map") ? "map" : "dist"] : o?.dims.includes("column") ? ["profile", "time", "phase"] : ["time", "phase"];
  const R = d?.R ?? 1;

  return (
    <div className="plot-cell">
      <div className="plot-bar">
        <select aria-label="Quantity" value={spec.obs} onChange={(e) => {
          const np = plotFor(model, e.target.value);
          set({ ...np, display: spec.display, theory: spec.theory, group: spec.group, replicate: spec.replicate });
        }}>
          {[...new Set(model.observables.map((x) => x.category))].map((cat) => (
            <optgroup key={cat} label={cat}>
              {model.observables.filter((x) => x.category === cat).map((x) => <option key={x.id} value={x.id}>{x.label}{x.unit ? ` (${x.unit})` : ""}</option>)}
            </optgroup>
          ))}
        </select>
        {views.length > 1 && (
          <select aria-label="View" value={spec.view} onChange={(e) => set({ view: e.target.value as View, obsY: spec.obsY ?? series.find((x) => x.id !== spec.obs)?.id })}>
            {views.map((v) => <option key={v} value={v}>{VIEW_LABEL[v]}</option>)}
          </select>
        )}
        {o?.dims.filter((dim) => !(spec.view === "profile" && dim === o.dims[0])).map((dim) => {
          const labels = dimLabels[dim] ?? [];
          if (labels.length <= 1) return null;
          return (
            <select key={dim} aria-label={dim} value={String(spec.comps[dim] ?? 0)}
              onChange={(e) => set({ comps: { ...spec.comps, [dim]: e.target.value === "all" ? "all" : Number(e.target.value) } })}>
              <option value="all">all {dim}s</option>
              {labels.map((l, i) => <option key={i} value={i}>{l}</option>)}
            </select>
          );
        })}
        {spec.view === "phase" && (
          <select aria-label="Y quantity" value={spec.obsY} onChange={(e) => set({ obsY: e.target.value, compsY: {} })}>
            {series.map((x) => <option key={x.id} value={x.id}>y: {x.label}</option>)}
          </select>
        )}
        {groupsMeta.length > 1 && (
          <select aria-label="Group" value={spec.group ?? ""} onChange={(e) => set({ group: e.target.value || null })}>
            {spec.view !== "map" && <option value="">All groups</option>}
            {groupsMeta.map((g) => <option key={g.id} value={g.id}>{g.label}</option>)}
          </select>
        )}
        {(spec.view === "map" || spec.view === "dist") && R > 1 && (
          <select aria-label="Replicate" value={spec.replicate} onChange={(e) => set({ replicate: Number(e.target.value) })}>
            {Array.from({ length: Math.min(R, 200) }, (_, r) => <option key={r} value={r}>replicate {r + 1}</option>)}
          </select>
        )}
        {(spec.view === "map" || spec.view === "dist" || spec.view === "profile") && d && (
          <label className="faint" title="Generation shown (latest when the slider is at the right end)">
            gen.
            <input type="range" aria-label="Generation shown" min={0} max={Math.max(1, d.generation)} style={{ width: 90 }}
              value={spec.gen ?? d.generation}
              onChange={(e) => {
                let g = Number(e.target.value);
                if (snapGens.length && spec.view !== "profile") g = snapGens.reduce((b, x) => (Math.abs(x - g) < Math.abs(b - g) ? x : b), snapGens[0]);
                set({ gen: g >= d.generation ? null : g });
              }} />
            <span className="mono">{spec.gen ?? d.generation}</span>
          </label>
        )}
        {(spec.view === "time" || spec.view === "profile") && R > 1 && (
          <select aria-label="Display" value={spec.display} onChange={(e) => set({ display: e.target.value as PlotSpec["display"] })}>
            <option value="both">replicates + mean</option><option value="replicates">replicates</option><option value="mean">mean ± CI</option>
          </select>
        )}
        {spec.view !== "map" && spec.view !== "dist" && (
          <label className="faint" title="Overlay theoretical predictions"><input type="checkbox" checked={spec.theory} onChange={(e) => set({ theory: e.target.checked })} />theory</label>
        )}
        {(spec.view === "time" || spec.view === "profile") && (
          <label className="faint"><input type="checkbox" checked={spec.logY} onChange={(e) => set({ logY: e.target.checked })} />log y</label>
        )}
        <span style={{ flex: 1 }} />
        <button className="tool" title="Export figure as PNG" aria-label="Export PNG" onClick={() => exportImage("png")}><Icon.Image /></button>
        <button className="tool" title="Export figure as SVG (vector)" aria-label="Export SVG" onClick={() => exportImage("svg")}><span style={{ fontSize: 9.5, fontWeight: 700 }}>SVG</span></button>
        <button className="tool" title="Export the plotted numbers as CSV" aria-label="Export plotted data" onClick={exportData}><Icon.Csv /></button>
      </div>
      {legend && (legend.series.length > 0 || legend.styles.length > 0) && (
        <div className="plot-legend">
          {/* line-style key first, so observed / estimate / theory stays visible when the series list scrolls */}
          {legend.styles.map((s) => <span key={s.label} className="faint" title={s.detail}><i className={`ls ${s.kind}`} />{s.label}</span>)}
          {legend.styles.length > 0 && legend.series.length > 0 && <span className="lbreak" />}
          {legend.series.map((s) => <span key={s.name}><i className="sw" style={{ background: s.color }} />{s.name}</span>)}
        </div>
      )}
      <div className="plot-area">
        <div ref={div} style={{ position: "absolute", inset: 0 }} aria-label={o ? `Plot of ${o.label}` : "Plot"} role="img" />
        {empty && <div className="plot-empty">{empty}</div>}
      </div>
      {note && <div className="plot-note" title={note}>{note}</div>}
      {o?.description && !note && <div className="plot-note" title={o.description}>{o.description}</div>}
    </div>
  );
}

export function SimulationView() {
  const p = app.use((s) => s.protocol);
  const n = app.use((s) => s.layout.plots);
  const plots = app.use((s) => s.plots);
  const d = run.use((s) => s.data);
  const info = app.use((s) => s.info);
  const model = info?.models.find((m) => m.id === (d?.meta.protocol.model.id ?? p?.model.id));
  if (!model) return <div className="pad muted">Open an experiment from the Library to begin.</div>;
  const shown = plots.slice(0, n);
  return (
    <div className={`plot-grid n${n}`}>
      {shown.map((_, i) => <PlotPanel key={i} index={i} model={model} />)}
    </div>
  );
}

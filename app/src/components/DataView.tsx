// Data table: the recorded numbers of one quantity, generation by generation.
import { useState } from "react";
import { app, modelOf } from "../store";
import { exportCsv, run } from "../run";
import { fmt } from "../lib/format";
import { meanCI } from "../lib/stats";

const PAGE = 250;

export function DataView() {
  const d = run.use((s) => s.data);
  run.use((s) => s.version);
  const status = run.use((s) => s.status);
  const model = modelOf(d?.meta.protocol ?? app.get().protocol);
  const [obs, setObs] = useState("");
  const [gid, setGid] = useState("");
  const [comp, setComp] = useState(0);
  const [page, setPage] = useState(0);
  if (!d || !model) return <div className="pad muted">No data yet. Run an experiment or open a saved run (File › Open run).</div>;
  const series = model.observables.filter((o) => o.kind === "series");
  const o = series.find((x) => x.id === obs) ?? series.find((x) => x.id === model.default_plots[0]) ?? series[0];
  const g = d.meta.groups.find((x) => x.id === gid) ?? d.meta.groups[0];
  const b = d.series[g.id]?.[o.id];
  const labels = d.dimLabels(g.id);
  const compNames: string[] = [];
  const rec = (k: number, pre: string[]) => { if (k === o.dims.length) { compNames.push(pre.join(", ")); return; } (labels[o.dims[k]] ?? [""]).forEach((l) => rec(k + 1, [...pre, l])); };
  rec(0, []);
  const c = Math.min(comp, (b?.comps ?? 1) - 1);
  const T = d.generation;
  const pages = Math.ceil((T + 1) / PAGE);
  const pg = Math.min(page, pages - 1);
  const repCols = Math.min(d.R, 20);
  const rows = Array.from({ length: Math.min(PAGE, T + 1 - pg * PAGE) }, (_, i) => pg * PAGE + i);
  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%" }}>
      <div className="row" style={{ padding: "4px 8px", borderBottom: "1px solid var(--border)", background: "var(--panel-2)" }}>
        <select aria-label="Quantity" style={{ width: "auto" }} value={o.id} onChange={(e) => { setObs(e.target.value); setComp(0); }}>
          {series.map((x) => <option key={x.id} value={x.id}>{x.label}{x.unit ? ` (${x.unit})` : ""}</option>)}</select>
        {compNames.length > 1 && <select aria-label="Component" style={{ width: "auto" }} value={c} onChange={(e) => setComp(Number(e.target.value))}>
          {compNames.map((n, i) => <option key={i} value={i}>{n}</option>)}</select>}
        {d.meta.groups.length > 1 && <select aria-label="Group" style={{ width: "auto" }} value={g.id} onChange={(e) => setGid(e.target.value)}>
          {d.meta.groups.map((x) => <option key={x.id} value={x.id}>{x.label}</option>)}</select>}
        <span className="faint">{d.R > repCols ? `First ${repCols} of ${d.R} replicates shown; mean and SD use all.` : ""}</span>
        <span style={{ flex: 1 }} />
        {pages > 1 && <span className="row"><button className="btn small" disabled={pg === 0} onClick={() => setPage(pg - 1)}>‹</button>
          <span className="faint">generations {pg * PAGE}–{Math.min(T, (pg + 1) * PAGE - 1)}</span>
          <button className="btn small" disabled={pg >= pages - 1} onClick={() => setPage(pg + 1)}>›</button></span>}
        <button className="btn small" disabled={status === "running"} onClick={() => exportCsv([o.id])}>Export this quantity (CSV)</button>
        {d.meta.groups.length > 1 && <button className="btn small" disabled={status === "running"} onClick={() => exportCsv(null, [g.id])}>Export this group (CSV)</button>}
        <button className="btn small" disabled={status === "running"} onClick={() => exportCsv(null)}>Export all (CSV)</button>
      </div>
      <div style={{ flex: 1, overflow: "auto" }}>
        <table className="grid">
          <thead><tr><th className="num">Generation</th><th className="num">Mean</th><th className="num">SD</th><th className="num">n</th>
            {Array.from({ length: repCols }, (_, r) => <th key={r} className="num">Rep. {r + 1}</th>)}</tr></thead>
          <tbody>{rows.map((t) => {
            const vals = Array.from({ length: d.R }, (_, r) => d.value(g.id, o.id, r, t, c));
            const s = meanCI(vals);
            return <tr key={t}><td className="num">{t}</td><td className="num">{fmt(s.mean, 5)}</td><td className="num">{fmt(s.sd, 4)}</td><td className="num">{s.n}</td>
              {vals.slice(0, repCols).map((v, r) => <td key={r} className="num">{fmt(v, 5)}</td>)}</tr>;
          })}</tbody>
        </table>
      </div>
      <div className="plot-note">{o.label}{o.unit ? ` (${o.unit})` : ""}: {o.description || "observed values recorded each generation."} Undefined values (e.g. a frequency in an extinct population) are shown as —.</div>
    </div>
  );
}

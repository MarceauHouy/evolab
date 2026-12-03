// Analysis workspace: statistics computed by the engine (SciPy), with every number labelled
// observed / estimate / theory, and a standing caution against reading significance as causation.
import { useEffect, useRef, useState } from "react";
import Plotly from "plotly.js-dist-min";
import { app, log, modelOf } from "../store";
import { run, type RunData } from "../run";
import { engine } from "../engine/client";
import { fmt, fmtCI, fmtP, slug } from "../lib/format";
import { groupColor, withAlpha } from "../lib/palette";
import { saveFile } from "../lib/files";
import type { ModelInfo } from "../engine/types";

export type AnalysisKind = "summary" | "timeseries" | "regression" | "fixation" | "ne" | "breeder";
const KINDS: { id: AnalysisKind; label: string; help: string; models?: string[] }[] = [
  { id: "summary", label: "Compare groups at a generation", help: "Distribution of a quantity across replicates in each group, with differences from the control group, confidence intervals, effect sizes and tests." },
  { id: "timeseries", label: "Mean trajectory with CI", help: "Mean over replicates at each generation with a 95% confidence interval of the mean." },
  { id: "regression", label: "Linear regression", help: "Least-squares regression of a quantity on generation or on another quantity, with the slope's confidence interval." },
  { id: "fixation", label: "Fixation and loss", help: "Proportion of replicates in which the focal allele fixed (Wilson CI) compared with the theoretical fixation probability.", models: ["wf_locus", "moran", "multilocus"] },
  { id: "ne", label: "Effective population size", help: "Estimate N_e from the rate of decline of mean heterozygosity and compare it with the census size.", models: ["wf_locus", "moran", "multilocus"] },
  { id: "breeder", label: "Breeder's equation", help: "Observed response to selection versus the breeder's equation R = h²S and the Robertson–Price identity; realised heritability.", models: ["quantitative"] },
];


interface Var { obs: string; component: number }

function VarPicker({ model, d, value, onChange, label }: { model: ModelInfo; d: RunData; value: Var; onChange: (v: Var) => void; label: string }) {
  const series = model.observables.filter((o) => o.kind === "series");
  const o = series.find((x) => x.id === value.obs);
  const labels = d.dimLabels(d.meta.groups[0].id);
  const comps: string[] = [];
  if (o?.dims.length) {
    const lists = o.dims.map((dim) => labels[dim] ?? [""]);
    const rec = (k: number, pre: string[]) => { if (k === lists.length) { comps.push(pre.join(", ")); return; } lists[k].forEach((l) => rec(k + 1, [...pre, l])); };
    rec(0, []);
  }
  return (
    <div className="field"><span className="flabel">{label}</span>
      <div className="stack" style={{ gap: 3 }}>
        <select aria-label={label} value={value.obs} onChange={(e) => onChange({ obs: e.target.value, component: 0 })}>
          {series.map((x) => <option key={x.id} value={x.id}>{x.label}{x.unit ? ` (${x.unit})` : ""}</option>)}
        </select>
        {comps.length > 1 && <select aria-label={`${label} component`} value={value.component} onChange={(e) => onChange({ ...value, component: Number(e.target.value) })}>
          {comps.map((c, i) => <option key={i} value={i}>{c}</option>)}</select>}
      </div>
    </div>
  );
}

export function AnalysisView() {
  const d = run.use((s) => s.data);
  const status = run.use((s) => s.status);
  const kindReq = app.use((s) => s.dialog?.kind === "analysis" ? (s.dialog.props?.kind as AnalysisKind) : null);
  const model = modelOf(d?.meta.protocol ?? null);
  const [kind, setKind] = useState<AnalysisKind>("summary");
  const [v, setV] = useState<Var>({ obs: "", component: 0 });
  const [x, setX] = useState<Var | null>(null);
  const [gen, setGen] = useState<number | null>(null);
  const [range, setRange] = useState<[number, number | null]>([0, null]);
  const [logY, setLogY] = useState(false);
  const [groups, setGroups] = useState<string[] | null>(null);
  const [result, setResult] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => { if (kindReq) { setKind(kindReq); app.set({ dialog: null }); } }, [kindReq]);
  useEffect(() => {
    if (model && !model.observables.some((o) => o.id === v.obs)) setV({ obs: model.default_plots[0] ?? model.observables[0].id, component: 0 });
    setResult(null);
  }, [model]); // eslint-disable-line

  if (!d || !model) return <div className="pad muted">Run an experiment (or open a saved run) to analyse its results.</div>;
  const available = KINDS.filter((k) => !k.models || k.models.includes(model.id));
  const k = KINDS.find((q) => q.id === kind)!;
  const usable = !k.models || k.models.includes(model.id);

  const go = async () => {
    const req: Record<string, unknown> = { kind, groups };
    if (kind === "summary") Object.assign(req, { var: v, generation: gen });
    if (kind === "timeseries") Object.assign(req, { var: v });
    if (kind === "regression") Object.assign(req, { y: v, x, gen_from: range[0], gen_to: range[1], log_y: logY });
    if (kind === "ne") Object.assign(req, { gen_from: range[0], gen_to: range[1] });
    setBusy(true); setError(null);
    try {
      const r = await engine.call("analyze", { request: req });
      setResult({ ...r, request: req, generationAtAnalysis: d.generation });
      log("info", `Analysis: ${k.label} (generation ${d.generation}).`);
    } catch (e) {
      setError((e as Error).message); setResult(null);
    } finally { setBusy(false); }
  };

  return (
    <div style={{ display: "flex", height: "100%", minHeight: 0 }}>
      <div style={{ width: 300, borderRight: "1px solid var(--border)", overflow: "auto", flex: "none" }}>
        <div className="pad stack">
          <div className="field" style={{ gridTemplateColumns: "1fr" }}>
            <label className="flabel" htmlFor="an-kind">Analysis</label>
            <select id="an-kind" value={kind} onChange={(e) => { setKind(e.target.value as AnalysisKind); setResult(null); setError(null); }}>
              {KINDS.map((q) => <option key={q.id} value={q.id} disabled={!available.includes(q)}>{q.label}{available.includes(q) ? "" : " (not for this model)"}</option>)}
            </select>
            <span className="help">{k.help}</span>
          </div>
          {(kind === "summary" || kind === "timeseries" || kind === "regression") && <VarPicker model={model} d={d} value={v} onChange={setV} label={kind === "regression" ? "Response (y)" : "Quantity"} />}
          {kind === "regression" && (
            <>
              <div className="field"><span className="flabel">Predictor (x)</span>
                <select aria-label="Predictor" value={x ? "obs" : "gen"} onChange={(e) => setX(e.target.value === "gen" ? null : { obs: model.observables[0].id, component: 0 })}>
                  <option value="gen">Generation</option><option value="obs">Another quantity</option></select></div>
              {x && <VarPicker model={model} d={d} value={x} onChange={setX} label="x quantity" />}
              <label><input type="checkbox" checked={logY} onChange={(e) => setLogY(e.target.checked)} />Natural log of y (exponential decay/growth)</label>
            </>
          )}
          {kind === "summary" && (
            <div className="field"><label className="flabel" htmlFor="an-gen">Generation</label>
              <input id="an-gen" type="number" min={0} max={d.generation} placeholder={`latest (${d.generation})`} value={gen ?? ""}
                onChange={(e) => setGen(e.target.value === "" ? null : Math.max(0, Math.min(d.generation, Number(e.target.value))))} /></div>
          )}
          {(kind === "regression" || kind === "ne") && (
            <div className="field"><span className="flabel">Generations</span>
              <div className="row" style={{ flexWrap: "nowrap" }}>
                <input type="number" aria-label="From generation" min={0} value={range[0]} onChange={(e) => setRange([Number(e.target.value), range[1]])} />
                <span>–</span>
                <input type="number" aria-label="To generation" min={0} placeholder="end" value={range[1] ?? ""} onChange={(e) => setRange([range[0], e.target.value === "" ? null : Number(e.target.value)])} />
              </div></div>
          )}
          {d.meta.groups.length > 1 && (
            <div className="field" style={{ gridTemplateColumns: "1fr" }}><span className="flabel">Groups</span>
              <div className="stack" style={{ gap: 1 }}>
                {d.meta.groups.map((g) => (
                  <label key={g.id}><input type="checkbox" checked={!groups || groups.includes(g.id)} onChange={(e) => {
                    const cur = groups ?? d.meta.groups.map((q) => q.id);
                    const next = e.target.checked ? [...cur, g.id] : cur.filter((q) => q !== g.id);
                    setGroups(next.length === d.meta.groups.length ? null : next);
                  }} />{g.label}{g.role === "control" ? <span className="faint"> (control)</span> : ""}</label>
                ))}
              </div></div>
          )}
          <div className="row end"><button className="btn primary" disabled={busy || !usable || status === "running"} onClick={go}>{busy ? "Computing…" : "Compute"}</button></div>
          {status === "running" && <p className="faint">Pause the run to analyse it.</p>}
          {d.R < 3 && <div className="notice warn">With {d.R} replicate(s) per group, between-replicate statistics are undefined or unreliable. Increase the number of replicates.</div>}
        </div>
      </div>
      <div style={{ flex: 1, overflow: "auto", minWidth: 0 }}>
        {error && <div className="notice error" style={{ margin: 10 }}>{error}</div>}
        {!result && !error && <div className="pad faint">Choose an analysis and press Compute. Results refer to the data at the time of computation.</div>}
        {result && <AnalysisResult r={result} d={d} model={model} />}
      </div>
    </div>
  );
}

function Kind({ k }: { k: "observed" | "estimate" | "theory" }) {
  const title = { observed: "Computed directly from the simulated data", estimate: "Statistical estimate with sampling uncertainty", theory: "Analytical prediction from the model, valid under stated assumptions" }[k];
  return <span className={`badge ${k}`} title={title}>{k.toUpperCase()}</span>;
}

function theoryAt(d: RunData, gid: string, obs: string, comp: number, t: number) {
  const ths = d.theory?.[gid]?.series.filter((s) => s.observable === obs && s.kind !== "variance") ?? [];
  return ths.map((s) => {
    const per = s.shape.slice(1).reduce((a, b) => a * b, 1);
    return t < s.shape[0] ? { label: s.label, kind: s.kind, exact: s.exact, value: s.data[t * per + comp] } : null;
  }).filter(Boolean) as { label: string; kind: string; exact: boolean; value: number }[];
}

function MiniPlot({ data, layout }: { data: any[]; layout: any }) {
  const ref = useRef<HTMLDivElement>(null);
  const theme = app.use((s) => s.theme);
  useEffect(() => {
    if (!ref.current) return;
    const dark = theme === "dark";
    const axis = { gridcolor: dark ? "#3a3c40" : "#e6e6e6", linecolor: dark ? "#777" : "#444", showline: true, mirror: true, ticks: "outside", automargin: true };
    Plotly.react(ref.current, data, {
      paper_bgcolor: dark ? "#26282b" : "#fff", plot_bgcolor: dark ? "#26282b" : "#fff", font: { size: 11.5, color: dark ? "#d8d8d8" : "#222" },
      margin: { l: 56, r: 12, t: 16, b: 42 }, legend: { orientation: "h", y: 1.02, yanchor: "bottom", x: 0 }, ...layout,
      xaxis: { ...axis, ...layout.xaxis }, yaxis: { ...axis, ...layout.yaxis } }, { displaylogo: false, responsive: true });
  }, [data, layout, theme]);
  useEffect(() => () => { if (ref.current) Plotly.purge(ref.current); }, []);
  return <div ref={ref} style={{ height: 300, borderBottom: "1px solid var(--border-soft)" }} />;
}

function AnalysisResult({ r, d, model }: { r: any; d: RunData; model: ModelInfo }) {
  const dark = app.use((s) => s.theme) === "dark";
  const gi = (id: string) => d.meta.groups.findIndex((g) => g.id === id);
  const exportJson = async () => {
    const path = await saveFile(`${slug(d.meta.protocol.title)}-analysis-${r.kind}.json`, JSON.stringify(r, null, 2), [{ name: "JSON", extensions: ["json"] }]);
    if (path) log("info", `Analysis saved: ${path}`);
  };
  const head = (
    <div className="row" style={{ justifyContent: "space-between", padding: "6px 10px", borderBottom: "1px solid var(--border-soft)", background: "var(--panel-2)" }}>
      <span><strong>{KINDS.find((k) => k.id === r.kind)?.label}</strong>{r.variable && <> — {r.variable}{r.unit ? ` (${r.unit})` : ""}</>}
        <span className="faint"> · computed at generation {r.generationAtAnalysis}</span></span>
      <span className="row"><span className="faint">Legend:</span><Kind k="observed" /><Kind k="estimate" /><Kind k="theory" />
        <button className="btn small" onClick={exportJson}>Save results (JSON)</button></span>
    </div>
  );
  let body: React.ReactNode = null;
  if (r.kind === "summary") {
    const t = r.generation;
    const vals = r.values as Record<string, (number | null)[]>;
    body = (
      <>
        <MiniPlot data={r.rows.map((row: any) => ({ type: "box", name: row.label, y: vals[row.group], boxpoints: "all", jitter: 0.4, pointpos: 0,
          marker: { color: groupColor(gi(row.group), dark), size: 4 }, line: { width: 1.2 }, fillcolor: withAlpha(groupColor(gi(row.group), dark), 0.12), boxmean: true }))}
          layout={{ showlegend: false, yaxis: { title: { text: `${r.variable}${r.unit ? ` (${r.unit})` : ""}` } }, xaxis: { title: { text: `Group (one point per replicate, generation ${t})` } } }} />
        <div className="pad stack">
          <table className="grid">
            <caption>Per group <Kind k="estimate" /> <span className="faint">(the distribution over {d.R} replicates)</span></caption>
            <thead><tr><th>Group</th><th className="num">n</th><th className="num">Mean</th><th className="num">95% CI of mean</th><th className="num">SD</th><th className="num">Median [IQR]</th><th className="num">Min – max</th><th>Theory at gen. {t} <Kind k="theory" /></th></tr></thead>
            <tbody>{r.rows.map((row: any) => {
              const th = theoryAt(d, row.group, r.request.var.obs, r.request.var.component, t);
              return (
                <tr key={row.group}><td>{row.label}{row.role === "control" ? <span className="faint"> (control)</span> : ""}</td>
                  <td className="num">{row.n}{row.missing ? ` (+${row.missing} undefined)` : ""}</td><td className="num">{fmt(row.mean)}</td>
                  <td className="num">{fmtCI(row.ci_low, row.ci_high)}</td><td className="num">{fmt(row.sd)}</td>
                  <td className="num">{fmt(row.median)} [{fmt(row.q1)}, {fmt(row.q3)}]</td><td className="num">{fmt(row.min)} – {fmt(row.max)}</td>
                  <td>{th.length ? th.map((x, i) => <div key={i}><span className="mono">{fmt(x.value)}</span> <span className="faint">{x.label}{x.exact ? "" : " (approx.)"}</span>
                    {row.ci_low !== null && Number.isFinite(x.value) && <span className="faint"> — {x.value >= row.ci_low && x.value <= row.ci_high ? "inside" : "outside"} the CI</span>}</div>) : <span className="faint">none</span>}</td></tr>
              );
            })}</tbody>
          </table>
          {r.pairwise.length > 0 && (
            <table className="grid">
              <caption>Differences from the control group <Kind k="estimate" /></caption>
              <thead><tr><th>Group − control</th><th className="num">Difference of means</th><th className="num">95% CI (Welch)</th><th className="num">Hedges g [95% CI]</th><th className="num">Welch t (df), P</th><th className="num">Mann–Whitney P</th><th className="num">Kolmogorov–Smirnov P</th></tr></thead>
              <tbody>{r.pairwise.map((p: any) => (
                <tr key={p.group}><td>{p.label} − {p.versus_label}</td><td className="num">{fmt(p.difference)}</td><td className="num">{fmtCI(p.ci_low, p.ci_high)}</td>
                  <td className="num">{fmt(p.hedges_g?.g, 3)} {fmtCI(p.hedges_g?.ci_low, p.hedges_g?.ci_high, 3)}</td>
                  <td className="num">{fmt(p.welch_t, 3)} ({fmt(p.welch_df, 3)}), {fmtP(p.welch_p)}</td><td className="num">{fmtP(p.mw_p)}</td><td className="num">{fmtP(p.ks_p)}</td></tr>
              ))}</tbody>
            </table>
          )}
          {r.omnibus && <p className="faint">All selected groups: one-way ANOVA F = {fmt(r.omnibus.anova_f, 4)}, P = {fmtP(r.omnibus.anova_p)}, η² = {fmt(r.omnibus.eta2, 3)}; Kruskal–Wallis H = {fmt(r.omnibus.kruskal_h, 4)}, P = {fmtP(r.omnibus.kruskal_p)}.</p>}
          <div className="notice"><strong>Interpreting tests.</strong> {r.caution}</div>
        </div>
      </>
    );
  } else if (r.kind === "timeseries") {
    const g = r.generations as number[];
    body = (
      <>
        <MiniPlot data={Object.entries(r.groups).flatMap(([id, s]: [string, any]) => {
          const col = groupColor(gi(id), dark);
          return [{ type: "scatter", mode: "lines", x: [...g, ...g.slice().reverse()], y: [...s.high, ...s.low.slice().reverse()], fill: "toself", fillcolor: withAlpha(col, 0.16), line: { width: 0 }, hoverinfo: "skip", showlegend: false },
            { type: "scatter", mode: "lines", x: g, y: s.mean, name: `${s.label} — mean ± 95% CI (estimate)`, line: { color: col, width: 2 } }];
        })} layout={{ xaxis: { title: { text: "Generation" } }, yaxis: { title: { text: r.variable } } }} />
        <div className="pad"><p className="faint">{r.note}</p>
          <div style={{ maxHeight: 360, overflow: "auto" }}>
            <table className="grid"><thead><tr><th className="num">Generation</th>{Object.values(r.groups).map((s: any) => <th key={s.label} className="num">{s.label}: mean [95% CI] (n)</th>)}</tr></thead>
              <tbody>{g.filter((_, i) => g.length <= 400 || i % Math.ceil(g.length / 400) === 0 || i === g.length - 1).map((t) => (
                <tr key={t}><td className="num">{t}</td>{Object.values(r.groups).map((s: any, j) => <td key={j} className="num">{fmt(s.mean[t])} {fmtCI(s.low[t], s.high[t])} ({s.n[t]})</td>)}</tr>
              ))}</tbody></table></div></div>
      </>
    );
  } else if (r.kind === "regression") {
    body = (
      <>
        <MiniPlot data={r.results.flatMap((res: any) => {
          const col = groupColor(gi(res.group), dark);
          const xs = (res.mean_points.x as (number | null)[]).filter((v) => v !== null) as number[];
          const lo = Math.min(...xs), hi = Math.max(...xs);
          return [{ type: "scatter", mode: "markers", x: res.points.x, y: res.points.y, name: `${res.label} — replicate values (observed)`, marker: { color: withAlpha(col, 0.25), size: 3 } },
            { type: "scatter", mode: "markers", x: res.mean_points.x, y: res.mean_points.y, name: `${res.label} — replicate mean (observed)`, marker: { color: col, size: 5 } },
            ...(res.slope !== null ? [{ type: "scatter", mode: "lines", x: [lo, hi], y: [res.intercept + res.slope * lo, res.intercept + res.slope * hi], name: `${res.label} — mean fitted line (estimate)`, line: { color: col, width: 2 } }] : [])];
        })} layout={{ xaxis: { title: { text: r.x } }, yaxis: { title: { text: r.y } } }} />
        <div className="pad stack">
          <table className="grid"><caption>Least-squares slopes, generations {r.range[0]}–{r.range[1]} <Kind k="estimate" /></caption>
            <thead><tr><th>Group</th><th className="num">Replicates</th><th className="num">Mean slope</th><th className="num">95% CI (t, across replicates)</th><th className="num">SD of slopes</th><th className="num">t (df), P (slope = 0)</th><th className="num">Pooled R² (descriptive)</th></tr></thead>
            <tbody>{r.results.map((res: any) => (
              <tr key={res.group}><td>{res.label}</td><td className="num">{res.n_replicates}</td><td className="num">{fmt(res.slope)}</td><td className="num">{fmtCI(res.slope_ci_low, res.slope_ci_high)}</td>
                <td className="num">{fmt(res.slope_sd)}</td><td className="num">{res.t === undefined ? "—" : `${fmt(res.t, 3)} (${res.df}), ${fmtP(res.p)}`}</td><td className="num">{fmt(res.pooled_r2, 3)}</td></tr>))}</tbody></table>
          {r.y.includes("natural log") && <p className="faint">With ln y, the slope b means y changes by a factor e^b ≈ 1 + b per generation.</p>}
          <div className="notice">{r.note} A regression describes association in these data; in a simulation the causal structure is the model you specified.</div>
        </div>
      </>
    );
  } else if (r.kind === "fixation") {
    body = (
      <div className="pad stack">
        <p>Focal allele: <strong>{r.allele}</strong>, at generation {r.generation}.</p>
        <table className="grid"><thead><tr><th>Group</th><th className="num">Replicates</th><th className="num">Fixed / lost / segregating <Kind k="observed" /></th>
          <th className="num">P(fixation) [95% Wilson CI] <Kind k="estimate" /></th><th className="num">Mean time to fixation [95% CI] <Kind k="estimate" /></th><th>Theory <Kind k="theory" /></th></tr></thead>
          <tbody>{r.results.map((res: any) => res.note ? <tr key={res.group}><td>{res.label}</td><td colSpan={5} className="faint">{res.note}</td></tr> : (
            <tr key={res.group}><td>{res.label}</td><td className="num">{res.replicates}</td><td className="num">{res.fixed} / {res.lost} / {res.segregating}</td>
              <td className="num">{fmt(res.p_fixed.p)} {fmtCI(res.p_fixed.ci_low, res.p_fixed.ci_high)}</td>
              <td className="num">{res.time_to_fixation.n ? `${fmt(res.time_to_fixation.mean)} ${fmtCI(res.time_to_fixation.ci_low, res.time_to_fixation.ci_high)} (n = ${res.time_to_fixation.n})` : "—"}</td>
              <td>{res.theory.map((t: any, i: number) => (
                <div key={i}><span className="mono">{fmt(t.value)}</span> {t.label}{t.approximate ? <span className="badge approx">≈</span> : null}
                  {typeof t.value === "number" && t.label.toLowerCase().includes("prob") && res.p_fixed.ci_low !== null &&
                    <span className="faint"> — {t.value >= res.p_fixed.ci_low && t.value <= res.p_fixed.ci_high ? "inside" : "outside"} the CI</span>}
                  <div className="faint">{t.formula}{t.assumptions ? `; assumes ${t.assumptions}` : ""}</div></div>))}</td></tr>
          ))}</tbody></table>
        <div className="notice">{r.note}</div>
      </div>
    );
  } else if (r.kind === "ne") {
    body = (
      <div className="pad stack">
        <p className="eq">{r.formula}</p>
        <table className="grid"><thead><tr><th>Group</th><th className="num">N<sub>e</sub> [95% CI] <Kind k="estimate" /></th><th className="num">Census N (parameter)</th><th className="num">Slope of ln H̄</th><th className="num">R²</th></tr></thead>
          <tbody>{r.results.map((res: any) => (
            <tr key={res.group}><td>{res.label}</td><td className="num">{res.Ne === null ? res.note ?? "—" : `${fmt(res.Ne)} [${fmt(res.Ne_low)}, ${res.Ne_high === null ? "∞" : fmt(res.Ne_high)}]`}</td>
              <td className="num">{fmt(res.census_N)}</td><td className="num">{fmt(res.regression?.slope)}</td><td className="num">{fmt(res.regression?.r2, 3)}</td></tr>))}</tbody></table>
        {r.results[0]?.ci_method && <p className="faint">Confidence interval: {r.results[0].ci_method}.</p>}
        <div className="notice">{r.note} The census N shown is the parameter value at the start; size changes (bottlenecks, schedules) make N<sub>e</sub> approach the harmonic mean of N over time.</div>
      </div>
    );
  } else if (r.kind === "breeder") {
    body = (
      <>
        <MiniPlot data={r.results.flatMap((res: any) => {
          const col = groupColor(gi(res.group), dark);
          return [{ type: "scatter", mode: "lines+markers", x: res.cumulative.S, y: res.cumulative.R, name: `${res.label} — cumulative R vs S (observed)`, line: { color: col }, marker: { size: 4 } }];
        })} layout={{ xaxis: { title: { text: "Cumulative selection differential ΣS (trait units)" } }, yaxis: { title: { text: "Cumulative response ΣR (trait units)" } } }} />
        <div className="pad stack">
          <table className="grid"><thead><tr><th>Group</th><th className="num">Slope of R on h²S [95% CI] <Kind k="estimate" /></th><th className="num">Slope of R on cov(w,A) [95% CI] <Kind k="estimate" /></th><th className="num">Realised h² [95% CI] <Kind k="estimate" /></th></tr></thead>
            <tbody>{r.results.map((res: any) => (
              <tr key={res.group}><td>{res.label}</td>
                <td className="num">{fmt(res.R_on_prediction.slope, 3)} {fmtCI(res.R_on_prediction.slope_ci_low, res.R_on_prediction.slope_ci_high, 3)}</td>
                <td className="num">{fmt(res.R_on_price.slope, 3)} {fmtCI(res.R_on_price.slope_ci_low, res.R_on_price.slope_ci_high, 3)}</td>
                <td className="num">{fmt(res.realized_h2.slope, 3)} {fmtCI(res.realized_h2.slope_ci_low, res.realized_h2.slope_ci_high, 3)}</td></tr>))}</tbody></table>
          <p className="faint">Theory: a slope of 1 is expected if the predictor is unbiased. The breeder's equation assumes a normal distribution of breeding values and linear parent–offspring regression; under truncation selection and drift these hold only approximately.</p>
          <div className="notice">{r.note}</div>
        </div>
      </>
    );
  }
  return <div>{head}{body}<div className="pad faint">Model: {model.name} v{model.version}. Seed {d.meta.protocol.seed}.</div></div>;
}

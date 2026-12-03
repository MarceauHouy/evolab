// Modal dialogs: parameter sweep, reproducibility check, keyboard shortcuts, quick guide, about.
import { useEffect, useState } from "react";
import { app, log, modelOf, setProtocol } from "../store";
import { engine } from "../engine/client";
import { fields } from "../lib/schema";
import { fmt } from "../lib/format";
import { Modal } from "./Section";

export function Dialogs() {
  const dlg = app.use((s) => s.dialog);
  const close = () => app.set({ dialog: null });
  if (!dlg) return null;
  switch (dlg.kind) {
    case "sweep": return <SweepDialog onClose={close} />;
    case "verify": return <VerifyDialog onClose={close} />;
    case "shortcuts": return <ShortcutsDialog onClose={close} />;
    case "guide": return <GuideDialog onClose={close} />;
    case "about": return <AboutDialog onClose={close} />;
    default: return null;
  }
}

function SweepDialog({ onClose }: { onClose: () => void }) {
  const p = app.get().protocol!;
  const model = modelOf(p)!;
  const numeric = fields(model).filter((f) => (f.schema.type === "number" || f.schema.type === "integer") && !f.widget);
  // Default: a parameter already varied between groups, else the first one that can change during a run.
  const varied = numeric.find((x) => p.groups.some((g) => x.name in g.overrides));
  const [name, setName] = useState((varied ?? numeric.find((x) => x.live) ?? numeric[0])?.name ?? "");
  const f = numeric.find((x) => x.name === name);
  const [mode, setMode] = useState<"linear" | "log" | "list">("linear");
  const [from, setFrom] = useState(String(p.parameters[name] ?? f?.default ?? 0));
  const [to, setTo] = useState("1");
  const [n, setN] = useState(5);
  const [list, setList] = useState("");
  const [replace, setReplace] = useState(true);
  useEffect(() => { setFrom(String(p.parameters[name] ?? f?.default ?? 0)); }, [name]); // eslint-disable-line
  let values: number[] = [];
  const a = Number(from), b = Number(to);
  if (mode === "list") values = list.split(/[\s,;]+/).filter(Boolean).map(Number);
  else if (n >= 2 && Number.isFinite(a) && Number.isFinite(b)) {
    values = Array.from({ length: n }, (_, i) => mode === "linear" ? a + (b - a) * i / (n - 1) : a * (b / a) ** (i / (n - 1)));
  }
  if (f?.schema.type === "integer") values = values.map(Math.round);
  values = [...new Set(values.map((v) => Number(v.toPrecision(10))))];
  const bad = values.filter((v) => !Number.isFinite(v) || (f?.schema.minimum !== undefined && v < f.schema.minimum) || (f?.schema.maximum !== undefined && v > f.schema.maximum)
    || (f?.schema.exclusiveMinimum !== undefined && v <= f.schema.exclusiveMinimum));
  const logBad = mode === "log" && (a <= 0 || b <= 0);
  const total = (replace ? 0 : p.groups.length) + values.length;
  const ok = f && values.length >= 1 && !bad.length && !logBad && total <= 50;
  const apply = () => {
    setProtocol((q) => {
      const base = replace ? [] : q.groups;
      const groups = values.map((v, i) => ({ id: `${name}_${i + 1}`.replace(/[^A-Za-z0-9_-]/g, "_").slice(0, 40), label: `${f!.symbol || f!.title} = ${fmt(v)}`,
        role: (replace && i === 0 ? "control" : "experimental") as "control" | "experimental", overrides: { [name]: v } }));
      const ids = new Set(base.map((g) => g.id));
      groups.forEach((g) => { while (ids.has(g.id)) g.id = `${g.id}x`; ids.add(g.id); });
      q.groups = [...base, ...groups];
      if (replace) q.interventions = q.interventions.filter((iv) => iv.group === null);
      return q;
    });
    log("info", `Parameter sweep: ${values.length} group(s) with ${name} = ${values.map((v) => fmt(v)).join(", ")}.`);
    onClose();
  };
  return (
    <Modal title="Parameter sweep (batch run)" onClose={onClose} width={520}
      foot={<><button className="btn" onClick={onClose}>Cancel</button><button className="btn primary" disabled={!ok} onClick={apply}>Create {values.length} group(s)</button></>}>
      <p className="faint">Creates one group per value of a parameter. All groups run together with the same number of replicates, so the effect of that single parameter can be compared directly.</p>
      <div className="field"><label className="flabel" htmlFor="sw-p">Parameter</label>
        <select id="sw-p" value={name} onChange={(e) => setName(e.target.value)}>{numeric.map((x) => <option key={x.name} value={x.name}>{x.title}{x.symbol ? ` (${x.symbol})` : ""}</option>)}</select></div>
      <div className="field"><span className="flabel">Values</span>
        <select aria-label="Spacing" value={mode} onChange={(e) => setMode(e.target.value as typeof mode)}>
          <option value="linear">evenly spaced</option><option value="log">logarithmically spaced</option><option value="list">list of values</option></select></div>
      {mode === "list" ? (
        <div className="field"><label className="flabel" htmlFor="sw-l">Values</label><input id="sw-l" placeholder="e.g. 10, 50, 100, 500" value={list} onChange={(e) => setList(e.target.value)} /></div>
      ) : (
        <div className="field"><span className="flabel">From / to / number</span>
          <div className="row" style={{ flexWrap: "nowrap" }}>
            <input aria-label="From" type="number" value={from} onChange={(e) => setFrom(e.target.value)} />
            <input aria-label="To" type="number" value={to} onChange={(e) => setTo(e.target.value)} />
            <input aria-label="Number of values" type="number" min={2} max={50} value={n} onChange={(e) => setN(Number(e.target.value))} style={{ width: 70, flex: "none" }} />
          </div></div>
      )}
      <div className="field"><span className="flabel">Existing groups</span>
        <label><input type="checkbox" checked={replace} onChange={(e) => setReplace(e.target.checked)} />replace them (the first value becomes the control)</label></div>
      <p>Values: <span className="mono">{values.map((v) => fmt(v)).join(", ") || "—"}</span></p>
      {bad.length > 0 && <div className="notice error">Outside the allowed range: {bad.join(", ")}.</div>}
      {logBad && <div className="notice error">Logarithmic spacing needs positive bounds.</div>}
      {total > 50 && <div className="notice error">At most 50 groups.</div>}
    </Modal>
  );
}

function VerifyDialog({ onClose }: { onClose: () => void }) {
  const [res, setRes] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { engine.call("verify").then(setRes).catch((e) => setErr(e.message)); }, []);
  const MSG: Record<string, string> = {
    identical: "Identical: every recorded value is reproduced bit for bit.",
    equivalent: "Reproduced: the simulated populations are identical; some derived statistics differ only by floating-point rounding (relative difference ≤ 10⁻¹², e.g. a different platform's maths library).",
    different: "Not reproduced: some recorded values differ beyond floating-point rounding.",
  };
  useEffect(() => { if (res) log(res.status === "different" ? "warn" : "info", `Reproducibility check (${res.generations} generations): ${MSG[res.status]}`); }, [res]); // eslint-disable-line
  return (
    <Modal title="Reproducibility check" onClose={onClose} width={620} foot={<button className="btn" onClick={onClose}>Close</button>}>
      <p className="faint">Re-runs the protocol from its seed, replaying every scheduled and live intervention, and compares every recorded value with the current results.</p>
      {!res && !err && <p>Re-running…</p>}
      {err && <div className="notice error">{err}</div>}
      {res && (
        <div className="stack">
          <div className={`notice${res.status === "different" ? " error" : ""}`}><strong>{MSG[res.status]}</strong> {res.generations} generations compared.</div>
          {!res.identical && (
            <div style={{ maxHeight: 200, overflow: "auto" }}>
              <table className="grid"><thead><tr><th>Group</th><th>Quantity</th><th className="num">Max |Δ|</th><th className="num">Max relative Δ</th><th>Within rounding</th></tr></thead>
                <tbody>{res.details.filter((x: any) => !x.identical).map((x: any, i: number) => (
                  <tr key={i}><td>{x.group}</td><td>{x.observable}</td><td className="num">{fmt(x.max_abs_difference)}</td><td className="num">{fmt(x.max_rel_difference)}</td><td>{x.within_tolerance ? "yes" : "no"}</td></tr>))}</tbody></table>
            </div>
          )}
          <div className="kv">
            <span>Original</span><span className="mono">{res.original_provenance ? `EvoLab ${res.original_provenance.engine_version}, NumPy ${res.original_provenance.numpy}, ${res.original_provenance.platform}` : "—"}</span>
            <span>This engine</span><span className="mono">{res.this_engine ? `EvoLab ${res.this_engine.engine_version}, NumPy ${res.this_engine.numpy}, ${res.this_engine.platform}` : "—"}</span>
          </div>
          <p className="faint">Runs are reproducible across platforms with the same NumPy version (the random streams are identical); only the last digits of a few derived statistics may differ.</p>
        </div>
      )}
    </Modal>
  );
}

export const SHORTCUTS: [string, string][] = [
  ["Ctrl+N", "New experiment (blank, same model)"], ["Ctrl+O", "Open protocol or run"], ["Ctrl+S", "Save protocol"], ["Ctrl+Shift+S", "Save run with results"],
  ["Ctrl+E", "Export all data (CSV)"], ["Ctrl+Z / Ctrl+Y", "Undo / redo protocol edit"], ["F5", "Run or continue"], ["F6", "Pause"],
  ["F10", "Step one generation"], ["Ctrl+R", "Restart (re-initialise with the current protocol)"], ["Ctrl+1 … Ctrl+5", "Experiment, Simulation, Analysis, Data, Model tab"],
  ["Ctrl+B", "Show/hide left panel"], ["Ctrl+J", "Show/hide bottom panel"], ["Ctrl+Shift+B", "Show/hide right panel"], ["Esc", "Close menu or dialog"],
];

function ShortcutsDialog({ onClose }: { onClose: () => void }) {
  return (
    <Modal title="Keyboard shortcuts" onClose={onClose} foot={<button className="btn" onClick={onClose}>Close</button>}>
      <table className="grid"><tbody>{SHORTCUTS.map(([k, v]) => <tr key={k}><td className="mono" style={{ whiteSpace: "nowrap" }}>{k}</td><td>{v}</td></tr>)}</tbody></table>
    </Modal>
  );
}

function GuideDialog({ onClose }: { onClose: () => void }) {
  return (
    <Modal title="Quick guide" onClose={onClose} width={700} foot={<button className="btn" onClick={onClose}>Close</button>}>
      <div className="doc" style={{ padding: 0 }}>
        <h3 style={{ marginTop: 0 }}>1. Choose an experiment</h3>
        <p>The <b>Library</b> (left panel) contains ready-made protocols. Each has an objective, a question, the model's assumptions and the theoretical expectation (tab <b>Experiment</b>). Or create a blank protocol for any model.</p>
        <h3>2. Design it</h3>
        <p>In <b>Protocol</b>, set replicates, generations and the seed, then the parameters. <b>Groups</b> are treatments: each group uses the base parameters plus its own overrides. Keep one <i>control</i> group and vary one factor per experimental group. Edit → <b>Parameter sweep</b> creates one group per value.</p>
        <h3>3. Run it</h3>
        <p>Simulation → Run (F5). Pause (F6), step (F10) or restart (Ctrl+R). Parameters marked <span className="badge live">LIVE</span> can be changed while running (right panel); the change is recorded and replayed when the run is reproduced. Other parameters need a restart.</p>
        <h3>4. Read the plots</h3>
        <p><span className="legend-key" style={{ opacity: .4 }} />thin lines: individual replicates (<b>observed</b>); <span className="legend-key" style={{ borderTopWidth: 3 }} />thick line and band: mean ± 95% confidence interval (<b>estimate</b>); <span className="legend-key dash" />dashed / <span className="legend-key dot" />dotted: <b>theory</b> (deterministic prediction / expected value). Every quantity, theory curve and value states its assumptions.</p>
        <h3>5. Analyse</h3>
        <p>The <b>Analysis</b> tab compares groups (differences with CIs, effect sizes, tests), fits regressions, and estimates fixation probabilities or N<sub>e</sub> against theory. A small P-value does not show that an effect is large or important; in a simulation, the cause of any difference is the parameter you changed.</p>
        <h3>6. Reproduce and share</h3>
        <p>File → Save protocol (the design) or Save run (design + results + provenance). Simulation → Verify reproducibility re-runs and compares every value. Plots export as PNG/SVG, data as CSV.</p>
        <p className="faint">Guided mode shows explanations and hides advanced options; research mode shows everything compactly. Both have the same capabilities (View menu).</p>
      </div>
    </Modal>
  );
}

function AboutDialog({ onClose }: { onClose: () => void }) {
  const info = app.get().info;
  const pv = info?.provenance;
  return (
    <Modal title="About EvoLab" onClose={onClose} width={600} foot={<button className="btn" onClick={onClose}>Close</button>}>
      <p><strong>EvoLab {info?.engine_version}</strong> — an open-source laboratory for experimental evolution: population-genetic and quantitative-genetic models with replicated, reproducible experiments.</p>
      <div className="kv" style={{ margin: "8px 0" }}>
        <span>Engine</span><span className="mono">evolab {pv?.engine_version}, Python {pv?.python}</span>
        <span>Numerics</span><span className="mono">NumPy {pv?.numpy}, SciPy {pv?.scipy}, Pydantic {pv?.pydantic}</span>
        <span>Platform</span><span className="mono">{pv?.platform}</span>
        <span>Random numbers</span><span className="mono">{pv?.rng}</span>
      </div>
      <p><b>Licences.</b> EvoLab software: MIT licence. Bundled experiment protocols and documentation: CC BY 4.0. Data and results you produce are yours.</p>
      <p className="faint">Third-party components: Pyodide (MPL-2.0), CPython (PSF), NumPy and SciPy (BSD-3-Clause), Pydantic (MIT), Plotly.js (MIT), React (MIT), Tauri (MIT / Apache-2.0). Full texts in THIRD_PARTY_LICENSES.md.</p>
      <p className="faint">EvoLab runs entirely on this computer; it sends no data anywhere.</p>
    </Modal>
  );
}

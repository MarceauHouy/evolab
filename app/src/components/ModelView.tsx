// Model documentation: equations, assumptions, parameters, recorded quantities, references.
import { app, modelOf } from "../store";
import { run } from "../run";
import { fields } from "../lib/schema";
import { fmt } from "../lib/format";

export function ModelView() {
  const p = app.use((s) => s.protocol);
  const d = run.use((s) => s.data);
  const info = app.use((s) => s.info);
  const model = modelOf(d?.meta.protocol ?? p);
  if (!model || !info) return <div className="pad muted">No model selected.</div>;
  const flds = fields(model);
  return (
    <div className="doc">
      <h2>{model.name} <span className="faint">({model.id} v{model.version})</span></h2>
      <p className="muted">{model.summary}</p>
      <p className="faint">{model.individual_based ? "Individual-based: every organism is represented." : "Genotype-count model: the population is represented by counts of each genotype class."}</p>
      <h3>Equations and life cycle</h3>
      {model.equations.map((e, i) => <div key={i}><div className="faint">{e.label}</div><div className="eq">{e.text}</div></div>)}
      <h3>Assumptions</h3>
      <ul>{model.assumptions.map((a, i) => <li key={i}>{a}</li>)}</ul>
      <h3>Parameters</h3>
      <table className="grid"><thead><tr><th>Parameter</th><th>Symbol</th><th>Unit</th><th className="num">Default</th><th>During a run</th><th>Description</th></tr></thead>
        <tbody>{flds.map((f) => <tr key={f.name}><td>{f.title} <span className="faint mono">{f.name}</span></td><td>{f.symbol}</td><td>{f.unit}</td>
          <td className="num">{fmt(f.default)}</td><td>{f.live ? <span className="badge live">LIVE</span> : <span className="badge restart">restart</span>}</td><td>{f.help}</td></tr>)}</tbody></table>
      <h3>Recorded quantities</h3>
      <table className="grid"><thead><tr><th>Quantity</th><th>Symbol</th><th>Unit</th><th>Per</th><th>Description</th></tr></thead>
        <tbody>{model.observables.map((o) => <tr key={o.id}><td>{o.label} <span className="faint mono">{o.id}</span></td><td>{o.symbol}</td><td>{o.unit}</td>
          <td>{o.kind === "snapshot" ? "snapshot" : o.dims.join(" × ") || "—"}</td><td>{o.description}</td></tr>)}</tbody></table>
      <h3>References</h3>
      <ul>{model.references.map((r, i) => <li key={i} className="ref">{r}</li>)}</ul>
      <h3>Other models in EvoLab</h3>
      <ul>{info.models.filter((m) => m.id !== model.id).map((m) => <li key={m.id}><strong>{m.name}</strong> — <span className="muted">{m.summary}</span></li>)}</ul>
    </div>
  );
}

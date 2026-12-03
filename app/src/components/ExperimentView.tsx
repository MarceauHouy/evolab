// Experiment overview: the scientific guide (question, variables, assumptions, expectations) and the design.
import { app, modelOf } from "../store";
import { run } from "../run";
import { fields } from "../lib/schema";
import { fmt } from "../lib/format";
import { differingParams } from "./ProtocolEditor";

export function ExperimentView() {
  const p = app.use((s) => s.protocol);
  const st = run.use((s) => s.status);
  const model = modelOf(p);
  if (!p || !model) return <div className="pad muted">Open an experiment from the Library.</div>;
  const g = p.guide;
  const flds = fields(model);
  const diff = differingParams(p, model);
  const name = (n: string) => { const f = flds.find((x) => x.name === n); return f ? `${f.title}${f.symbol ? ` (${f.symbol})` : ""}` : n; };
  const confounded = p.groups.filter((x) => x.role !== "control" && diff[x.id].length > 1);
  const identical = p.groups.filter((x) => x.role !== "control" && diff[x.id].length === 0);
  return (
    <div className="doc">
      <h2>{p.title}</h2>
      {p.description && <p className="muted" style={{ whiteSpace: "pre-wrap" }}>{p.description}</p>}
      <p className="faint">Model: {model.name} · {p.groups.length} group(s) × {p.replicates} replicate(s) · {p.generations} generations · seed {p.seed}{st !== "idle" ? ` · run status: ${st}` : ""}</p>
      {g ? (
        <>
          <h3>Objective and question</h3>
          <dl>
            <dt>Objective</dt><dd>{g.objective}</dd>
            <dt>Question</dt><dd>{g.question}</dd>
            <dt>Initial conditions</dt><dd>{g.initial_conditions}</dd>
            <dt>Independent variable(s)</dt><dd>{g.independent_variables.join("; ")}</dd>
            <dt>Dependent variable(s)</dt><dd>{g.dependent_variables.join("; ")}</dd>
            <dt>Level</dt><dd>{g.level}</dd>
          </dl>
          <h3>Assumptions of the model in this experiment <span className="badge assumption">ASSUMPTIONS</span></h3>
          <ul>{g.assumptions.map((a, i) => <li key={i}>{a}</li>)}</ul>
          <h3>What theory predicts <span className="badge theory">THEORY</span></h3>
          <p>{g.expected}</p>
          <h3>What to observe and record</h3>
          <ul>{g.observations.map((a, i) => <li key={i}>{a}</li>)}</ul>
          <p className="faint">EvoLab does not write conclusions for you: compare your own observations with the prediction, taking replicate variability into account (Analysis menu).</p>
        </>
      ) : <p className="faint">This protocol has no guide. Describe your question and hypothesis in the protocol description.</p>}
      <h3>Experimental design</h3>
      <table className="grid">
        <thead><tr><th>Group</th><th>Role</th><th>Differs from control in</th></tr></thead>
        <tbody>{p.groups.map((x) => (
          <tr key={x.id}><td>{x.label}</td><td>{x.role}</td>
            <td>{x.role === "control" ? "—" : diff[x.id].length ? diff[x.id].map((n) => {
              const ctrl = p.groups.find((q) => q.role === "control") ?? p.groups[0];
              const cv = { ...p.parameters, ...ctrl.overrides }[n], v = { ...p.parameters, ...x.overrides }[n];
              return <div key={n}>{name(n)}: {fmt(cv)} → <strong>{fmt(v)}</strong></div>;
            }) : <span className="faint">nothing</span>}</td></tr>
        ))}</tbody>
      </table>
      {confounded.length > 0 && <div className="notice warn" style={{ marginTop: 6 }}>{confounded.map((x) => x.label).join(", ")}: more than one parameter differs from the control, so a difference in outcome cannot be attributed to a single factor. Vary one factor per group to isolate its effect.</div>}
      {identical.length > 0 && <div className="notice" style={{ marginTop: 6 }}>{identical.map((x) => x.label).join(", ")}: identical to the control (differences will reflect chance alone — useful as a check of replicate variability).</div>}
      {p.interventions.length > 0 && (
        <>
          <h3>Scheduled interventions</h3>
          <ul>{p.interventions.map((iv, i) => <li key={i}>After generation {iv.generation}: {name(iv.parameter)} = {fmt(iv.value)} in {iv.group ? p.groups.find((q) => q.id === iv.group)?.label : "all groups"}{iv.note ? ` — ${iv.note}` : ""}</li>)}</ul>
        </>
      )}
    </div>
  );
}

// Protocol editor: experimental design, groups, parameters (generated from the model schema), interventions.
import { useMemo, useState } from "react";
import { app, modelOf, openDialog, randomSeed, setProtocol } from "../store";
import { fields, type FieldInfo } from "../lib/schema";
import { fmt } from "../lib/format";
import { NumberInput, ValueInput } from "./ValueInput";
import { Section } from "./Section";
import { Icon } from "./Icons";
import type { Group, Intervention, ModelInfo, Protocol } from "../engine/types";

export function errorMentions(errors: string[], name: string, groupLabel?: string): string[] {
  return errors.filter((e) => {
    if (!new RegExp(`(^|[\\s.:'(])${name}([.:\\s]|$)`).test(e)) return false;
    return groupLabel === undefined || !e.startsWith("group '") || e.startsWith(`group '${groupLabel}'`);
  });
}

export function differingParams(p: Protocol, model: ModelInfo): Record<string, string[]> {
  // For each group: parameters whose effective value differs from the control group's.
  const ctrl = p.groups.find((g) => g.role === "control") ?? p.groups[0];
  const eff = (g: Group) => ({ ...p.parameters, ...g.overrides });
  const c = eff(ctrl);
  const names = fields(model).map((f) => f.name);
  return Object.fromEntries(p.groups.map((g) => {
    const e = eff(g);
    return [g.id, names.filter((n) => JSON.stringify(e[n]) !== JSON.stringify(c[n]))];
  }));
}

function newGroupId(p: Protocol, base = "group") {
  let i = p.groups.length + 1;
  while (p.groups.some((g) => g.id === `${base}${i}`)) i++;
  return `${base}${i}`;
}

export function ProtocolEditor() {
  const p = app.use((s) => s.protocol);
  const errors = app.use((s) => s.errors);
  const mode = app.use((s) => s.mode);
  const editing = app.use((s) => s.editingGroup);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const model = modelOf(p);
  const flds = useMemo(() => (model ? fields(model) : []), [model]);
  if (!p || !model) return <div className="pad muted">No experiment open. Choose one from the Library or use File › New experiment.</div>;

  const group = p.groups.find((g) => g.id === editing) ?? null;
  const eff = { ...p.parameters, ...(group?.overrides ?? {}) };
  const sections = [...new Set(flds.map((f) => f.group))];
  const advancedHidden = mode === "guided" && !showAdvanced;
  const diff = differingParams(p, model);

  const setValue = (f: FieldInfo, v: unknown) => setProtocol((q) => {
    if (group) {
      const g = q.groups.find((x) => x.id === group.id)!;
      if (JSON.stringify(v) === JSON.stringify(q.parameters[f.name])) delete g.overrides[f.name];
      else g.overrides[f.name] = v;
    } else {
      q.parameters[f.name] = v;
      if (f.name === "alleles" && Array.isArray(q.parameters.p0) && (q.parameters.p0 as number[]).length !== v) {
        q.parameters.p0 = Array(v as number).fill(1 / (v as number)); // keep the allele-frequency vector consistent
      }
    }
    return q;
  });

  return (
    <div>
      {errors.length > 0 && (
        <ul className="err-list" role="alert" aria-label="Protocol errors">
          {errors.slice(0, 12).map((e, i) => <li key={i}>{e}</li>)}
          {errors.length > 12 && <li>… {errors.length - 12} more</li>}
        </ul>
      )}
      <Section title="Experiment">
        <div className="field"><label className="flabel" htmlFor="p-title">Title</label>
          <input id="p-title" value={p.title} onChange={(e) => setProtocol((q) => ({ ...q, title: e.target.value }))} /></div>
        <div className="field"><label className="flabel" htmlFor="p-desc">Description / notes</label>
          <textarea id="p-desc" value={p.description} onChange={(e) => setProtocol((q) => ({ ...q, description: e.target.value }))} /></div>
        <div className="field"><span className="flabel">Model</span><span>{model.name} <span className="faint">v{model.version}</span></span></div>
      </Section>

      <Section title="Design">
        <div className="field"><label className="flabel" htmlFor="p-rep">Replicates per group</label>
          <NumberInput id="p-rep" schema={{ type: "integer", minimum: 1, maximum: 10000 }} value={p.replicates} onChange={(v) => setProtocol((q) => ({ ...q, replicates: v }))} />
          <span className="help">Independent runs with different random numbers, for estimating variability.</span></div>
        <div className="field"><label className="flabel" htmlFor="p-gen">Generations</label>
          <NumberInput id="p-gen" schema={{ type: "integer", minimum: 1, maximum: 100000 }} value={p.generations} onChange={(v) => setProtocol((q) => ({ ...q, generations: v }))} /></div>
        <div className="field"><label className="flabel" htmlFor="p-seed">Random seed</label>
          <div className="row" style={{ flexWrap: "nowrap" }}>
            <NumberInput id="p-seed" schema={{ type: "integer", minimum: 0 }} value={p.seed} onChange={(v) => setProtocol((q) => ({ ...q, seed: v }))} />
            <button className="tool" title="Draw a new random seed" aria-label="New random seed" onClick={() => setProtocol((q) => ({ ...q, seed: randomSeed() }))}><Icon.Dice /></button>
          </div>
          <span className="help">The same protocol and seed always reproduce the same results.</span></div>
        {!advancedHidden && (
          <div className="field"><label className="flabel" htmlFor="p-snap">Snapshot interval</label>
            <NumberInput id="p-snap" schema={{ type: "integer", minimum: 1 }} value={p.snapshot_interval ?? null}
              onChange={(v) => setProtocol((q) => ({ ...q, snapshot_interval: v }))} />
            <span className="help">Generations between stored maps / distributions (blank = automatic, about 200 snapshots per run).</span></div>
        )}
      </Section>

      <Section title="Groups" count={p.groups.length} tools={
        <div className="row" style={{ padding: "0 4px", flexWrap: "nowrap", gap: 0, background: "var(--panel-2)", alignSelf: "stretch", borderBottom: "1px solid var(--border-soft)" }}>
          <button className="tool" title="Add group" aria-label="Add group" onClick={() => setProtocol((q) => {
            const id = newGroupId(q);
            q.groups.push({ id, label: `Group ${q.groups.length + 1}`, role: "experimental", overrides: {} });
            app.set({ editingGroup: id });
            return q;
          })}><Icon.Plus /></button>
          <button className="tool" title="Parameter sweep: create one group per value" aria-label="Parameter sweep" onClick={() => openDialog("sweep")}><Icon.Sweep /></button>
        </div>}>
        <table className="grid">
          <thead><tr><th>Group</th><th>Role</th><th>Differs from control in</th><th /></tr></thead>
          <tbody>
            {p.groups.map((g, i) => (
              <tr key={g.id} className={editing === g.id ? "sel" : ""} onClick={() => app.set({ editingGroup: g.id })}>
                <td style={{ width: "45%" }}><input aria-label={`Label of group ${i + 1}`} value={g.label} title={g.label}
                  onChange={(e) => setProtocol((q) => { q.groups[i].label = e.target.value; return q; })} /></td>
                <td><select aria-label={`Role of group ${g.label}`} value={g.role} style={{ minWidth: 92 }}
                  onChange={(e) => setProtocol((q) => { q.groups[i].role = e.target.value as Group["role"]; return q; })}>
                  <option value="control">control</option><option value="experimental">exper.</option></select></td>
                <td>{g.role === "control" ? <span className="faint">reference</span>
                  : diff[g.id].length === 0 ? <span className="faint">nothing (identical to control)</span>
                  : <span>{diff[g.id].map((n) => flds.find((f) => f.name === n)?.symbol || n).join(", ")}
                    {diff[g.id].length > 1 && <span className="badge approx" title="More than one parameter differs: an observed difference cannot be attributed to a single factor.">{diff[g.id].length} factors</span>}</span>}</td>
                <td style={{ whiteSpace: "nowrap" }}>
                  <button className="tool" title="Duplicate group" aria-label={`Duplicate ${g.label}`} onClick={(e) => { e.stopPropagation(); setProtocol((q) => {
                    const id = newGroupId(q);
                    q.groups.splice(i + 1, 0, { ...structuredClone(g), id, label: `${g.label} (copy)`, role: "experimental" });
                    return q;
                  }); }}><Icon.Copy /></button>
                  <button className="tool" title="Remove group" aria-label={`Remove ${g.label}`} disabled={p.groups.length === 1} onClick={(e) => { e.stopPropagation(); setProtocol((q) => {
                    q.groups.splice(i, 1);
                    q.interventions = q.interventions.filter((iv) => iv.group !== g.id);
                    if (editing === g.id) app.set({ editingGroup: null });
                    return q;
                  }); }}><Icon.Minus /></button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {p.groups.filter((g) => g.role === "control").length !== 1 && (
          <div className="notice warn" style={{ marginTop: 6 }}>Designate exactly one control group; comparisons are made against it (otherwise the first group is used).</div>
        )}
      </Section>

      <div className="row" style={{ padding: "6px 8px", borderBottom: "1px solid var(--border-soft)", background: "var(--panel-2)", position: "sticky", top: 0, zIndex: 2 }}>
        <label htmlFor="edit-target" className="muted">Editing</label>
        <select id="edit-target" style={{ width: "auto", flex: 1 }} value={editing ?? ""} onChange={(e) => app.set({ editingGroup: e.target.value || null })}>
          <option value="">Base parameters (all groups)</option>
          {p.groups.map((g) => <option key={g.id} value={g.id}>Overrides for “{g.label}”</option>)}
        </select>
        {mode === "guided" && <label><input type="checkbox" checked={showAdvanced} onChange={(e) => setShowAdvanced(e.target.checked)} />Advanced</label>}
      </div>
      {group && <div className="notice" style={{ margin: "6px 8px 0" }}>Values marked ● are specific to “{group.label}”. Other values come from the base parameters. Set a value back to the base value to remove the override.</div>}

      {sections.map((sec) => {
        const fs = flds.filter((f) => f.group === sec && !(advancedHidden && f.advanced));
        const hidden = flds.filter((f) => f.group === sec && advancedHidden && f.advanced).length;
        if (!fs.length && !hidden) return null;
        return (
          <Section key={sec} title={sec} count={hidden ? `${hidden} advanced hidden` : undefined}>
            {fs.map((f) => {
              const overridden = !!group && f.name in group.overrides;
              const errs = errorMentions(errors, f.name, group?.label);
              const fid = `f-${f.name}`;
              return (
                <div key={f.name} className={`field${overridden ? " overridden" : ""}`}>
                  <label className="flabel" htmlFor={fid} title={f.help}>
                    {f.title}{f.symbol && <span className="sym">{f.symbol}</span>}
                    {f.live ? <span className="badge live" title="Can be changed while the simulation runs (Live parameters panel)">LIVE</span> : null}
                    {f.unit && <div className="unit">{f.unit}</div>}
                  </label>
                  <div>
                    <ValueInput field={f} value={eff[f.name]} params={eff} id={fid} invalid={errs.length > 0} onChange={(v) => setValue(f, v)} />
                    {overridden && <button className="btn small" style={{ marginTop: 2 }} onClick={() => setProtocol((q) => { delete q.groups.find((x) => x.id === group!.id)!.overrides[f.name]; return q; })}>Use base value ({fmt(p.parameters[f.name])})</button>}
                  </div>
                  {(mode === "guided" || errs.length > 0) && f.help && <span className="help">{f.help}</span>}
                  {errs.map((e, i) => <span key={i} className="ferr">{e}</span>)}
                </div>
              );
            })}
          </Section>
        );
      })}
      <InterventionsEditor p={p} model={model} flds={flds} />
    </div>
  );
}

function InterventionsEditor({ p, model, flds }: { p: Protocol; model: ModelInfo; flds: FieldInfo[] }) {
  const live = flds.filter((f) => f.live);
  const add = () => setProtocol((q) => {
    const f = live[0];
    q.interventions.push({ generation: Math.floor(q.generations / 2), parameter: f.name, value: structuredClone(q.parameters[f.name] ?? f.default), group: null, note: "" });
    return q;
  });
  const upd = (i: number, patch: Partial<Intervention>) => setProtocol((q) => { q.interventions[i] = { ...q.interventions[i], ...patch }; return q; });
  return (
    <Section title="Scheduled interventions" count={p.interventions.length} defaultOpen={p.interventions.length > 0}>
      <p className="faint">A parameter change applied between generation <i>t</i> and <i>t</i> + 1 (e.g. an environmental change). Only parameters marked LIVE can change during a run.</p>
      {live.length === 0 ? <p className="faint">This model has no parameters that can change during a run.</p> : (
        <>
          {p.interventions.map((iv, i) => {
            const f = live.find((x) => x.name === iv.parameter) ?? flds.find((x) => x.name === iv.parameter);
            return (
              <div key={i} className="stack" style={{ borderTop: i ? "1px solid var(--border-soft)" : undefined, padding: "5px 0", gap: 3 }}>
                <div className="row" style={{ flexWrap: "nowrap" }}>
                  <span className="faint">after gen.</span>
                  <NumberInput schema={{ type: "integer", minimum: 0, maximum: p.generations - 1 }} value={iv.generation} width={70} onChange={(v) => upd(i, { generation: v })} />
                  <select aria-label="Parameter" value={iv.parameter} onChange={(e) => {
                    const nf = live.find((x) => x.name === e.target.value)!;
                    upd(i, { parameter: nf.name, value: structuredClone(p.parameters[nf.name] ?? nf.default) });
                  }}>{live.map((x) => <option key={x.name} value={x.name}>{x.title}{x.symbol ? ` (${x.symbol})` : ""}</option>)}</select>
                  <button className="tool" aria-label="Remove intervention" onClick={() => setProtocol((q) => { q.interventions.splice(i, 1); return q; })}>✕</button>
                </div>
                <div className="row" style={{ flexWrap: "nowrap" }}>
                  <span className="faint">value</span>
                  <div style={{ flex: 1 }}>{f && <ValueInput field={f} value={iv.value} params={p.parameters} onChange={(v) => upd(i, { value: v })} />}</div>
                  <select aria-label="Applies to" style={{ width: "auto" }} value={iv.group ?? ""} onChange={(e) => upd(i, { group: e.target.value || null })}>
                    <option value="">all groups</option>
                    {p.groups.map((g) => <option key={g.id} value={g.id}>{g.label}</option>)}
                  </select>
                </div>
                <input aria-label="Note" placeholder="Note (optional)" value={iv.note} onChange={(e) => upd(i, { note: e.target.value })} />
              </div>
            );
          })}
          <button className="btn small" onClick={add}><Icon.Plus />Add intervention</button>
        </>
      )}
      <p className="faint" style={{ marginTop: 6 }}>{model.live_parameters.length} live parameter(s): {live.map((f) => f.symbol || f.title).join(", ")}.</p>
    </Section>
  );
}

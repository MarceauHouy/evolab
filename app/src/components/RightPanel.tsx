// Right dock: live parameter changes, theoretical values, individual / genotype inspector.
import { useEffect, useMemo, useState } from "react";
import { modelOf } from "../store";
import { intervene, run } from "../run";
import { engine } from "../engine/client";
import { defaults, fields } from "../lib/schema";
import { fmt } from "../lib/format";
import { ValueInput } from "./ValueInput";
import { Section, Tabs } from "./Section";
import type { TheoryValue } from "../engine/types";

export function RightPanel() {
  const [tab, setTab] = useState<"live" | "theory" | "inspect">("live");
  return (
    <>
      <Tabs tabs={[{ id: "live", label: "Live parameters" }, { id: "theory", label: "Theory" }, { id: "inspect", label: "Inspector" }]} value={tab} onChange={setTab} />
      <div className="tab-body">{tab === "live" ? <LivePanel /> : tab === "theory" ? <TheoryPanel /> : <InspectorPanel />}</div>
    </>
  );
}

function effectiveParams(gid: string) {
  const d = run.get().data!;
  const p = d.meta.protocol;
  const g = p.groups.find((x) => x.id === gid)!;
  const m = modelOf(p);
  const cur: Record<string, unknown> = { ...(m ? defaults(m) : {}), ...p.parameters, ...g.overrides };
  const ivs = [...p.interventions, ...d.live].filter((iv) => iv.generation <= d.generation && (iv.group === null || iv.group === gid))
    .sort((a, b) => a.generation - b.generation);
  for (const iv of ivs) cur[iv.parameter] = iv.value;
  return cur;
}

function LivePanel() {
  const d = run.use((s) => s.data);
  const status = run.use((s) => s.status);
  run.use((s) => s.version);
  const model = modelOf(d?.meta.protocol ?? null);
  const [gid, setGid] = useState<string>("");
  const [draft, setDraft] = useState<Record<string, unknown>>({});
  const flds = useMemo(() => (model ? fields(model) : []), [model]);
  if (!d || !model) return <div className="pad muted">Start a run to change parameters while it runs.</div>;
  if (d.loaded) return <div className="pad muted">This run was loaded from a file. Re-run it (Simulation › Restart) to change parameters live.</div>;
  const target = gid || d.meta.groups[0].id;
  const eff = effectiveParams(target);
  const live = flds.filter((f) => f.live);
  const fixed = flds.filter((f) => !f.live);
  const finished = d.generation >= d.G;
  return (
    <div>
      <div className="pad stack" style={{ borderBottom: "1px solid var(--border-soft)" }}>
        <p className="faint" style={{ margin: 0 }}>Changes apply between generation {d.generation} and {d.generation + 1}. They are recorded in the run and replayed when it is reproduced.</p>
        <div className="row"><label htmlFor="live-group" className="muted">Apply to</label>
          <select id="live-group" style={{ width: "auto", flex: 1 }} value={gid} onChange={(e) => { setGid(e.target.value); setDraft({}); }}>
            <option value="">All groups</option>
            {d.meta.groups.map((g) => <option key={g.id} value={g.id}>{g.label} only</option>)}
          </select></div>
        {!gid && d.meta.groups.length > 1 && <p className="faint" style={{ margin: 0 }}>Current values shown for “{d.meta.groups[0].label}”.</p>}
      </div>
      <Section title="Can change during the run" count={live.length}>
        {live.map((f) => {
          const changed = f.name in draft && JSON.stringify(draft[f.name]) !== JSON.stringify(eff[f.name]);
          return (
            <div className="field" key={f.name}>
              <label className="flabel" title={f.help}>{f.title}{f.symbol && <span className="sym">{f.symbol}</span>}{f.unit && <div className="unit">{f.unit}</div>}</label>
              <div className="stack" style={{ gap: 2 }}>
                <ValueInput field={f} value={f.name in draft ? draft[f.name] : eff[f.name]} params={eff} onChange={(v) => setDraft({ ...draft, [f.name]: v })} />
                {changed && (
                  <div className="row">
                    <button className="btn small primary" disabled={finished || status === "starting"} onClick={async () => {
                      await intervene(f.name, draft[f.name], gid || null);
                      const { [f.name]: _, ...rest } = draft;
                      setDraft(rest);
                    }}>Apply</button>
                    <button className="btn small" onClick={() => { const { [f.name]: _, ...rest } = draft; setDraft(rest); }}>Cancel</button>
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </Section>
      <Section title="Require a restart" count={fixed.length} defaultOpen={false}>
        <p className="faint">These define the initial state or the structure of the model. Edit them in the Protocol panel, then restart (Ctrl+R).</p>
        <div className="kv">
          {fixed.map((f) => [<span key={f.name + "k"}>{f.title}</span>, <span key={f.name + "v"} className="mono">{fmt(eff[f.name])}</span>])}
        </div>
      </Section>
      {d.live.length > 0 && (
        <Section title="Interventions made in this run" count={d.live.length}>
          <table className="grid"><thead><tr><th className="num">After gen.</th><th>Parameter</th><th>Value</th><th>Group</th></tr></thead>
            <tbody>{d.live.map((iv, i) => <tr key={i}><td className="num">{iv.generation}</td><td>{iv.parameter}</td><td className="mono">{fmt(iv.value)}</td>
              <td>{iv.group ? d.meta.groups.find((g) => g.id === iv.group)?.label : "all"}</td></tr>)}</tbody></table>
        </Section>
      )}
    </div>
  );
}

export function TheoryValueRow({ v }: { v: TheoryValue }) {
  return (
    <tr>
      <td>{v.label}{v.approximate ? <span className="badge approx" title="Approximation">≈</span> : <span className="badge theory">exact</span>}</td>
      <td className="num">{typeof v.value === "number" ? fmt(v.value) : v.value ?? "—"}{v.unit ? ` ${v.unit}` : ""}</td>
      <td><span className="mono" style={{ fontSize: 11 }}>{v.formula}</span>
        {v.assumptions && <div className="faint">Assumes: {v.assumptions}</div>}
        {v.reference && <div className="faint">{v.reference}</div>}</td>
    </tr>
  );
}

function TheoryPanel() {
  const d = run.use((s) => s.data);
  run.use((s) => s.version);
  if (!d?.theory) return <div className="pad muted">Theoretical predictions appear here once a run has started.</div>;
  return (
    <div>
      <p className="pad faint" style={{ margin: 0 }}>Values derived analytically from the model parameters (with interventions applied so far), not from the simulated data. Each holds only under its stated assumptions.</p>
      {d.meta.groups.map((g) => {
        const th = d.theory![g.id];
        return (
          <Section key={g.id} title={g.label} count={th?.values.length}>
            {th?.values.length ? (
              <table className="grid"><thead><tr><th>Quantity</th><th className="num">Value</th><th>Formula</th></tr></thead>
                <tbody>{th.values.map((v) => <TheoryValueRow key={v.id} v={v} />)}</tbody></table>
            ) : <p className="faint">No closed-form values for these parameters.</p>}
            {th?.unavailable.length > 0 && <div className="faint" style={{ marginTop: 6 }}>Not available: {th.unavailable.join(" ")}</div>}
          </Section>
        );
      })}
    </div>
  );
}

function InspectorPanel() {
  const d = run.use((s) => s.data);
  const version = run.use((s) => s.version);
  const status = run.use((s) => s.status);
  const [gid, setGid] = useState("");
  const [rep, setRep] = useState(0);
  const [res, setRes] = useState<{ columns: string[]; rows: unknown[][]; note?: string } | null>(null);
  const model = modelOf(d?.meta.protocol ?? null);
  const target = gid || d?.meta.groups[0]?.id || "";
  useEffect(() => {
    if (!d || status === "running") return;
    engine.call("inspect", { group: target, replicate: rep, limit: 300 }).then(setRes).catch((e) => setRes({ columns: [], rows: [], note: e.message }));
  }, [d, target, rep, version, status]);
  if (!d || !model) return <div className="pad muted">Start a run to inspect the population.</div>;
  const t = d.generation;
  const series = model.observables.filter((o) => o.kind === "series");
  const labels = d.dimLabels(target);
  return (
    <div>
      <div className="pad row" style={{ borderBottom: "1px solid var(--border-soft)" }}>
        {d.meta.groups.length > 1 && <select aria-label="Group" style={{ width: "auto" }} value={target} onChange={(e) => setGid(e.target.value)}>
          {d.meta.groups.map((g) => <option key={g.id} value={g.id}>{g.label}</option>)}</select>}
        <label className="muted">Replicate <input type="number" min={1} max={d.R} value={rep + 1} style={{ width: 70 }}
          onChange={(e) => setRep(Math.max(0, Math.min(d.R - 1, Number(e.target.value) - 1)))} /></label>
        <span className="faint">generation {t}</span>
      </div>
      <Section title="Current state (observed)">
        <table className="grid"><tbody>
          {series.map((o) => {
            const b = d.series[target]?.[o.id];
            if (!b) return null;
            const vals = Array.from({ length: Math.min(b.comps, 8) }, (_, c) => d.value(target, o.id, rep, t, c));
            const compLabels = o.dims.length === 1 ? labels[o.dims[0]] : undefined;
            return <tr key={o.id}><td title={o.description}>{o.label}{o.unit ? ` (${o.unit})` : ""}</td>
              <td className="num">{vals.map((v, i) => (compLabels && b.comps > 1 ? `${compLabels[i]}: ` : "") + fmt(v)).join("  ")}{b.comps > 8 ? " …" : ""}</td></tr>;
          })}
        </tbody></table>
      </Section>
      <Section title={model.individual_based ? "Individuals" : "Genotype classes"}>
        {status === "running" ? <p className="faint">Pause the run to inspect.</p> : res && (
          <>
            {res.note && <p className="faint">{res.note}</p>}
            {res.columns.length > 0 && (
              <div style={{ maxHeight: 420, overflow: "auto" }}>
                <table className="grid"><thead><tr>{res.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
                  <tbody>{res.rows.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j} className={typeof v === "number" ? "num" : ""}>{fmt(v)}</td>)}</tr>)}</tbody></table>
              </div>
            )}
          </>
        )}
      </Section>
    </div>
  );
}

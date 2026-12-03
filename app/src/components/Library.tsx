// Experiment library: the bundled protocols, with their scientific guide.
import { useState } from "react";
import { app, loadProtocol, newProtocol } from "../store";
import { run } from "../run";
import type { Protocol } from "../engine/types";

const LEVEL: Record<string, string> = { secondary: "Secondary", undergraduate: "Undergraduate", advanced: "Advanced" };

export function confirmDiscard(): boolean {
  return !app.get().dirty || window.confirm("The current protocol has unsaved changes. Discard them?");
}

export function openLibraryProtocol(p: Protocol) {
  if (!confirmDiscard()) return;
  loadProtocol(structuredClone(p), null);
  run.set({ data: null, status: "idle", startedProtocol: null });
  app.set({ leftTab: "protocol", centerTab: app.get().mode === "guided" ? "experiment" : "simulation" });
}

export function Library() {
  const info = app.use((s) => s.info)!;
  const current = app.use((s) => s.protocol?.library_id);
  const [sel, setSel] = useState<string | null>(current ?? info.library[0]?.library_id ?? null);
  const [q, setQ] = useState("");
  const [level, setLevel] = useState("");
  const list = info.library.filter((p) =>
    (!level || p.guide?.level === level) &&
    (!q || `${p.title} ${p.description} ${p.guide?.question ?? ""}`.toLowerCase().includes(q.toLowerCase())));
  const chosen = info.library.find((p) => p.library_id === sel);
  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%" }}>
      <div className="list-filter">
        <input aria-label="Search experiments" placeholder="Search…" value={q} onChange={(e) => setQ(e.target.value)} />
        <select aria-label="Level" style={{ width: "auto" }} value={level} onChange={(e) => setLevel(e.target.value)}>
          <option value="">All levels</option>{Object.entries(LEVEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
      </div>
      <ul className="list" style={{ flex: "1 1 50%", overflow: "auto", minHeight: 80 }} role="listbox" aria-label="Library experiments">
        {list.map((p) => (
          <li key={p.library_id} role="option" aria-selected={sel === p.library_id} className={sel === p.library_id ? "sel" : ""}
            tabIndex={0} onClick={() => setSel(p.library_id!)} onDoubleClick={() => openLibraryProtocol(p)}
            onKeyDown={(e) => { if (e.key === "Enter") openLibraryProtocol(p); }}>
            <div className="lt"><span className="num">{p.library_id!.slice(0, 2)}</span><span>{p.title}</span></div>
            <div className="sub">{info.models.find((m) => m.id === p.model.id)?.name} · {LEVEL[p.guide?.level ?? "secondary"]}</div>
          </li>
        ))}
        {list.length === 0 && <li className="faint">No experiment matches.</li>}
      </ul>
      {chosen && (
        <div style={{ flex: "1 1 50%", overflow: "auto", borderTop: "1px solid var(--border)", minHeight: 120 }} className="pad">
          <div className="row" style={{ justifyContent: "space-between", marginBottom: 4 }}>
            <strong>{chosen.title}</strong>
            <button className="btn primary" onClick={() => openLibraryProtocol(chosen)}>Open</button>
          </div>
          <p className="muted">{chosen.description}</p>
          {chosen.guide?.question && <p><span className="muted">Question:</span> {chosen.guide.question}</p>}
          <p className="faint">{chosen.groups.length} group(s) · {chosen.replicates} replicates · {chosen.generations} generations</p>
        </div>
      )}
      <div className="list-filter" style={{ borderTop: "1px solid var(--border)", borderBottom: 0 }}>
        <select aria-label="Model for a new experiment" id="new-model" defaultValue={info.models[0].id}>
          {info.models.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
        </select>
        <button className="btn" onClick={() => {
          if (!confirmDiscard()) return;
          const id = (document.getElementById("new-model") as HTMLSelectElement).value;
          loadProtocol(newProtocol(id), null);
          run.set({ data: null, status: "idle", startedProtocol: null });
          app.set({ leftTab: "protocol", centerTab: "simulation" });
        }}>New blank</button>
      </div>
    </div>
  );
}

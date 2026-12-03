// Bottom dock: console log and the table of simulation events.
import { useEffect, useRef, useState } from "react";
import { app } from "../store";
import { run } from "../run";
import { Tabs } from "./Section";

export function BottomPanel() {
  const tab = app.use((s) => s.bottomTab);
  const logs = app.use((s) => s.log);
  const d = run.use((s) => s.data);
  run.use((s) => s.version);
  const ref = useRef<HTMLDivElement>(null);
  const [filter, setFilter] = useState("");
  useEffect(() => { if (tab === "console" && ref.current) ref.current.scrollTop = ref.current.scrollHeight; }, [logs, tab]);
  const events = (d?.events ?? []).filter((e) => !filter || e.type === filter);
  const types = [...new Set((d?.events ?? []).map((e) => e.type))];
  return (
    <>
      <Tabs tabs={[{ id: "console", label: "Console" }, { id: "events", label: `Events${d?.events.length ? ` (${d.events.length})` : ""}` }]}
        value={tab} onChange={(t) => app.set({ bottomTab: t })}
        tools={tab === "console" ? <button className="btn small" onClick={() => app.set({ log: [] })}>Clear</button> :
          <select aria-label="Event type" value={filter} onChange={(e) => setFilter(e.target.value)} style={{ width: "auto", minHeight: 20, fontSize: 12 }}>
            <option value="">all types</option>{types.map((t) => <option key={t}>{t}</option>)}</select>} />
      <div className="tab-body" ref={ref}>
        {tab === "console" ? (
          <div className="console" role="log" aria-live="polite">
            {logs.map((l, i) => <div key={i} className={l.level}><span className="t">{l.t}</span>{l.text}</div>)}
          </div>
        ) : (
          events.length === 0 ? <div className="pad faint">No events (fixation, loss, extinction …) recorded.</div> :
          <table className="grid">
            <thead><tr><th className="num">Generation</th><th>Group</th><th className="num">Replicate</th><th>Event</th><th>Details</th></tr></thead>
            <tbody>{events.slice(-2000).map((e, i) => (
              <tr key={i}><td className="num">{e.generation}</td><td>{d!.meta.groups.find((g) => g.id === e.group)?.label ?? e.group}</td>
                <td className="num">{e.replicate === undefined ? "—" : e.replicate + 1}</td><td>{e.type}</td><td>{e.text ?? ""}</td></tr>
            ))}</tbody>
          </table>
        )}
      </div>
    </>
  );
}

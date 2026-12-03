import { useEffect } from "react";
import { app, DEFAULT_LAYOUT, loadProtocol, log, modelOf, newProtocol, openDialog, redo, restoreWorkspace, setLayout, undo } from "./store";
import { exportCsv, loadRunFile, pause, play, restart, run, saveRun, stepOnce } from "./run";
import { engine } from "./engine/client";
import { openTextFile, saveFile } from "./lib/files";
import { slug } from "./lib/format";
import type { InitInfo, Protocol } from "./engine/types";
import { MenuBar, type Menu } from "./components/MenuBar";
import { Icon } from "./components/Icons";
import { Splitter } from "./components/Splitter";
import { Tabs } from "./components/Section";
import { Library, confirmDiscard } from "./components/Library";
import { ProtocolEditor } from "./components/ProtocolEditor";
import { SimulationView } from "./components/PlotPanel";
import { RightPanel } from "./components/RightPanel";
import { BottomPanel } from "./components/BottomPanel";
import { AnalysisView, type AnalysisKind } from "./components/AnalysisView";
import { DataView } from "./components/DataView";
import { ModelView } from "./components/ModelView";
import { ExperimentView } from "./components/ExperimentView";
import { Dialogs } from "./components/Dialogs";

const CENTER = [
  { id: "experiment", label: "Experiment" }, { id: "simulation", label: "Simulation" }, { id: "analysis", label: "Analysis" },
  { id: "data", label: "Data" }, { id: "model", label: "Model" },
];

// ----- file commands -----------------------------------------------------------------------------
async function saveProtocol() {
  const p = app.get().protocol;
  if (!p) return;
  const path = await saveFile(app.get().fileName ?? `${slug(p.title)}.evolab-protocol.json`, JSON.stringify(p, null, 2), [{ name: "EvoLab protocol", extensions: ["json"] }]);
  if (path) { app.set({ dirty: false, fileName: path.split(/[\\/]/).pop() ?? path }); log("info", `Protocol saved: ${path}`); }
}

async function openFile() {
  const f = await openTextFile(".json,application/json");
  if (!f) return;
  let doc: any;
  try { doc = JSON.parse(f.text); } catch { return log("error", `${f.name} is not valid JSON.`); }
  if (doc?.format === "evolab-run") return loadRunFile(f.text, f.name);
  if (doc?.format !== "evolab-protocol") return log("error", `${f.name} is neither an EvoLab protocol nor an EvoLab run.`);
  if (!app.get().info?.models.some((m) => m.id === doc.model?.id)) return log("error", `${f.name} uses an unknown model '${doc.model?.id}'.`);
  if (!confirmDiscard()) return;
  loadProtocol(doc as Protocol, f.name);
  run.set({ data: null, status: "idle", startedProtocol: null });
  app.set({ leftTab: "protocol" });
  log("info", `Opened protocol ${f.name}.`);
}

function newExperiment() {
  if (!confirmDiscard()) return;
  const id = app.get().protocol?.model.id ?? app.get().info!.models[0].id;
  loadProtocol(newProtocol(id), null);
  run.set({ data: null, status: "idle", startedProtocol: null });
  app.set({ leftTab: "protocol", centerTab: "simulation" });
}

const analysis = (kind: AnalysisKind) => { app.set({ centerTab: "analysis", dialog: { kind: "analysis", props: { kind } } }); };

// ----- keyboard ------------------------------------------------------------------------------------
function onKey(e: KeyboardEvent) {
  const t = e.target as HTMLElement;
  const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName) && !(t as HTMLInputElement).type?.match(/checkbox|radio|range/);
  const mod = e.ctrlKey || e.metaKey;
  if (app.get().dialog && e.key !== "Escape") return;
  const k = e.key.toLowerCase();
  const act = (f: () => void) => { e.preventDefault(); f(); };
  if (e.key === "F5") return act(play);
  if (e.key === "F6") return act(pause);
  if (e.key === "F10") return act(stepOnce);
  if (e.key === "Escape" && app.get().dialog) return act(() => app.set({ dialog: null }));
  if (!mod) return;
  if (k === "s" && e.shiftKey) return act(saveRun);
  if (k === "s") return act(saveProtocol);
  if (k === "o") return act(openFile);
  if (k === "n") return act(newExperiment);
  if (k === "e") return act(() => exportCsv(null));
  if (k === "r") return act(restart);
  if (k === "b" && e.shiftKey) return act(() => setLayout({ right: !app.get().layout.right }));
  if (k === "b") return act(() => setLayout({ left: !app.get().layout.left }));
  if (k === "j") return act(() => setLayout({ bottom: !app.get().layout.bottom }));
  if (/^[1-5]$/.test(e.key)) return act(() => app.set({ centerTab: CENTER[Number(e.key) - 1].id }));
  if (typing) return; // let text fields handle their own undo
  if (k === "z" && !e.shiftKey) return act(undo);
  if (k === "y" || (k === "z" && e.shiftKey)) return act(redo);
}

// ----- components ----------------------------------------------------------------------------------
function Toolbar() {
  const st = run.use((s) => s.status);
  const d = run.use((s) => s.data);
  run.use((s) => s.version);
  const speed = run.use((s) => s.speed);
  const past = app.use((s) => s.past.length);
  const future = app.use((s) => s.future.length);
  const plots = app.use((s) => s.layout.plots);
  const mode = app.use((s) => s.mode);
  const hasP = app.use((s) => !!s.protocol);
  const running = st === "running";
  const frac = d ? Math.max(0, d.generation) / d.G : 0;
  return (
    <div className="toolbar" role="toolbar" aria-label="Main toolbar">
      <button className="tool" title="New experiment (Ctrl+N)" aria-label="New experiment" onClick={newExperiment}><Icon.New /></button>
      <button className="tool" title="Open protocol or run (Ctrl+O)" aria-label="Open" onClick={openFile}><Icon.Open /></button>
      <button className="tool" title="Save protocol (Ctrl+S)" aria-label="Save protocol" disabled={!hasP} onClick={saveProtocol}><Icon.Save /></button>
      <span className="sep" />
      <button className="tool" title="Undo (Ctrl+Z)" aria-label="Undo" disabled={!past} onClick={undo}><Icon.Undo /></button>
      <button className="tool" title="Redo (Ctrl+Y)" aria-label="Redo" disabled={!future} onClick={redo}><Icon.Redo /></button>
      <span className="sep" />
      {running
        ? <button className="tool on" title="Pause (F6)" aria-label="Pause" onClick={pause}><Icon.Pause />Pause</button>
        : <button className="tool" title="Run / continue (F5)" aria-label="Run" disabled={!hasP || st === "starting"} onClick={play}><Icon.Run />{d && !d.loaded && st === "paused" ? "Continue" : "Run"}</button>}
      <button className="tool" title="Step one generation (F10)" aria-label="Step" disabled={!hasP || st === "starting"} onClick={stepOnce}><Icon.Step /></button>
      <button className="tool" title="Restart with the current protocol (Ctrl+R)" aria-label="Restart" disabled={!hasP || st === "starting"} onClick={restart}><Icon.Restart /></button>
      <label title="Simulation speed">
        <select aria-label="Speed" style={{ width: "auto", minHeight: 22, fontSize: 12 }} value={speed} onChange={(e) => run.set({ speed: Number(e.target.value) })}>
          <option value={0}>maximum speed</option><option value={50}>50 gen/s</option><option value={10}>10 gen/s</option><option value={2}>2 gen/s</option>
        </select>
      </label>
      <div className="progress" aria-hidden="true"><div style={{ width: `${frac * 100}%` }} /></div>
      <span className="gen-readout" aria-live="off">gen {d ? Math.max(0, d.generation) : 0} / {d?.G ?? app.get().protocol?.generations ?? 0}</span>
      <span className="sep" />
      <button className="tool" title="Export all data as CSV (Ctrl+E)" aria-label="Export CSV" disabled={!d} onClick={() => exportCsv(null)}><Icon.Csv /></button>
      <button className="tool" title="Save run with results and provenance (Ctrl+Shift+S)" aria-label="Save run" disabled={!d} onClick={saveRun}><Icon.Table /></button>
      <button className="tool" title="Verify that the run reproduces exactly" aria-label="Verify reproducibility" disabled={!d || running} onClick={() => openDialog("verify")}><Icon.Verify /></button>
      <span className="sep" />
      {([1, 2, 4] as const).map((n) => {
        const I = n === 1 ? Icon.Layout1 : n === 2 ? Icon.Layout2 : Icon.Layout4;
        return <button key={n} className={`tool${plots === n ? " on" : ""}`} title={`${n} plot${n > 1 ? "s" : ""}`} aria-label={`${n} plots`} aria-pressed={plots === n}
          onClick={() => { setLayout({ plots: n }); app.set({ centerTab: "simulation" }); }}><I /></button>;
      })}
      <span className="spacer" />
      <div role="radiogroup" aria-label="Mode" className="row" style={{ gap: 0 }}>
        {(["guided", "research"] as const).map((m) => (
          <button key={m} role="radio" aria-checked={mode === m} className={`tool${mode === m ? " on" : ""}`} onClick={() => app.set({ mode: m })}>
            {m === "guided" ? "Guided" : "Research"}</button>
        ))}
      </div>
    </div>
  );
}

function StatusBar() {
  const engineState = app.use((s) => s.engine);
  const msg = app.use((s) => s.engineMsg);
  const p = app.use((s) => s.protocol);
  const errors = app.use((s) => s.errors.length);
  const dirty = app.use((s) => s.dirty);
  const file = app.use((s) => s.fileName);
  const st = run.use((s) => s.status);
  const gps = run.use((s) => s.genPerSec);
  const d = run.use((s) => s.data);
  const model = modelOf(p);
  const color = engineState === "ready" ? "var(--ok)" : engineState === "error" ? "var(--error)" : "var(--warn)";
  return (
    <div className="statusbar" role="status">
      <span><i className="status-dot" style={{ background: color }} />{engineState === "ready" ? "Engine ready" : msg}</span>
      <span>{model ? model.name : "No model"}</span>
      <span>{p ? `${p.groups.length} group(s) × ${p.replicates} rep.` : ""}</span>
      <span>{errors ? `${errors} protocol error(s)` : p ? "Protocol valid" : ""}</span>
      <span className="grow">{file ?? p?.title ?? ""}{dirty ? " (modified)" : ""}</span>
      <span>{d?.loaded ? "Loaded run" : st}{st === "running" && gps ? ` · ${gps.toFixed(gps < 10 ? 1 : 0)} gen/s` : ""}</span>
      <span>seed {d?.meta.protocol.seed ?? p?.seed ?? "—"}</span>
    </div>
  );
}

function useMenus(): Menu[] {
  const st = run.use((s) => s.status);
  const hasRun = run.use((s) => !!s.data);
  const speed = run.use((s) => s.speed);
  const s = app.use((x) => x);
  const hasP = !!s.protocol;
  const model = modelOf(s.protocol);
  const L = s.layout;
  const mid = model?.id ?? "";
  return [
    { title: "File", items: [
      { label: "New experiment", key: "Ctrl+N", action: newExperiment },
      { label: "Open protocol or run…", key: "Ctrl+O", action: openFile },
      { sep: true },
      { label: "Save protocol…", key: "Ctrl+S", action: saveProtocol, disabled: !hasP },
      { label: "Save run with results…", key: "Ctrl+Shift+S", action: saveRun, disabled: !hasRun },
      { sep: true },
      { label: "Export all data (CSV)…", key: "Ctrl+E", action: () => exportCsv(null), disabled: !hasRun },
    ] },
    { title: "Edit", items: [
      { label: "Undo", key: "Ctrl+Z", action: undo, disabled: !s.past.length },
      { label: "Redo", key: "Ctrl+Y", action: redo, disabled: !s.future.length },
      { sep: true },
      { label: "Edit protocol", action: () => { setLayout({ left: true }); app.set({ leftTab: "protocol" }); }, disabled: !hasP },
      { label: "Parameter sweep (batch)…", action: () => openDialog("sweep"), disabled: !hasP },
    ] },
    { title: "Experiment", items: [
      { label: "Experiment library", action: () => { setLayout({ left: true }); app.set({ leftTab: "library" }); } },
      { label: "Experiment overview and guide", key: "Ctrl+1", action: () => app.set({ centerTab: "experiment" }), disabled: !hasP },
      { label: "Protocol editor", action: () => { setLayout({ left: true }); app.set({ leftTab: "protocol" }); }, disabled: !hasP },
      { sep: true },
      { label: "Parameter sweep (batch)…", action: () => openDialog("sweep"), disabled: !hasP },
    ] },
    { title: "Simulation", items: [
      { label: st === "paused" ? "Continue" : "Run", key: "F5", action: play, disabled: !hasP || st === "running" },
      { label: "Pause", key: "F6", action: pause, disabled: st !== "running" },
      { label: "Step one generation", key: "F10", action: stepOnce, disabled: !hasP },
      { label: "Restart", key: "Ctrl+R", action: restart, disabled: !hasP },
      { sep: true }, { head: "Speed" },
      ...[[0, "Maximum"], [50, "50 generations/s"], [10, "10 generations/s"], [2, "2 generations/s"]].map(([v, l]) =>
        ({ label: l as string, checked: speed === v, action: () => run.set({ speed: v as number }) })),
      { sep: true },
      { label: "Verify reproducibility…", action: () => openDialog("verify"), disabled: !hasRun || st === "running" },
    ] },
    { title: "Analysis", items: [
      { label: "Compare groups at a generation", action: () => analysis("summary"), disabled: !hasRun },
      { label: "Mean trajectory with CI", action: () => analysis("timeseries"), disabled: !hasRun },
      { label: "Linear regression", action: () => analysis("regression"), disabled: !hasRun },
      { sep: true },
      { label: "Fixation and loss", action: () => analysis("fixation"), disabled: !hasRun || !["wf_locus", "moran", "multilocus"].includes(mid) },
      { label: "Effective population size", action: () => analysis("ne"), disabled: !hasRun || !["wf_locus", "moran", "multilocus"].includes(mid) },
      { label: "Breeder's equation", action: () => analysis("breeder"), disabled: !hasRun || mid !== "quantitative" },
      { sep: true },
      { label: "Data table", key: "Ctrl+4", action: () => app.set({ centerTab: "data" }), disabled: !hasRun },
    ] },
    { title: "View", items: [
      { label: "Left panel (library, protocol)", key: "Ctrl+B", checked: L.left, action: () => setLayout({ left: !L.left }) },
      { label: "Right panel (live, theory, inspector)", key: "Ctrl+Shift+B", checked: L.right, action: () => setLayout({ right: !L.right }) },
      { label: "Bottom panel (console, events)", key: "Ctrl+J", checked: L.bottom, action: () => setLayout({ bottom: !L.bottom }) },
      { sep: true }, { head: "Plots" },
      ...([1, 2, 4] as const).map((n) => ({ label: `${n} plot${n > 1 ? "s" : ""}`, checked: L.plots === n, action: () => setLayout({ plots: n }) })),
      { sep: true }, { head: "Mode" },
      { label: "Guided", checked: s.mode === "guided", action: () => app.set({ mode: "guided" }) },
      { label: "Research", checked: s.mode === "research", action: () => app.set({ mode: "research" }) },
      { sep: true }, { head: "Theme" },
      { label: "Light", checked: s.theme === "light", action: () => app.set({ theme: "light" }) },
      { label: "Dark", checked: s.theme === "dark", action: () => app.set({ theme: "dark" }) },
      { sep: true },
      { label: "Reset layout", action: () => app.set({ layout: { ...DEFAULT_LAYOUT } }) },
    ] },
    { title: "Help", items: [
      { label: "Quick guide", action: () => openDialog("guide") },
      { label: "Model documentation", key: "Ctrl+5", action: () => app.set({ centerTab: "model" }), disabled: !hasP },
      { label: "Keyboard shortcuts", action: () => openDialog("shortcuts") },
      { sep: true },
      { label: "About EvoLab", action: () => openDialog("about") },
    ] },
  ];
}

function Workspace() {
  const L = app.use((s) => s.layout);
  const leftTab = app.use((s) => s.leftTab);
  const center = app.use((s) => s.centerTab);
  const menus = useMenus();
  const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v));
  return (
    <div className="app">
      <MenuBar menus={menus} />
      <Toolbar />
      <div className="workspace">
        {L.left && (
          <>
            <div className="dock dock-left" style={{ width: L.leftW }}>
              <Tabs tabs={[{ id: "library", label: "Library" }, { id: "protocol", label: "Protocol" }]} value={leftTab} onChange={(t) => app.set({ leftTab: t })} />
              <div className="tab-body">{leftTab === "library" ? <Library /> : <ProtocolEditor />}</div>
            </div>
            <Splitter dir="v" label="Resize left panel" onDrag={(dx) => setLayout({ leftW: clamp(app.get().layout.leftW + dx, 220, 700) })} />
          </>
        )}
        <div className="center">
          <div className="center-main">
            <Tabs tabs={CENTER} value={center} onChange={(t) => app.set({ centerTab: t })} />
            <div className="tab-body" style={{ display: "flex", flexDirection: "column", overflow: center === "simulation" || center === "analysis" || center === "data" ? "hidden" : "auto" }}>
              {center === "experiment" && <ExperimentView />}
              {center === "simulation" && <SimulationView />}
              {center === "analysis" && <AnalysisView />}
              {center === "data" && <DataView />}
              {center === "model" && <ModelView />}
            </div>
          </div>
          {L.bottom && (
            <>
              <Splitter dir="h" label="Resize bottom panel" onDrag={(dy) => setLayout({ bottomH: clamp(app.get().layout.bottomH - dy, 60, 500) })} />
              <div className="dock-bottom" style={{ height: L.bottomH }}><BottomPanel /></div>
            </>
          )}
        </div>
        {L.right && (
          <>
            <Splitter dir="v" label="Resize right panel" onDrag={(dx) => setLayout({ rightW: clamp(app.get().layout.rightW - dx, 220, 640) })} />
            <div className="dock dock-right" style={{ width: L.rightW }}><RightPanel /></div>
          </>
        )}
      </div>
      <StatusBar />
      <Dialogs />
    </div>
  );
}

let started = false;

export default function App() {
  const state = app.use((s) => s.engine);
  const msg = app.use((s) => s.engineMsg);
  useEffect(() => {
    window.addEventListener("keydown", onKey);
    const beforeUnload = (e: BeforeUnloadEvent) => { if (app.get().dirty) { e.preventDefault(); } };
    window.addEventListener("beforeunload", beforeUnload);
    const cleanup = () => { window.removeEventListener("keydown", onKey); window.removeEventListener("beforeunload", beforeUnload); };
    if (started) return cleanup;
    started = true;
    engine.onProgress = (text) => app.set({ engineMsg: text });
    const base = new URL(".", document.baseURI).href;
    engine.call<InitInfo>("init", { base }).then((info) => {
      app.set({ info, engine: "ready" });
      const pv = info.provenance;
      log("info", `EvoLab ${info.engine_version} ready — Python ${pv.python}, NumPy ${pv.numpy}, SciPy ${pv.scipy} (${pv.platform}). ${info.models.length} models, ${info.library.length} library experiments.`);
      const saved = restoreWorkspace();
      if (saved && info.models.some((m) => m.id === saved.protocol.model.id)) {
        loadProtocol(saved.protocol, saved.fileName);
        log("info", "Restored the protocol from the previous session.");
      } else if (info.library.length) {
        loadProtocol(structuredClone(info.library[0]), null);
        app.set({ centerTab: "experiment" });
      }
    }).catch((e) => {
      app.set({ engine: "error", engineMsg: `Engine failed to start: ${e.message}` });
    });
    return cleanup;
  }, []);
  if (state !== "ready") {
    return (
      <div className="splash" role="status">
        <strong style={{ fontSize: 15, color: "var(--text)" }}>EvoLab</strong>
        {state === "loading" ? <><div className="bar"><div /></div><span>{msg}</span></> :
          <div className="notice error" style={{ maxWidth: 560 }}>{msg}<br />If you are running from source, run <code>npm run setup</code> first.</div>}
      </div>
    );
  }
  return <Workspace />;
}

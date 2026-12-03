// Run state: receives frames from the engine and drives the simulation loop.
import { createStore } from "./lib/createStore";
import { engine } from "./engine/client";
import type { EventRec, FrameHeader, Intervention, Protocol, RunMeta, TheoryGroup } from "./engine/types";
import { app, loadProtocol, log, modelOf } from "./store";
import { saveFile } from "./lib/files";
import { slug } from "./lib/format";

export interface SeriesBuf { shape: number[]; comps: number; data: Float64Array }
export interface Snap { replicate: number; generation: number; shape: number[]; data: Float64Array }

export class RunData {
  series: Record<string, Record<string, SeriesBuf>> = {};
  snaps: Record<string, Record<string, Snap[]>> = {};
  events: EventRec[] = [];
  generation = -1;
  theory: Record<string, TheoryGroup> | null = null;
  live: Intervention[];
  constructor(public meta: RunMeta, public loaded = false) {
    this.live = meta.live_interventions ?? [];
  }
  get G() { return this.meta.generations; }
  get R() { return this.meta.protocol.replicates; }

  apply(h: FrameHeader, data: Float64Array) {
    const G1 = this.G + 1;
    for (const g of h.groups) {
      const gs = (this.series[g.id] ??= {});
      for (const s of g.series) {
        const [R, n, ...dims] = s.shape;
        const C = dims.reduce((a, b) => a * b, 1);
        let buf = gs[s.obs];
        if (!buf) {
          buf = gs[s.obs] = { shape: [R, G1, ...dims], comps: C, data: new Float64Array(R * G1 * C).fill(NaN) };
        }
        const chunk = data.subarray(s.offset, s.offset + s.size);
        for (let r = 0; r < R; r++) buf.data.set(chunk.subarray(r * n * C, (r + 1) * n * C), (r * G1 + h.from) * C);
      }
      const sn = (this.snaps[g.id] ??= {});
      for (const s of g.snapshots) {
        (sn[s.obs] ??= []).push({ replicate: s.replicate, generation: s.generation, shape: s.shape,
                                  data: data.slice(s.offset, s.offset + s.size) });
      }
    }
    this.events.push(...h.events);
    this.generation = h.generation;
  }

  /** Value of component c of observable obs for replicate r at generation t. */
  value(gid: string, obs: string, r: number, t: number, c = 0): number {
    const b = this.series[gid]?.[obs];
    if (!b) return NaN;
    return b.data[(r * (this.G + 1) + t) * b.comps + c];
  }

  dimLabels(gid: string): Record<string, string[]> {
    return this.meta.groups.find((g) => g.id === gid)?.dim_labels ?? {};
  }
}

interface RunState {
  status: "idle" | "starting" | "running" | "paused" | "done" | "error";
  data: RunData | null;
  version: number;
  speed: number; // generations per second; 0 = as fast as possible
  genPerSec: number;
  startedProtocol: string | null; // JSON of the protocol the run was started with
}

export const run = createStore<RunState>({ status: "idle", data: null, version: 0, speed: 0, genPerSec: 0, startedProtocol: null });

const bump = () => run.set((s) => ({ version: s.version + 1 }));
let loopToken = 0;

async function fetchTheory() {
  const d = run.get().data;
  if (!d) return;
  try {
    const { header, data } = await engine.call<{ header: Record<string, TheoryGroup>; data: Float64Array }>("theory");
    for (const g of Object.values(header)) for (const s of g.series) s.data = data.subarray(s.offset, s.offset + s.size);
    d.theory = header;
    bump();
  } catch (e) {
    log("warn", `Theory could not be computed: ${(e as Error).message}`);
  }
}

function logEvents(events: EventRec[]) {
  const ext = events.filter((e) => e.type === "extinction");
  for (const e of ext.slice(0, 5)) log("info", `Generation ${e.generation}: ${groupLabel(e.group)}, replicate ${(e.replicate ?? 0) + 1} — ${e.text}`);
  if (ext.length > 5) log("info", `… ${ext.length - 5} more extinction events (see Events)`);
}

function groupLabel(id: string) {
  return run.get().data?.meta.groups.find((g) => g.id === id)?.label ?? id;
}

export function protocolChangedSinceStart(): boolean {
  const s = run.get();
  const p = app.get().protocol;
  return !!(s.startedProtocol && p && JSON.stringify(p) !== s.startedProtocol);
}

export async function start(autoplay: boolean, live: Intervention[] = []): Promise<boolean> {
  const p = app.get().protocol;
  if (!p) return false;
  if (app.get().errors.length) {
    log("error", "The protocol is not valid; see the messages in the Protocol panel.");
    app.set({ leftTab: "protocol" });
    return false;
  }
  loopToken++;
  run.set({ status: "starting" });
  try {
    const meta = await engine.call<RunMeta>("start", { protocol: p, live });
    const d = new RunData(meta);
    const first = await engine.call<{ header: FrameHeader; data: Float64Array }>("step", { n: 0 });
    d.apply(first.header, first.data);
    run.set({ data: d, status: "paused", startedProtocol: JSON.stringify(p), genPerSec: 0 });
    log("info", `Started "${p.title}": ${p.groups.length} group(s) × ${p.replicates} replicate(s), ${p.generations} generations, seed ${p.seed}.`);
    bump();
    await fetchTheory();
    if (autoplay) loop();
    return true;
  } catch (e) {
    run.set({ status: "error" });
    log("error", `Could not start: ${(e as Error).message}`);
    return false;
  }
}

async function loop() {
  const token = ++loopToken;
  run.set({ status: "running" });
  let n = 1;
  let last = performance.now();
  let gensWindow = 0, t0 = performance.now();
  while (token === loopToken) {
    const d = run.get().data;
    if (!d || d.generation >= d.G) break;
    const speed = run.get().speed;
    if (speed > 0) {
      const due = Math.floor(((performance.now() - last) / 1000) * speed);
      if (due < 1) { await new Promise((r) => setTimeout(r, Math.max(4, 1000 / speed / 2))); continue; }
      n = Math.min(due, 50);
    }
    let engineMs = 0;
    try {
      const { header, data } = await engine.call<{ header: FrameHeader; data: Float64Array }>("step", { n });
      if (token !== loopToken && run.get().data !== d) return;
      d.apply(header, data);
      logEvents(header.events);
      gensWindow += header.generation - header.from + 1;
      engineMs = header.engine_ms ?? 0;
    } catch (e) {
      log("error", `Simulation error: ${(e as Error).message}`);
      run.set({ status: "error" });
      return;
    }
    last = performance.now();
    // Size batches from engine time only (aim for ~60 ms per request), so slow redraws do not throttle the run.
    if (speed === 0) n = Math.max(1, Math.min(1000, Math.round(n * Math.min(2, 60 / Math.max(engineMs, 0.5)))));
    if (performance.now() - t0 > 500) {
      run.set({ genPerSec: (gensWindow * 1000) / (performance.now() - t0) });
      gensWindow = 0;
      t0 = performance.now();
    }
    bump();
    await new Promise((r) => setTimeout(r, 0)); // let the UI paint
  }
  if (token === loopToken) {
    const d = run.get().data;
    const finished = !!d && d.generation >= d.G;
    run.set({ status: finished ? "done" : "paused" });
    if (finished) log("info", `Run complete at generation ${d!.generation}.`);
  }
}

export async function play() {
  const s = run.get();
  if (s.status === "running") return;
  if (!s.data || s.data.loaded || s.status === "done" || s.status === "idle" || s.status === "error") {
    await start(true);
  } else {
    if (protocolChangedSinceStart()) log("warn", "The protocol was edited after this run started; restart (Ctrl+R) to apply the changes. Continuing the current run.");
    loop();
  }
}

export function pause() {
  if (run.get().status === "running") {
    loopToken++;
    run.set({ status: "paused" });
  }
}

export async function stepOnce() {
  const s = run.get();
  if (s.status === "running") return pause();
  if (!s.data || s.data.loaded || s.status === "idle" || s.status === "done" || s.status === "error") {
    if (!(await start(false))) return;
  }
  const d = run.get().data!;
  if (d.generation >= d.G) return;
  const { header, data } = await engine.call<{ header: FrameHeader; data: Float64Array }>("step", { n: 1 });
  d.apply(header, data);
  logEvents(header.events);
  if (d.generation >= d.G) run.set({ status: "done" });
  bump();
}

export async function restart() {
  pause();
  await start(false);
}

export async function intervene(parameter: string, value: unknown, group: string | null) {
  const d = run.get().data;
  if (!d || d.loaded) return;
  try {
    const iv = await engine.call<Intervention>("intervene", { parameter, value, group });
    d.live.push(iv);
    log("info", `Intervention at generation ${iv.generation}: ${parameter} = ${JSON.stringify(value)} (${group ? groupLabel(group) : "all groups"}). Logged for replay.`);
    bump();
    fetchTheory();
  } catch (e) {
    log("error", `Intervention refused: ${(e as Error).message}`);
  }
}

export async function loadRunFile(text: string, name: string) {
  pause();
  try {
    const { meta, header, data } = await engine.call<{ meta: RunMeta; header: FrameHeader; data: Float64Array }>("load_run", { text });
    const d = new RunData(meta, true);
    d.apply(header, data);
    loadProtocol(meta.protocol as Protocol, null);
    run.set({ data: d, status: "done", startedProtocol: JSON.stringify(meta.protocol) });
    bump();
    await fetchTheory();
    log("info", `Opened run "${name}" (generation ${d.generation}, created ${meta.provenance?.created_utc ?? "?"} with EvoLab ${meta.provenance?.engine_version ?? "?"}, NumPy ${meta.provenance?.numpy ?? "?"}).`);
  } catch (e) {
    log("error", `Could not open run: ${(e as Error).message}`);
  }
}

export async function saveRun() {
  const d = run.get().data;
  if (!d) return log("warn", "No run to save.");
  pause();
  const doc = await engine.call<string>("run_document");
  const path = await saveFile(`${slug(d.meta.protocol.title)}.evolab-run.json`, doc, [{ name: "EvoLab run", extensions: ["json"] }]);
  if (path) log("info", `Run saved: ${path}`);
}

export async function exportCsv(observables: string[] | null = null, groups: string[] | null = null) {
  const d = run.get().data;
  if (!d) return log("warn", "No data to export.");
  try {
    const csv = await engine.call<string>("csv", { observables, groups });
    const suffix = groups?.length === 1 ? `-${slug(groups[0])}` : "";
    const path = await saveFile(`${slug(d.meta.protocol.title)}${suffix}.csv`, csv, [{ name: "CSV", extensions: ["csv"] }]);
    if (path) log("info", `Data exported: ${path}`);
  } catch (e) {
    log("error", `Export failed: ${(e as Error).message}`);
  }
}

export function currentModel() {
  return modelOf(run.get().data?.meta.protocol ?? app.get().protocol);
}

export function protocolForReplay(): Protocol | null {
  return run.get().data?.meta.protocol ?? null;
}

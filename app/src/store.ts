import { createStore } from "./lib/createStore";
import { defaults } from "./lib/schema";
import { timestamp } from "./lib/format";
import { engine } from "./engine/client";
import type { InitInfo, ModelInfo, Protocol } from "./engine/types";

export type View = "time" | "profile" | "map" | "dist" | "phase";
export interface PlotSpec {
  view: View;
  obs: string;
  obsY?: string;
  comps: Record<string, number | "all">; // dimension -> index, or "all"
  compsY?: Record<string, number | "all">;
  display: "both" | "replicates" | "mean";
  theory: boolean;
  logY: boolean;
  gen: number | null; // null = latest
  replicate: number;
  group: string | null;
}
export interface LogEntry { t: string; level: "info" | "warn" | "error"; text: string }
export interface Layout {
  left: boolean; right: boolean; bottom: boolean;
  leftW: number; rightW: number; bottomH: number; plots: 1 | 2 | 4;
}
export interface Dialog { kind: string; props?: Record<string, unknown> }

interface AppState {
  info: InitInfo | null;
  engine: "loading" | "ready" | "error";
  engineMsg: string;
  protocol: Protocol | null;
  past: Protocol[];
  future: Protocol[];
  dirty: boolean;
  fileName: string | null;
  errors: string[];
  mode: "guided" | "research";
  theme: "light" | "dark";
  layout: Layout;
  centerTab: string;
  leftTab: string;
  bottomTab: string;
  editingGroup: string | null;
  plots: PlotSpec[];
  log: LogEntry[];
  dialog: Dialog | null;
}

const PREFS = "evolab.prefs.v1";
const WORKSPACE = "evolab.workspace.v1";
const savedPrefs = (() => { try { return JSON.parse(localStorage.getItem(PREFS) || "{}"); } catch { return {}; } })();

export const DEFAULT_LAYOUT: Layout = { left: true, right: true, bottom: true, leftW: 390, rightW: 300, bottomH: 150, plots: 4 };

export const app = createStore<AppState>({
  info: null, engine: "loading", engineMsg: "Starting…",
  protocol: null, past: [], future: [], dirty: false, fileName: null, errors: [],
  mode: savedPrefs.mode ?? "guided", theme: savedPrefs.theme ?? "light",
  layout: { ...DEFAULT_LAYOUT, ...(savedPrefs.layout ?? {}) },
  centerTab: "simulation", leftTab: "library", bottomTab: "console", editingGroup: null,
  plots: [], log: [], dialog: null,
});

app.subscribe(() => {
  const s = app.get();
  localStorage.setItem(PREFS, JSON.stringify({ mode: s.mode, theme: s.theme, layout: s.layout }));
  document.documentElement.dataset.theme = s.theme;
});

export function log(level: LogEntry["level"], text: string) {
  app.set((s) => ({ log: [...s.log.slice(-999), { t: timestamp(), level, text }] }));
}

export function modelOf(p: Protocol | null): ModelInfo | null {
  const info = app.get().info;
  return (p && info?.models.find((m) => m.id === p.model.id)) || null;
}

export function obsMeta(model: ModelInfo | null, id: string) {
  return model?.observables.find((o) => o.id === id);
}

// ----- protocol editing with undo/redo and live validation -------------------------------------
let validateTimer: ReturnType<typeof setTimeout> | undefined;
function revalidate() {
  clearTimeout(validateTimer);
  validateTimer = setTimeout(async () => {
    const p = app.get().protocol;
    if (!p || app.get().engine !== "ready") return;
    try {
      app.set({ errors: await engine.call<string[]>("validate", { protocol: p }) });
    } catch (e) {
      app.set({ errors: [String((e as Error).message)] });
    }
    localStorage.setItem(WORKSPACE, JSON.stringify({ protocol: p, fileName: app.get().fileName }));
  }, 250);
}

export function setProtocol(update: Protocol | ((p: Protocol) => Protocol)) {
  const cur = app.get().protocol;
  if (!cur) return;
  const next = typeof update === "function" ? update(structuredClone(cur)) : update;
  app.set((s) => ({ protocol: next, past: [...s.past.slice(-99), cur], future: [], dirty: true }));
  revalidate();
}

export function undo() {
  const { past, protocol, future } = app.get();
  if (!past.length || !protocol) return;
  app.set({ protocol: past[past.length - 1], past: past.slice(0, -1), future: [protocol, ...future], dirty: true });
  revalidate();
}

export function redo() {
  const { past, protocol, future } = app.get();
  if (!future.length || !protocol) return;
  app.set({ protocol: future[0], future: future.slice(1), past: [...past, protocol], dirty: true });
  revalidate();
}

export function defaultPlots(p: Protocol): PlotSpec[] {
  const m = modelOf(p);
  if (!m) return [];
  const wanted = [...(p.guide?.suggested_plots ?? []), ...m.default_plots, ...m.observables.map((o) => o.id)];
  const ids = [...new Set(wanted)].filter((id) => m.observables.some((o) => o.id === id));
  return [0, 1, 2, 3].map((i) => plotFor(m, ids[i % ids.length]));
}

export function plotFor(m: ModelInfo, id: string): PlotSpec {
  const o = m.observables.find((x) => x.id === id)!;
  const view: View = o.kind === "snapshot" ? (o.id.endsWith("map") ? "map" : "dist") : o.dims.includes("column") ? "profile" : "time";
  const comps: Record<string, number | "all"> = {};
  // Show every component of the first dimension (demes, loci, genotypes …) and the first of the others.
  o.dims.forEach((d, i) => { comps[d] = d === "genotype" || (i === 0 && !o.dims.includes("genotype")) ? "all" : 0; });
  return { view, obs: id, comps, display: "both", theory: true, logY: false, gen: null, replicate: 0, group: null };
}

export function loadProtocol(p: Protocol, fileName: string | null = null) {
  const m = app.get().info?.models.find((x) => x.id === p.model.id);
  // Make every parameter explicit, so the editor shows the values the engine will use.
  if (m) p = { ...p, parameters: { ...defaults(m), ...p.parameters } };
  app.set({ protocol: p, past: [], future: [], dirty: false, fileName, editingGroup: null, plots: defaultPlots(p), errors: [] });
  revalidate();
}

export function newProtocol(modelId: string): Protocol {
  const m = app.get().info!.models.find((x) => x.id === modelId)!;
  return {
    format: "evolab-protocol", format_version: 1, title: `New ${m.name} experiment`, description: "",
    library_id: null, model: { id: m.id, version: m.version }, parameters: defaults(m),
    groups: [{ id: "control", label: "Control", role: "control", overrides: {} }],
    replicates: 10, generations: 100, seed: randomSeed(), interventions: [], snapshot_interval: null, guide: null,
  };
}

export function randomSeed(): number {
  const a = new Uint32Array(2);
  crypto.getRandomValues(a);
  return (a[0] & 0x1fffff) * 2 ** 32 + a[1]; // < 2^53, within the engine's 0 … 2^63−1
}

export function restoreWorkspace(): { protocol: Protocol; fileName: string | null } | null {
  try {
    const w = JSON.parse(localStorage.getItem(WORKSPACE) || "null");
    return w?.protocol ? w : null;
  } catch {
    return null;
  }
}

export function setLayout(patch: Partial<Layout>) {
  app.set((s) => ({ layout: { ...s.layout, ...patch } }));
}

export function openDialog(kind: string, props?: Record<string, unknown>) {
  app.set({ dialog: { kind, props } });
}

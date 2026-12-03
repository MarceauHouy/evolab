/// <reference lib="webworker" />
// Hosts the Python engine (Pyodide) off the UI thread. Messages: {id, type, args} → {id, ok, result|error}.

type PyProxy = { get(i: number): any; destroy(): void; getBuffer(t: string): { data: Float64Array; release(): void } };

let py: any = null;
let api: any = null;

const progress = (text: string) => (self as any).postMessage({ type: "progress", text });

async function init(base: string) {
  progress("Loading the Python runtime…");
  const { loadPyodide } = await import(/* @vite-ignore */ new URL("pyodide/pyodide.mjs", base).href);
  py = await loadPyodide({ indexURL: new URL("pyodide/", base).href });
  const pkgs: string[] = await (await fetch(new URL("pyodide/evolab-packages.json", base))).json();
  progress("Loading NumPy, SciPy and Pydantic…");
  await py.loadPackage(pkgs, { messageCallback: () => {}, errorCallback: (m: string) => progress(m) });
  progress("Loading the EvoLab engine…");
  const bundle = await (await fetch(new URL("engine/evolab-bundle.json", base))).json();
  for (const [path, text] of Object.entries<string>(bundle.files)) {
    py.FS.mkdirTree("/engine/" + path.split("/").slice(0, -1).join("/"));
    py.FS.writeFile("/engine/" + path, text);
  }
  py.runPython("import sys; sys.path.insert(0, '/engine')");
  api = py.pyimport("evolab.api");
  return JSON.parse(api.init());
}

function buffer(proxy: PyProxy): Float64Array {
  const b = proxy.getBuffer("f64");
  const copy = b.data.slice();
  b.release();
  proxy.destroy();
  return copy;
}

function pair(r: PyProxy, t0?: number) {
  const header = JSON.parse(r.get(0));
  if (t0 !== undefined) header.engine_ms = performance.now() - t0;
  const data = buffer(r.get(1));
  r.destroy();
  return { result: { header, data }, transfer: [data.buffer] };
}

function cleanError(err: unknown): string {
  const msg = String((err as Error)?.message ?? err).trim();
  const lines = msg.split("\n").filter((l) => l.trim());
  // Python tracebacks: keep the final "ExceptionType: message" part, which may span several lines.
  const i = lines.findIndex((l) => /^[A-Za-z_.]*(Error|Exception)\b/.test(l));
  return (i >= 0 ? lines.slice(i) : lines.slice(-3)).join("\n").replace(/^\w+\.?\w*Error: /, "");
}

self.onmessage = async (e: MessageEvent) => {
  const { id, type, args = {} } = e.data;
  try {
    let result: unknown;
    let transfer: Transferable[] = [];
    const J = JSON.stringify;
    switch (type) {
      case "init": result = await init(args.base); break;
      case "validate": result = JSON.parse(api.validate(J(args.protocol))); break;
      case "start": result = JSON.parse(api.start(J(args.protocol), J(args.live ?? []))); break;
      case "step": { const t0 = performance.now(); ({ result, transfer } = pair(api.step(args.n), t0)); break; }
      case "theory": ({ result, transfer } = pair(api.theory())); break;
      case "intervene": result = JSON.parse(api.intervene(args.parameter, J(args.value), args.group ?? null, args.note ?? "")); break;
      case "load_run": {
        const r = api.load_run(args.text);
        const meta = JSON.parse(r.get(0));
        const header = JSON.parse(r.get(1));
        const data = buffer(r.get(2));
        r.destroy();
        result = { meta, header, data };
        transfer = [data.buffer];
        break;
      }
      case "run_document": result = api.run_document(); break;
      case "csv": result = api.csv(J(args.observables ?? null), J(args.groups ?? null)); break;
      case "analyze": result = JSON.parse(api.analyze(J(args.request))); break;
      case "inspect": result = JSON.parse(api.inspect(args.group, args.replicate, args.limit ?? 300)); break;
      case "verify": result = JSON.parse(api.verify_current()); break;
      default: throw new Error(`Unknown request ${type}`);
    }
    (self as any).postMessage({ id, ok: true, result }, transfer);
  } catch (err) {
    (self as any).postMessage({ id, ok: false, error: cleanError(err) });
  }
};

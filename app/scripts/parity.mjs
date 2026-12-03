// Runs every library experiment (first 60 generations) inside Pyodide (Node.js) and natively with
// CPython, then compares every recorded value.
//   identical  – every value bit-for-bit equal
//   ≤ 1e-12    – population states identical; some derived statistics differ in the last bits
//                (floating-point summation order / libm differences between platforms)
//   DIFFERENT  – larger differences (a failure)
// Usage: node scripts/parity.mjs <python-with-numpy-scipy-pydantic> [library-id ...]
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const python = process.argv[2] || "python3";
const { loadPyodide } = await import(join(root, "public", "pyodide", "pyodide.mjs"));
const py = await loadPyodide({ indexURL: join(root, "public", "pyodide") + "/" });
await py.loadPackage(JSON.parse(readFileSync(join(root, "public", "pyodide", "evolab-packages.json"), "utf8")),
                     { messageCallback: () => {} });
const bundle = JSON.parse(readFileSync(join(root, "public", "engine", "evolab-bundle.json"), "utf8"));
for (const [path, text] of Object.entries(bundle.files)) {
  py.FS.mkdirTree("/engine/" + path.split("/").slice(0, -1).join("/"));
  py.FS.writeFile("/engine/" + path, text);
}
py.runPython("import sys; sys.path.insert(0, '/engine')");
const code = (id) => `
import json
from evolab.library import get
from evolab import Simulation
from evolab.core.simulation import _jsonable
p = get(${JSON.stringify(id)})
p["generations"] = min(p["generations"], 60)
p["interventions"] = [i for i in p["interventions"] if i["generation"] < p["generations"]]
sim = Simulation(p); sim.step(sim.G)
out = json.dumps({g: {k: _jsonable(v) for k, v in d.items()} for g, d in sim.results().data.items()})`;
const ids = process.argv.length > 3 ? process.argv.slice(3)
  : JSON.parse(py.runPython("import json; from evolab.library import list_library; json.dumps([p['library_id'] for p in list_library()])"));
let failures = 0;
for (const id of ids) {
  py.runPython(code(id));
  const w = JSON.parse(py.globals.get("out"));
  const n = JSON.parse(execFileSync(python, ["-c", code(id) + "\nprint(out)"],
                                    { cwd: join(root, "..", "engine"), maxBuffer: 1 << 29 }).toString());
  let worst = 0, differing = [];
  for (const g in w) for (const k in w[g]) {
    const a = w[g][k].flat(9), b = n[g][k].flat(9);
    let mx = 0;
    for (let i = 0; i < a.length; i++) {
      if (a[i] === b[i]) continue;
      const rel = a[i] === null || b[i] === null ? Infinity
        : Math.abs(a[i] - b[i]) / Math.max(1e-300, Math.abs(a[i]), Math.abs(b[i]));
      mx = Math.max(mx, rel);
    }
    if (mx > 0) differing.push(`${k}:${mx.toExponential(0)}`);
    worst = Math.max(worst, mx);
  }
  const status = worst === 0 ? "identical" : worst <= 1e-12 ? "≤ 1e-12  " : "DIFFERENT";
  if (worst > 1e-12) failures++;
  console.log(`${status}  ${id.padEnd(34)} ${[...new Set(differing.map((d) => d.split(":")[0]))].join(", ")}`);
}
console.log(failures ? `${failures} experiment(s) differ beyond 1e-12` : "Pyodide and CPython agree for all experiments.");
process.exit(failures ? 1 : 0);

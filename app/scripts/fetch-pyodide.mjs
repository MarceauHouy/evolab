// Copies the Pyodide runtime from node_modules and downloads the wheels EvoLab needs into
// public/pyodide/, verifying every wheel against the SHA-256 recorded in pyodide-lock.json.
// After this step the application runs fully offline.
import { createHash } from "node:crypto";
import { copyFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const src = join(root, "node_modules", "pyodide");
const out = join(root, "public", "pyodide");
const version = JSON.parse(readFileSync(join(src, "package.json"), "utf8")).version;
const CDN = `https://cdn.jsdelivr.net/pyodide/v${version}/full/`;
const WANTED = ["numpy", "scipy", "pydantic"];

mkdirSync(out, { recursive: true });
for (const f of ["pyodide.mjs", "pyodide.js", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip",
                 "pyodide-lock.json", "package.json"]) {
  copyFileSync(join(src, f), join(out, f));
}
const lock = JSON.parse(readFileSync(join(out, "pyodide-lock.json"), "utf8"));
const norm = (n) => n.toLowerCase().replace(/_/g, "-");
const byName = Object.fromEntries(Object.entries(lock.packages).map(([k, v]) => [norm(k), v]));
const needed = new Map();
const visit = (name) => {
  const pkg = byName[norm(name)];
  if (!pkg) throw new Error(`Package ${name} not in pyodide-lock.json`);
  if (needed.has(pkg.name)) return;
  needed.set(pkg.name, pkg);
  for (const d of pkg.depends) visit(d);
};
WANTED.forEach(visit);

const sha256 = (buf) => createHash("sha256").update(buf).digest("hex");
for (const pkg of needed.values()) {
  const dest = join(out, pkg.file_name);
  if (existsSync(dest) && sha256(readFileSync(dest)) === pkg.sha256) continue;
  process.stdout.write(`downloading ${pkg.file_name} … `);
  const res = await fetch(CDN + pkg.file_name);
  if (!res.ok) throw new Error(`${pkg.file_name}: HTTP ${res.status}`);
  const buf = Buffer.from(await res.arrayBuffer());
  if (sha256(buf) !== pkg.sha256) throw new Error(`${pkg.file_name}: checksum mismatch`);
  writeFileSync(dest, buf);
  console.log(`${(buf.length / 1e6).toFixed(1)} MB, sha256 ok`);
}
writeFileSync(join(out, "evolab-packages.json"), JSON.stringify([...needed.keys()]));
console.log(`Pyodide ${version} with ${[...needed.keys()].join(", ")} ready in public/pyodide/`);

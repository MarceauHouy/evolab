// Bundles the Python engine (engine/evolab) into one JSON file loaded by the Pyodide worker.
import { mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const engine = join(root, "..", "engine");
const files = {};
const walk = (dir) => {
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    if (name === "__pycache__") continue;
    if (statSync(p).isDirectory()) walk(p);
    else if (name.endsWith(".py") || name.endsWith(".json")) files[relative(engine, p).replaceAll("\\", "/")] = readFileSync(p, "utf8");
  }
};
walk(join(engine, "evolab"));
const version = /__version__ = "([^"]+)"/.exec(files["evolab/__init__.py"])[1];
mkdirSync(join(root, "public", "engine"), { recursive: true });
writeFileSync(join(root, "public", "engine", "evolab-bundle.json"), JSON.stringify({ version, files }));
console.log(`engine ${version}: ${Object.keys(files).length} files bundled`);

"""Generate docs/MODELS.md from the models' own metadata (single source of truth).

    python tools/make_model_docs.py ../docs/MODELS.md          # write
    python tools/make_model_docs.py ../docs/MODELS.md --check  # fail if out of date (CI)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # run from a source checkout
from evolab import list_models  # noqa: E402

INTRO = """# Models

This file is generated from the engine's model metadata by `engine/tools/make_model_docs.py`;
edit the model classes, not this file. Every model also displays this information in the
application (Model tab), and every theoretical value shown in the application carries its
formula, assumptions and reference.

Conventions: one *generation* is one life cycle (Moran model: N birth–death events).
Frequencies are of the first-listed allele unless stated. "Live" parameters can be changed
during a run (the change is recorded and replayed); the others define the initial state or
structure and need a restart.

Validation of each model against analytical results is described in [VALIDATION.md](VALIDATION.md).
"""


def fmt(v) -> str:
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:g}"
    if isinstance(v, list):
        return "[" + ", ".join(fmt(x) for x in v) + "]" if len(str(v)) < 40 else "list"
    return str(v)


def render() -> str:
    out = [INTRO]
    models = list_models()
    out.append("## Contents\n")
    out += [f"- [{m.name}](#{m.id.replace('_', '-')}) — `{m.id}` v{m.version}" for m in models]
    for m in models:
        d = m.describe()
        out.append(f'\n<a id="{m.id.replace("_", "-")}"></a>\n\n## {m.name}\n')
        out.append(f"`{m.id}` v{m.version} · {'individual-based' if m.individual_based else 'genotype-count model'}\n")
        out.append(d["summary"] + "\n")
        out.append("### Equations and life cycle\n")
        out += [f"- **{e['label']}.** `{e['text']}`" for e in d["equations"]]
        out.append("\n### Assumptions\n")
        out += [f"- {a}" for a in d["assumptions"]]
        out.append("\n### Parameters\n")
        out.append("| Name | Symbol | Unit | Default | Live | Description |\n|---|---|---|---|---|---|")
        for name, p in d["parameters"]["properties"].items():
            desc = " ".join(p.get("description", "").split()).replace("|", "\\|")
            out.append(f"| `{name}` | {p.get('symbol', '')} | {p.get('unit', '')} | {fmt(p.get('default'))} | "
                       f"{'yes' if p.get('live') else ''} | {p.get('title', '')}. {desc} |")
        out.append("\n### Recorded quantities\n")
        out.append("| Id | Quantity | Unit | Dimensions | Description |\n|---|---|---|---|---|")
        for o in d["observables"]:
            dims = "snapshot" if o["kind"] == "snapshot" else " × ".join(o["dims"]) or "scalar"
            out.append(f"| `{o['id']}` | {o['label']} | {o['unit']} | {dims} | {o['description']} |")
        out.append("\n### References\n")
        out += [f"- {r}" for r in d["references"]]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    path = Path(sys.argv[1])
    text = render()
    if "--check" in sys.argv:
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            print(f"{path} is out of date: run tools/make_model_docs.py {path}")
            raise SystemExit(1)
        print("MODELS.md up to date")
    else:
        path.write_text(text, encoding="utf-8")
        print(f"wrote {path}")

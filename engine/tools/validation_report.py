"""Run the test suite and write the per-test table of docs/VALIDATION.md (between markers).

    python tools/validation_report.py ../docs/VALIDATION.md
"""
from __future__ import annotations

import ast
import platform
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import numpy
import scipy

HERE = Path(__file__).resolve().parent.parent
BEGIN, END = "<!-- BEGIN TEST TABLE -->", "<!-- END TEST TABLE -->"


def docstrings() -> dict[tuple[str, str], str]:
    out = {}
    for f in sorted((HERE / "tests").glob("test_*.py")):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                out[(f.stem, node.name)] = " ".join((ast.get_docstring(node) or "").split())
    return out


def main(target: str) -> int:
    with tempfile.TemporaryDirectory() as tmp:
        xml = Path(tmp) / "r.xml"
        proc = subprocess.run([sys.executable, "-m", "pytest", "-q", f"--junitxml={xml}"], cwd=HERE)
        root = ET.parse(xml).getroot()
    docs = docstrings()
    rows, counts = [], {"passed": 0, "failed": 0, "skipped": 0}
    for tc in root.iter("testcase"):
        mod = tc.get("classname", "").split(".")[-1]
        name = tc.get("name", "")
        base = name.split("[")[0]
        status = "failed" if tc.find("failure") is not None or tc.find("error") is not None else \
            "skipped" if tc.find("skipped") is not None else "passed"
        counts[status] += 1
        rows.append(f"| `{mod}` | `{name}` | {docs.get((mod, base)) or base.removeprefix('test_').replace('_', ' ').capitalize()} | {status} | {float(tc.get('time', 0)):.2f} |")
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    table = "\n".join([
        BEGIN,
        f"Generated {stamp} by `engine/tools/validation_report.py` — Python {platform.python_version()}, "
        f"NumPy {numpy.__version__}, SciPy {scipy.__version__}, {platform.system()} {platform.machine()}.",
        "",
        f"**{counts['passed']} passed, {counts['failed']} failed, {counts['skipped']} skipped.**",
        "",
        "| File | Test | What it checks | Result | Time (s) |",
        "|---|---|---|---|---|",
        *rows,
        END,
    ])
    path = Path(target)
    text = path.read_text(encoding="utf-8")
    a, b = text.index(BEGIN), text.index(END) + len(END)
    path.write_text(text[:a] + table + text[b:], encoding="utf-8")
    print(f"{counts} → {path}")
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))

"""Command-line interface: run protocols and verify runs without the desktop application.

    python -m evolab models
    python -m evolab library [--export DIR]
    python -m evolab run PROTOCOL.json [-o RUN.json] [--csv DATA.csv]
    python -m evolab verify RUN.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .core.protocol import validate_protocol
from .core.registry import list_models
from .core.simulation import Simulation, verify
from .library import list_library


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="evolab", description=f"EvoLab engine {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("models", help="list available models")
    lib = sub.add_parser("library", help="list built-in experiments")
    lib.add_argument("--export", metavar="DIR", help="write the protocols to DIR")
    run = sub.add_parser("run", help="run a protocol")
    run.add_argument("protocol")
    run.add_argument("-o", "--output", help="run file (.json) with full provenance")
    run.add_argument("--csv", help="CSV data file")
    ver = sub.add_parser("verify", help="re-run a saved run and check that it is reproduced exactly")
    ver.add_argument("run")
    a = ap.parse_args(argv)

    if a.cmd == "models":
        for m in list_models():
            print(f"{m.id:18s} v{m.version}  {m.name}")
    elif a.cmd == "library":
        for p in list_library():
            print(f"{p['library_id']:32s} {p['title']}")
            if a.export:
                Path(a.export).mkdir(parents=True, exist_ok=True)
                (Path(a.export) / f"{p['library_id']}.json").write_text(json.dumps(p, indent=2, ensure_ascii=False))
    elif a.cmd == "run":
        proto = json.loads(Path(a.protocol).read_text(encoding="utf-8"))
        errors = validate_protocol(proto)
        if errors:
            print("Invalid protocol:\n  " + "\n  ".join(errors), file=sys.stderr)
            return 2
        sim = Simulation(proto)
        sim.step(sim.G)
        rs = sim.results()
        if a.output:
            Path(a.output).write_text(json.dumps(rs.to_document(), allow_nan=False))
        if a.csv:
            Path(a.csv).write_text(rs.to_csv())
        print(f"Ran {proto['title']!r}: {len(sim.protocol.groups)} group(s) × {sim.protocol.replicates} "
              f"replicate(s) × {sim.G} generations; {len(rs.events)} events.")
    elif a.cmd == "verify":
        rep = verify(json.loads(Path(a.run).read_text(encoding="utf-8")))
        bad = [d for d in rep["details"] if not d["identical"]]
        print({"identical": "Reproduced exactly: every recorded value is bit-for-bit identical.",
               "equivalent": f"Reproduced: {len(bad)} derived series differ only by floating-point rounding "
                             f"(relative difference ≤ {rep['tolerance']:g}, e.g. a different platform's maths library).",
               "different": f"NOT reproduced: {sum(not d['within_tolerance'] for d in bad)} series differ."}[rep["status"]])
        for d in bad[:20]:
            print(f"  {d['group']}/{d['observable']}: max |Δ| = {d['max_abs_difference']:.3g} "
                  f"(relative {d['max_rel_difference']:.3g})")
        return 0 if rep["status"] != "different" else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

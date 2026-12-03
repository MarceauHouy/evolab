# Data formats

All files are UTF-8. JSON files use standard JSON (no NaN/Infinity: undefined numbers are `null`).

## Protocol — `*.evolab-protocol.json`

The complete, reproducible description of an experiment, without results.

```json
{
  "format": "evolab-protocol",
  "format_version": 1,
  "title": "Genetic drift in small and large populations",
  "description": "",
  "library_id": "02-drift-population-size",
  "model": { "id": "wf_locus", "version": "1.0.0" },
  "parameters": { "N": 250, "p0": [0.5, 0.5] },
  "groups": [
    { "id": "large", "label": "Large population (N = 250)", "role": "control", "overrides": {} },
    { "id": "small", "label": "Small population (N = 10)", "role": "experimental", "overrides": { "N": 10 } }
  ],
  "replicates": 20,
  "generations": 200,
  "seed": 1002,
  "interventions": [
    { "generation": 100, "parameter": "N", "value": 1000, "group": null, "note": "population recovers" }
  ],
  "snapshot_interval": null,
  "guide": { "objective": "…", "question": "…", "initial_conditions": "…",
             "independent_variables": ["…"], "dependent_variables": ["…"], "assumptions": ["…"],
             "expected": "…", "observations": ["…"], "level": "secondary", "suggested_plots": ["H_exp"] }
}
```

| Field | Meaning |
|---|---|
| `model.id`, `model.version` | Model and the version the protocol was written for. A different *major* version is rejected. |
| `parameters` | Base parameter values. Missing parameters take the model's defaults (the application writes them all out). Names, units and ranges: [MODELS.md](MODELS.md). |
| `groups[]` | 1–50 groups. `id`: letters, digits, `_`, `-` (≤ 40). `overrides`: parameters that differ from the base for this group. One group should have `role: "control"`. |
| `replicates` | 1–10 000 per group. |
| `generations` | 1–100 000. |
| `seed` | Integer 0 … 2⁶³ − 1. |
| `interventions[]` | Change of a *live* parameter applied between generation `generation` and the next; `group: null` = all groups. Applied in increasing generation order (and in file order within a generation). |
| `snapshot_interval` | Generations between stored snapshots (maps, phenotype distributions); `null` = about 200 per run. |
| `guide` | Teaching text shown in the Experiment tab; ignored by the engine. |

Validation (also available as `evolab.core.protocol.validate_protocol`) checks every field, every
group's effective parameters, and that every intervention leaves the parameters of each affected
group valid.

## Run — `*.evolab-run.json`

A protocol together with its results and provenance.

```json
{
  "format": "evolab-run",
  "format_version": 1,
  "protocol": { "…": "the protocol, as above" },
  "model": { "id": "wf_locus", "version": "1.0.0" },
  "live_interventions": [ { "generation": 37, "parameter": "s", "value": 0.1, "group": null, "note": "" } ],
  "generation_reached": 200,
  "complete": true,
  "provenance": {
    "software": "EvoLab", "engine_version": "0.1.0", "python": "3.14.2", "numpy": "2.4.6",
    "scipy": "1.18.0", "pydantic": "2.12.5", "platform": "emscripten-wasm32",
    "rng": "numpy.random.PCG64(SeedSequence(seed, spawn_key=(group_index, replicate)))",
    "created_utc": "2026-12-03T19:31:18+00:00"
  },
  "events": [ { "group": "small", "generation": 23, "type": "fixation", "replicate": 4, "deme": 0, "allele": 0, "text": "A1 fixed in Deme 1" } ],
  "groups": [
    {
      "id": "large",
      "dim_labels": { "deme": ["Deme 1"], "allele": ["A1", "A2"] },
      "series": { "p": [[[[0.5, 0.5]], "… one entry per generation …"], "… one entry per replicate …"] },
      "snapshots": { "phenotypes": [ { "replicate": 0, "generation": 10, "shape": [500], "data": [0.12, "…"] } ] }
    }
  ]
}
```

- `series[obs]` has shape *(replicates, generation_reached + 1, …dimensions)*; the dimensions of
  each observable and their labels are given by the model (`dims`) and by `dim_labels`.
- `live_interventions` are changes made during the run; together with the protocol they are
  sufficient to reproduce every value (`python -m evolab verify run.json`).
- `events` types: `fixation`, `loss`, `deme_extinction`, `extinction`, `extinction_population`
  (competition), with the replicate (0-based) and a description.

## CSV — data export

One row per group × replicate × generation; one column per scalar component of each recorded
quantity, with the unit in the header:

```
group,group_label,replicate,generation,p[Deme 1, A1],p[Deme 1, A2],H_exp[Deme 1],N[Deme 1] (individuals),…
large,Large population (N = 250),1,0,0.5,0.5,0.5,250,…
```

Replicates are numbered from 1. Undefined values (e.g. a frequency in an extinct population) are
empty. All groups in one file must have the same components; otherwise export groups separately.

**Plotted data** (the CSV button of a plot) is in long format: `trace,segment,x,y,z`, where *trace* is
the legend entry (e.g. "Small population — mean ± 95% CI (estimate)"), *segment* numbers the replicate
lines within a trace, and *z* is used by maps.

## Analysis results — JSON

*Save results* in the Analysis tab writes the engine's analysis output: the request, every number
with its status (`observed`, `estimate`, `theory`), confidence level and explanatory notes.

## Figures

PNG (2400 × 1600 px) and SVG (vector), with title, axis titles and units, and a full legend.

## Compatibility

`format_version` is incremented on any incompatible change; readers reject versions they do not
know. Model versions follow semantic versioning: a change in a model's *major* version means
results are not comparable, and protocols written for another major version are rejected.

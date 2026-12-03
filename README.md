# EvoLab

**An open-source laboratory for experimental evolution.** EvoLab simulates evolving populations
under selection, genetic drift, mutation, migration, recombination, sexual selection, bottlenecks,
founder events, environmental change, competition and extinction. You design an experiment
(control and treatment groups, replicates, a seed), run it, change parameters while it runs, compare
the outcome with theory and analyse it statistically. Every run can be saved and reproduced.

It is aimed at secondary-school and university teaching and at quick exploratory work. It is
scientific software, not a game: every plotted quantity has a definition and a unit, every
theoretical curve states its assumptions, and the interface keeps **observed values**, **statistical
estimates** and **theoretical predictions** visibly distinct.

![EvoLab main window: library, protocol editor, four live plots with theory overlays, live parameters](docs/images/main-window.png)

## What you can do

| Mechanism or topic | Model | Library experiments |
|---|---|---|
| Hardy–Weinberg proportions, inbreeding | Wright–Fisher, one locus | 01 |
| Genetic drift, effective size, replicate variability | Wright–Fisher; Moran | 02, 15, 17 |
| Selection: dominance, recessivity, over/underdominance, frequency dependence | Wright–Fisher | 03, 04, 16 |
| Mutation–selection balance | Wright–Fisher | 05 |
| Founder effect, bottleneck | Wright–Fisher (founders, size schedule) | 06, 07 |
| Migration, population structure (island, stepping-stone, custom matrix) | Wright–Fisher, several demes | 08 |
| Recombination, linkage disequilibrium, genetic hitch-hiking | Multilocus haplotypes | 18, 19 |
| Quantitative traits: directional, stabilising, disruptive selection; breeder's equation | Polygenic individual-based model | 09–12 |
| Environmental change, adaptation and extinction (moving optimum) | Polygenic model with density regulation | 13 |
| Competition between populations, competitive exclusion | Leslie–Gower | 14 |
| Sexual selection by female choice | Kirkpatrick (1982) haploid model | 20 |
| Clines, range expansion and gene surfing, secondary contact | Spatial stepping-stone grid | 21–23 |

Seven models, 23 ready-made experiments (each with objective, question, initial conditions,
variables, assumptions, theoretical expectation and what to observe, but no pre-written conclusions),
and blank protocols for any model.

- **Experiments:** control/experimental groups, 1–10 000 replicates per group, parameter sweeps
  (one group per value), scheduled interventions (e.g. "optimum starts moving at generation 50").
- **Running:** run, pause, step, restart; change *live* parameters during a run (logged and replayed);
  parameters that need a restart are marked as such. Inspector for genotype classes or individuals.
- **Plots** (Plotly): replicate trajectories, mean ± 95 % CI, theory overlays (deterministic and
  exact expectations where available), spatial profiles, maps, distributions, phase planes. Every
  figure exports to PNG, SVG and the plotted numbers to CSV.
- **Analysis** (SciPy): group comparisons with confidence intervals, Hedges' g, Welch / Mann–Whitney /
  Kolmogorov–Smirnov / ANOVA / Kruskal–Wallis; regressions with replicate-level inference; fixation
  probabilities vs Kimura's formula; N<sub>e</sub> from heterozygosity decay (bootstrap CI);
  breeder's equation and realised heritability. Significance is never presented as causation.
- **Reproducibility:** JSON protocols, run files with full provenance (software and library
  versions, seed, RNG scheme, live interventions), one-click re-run verification, CSV export.
- **Offline, local:** the Python engine runs inside the application (Pyodide/WebAssembly). Nothing is
  sent anywhere.
- **Two modes, same capabilities:** *guided* (explanations, advanced options folded away) and
  *research* (everything visible, compact).

## Install

### Desktop application

Download a bundle from the project's Releases page (built by CI for each tagged version):

| Platform | Files |
|---|---|
| Linux | `.deb` (Debian/Ubuntu), `.rpm` (Fedora/openSUSE), `.AppImage` |
| Windows 10/11 | `.msi` or `-setup.exe` (needs the WebView2 runtime, preinstalled on current Windows) |
| macOS 11+ | `.dmg` (unsigned builds: right-click → Open the first time) |

### From source

Requirements: Node.js ≥ 20, Python ≥ 3.11 (for the engine tests), and for the desktop shell Rust ≥ 1.77
plus the [Tauri prerequisites](https://v2.tauri.app/start/prerequisites/) (on Linux: webkit2gtk 4.1).

```bash
git clone <repository-url> evolab && cd evolab/app
npm ci
npm run setup        # downloads Pyodide + NumPy/SciPy/Pydantic wheels (≈ 30 MB, SHA-256 verified)
npm run dev          # browser at http://localhost:5174
npx tauri dev        # or: the desktop window
npx tauri build      # desktop bundles in src-tauri/target/release/bundle/
```

On Linux without webkit2gtk development packages, build in a container:
`podman build -t evolab-build -f packaging/linux/Containerfile .` then
`podman run --rm --security-opt label=disable -v "$PWD":/src evolab-build packaging/linux/build.sh`.

`npm run build` also produces a static web application in `app/dist/` that works from any web
server (or a USB stick served locally) without the desktop shell.

### Engine only (Python)

```bash
cd engine
python -m venv .venv && . .venv/bin/activate
pip install -e ".[test]"
python -m evolab library --export my-protocols/        # the built-in experiments as JSON
python -m evolab run my-protocols/02-drift-population-size.evolab-protocol.json -o run.json --csv data.csv
python -m evolab verify run.json                         # re-run and compare every value
pytest                                                   # the validation suite
```

## Documentation

- [User guide](docs/USER_GUIDE.md): designing, running and analysing an experiment.
- [Models](docs/MODELS.md): equations, assumptions, parameters, recorded quantities and references
  for every model (generated from the code).
- [Validation](docs/VALIDATION.md): what was tested against which theoretical result, with the
  actual results and known limitations.
- [Data formats](docs/DATA_FORMATS.md): protocol, run and CSV files.
- [Architecture](docs/ARCHITECTURE.md): how the engine, worker, interface and shell fit together.
- [Specification](docs/SPECIFICATION.md) and [survey of existing software](docs/RESEARCH.md).
- [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) · [Citation](CITATION.cff)

## Repository layout

```
engine/           Python engine (NumPy/SciPy/Pydantic): models, protocols, simulation, analysis, CLI
  evolab/models/    the seven models
  evolab/library/   built-in experiment protocols (JSON)
  tests/            validation tests against analytical results
app/              React + TypeScript interface (Vite); the engine runs in a Web Worker via Pyodide
  src-tauri/        Tauri 2 desktop shell (window + native save dialog only)
  scripts/          fetch-pyodide, pack-engine, parity (WebAssembly vs native comparison)
docs/             documentation
packaging/        container build for Linux bundles
.github/          CI, release workflow, issue and pull-request templates
```

## Validation status

The engine's test suite compares every model with analytical results: exact Markov-chain
moments and fixation probabilities on small populations, Kimura's diffusion formula, mutation–
selection and migration–drift equilibria, recombination fractions, Robbins' LD decay, the
breeder's equation and Robertson–Price identity, Kirkpatrick's line of equilibria, cline width and
Fisher–KPP wave speed, and the calibration of the statistical intervals. See
[VALIDATION.md](docs/VALIDATION.md) for each test, its tolerance and the latest results, including
the places where the models are approximations. A separate script runs every library experiment both
in WebAssembly (the application) and in native CPython and compares every recorded value.

## Licences

- **Software** (all source code): [MIT](LICENSE).
- **Content** (built-in experiment protocols and their guide texts, documentation): [CC BY 4.0](LICENSE-CONTENT.md).
- **Your data** (protocols you write, simulation results, exported figures and tables): yours, without restriction.
- Bundled third-party components keep their licences: [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

## A note on the name

"EvoLab" is also the name of an inactive genetic-programming project on SourceForge and of a
NetLogo-based curriculum unit at Northwestern University; this project is unrelated to both.
The name is provisional and may change before a 1.0 release (see [RESEARCH.md](docs/RESEARCH.md)).

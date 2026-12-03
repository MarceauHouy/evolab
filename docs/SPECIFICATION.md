# EvoLab — Technical Specification

Status: v0.1 (written before implementation, kept in step with the code).
Section 2 (existing tools) is filled from the Stage 1 survey; see `docs/RESEARCH.md`.

## 1. Purpose

EvoLab is an offline desktop laboratory for experimental evolution *in silico*. A user
writes (or opens) an **experimental protocol**: a model, its parameters, one or more
experimental groups, a number of replicates, a random seed and optional scheduled
interventions. EvoLab runs the protocol, records every observable at every generation,
overlays theoretical expectations where the theory applies, and provides an analysis
workspace and data export. Every run can be reproduced bit-for-bit from its file.

Non-goals: no lessons/gamification, no cloud service, no AI assistant, no invented models.

## 2. Positioning (summary of the survey)

Existing teaching tools (PopG, AlleleA1, Populus, PhET, web drift simulators) cover
single models with one population and little or no notion of an *experiment*
(groups, replicates, seeds, provenance, statistics). Research simulators (SLiM, simuPOP)
are powerful but require programming. EvoLab's differentiators:

1. **Experiments, not single runs**: control/experimental groups, replicates, batch
   sweeps, parameter-isolation check.
2. **Reproducibility by construction**: protocol + seed + engine version ⇒ identical
   output; live parameter changes are logged as timed interventions and replayed.
3. **Theory side by side with simulation**, with the assumptions under which each
   formula holds; theory is withheld (with the reason) when assumptions are violated.
4. **Statistics with explicit epistemic labels**: observed values, theoretical
   expectations, statistical estimates and model assumptions are visually distinct.
5. **One scientific engine** (Python/NumPy/SciPy) that runs natively for scripting and
   unchanged inside the app (Pyodide/WebAssembly), so the app needs no Python install.

## 3. Architecture decision

| Option | Verdict |
|---|---|
| A. Tauri + Python sidecar (PyInstaller + FastAPI) | Rejected: per-OS Python bundling, port/process management, antivirus false positives on school PCs, ~100 MB. |
| B. Python desktop (PySide6 + pyqtgraph) | Viable, but diverges from the requested React/TS stack and gives no web deployment. |
| **C. Tauri shell + React/TS UI + Python engine in Pyodide (Web Worker)** | **Chosen.** One engine codebase, tested natively with pytest; no Python install for users; no server, no ports; the same build also runs as a static site (e.g. a school intranet) for machines where installation is not allowed. |

Consequences:
- The engine is a pure-Python package (`engine/evolab`) depending only on NumPy, SciPy
  and Pydantic, versions pinned to the Pyodide distribution (Python 3.14, NumPy 2.4.6,
  SciPy 1.18.0, Pydantic 2.12.5) so native and in-app results can be compared.
- FastAPI is not used: there is no network boundary.
- The UI talks to the engine through a typed message protocol over a Web Worker.
- Pyodide and its wheels are downloaded once at build time (SHA-256 verified against
  `pyodide-lock.json`) and bundled: the application never touches the network.

## 4. Engine

### 4.1 Core abstractions

- **Model** (`evolab.core.model.Model`): `Params` (a Pydantic model whose JSON schema
  drives the UI form, with metadata: symbol, unit, `live`, help text, group), declared
  **observables** (id, label, unit, dimensions, kind = series | snapshot), assumptions,
  equations, references, `observe()`, `step()`, `set_param()`, `inspect()`, and a
  classmethod `theory()` returning deterministic/expected series and analytic
  quantities, each with its validity conditions.
- **Registry**: models register by id; adding a model = one module + `@register`.
- **Protocol** (Pydantic): format, version, title, model id+version, base parameters,
  groups (id, label, role, parameter overrides), replicates, generations, seed,
  scheduled interventions, snapshot interval, optional experiment guide metadata.
- **Simulation**: instantiates one model per (group, replicate), steps them in lock-step,
  applies scheduled and live interventions at generation boundaries, records all
  observables into preallocated arrays, collects events (fixation, loss, extinction).
- **Run document**: protocol + live interventions + provenance + data (JSON); CSV export.

### 4.2 Randomness and reproducibility

- Root seed `S` (0 ≤ S < 2⁶³). Replicate *r* of group *g* uses
  `Generator(PCG64(SeedSequence(S, spawn_key=(g, r))))`.
  A replicate's stream is independent of how many replicates/groups exist.
- Interventions apply *between* generation *t* and *t+1*, in a fixed order
  (scheduled first, then live in the order issued), so replay is deterministic.
- Provenance stores EvoLab, model, Python, NumPy, SciPy versions and platform.
  Guarantee: identical output for identical protocol + seed + engine/NumPy version.
  NumPy may change distribution algorithms across versions; the version is recorded.

### 4.3 Models

All models use discrete, non-overlapping generations except the Moran scheme.

1. **`wf_locus` — Wright–Fisher, one locus, diploid, K alleles, D demes.**
   Life cycle per generation: adults (genotype counts) → selection (fecundity/viability
   weights per genotype, optional frequency dependence) → gamete pool → mutation
   (K×K matrix) → migration of juveniles (forward matrix: island, stepping-stone,
   custom) → zygotes by union of gametes with Wright's fixation index F (F = 0: random
   mating) → multinomial sampling of N individuals. Demography: fixed size (with
   size schedule: bottlenecks; founders: initial sample of n individuals) or
   Beverton–Holt regulation with absolute fitness (extinction possible).
   Observables: N, allele and genotype frequencies, H_obs, H_exp, F_IS, HWE χ² and
   P-value, mean fitness, metapopulation frequency, Nei's G_ST.
   Theory: deterministic recursion; exact expectation of E[p], Var(p), E[H_exp] under
   neutrality (any N schedule, mutation); Kimura fixation probability; Kimura–Ohta
   fixation time; mutation–selection balance; island-model F_ST.
2. **`moran` — haploid two-allele population, Moran or Wright–Fisher scheme.**
   Moran: one birth (∝ birth fitness) and one death (∝ death weight) per event, N events
   per generation; exact fixation probability and expected absorption time; exact
   E[H] recursions for both schemes.
3. **`multilocus` — L biallelic loci, diploid individuals, recombination.**
   Individual-based WF; crossover in each interval with probability r (no interference);
   one optional selected locus. Observables: allele frequencies, D and r² (adjacent and
   with the selected locus), haplotype diversity. Theory: D_t = D₀(1−c)^t, Sved's E[r²].
4. **`quantitative` — polygenic trait, individual-based.** L additive diploid loci, free
   recombination, Gaussian environmental deviation. Selection: truncation, directional
   (exponential), stabilizing and disruptive (Gaussian), moving optimum. Fixed or
   regulated demography (evolutionary rescue / extinction). Observables: z̄, V_P, V_A,
   V_E, h², S, β, γ, Robertson–Price response cov(w, A), breeder's prediction h²S,
   offspring–midparent slope, phenotype snapshots. Theory: breeder's equation /
   Lande (1976) infinitesimal recursions with stated assumptions.
5. **`spatial` — stepping-stone grid of demes.** Local Beverton–Holt growth, local
   viability selection along a gradient (linear or step), dispersal to 4 or 8 neighbours
   (reflecting edges; migrants into unsuitable cells die), optional barrier (live).
   Observables: density and allele-frequency maps, cline profile, G_ST, range front.
   Theory: deterministic lattice; Haldane–Slatkin cline width σ√(6/s).
6. **`sexual_selection` — Kirkpatrick (1982) haploid female-choice model, IBM.**
   Theory: exact deterministic recursion and the line of equilibria.
7. **`competition` — two populations, stochastic Leslie–Gower model.**
   Theory: deterministic trajectory, equilibria and invasion criteria.

### 4.4 Analysis

Summary statistics (mean, SD, SE, t-based 95 % CI, median, range), two-group
comparison (difference of means with Welch CI, Welch t, Mann–Whitney U, KS, Hedges' g
with CI), multi-group one-way ANOVA / Kruskal–Wallis with η², proportions with
Wilson CI, linear regression with slope CI, replicate bands (mean ± CI per generation),
model-specific analyses (fixation vs Kimura, N_e from heterozygosity decay, breeder's
equation vs observed response). Every output is tagged *observed*, *theory*,
*estimate* or *assumption*. Significance is never presented as causation.

## 5. User interface

Desktop workspace: menu bar (File, Edit, Experiment, Simulation, Analysis, View, Help),
toolbar, left dock (experiment library, protocol editor), central tabbed documents
(Simulation, Inspector, Analysis, Data, Model), right dock (properties, model
information, live measurements), bottom dock (console, events, diagnostics) and status
bar. Docks are resizable and can be hidden; layouts persist. Light theme by default,
dark optional. Parameter forms are generated from the model's JSON schema; parameters
that can change during a run are marked LIVE, the others are locked while running.
Guided mode adds explanations; research mode adds symbols/equations density. Both
expose the same capabilities.

## 6. Data formats

- Protocol: `*.evolab-protocol.json` (`format: "evolab-protocol"`, `format_version: 1`).
- Run: `*.evolab-run.json` (protocol, live interventions, provenance, data, events).
- CSV: one row per group × replicate × generation, one column per scalar component.
- Figures: PNG and SVG from every plot.

## 7. Validation

pytest suite comparing the engine with analytical results (exact where an exact result
exists, Monte Carlo with explicit confidence bounds otherwise), boundary and invalid
parameter tests, reproducibility tests, and a native-vs-Pyodide parity check.
Results and known discrepancies are reported in `docs/VALIDATION.md`.

## 8. Distribution

Tauri 2 bundles (Linux AppImage/deb, Windows MSI/NSIS, macOS dmg built by CI), plus the
static web build. CI: engine tests, frontend type-check/tests, build.

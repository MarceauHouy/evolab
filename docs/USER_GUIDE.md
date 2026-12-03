# User guide

This guide walks through one experiment from question to analysis, then describes every part of
the window. The same steps apply to every model.

## 1. The window

```
┌ Menu bar: File  Edit  Experiment  Simulation  Analysis  View  Help ─────────────────────────────┐
│ Toolbar: new · open · save │ undo · redo │ run/pause · step · restart · speed · progress │ ... │
├──────────────┬──────────────────────────────────────────────────────────┬───────────────────────┤
│ Library      │ Experiment │ Simulation │ Analysis │ Data │ Model          │ Live parameters       │
│ Protocol     │                                                          │ Theory                │
│ (left dock)  │  central workspace (tabs)                                │ Inspector (right dock)│
│              ├──────────────────────────────────────────────────────────┤                       │
│              │ Console · Events (bottom dock)                           │                       │
├──────────────┴──────────────────────────────────────────────────────────┴───────────────────────┤
│ Status bar: engine · model · design · protocol validity · file · run state · seed                 │
└───────────────────────────────────────────────────────────────────────────────────────────────────┘
```

All docks can be resized by dragging their edges and hidden from the **View** menu (Ctrl+B left,
Ctrl+Shift+B right, Ctrl+J bottom). **View › Reset layout** restores the default arrangement.
The layout, theme (light/dark) and mode are remembered between sessions, and the protocol being
edited is restored after a restart of the application.

**Guided and research modes** (toolbar, right) offer exactly the same capabilities. Guided mode
shows explanations under every parameter, opens the Experiment overview when a library protocol is
opened, and folds away advanced parameters (tick *Advanced* in the Protocol panel to show them).
Research mode shows every parameter compactly.

## 2. Choose or design an experiment

**Library** (left dock) lists the 23 built-in experiments, filterable by level (secondary,
undergraduate, advanced). Select one to read its question; double-click or press **Open**.
The **Experiment** tab then shows its objective, question, initial conditions, independent and
dependent variables, the model's assumptions, what theory predicts and what to observe. EvoLab does
not provide conclusions: you compare your observations with the prediction.

To start from scratch choose a model at the bottom of the Library and press **New blank**, or
File › New experiment (Ctrl+N, same model as the current protocol).

## 3. Set up the protocol

The **Protocol** panel edits the experiment. Changes are validated as you type; problems are
listed at the top of the panel in red and the offending fields are outlined. A run cannot start
while the protocol is invalid. Every change can be undone (Ctrl+Z) and redone (Ctrl+Y).

- **Design.** *Replicates per group*: independent runs with different random numbers; you need
  several (≥ 10 is a good start) to separate an effect from chance. *Generations*. *Random seed*:
  the same protocol and seed always give the same results (the dice button draws a new seed).
- **Groups.** A group is a treatment: it uses the base parameters plus its own *overrides*. Mark one
  group as the **control**; comparisons are made against it. The column *Differs from control in*
  lists the parameters that differ; a warning appears when an experimental group differs in more
  than one parameter, because then a difference in outcome cannot be attributed to a single factor.
  To edit a group's overrides choose it in the *Editing* selector above the parameters; overridden
  values are marked ●, and *Use base value* removes an override.
- **Parameter sweep** (Edit menu, or the bar-chart button in the Groups header): creates one group per
  value of a parameter (evenly or logarithmically spaced, or a list). All groups run with the same
  replicates, so the sweep is a single batch experiment.
- **Parameters** are grouped by topic (Population, Genetics, Selection, …). Each shows its symbol,
  unit and allowed range. **LIVE** marks parameters that can be changed while the simulation runs.
- **Scheduled interventions** change a live parameter at a given generation, for all groups or one
  group (e.g. an environmental change, a bottleneck that is part of the design). They are part of
  the protocol and are drawn as vertical dash-dot lines on time plots.

Save the protocol with File › Save protocol (Ctrl+S) as `*.evolab-protocol.json`.

## 4. Run

| Action | Toolbar | Key |
|---|---|---|
| Run / continue | ▶ | F5 |
| Pause | ❚❚ | F6 |
| One generation | ▶❙ | F10 |
| Restart (re-initialise from the current protocol) | ↻ | Ctrl+R |

The speed selector limits generations per second (useful for watching dynamics); *maximum speed*
runs as fast as the computer allows. If you edit the protocol while a run is paused, *Continue*
carries on with the run as it was started (the console says so); *Restart* applies the edits.

**Live parameters** (right dock) shows the current value of every live parameter. Type a new value,
press **Apply**, and it takes effect between the current generation and the next, for all groups or
one group. Each change is logged (table at the bottom of the panel, console, plots) and stored in
the run, so the run remains reproducible. The section *Require a restart* lists the parameters that
define the initial state or the structure of the model.

**Theory** (right dock) lists closed-form predictions for each group (e.g. fixation probability,
equilibrium frequency, expected heterozygosity, critical rate of environmental change) with the
formula, assumptions and reference. "≈" marks approximations; a list of predictions that are *not*
available for the current parameters is given with the reason.

**Inspector** (right dock) shows the current state of one replicate of one group: every recorded
quantity, and the genotype classes (count-based models) or individuals (individual-based models)
in the population. Pause the run to inspect individuals.

**Events** (bottom dock) lists fixation, loss and extinction events with generation and replicate.

## 5. Read the plots

The **Simulation** tab shows 1, 2 or 4 plots (toolbar layout buttons or View menu). Each plot has its
own controls: the quantity, the view (over time, spatial profile, map, distribution, phase plane),
the component (deme, allele, genotype, locus …), the group, the display and theory overlay.

The visual grammar is the same in every plot and is explained in each plot's legend:

| Mark | Meaning | Status |
|---|---|---|
| thin translucent lines | individual replicates | observed |
| thick line with shaded band | mean over replicates ± 95 % t-confidence interval of the mean | estimate |
| dashed line | deterministic prediction (infinite population, no drift) | theory |
| dotted line | exact expected value under drift (or expected ± 2 SD between replicates) | theory |
| vertical dash-dot line | a scheduled or live intervention | — |

With many replicates only the first 40 lines are drawn (the mean and CI always use all replicates);
very long runs are drawn at most every *k*-th generation (stated under the plot). Zoom by dragging,
double-click to reset. The three buttons at the right export the figure as **PNG** or **SVG** (with a
full legend and title) and the **plotted numbers as CSV**.

## 6. Analyse

The **Analysis** tab (or the Analysis menu) computes statistics with SciPy. Pause the run first.
Each number is tagged **OBSERVED** (read from the simulated data), **ESTIMATE** (with sampling
uncertainty) or **THEORY** (derived from the model's equations).

- **Compare groups at a generation.** Distribution over replicates (box plot with one point per
  replicate), mean with 95 % CI, SD, median and IQR, the theoretical value at that generation and
  whether it lies inside the CI; differences from the control with Welch CI, Hedges' g with CI and
  Welch, Mann–Whitney and Kolmogorov–Smirnov tests; ANOVA and Kruskal–Wallis for ≥ 3 groups.
- **Mean trajectory with CI.** Mean and CI at every generation, as a table and plot.
- **Linear regression** of a quantity on generation or on another quantity. One slope is fitted per
  replicate and the mean slope is reported with a t-interval across replicates, because successive
  generations of a replicate are not independent observations. Optionally on the natural log of y
  (exponential growth or decay).
- **Fixation and loss** (single-locus and multilocus models). Fixed / lost / still segregating
  counts, fixation probability with a Wilson interval, mean time to fixation, and the theoretical
  probability (e.g. Kimura's formula) with a note whether it lies inside the interval.
- **Effective population size** from the decay of mean heterozygosity, with a bootstrap interval
  over replicates, compared with the census size.
- **Breeder's equation** (quantitative model). Observed response vs the predictions h²S and
  cov(w, A), and realised heritability, all with replicate-level intervals.

*Interpreting tests.* A P-value measures how surprising the observed difference would be if the
groups had the same distribution; it depends on the number of replicates you chose and says nothing
about the size or importance of an effect. In a simulated experiment, the groups differ only in the
parameters you set, so a difference is caused by that change *by design*, not because a test is
significant. Statements about real organisms additionally depend on the model's assumptions (Model tab).

Results can be saved as JSON (*Save results*).

## 7. Data, reproducibility and sharing

- **Data** tab: the recorded values of any quantity, generation by generation, per replicate, with
  mean, SD and n. *Export this quantity* or *Export all* write CSV (one row per group × replicate ×
  generation).
- **File › Save run with results** (Ctrl+Shift+S) writes `*.evolab-run.json`: the protocol, every
  recorded value, live interventions, events and provenance (EvoLab, Python, NumPy, SciPy and
  Pydantic versions, platform, random-number scheme, creation time). Open it with File › Open.
- **Simulation › Verify reproducibility** re-runs the protocol from its seed, replays every
  intervention and compares every recorded value with the results in memory. It reports *identical*,
  *reproduced* (identical populations; a few derived statistics differ only by floating-point rounding,
  ≤ 10⁻¹² relative, which happens across platforms) or *not reproduced*.
- The same check runs from the command line: `python -m evolab verify run.json`.

## 8. Keyboard shortcuts

Help › Keyboard shortcuts lists them all: Ctrl+N/O/S, Ctrl+Shift+S, Ctrl+E (export CSV),
Ctrl+Z/Y, F5/F6/F10, Ctrl+R, Ctrl+1…5 (central tabs), Ctrl+B / Ctrl+Shift+B / Ctrl+J (docks), Esc.
Menus are keyboard-navigable (arrow keys, Enter, Esc).

## 9. Troubleshooting

- *"Engine failed to start"* when running from source: run `npm run setup` (downloads the Python
  runtime and wheels into `app/public/pyodide/`).
- *Export all (CSV) fails with "different number of components"*: the groups have different numbers
  of demes or loci, so their columns differ; use *Export this group* in the Data tab for each group.
- *Slow runs*: individual-based models with large N, many replicates and many groups take longer;
  reduce the plot count to 1 (fewer redraws) or lower the replicates while exploring.

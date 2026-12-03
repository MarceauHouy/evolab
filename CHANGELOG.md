# Changelog

All notable changes are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and versions follow [Semantic Versioning](https://semver.org/). Model versions are listed separately
because they determine whether results are comparable.

## [0.1.0] — 2026-12-03

First public version.

### Engine
- Models (all version 1.0.0): one-locus Wright–Fisher (k alleles, demes, dominance, frequency
  dependence, mutation, migration, inbreeding, bottlenecks, founders, density regulation and extinction);
  Moran process (with Wright–Fisher scheme for comparison); multilocus haplotypes with recombination
  and a selected locus; polygenic quantitative trait (directional, stabilising, disruptive, truncation
  selection; moving optimum with density regulation); spatial stepping-stone grid (clines, barriers,
  range expansion, secondary contact); sexual selection by female choice (Kirkpatrick 1982);
  Leslie–Gower competition.
- Theoretical predictions: deterministic trajectories, exact moments under drift where available,
  closed-form values with assumptions and references, and explicit lists of unavailable predictions.
- Protocols with control and experimental groups, replicates, seeds, scheduled interventions;
  live interventions logged and replayed.
- Analyses: group comparisons (CI, Hedges' g, Welch, Mann–Whitney, KS, ANOVA, Kruskal–Wallis),
  regression with replicate-level inference, fixation vs Kimura, N_e with bootstrap interval,
  breeder's equation and realised heritability.
- Run files with provenance; `verify` reports identical / equivalent (rounding only) / different.
- Command-line interface: `models`, `library`, `run`, `verify`.
- Validation suite (see docs/VALIDATION.md).

### Application
- Tauri 2 desktop application and static web build; engine in Pyodide 314.0.8, fully offline.
- Menu bar, resizable and hideable docks, light and dark themes, guided and research modes.
- Library of 23 experiments with guides.
- Live plots (replicates, mean ± 95 % CI, theory overlays; profiles, maps, distributions, phase plane)
  with PNG/SVG/CSV export; analysis workspace; data table; model documentation; inspector.

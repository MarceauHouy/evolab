# Stage 1 — Survey of existing tools

Survey made 2026-12-03 from the tools' official pages where they could be opened
(otherwise marked). It informs what EvoLab should and should not try to be.

| Tool | Licence | Platform | Scope | Notes |
|---|---|---|---|---|
| PopG (Felsenstein) | Proprietary, free for non-commercial use | Java desktop | 1 locus, 2 alleles, selection, mutation, migration, drift, up to 1000 populations, infinite-population reference curve | Last release 4.03 (2016). Figures only (JPG/PNG), no numerical export found. |
| AlleleA1 (Herron) | Proprietary ("may not copy, repost, reuse") | Browser | 1 locus: selection, mutation, migration, drift, inbreeding | Accompanies a textbook. |
| Populus (Alstad, UMN) | Not stated for the software | Java desktop | Many population-biology models | Version 1.0 on QUBES (2018). |
| SLiM (Haller & Messer) | GPL-3.0 | C++ engine, SLiMgui (macOS/Linux/Windows) | Research-grade forward simulation, Eidos scripting, spatial, multispecies | Requires scripting; not designed for classrooms. |
| simuPOP (Peng) | GPL | Python/C++ | General individual-based forward simulation | Programming required. |
| Avida-ED (MSU) | Not found | Browser (v3), Docker (v4) | Digital organisms (self-replicating programs) | Teaching of evolution by analogy, not population-genetics models. |
| SimBio EvoBeaker | Commercial | Desktop | Scenario-based labs (snails, guppies) | Closed, paid. |
| PhET Natural Selection | Not stated on page | Browser | Bunnies, mutation and environment | Middle/high school, qualitative. |
| popgensim (coleoguy) | GPL-2.0 | R/Shiny | Wright–Fisher teaching simulator | Small. |
| 1LocusSim, PopGeneJS, DraggleSimulator, Genie, Berkeley WF | Various / not found | Browser | Single-model drift/selection demos | |

## Observations

1. Teaching tools are single-model and single-run. None found models an *experiment*:
   control and treatment groups, replicates, recorded seeds, statistics, provenance.
2. Theory overlays exist (PopG's infinite-population curve) but the assumptions
   behind them are rarely stated, and they are never withheld when invalid.
3. Several popular tools are closed-source or have restrictive terms (PopG, AlleleA1,
   EvoBeaker), which matters for schools that want to adapt material.
4. Research simulators (SLiM, simuPOP) are the reference for correctness and power,
   but they need programming. EvoLab does not compete with them. Its engine is a
   small, readable, tested reference implementation of the classic models.

## EvoLab's differentiators (adopted in the specification)

Experiments as first-class objects; reproducibility by construction (seeded per
replicate, interventions logged and replayed); theory with explicit validity
conditions; labelled statistics (observed / theory / estimate / assumption); one
open engine usable from the GUI and from Python.

## Naming

The name "EvoLab" is already used by (a) an inactive GPL-2.0 genetic-programming
project on SourceForge (last update 2016) and (b) Northwestern CCL's *EvoLab*, a
NetLogo curriculum. Neither is this software. Check this before any public release
or trademark-sensitive use. The name is easy to change: it appears in the package
metadata, window title and documentation only.

## Reference verification

The model references in `docs/MODELS.md` were checked against Crossref records.
Corrections applied: Weinberg (1908) pages 369–382, and Wright, *Ann. Eugen.* 15
(the volume is dated 1949–1951; the article is commonly cited as 1951). The Kirkpatrick
(1982) line of equilibria used in EvoLab was derived independently. It agrees with
eq. A4 in the supplement of Kuijper, Pen & Weissing (2012, *Annu. Rev. Ecol. Evol.
Syst.* 43:287–312).

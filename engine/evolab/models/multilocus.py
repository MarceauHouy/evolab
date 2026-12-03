"""Individual-based diploid population with several linked biallelic loci."""

from __future__ import annotations

from typing import Any, Literal

import numpy as np
from pydantic import model_validator

from ..core.model import Model, Observable, P, ParamsBase, Theory, TheorySeries, TheoryValue
from ..core.registry import register
from ._common import param_timeline


class MultilocusParams(ParamsBase):
    N: int = P(500, title="Population size", symbol="N", unit="diploid individuals", ge=2, le=20000,
               group="Population")
    loci: int = P(5, title="Number of loci", symbol="L", ge=2, le=24, group="Genome",
                  help="Biallelic loci in a row on one chromosome (alleles 0 and 1).")
    r: float = P(0.1, title="Recombination fraction between adjacent loci", symbol="r", ge=0, le=0.5,
                 group="Genome", help="Probability of an odd number of crossovers between neighbouring "
                                      "loci per meiosis (0.5 = unlinked).")
    p0: float = P(0.5, title="Initial frequency of allele 1 (neutral loci)", symbol="p₀", ge=0, le=1,
                  group="Initial state")
    initial_ld: Literal["equilibrium", "coupling"] = P(
        "equilibrium", title="Initial linkage disequilibrium", group="Initial state",
        help="'equilibrium': alleles assigned independently (D ≈ 0). 'coupling': each chromosome carries "
             "either all 1 alleles (probability p₀) or all 0 alleles, so D = p₀(1−p₀) is maximal.")
    selected_locus: int = P(0, title="Selected locus (0 = none)", ge=0, le=24, group="Selection",
                            help="Position (1…L) of the locus under selection; 0 means all loci are neutral.")
    selected_p0: float = P(0.002, title="Initial frequency of the favoured allele", ge=0, le=1,
                           group="Selection",
                           help="Allele 1 at the selected locus is placed on this fraction of chromosomes "
                                "(at least one copy), chosen at random: a new mutation when tiny.")
    s: float = P(0.0, title="Selection coefficient", symbol="s", ge=-1, le=10, live=True, group="Selection",
                 help="Fitness 1+s (11), 1+hs (10), 1 (00) at the selected locus.")
    h: float = P(0.5, title="Dominance coefficient", symbol="h", ge=-10, le=10, live=True, group="Selection")
    mu: float = P(0.0, title="Mutation rate", symbol="μ", unit="per locus per gamete", ge=0, le=0.1,
                  live=True, group="Mutation", help="Symmetric: 0 → 1 and 1 → 0 at the same rate.")

    @model_validator(mode="after")
    def _check(self) -> "MultilocusParams":
        if self.selected_locus > self.loci:
            raise ValueError("selected_locus must be between 0 and the number of loci")
        if 1 + self.h * self.s < 0:
            raise ValueError("1 + h·s must be ≥ 0")
        return self


def _ld(H: np.ndarray, a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """D and r² between columns a and b of gamete matrix H (2N × L)."""
    pa, pb = H[:, a].mean(0), H[:, b].mean(0)
    pab = (H[:, a] & H[:, b]).mean(0)
    D = pab - pa * pb
    den = pa * (1 - pa) * pb * (1 - pb)
    with np.errstate(invalid="ignore", divide="ignore"):
        r2 = np.where(den > 0, D * D / den, np.nan)
    return D, r2


@register
class MultilocusModel(Model):
    id = "multilocus"
    version = "1.0.0"
    name = "Multilocus recombination and linkage disequilibrium"
    summary = ("Individual-based Wright–Fisher population of diploids with L linked biallelic loci: "
               "recombination, decay of linkage disequilibrium, and genetic hitchhiking of neutral "
               "loci linked to a selected locus.")
    Params = MultilocusParams
    individual_based = True
    default_plots = ["D_adj", "p", "H_hap"]
    observables = [
        Observable("p", "Allele-1 frequency", dims=("locus",), category="Population genetics", symbol="p"),
        Observable("H_exp", "Expected heterozygosity", dims=("locus",), category="Diversity",
                   description="2p(1−p) at each locus."),
        Observable("D_adj", "Linkage disequilibrium D (adjacent loci)", dims=("pair",), category="Linkage",
                   symbol="D", description="D = p₁₁ − p₁p₂ between neighbouring loci, from the 2N gametes."),
        Observable("r2_adj", "r² (adjacent loci)", dims=("pair",), category="Linkage", symbol="r²"),
        Observable("D_sel", "D with the selected locus", dims=("locus",), category="Linkage",
                   description="Linkage disequilibrium between each locus and the selected locus."),
        Observable("H_hap", "Haplotype diversity", category="Diversity",
                   description="1 − Σ f_h², f_h = frequency of each distinct chromosome."),
        Observable("n_hap", "Number of distinct haplotypes", category="Diversity"),
        Observable("w_mean", "Mean fitness", category="Selection", symbol="w̄"),
    ]
    assumptions = [
        "Wright–Fisher population of N monoecious diploids; parents drawn with probability ∝ fitness "
        "(self-fertilisation possible with probability ≈ 1/N, as in the ideal population).",
        "Recombination: independent crossovers in each interval with probability r (no interference).",
        "At most one selected locus; all other loci are neutral.",
    ]
    equations = [
        {"label": "LD", "text": "D = p₁₁ − p₁·p₂,  r² = D²/(p₁q₁p₂q₂)"},
        {"label": "Decay", "text": "D_t = D₀ (1 − c)^t  (infinite population, neutral)"},
        {"label": "Map", "text": "c(k intervals) = [1 − (1 − 2r)^k]/2"},
        {"label": "Drift–recombination", "text": "E[r²] ≈ 1/(1 + 4Nc)"},
    ]
    references = [
        "Robbins RB (1918) Some applications of mathematics to breeding problems III. Genetics 3:375–389. doi:10.1093/genetics/3.4.375",
        "Lewontin RC (1964) The interaction of selection and linkage. I. General considerations; heterotic models. Genetics 49:49–67. doi:10.1093/genetics/49.1.49",
        "Sved JA (1971) Linkage disequilibrium and homozygosity of chromosome segments in finite populations. Theor Popul Biol 2:125–141. doi:10.1016/0040-5809(71)90011-6",
        "Maynard Smith J, Haigh J (1974) The hitch-hiking effect of a favourable gene. Genet Res 23:23–35. doi:10.1017/S0016672300014634",
    ]

    def __init__(self, params: MultilocusParams, rngs, deterministic: bool = False):
        if deterministic:
            raise NotImplementedError("Individual-based model; theory is analytical")
        super().__init__(params, rngs, deterministic)
        N, L = params.N, params.loci
        self.pop: list[np.ndarray] = []  # per replicate: (2N, L) uint8, chromosomes 2i and 2i+1 = individual i
        for g in self.rngs:
            if params.initial_ld == "coupling":
                hap = (g.random(2 * N) < params.p0)[:, None].repeat(L, 1).astype(np.uint8)
            else:
                hap = (g.random((2 * N, L)) < params.p0).astype(np.uint8)
            if params.selected_locus:
                j = params.selected_locus - 1
                k = max(1, int(round(2 * N * params.selected_p0))) if params.selected_p0 > 0 else 0
                hap[:, j] = 0
                hap[g.permutation(2 * N)[:k], j] = 1
            self.pop.append(hap)
        self._last_sel = [self._sel_freq(h) for h in self.pop]

    def _sel_freq(self, hap: np.ndarray) -> float:
        j = self.params.selected_locus - 1
        return float(hap[:, j].mean()) if j >= 0 else np.nan

    def _fitness(self, hap: np.ndarray) -> np.ndarray:
        q = self.params
        if not q.selected_locus or q.s == 0:
            return np.ones(len(hap) // 2)
        x = hap[0::2, q.selected_locus - 1] + hap[1::2, q.selected_locus - 1]
        return np.where(x == 2, 1 + q.s, np.where(x == 1, 1 + q.h * q.s, 1.0))

    def dim_labels(self) -> dict[str, list[str]]:
        L = self.params.loci
        return {"locus": [f"Locus {i + 1}" for i in range(L)],
                "pair": [f"{i + 1}–{i + 2}" for i in range(L - 1)]}

    def observe(self) -> dict[str, Any]:
        q = self.params
        L = q.loci
        out: dict[str, list] = {k: [] for k in ("p", "H_exp", "D_adj", "r2_adj", "D_sel", "H_hap", "n_hap", "w_mean")}
        a, b = np.arange(L - 1), np.arange(1, L)
        weights = 1 << np.arange(L, dtype=np.int64)
        for hap in self.pop:
            p = hap.mean(0)
            out["p"].append(p)
            out["H_exp"].append(2 * p * (1 - p))
            D, r2 = _ld(hap, a, b)
            out["D_adj"].append(D)
            out["r2_adj"].append(r2)
            if q.selected_locus:
                Ds, _ = _ld(hap, np.full(L, q.selected_locus - 1), np.arange(L))
            else:
                Ds = np.full(L, np.nan)
            out["D_sel"].append(Ds)
            codes = hap.astype(np.int64) @ weights
            _, cnt = np.unique(codes, return_counts=True)
            f = cnt / cnt.sum()
            out["H_hap"].append(1 - (f * f).sum())
            out["n_hap"].append(len(cnt))
            out["w_mean"].append(self._fitness(hap).mean())
        return {k: np.array(v, dtype=float) for k, v in out.items()}

    def step(self) -> list[dict[str, Any]]:
        q = self.params
        N, L = q.N, q.loci
        events = []
        for r, g in enumerate(self.rngs):
            hap = self.pop[r]
            w = self._fitness(hap)
            if np.all(w == w[0]):
                parents = g.integers(0, N, size=2 * N)
            else:
                parents = g.choice(N, size=2 * N, p=w / w.sum())
            start = g.integers(0, 2, size=2 * N)
            gam = hap[2 * parents + start]                 # chromosome the gamete starts on
            if L > 1 and q.r > 0:
                # Odd number of crossovers to the left of a locus = gamete copies the other chromosome there.
                switched = np.logical_xor.accumulate(g.random((2 * N, L - 1)) < q.r, axis=1)
                other = hap[2 * parents + 1 - start]
                gam[:, 1:] = np.where(switched, other[:, 1:], gam[:, 1:])
            if q.mu > 0:
                gam ^= (g.random((2 * N, L)) < q.mu).astype(np.uint8)
            self.pop[r] = gam
            if q.selected_locus:
                f = self._sel_freq(gam)
                old = self._last_sel[r]
                if old > 0 and f == 0:
                    events.append({"type": "loss", "replicate": r, "allele": 1, "locus": q.selected_locus - 1,
                                   "text": "Favoured allele lost at the selected locus"})
                elif old < 1 and f == 1:
                    events.append({"type": "fixation", "replicate": r, "allele": 1, "locus": q.selected_locus - 1,
                                   "text": "Favoured allele fixed at the selected locus"})
                self._last_sel[r] = f
        return events

    def inspect(self, replicate: int, limit: int = 200) -> dict[str, Any]:
        hap = self.pop[replicate]
        w = self._fitness(hap)
        rows = []
        for i in range(min(limit, len(hap) // 2)):
            rows.append([i + 1, "".join(map(str, hap[2 * i])), "".join(map(str, hap[2 * i + 1])), float(w[i])])
        return {"columns": ["Individual", "Chromosome 1", "Chromosome 2", "Relative fitness"], "rows": rows,
                "note": f"Showing {len(rows)} of {len(hap) // 2} individuals. Loci read left to right."}

    @classmethod
    def theory(cls, params: MultilocusParams, generations: int, interventions=None) -> Theory:
        th = Theory()
        L, r, p0 = params.loci, params.r, params.p0
        timeline = param_timeline(params, generations, interventions)
        neutral = all(q.s == 0 or not q.selected_locus for q in timeline)
        no_mut = all(q.mu == 0 for q in timeline)
        t = np.arange(generations + 1)[:, None]
        if neutral and no_mut and not params.selected_locus:
            D0 = p0 * (1 - p0) if params.initial_ld == "coupling" else 0.0
            th.series.append(TheorySeries(
                "D_adj", "Expected decay D₀(1 − r)^t (infinite population)",
                D0 * (1 - r) ** t * np.ones((1, L - 1)), kind="deterministic",
                note="Robbins (1918). In a finite population drift creates LD of both signs; the mean over "
                     "replicates follows this curve only approximately (E[D] is not exactly preserved)."))
            th.series.append(TheorySeries("p", "Expected (neutral, no mutation)", np.full((generations + 1, L), p0),
                                          kind="expectation"))
        else:
            th.unavailable.append("D decay curve shown only for neutral loci without mutation and no selected locus.")
        H0 = 2 * p0 * (1 - p0)
        if no_mut and (neutral or not params.selected_locus):
            th.series.append(TheorySeries(
                "H_exp", "Expected under drift H₀(1 − 1/(2N))^t", H0 * (1 - 1 / (2 * params.N)) ** t * np.ones((1, L)),
                kind="expectation", note="Neutral loci (the selected locus excepted when there is one)."))
        c = 0.5 * (1 - (1 - 2 * r) ** 1)
        if c > 0:
            th.values.append(TheoryValue(
                "r2_eq", "Drift–recombination equilibrium E[r²] (adjacent loci)", 1 / (1 + 4 * params.N * c),
                formula="E[r²] ≈ 1/(1 + 4Nc)", approximate=True,
                assumptions="Neutral loci, constant N, mutation negligible; Sved's approximation (ignores the "
                            "sampling term ≈ 1/(2N) and is biased for small Nc).",
                reference="Sved (1971); Hill & Robertson (1968)"))
        if params.selected_locus and params.s > 0:
            k = max(1, int(round(2 * params.N * params.selected_p0)))
            ps = k / (2 * params.N)
            from .wf_locus import kimura_fixation
            th.values.append(TheoryValue(
                "fix_prob_sel", "Fixation probability of the favoured allele",
                kimura_fixation(ps, params.N, params.s, params.h),
                formula="Kimura (1962) diffusion approximation", approximate=True,
                assumptions="Selected locus treated as a single locus (linkage does not affect it).",
                reference="Kimura (1962)"))
        return th

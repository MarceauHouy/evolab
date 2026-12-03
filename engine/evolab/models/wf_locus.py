"""Wright–Fisher model of one diploid locus with K alleles in D demes."""

from __future__ import annotations

import math
from typing import Any, Literal

import numpy as np
from pydantic import Field, model_validator
from scipy import integrate, special

from ..core.model import (Model, Observable, P, ParamsBase, Theory, TheorySeries, TheoryValue)
from ..core.registry import register
from ._common import param_timeline


class SizeChange(ParamsBase):
    generation: int = Field(ge=1, le=100_000, title="From generation")
    N: int = Field(ge=1, le=10_000_000, title="Population size")


class WFLocusParams(ParamsBase):
    # Population
    demes: int = P(1, title="Number of demes", symbol="D", ge=1, le=20, group="Population",
                   help="Number of local populations (demes). One deme = a single panmictic population.")
    N: int = P(100, title="Population size", symbol="N", unit="individuals", ge=1, le=10_000_000,
               live=True, group="Population",
               help="Number of diploid individuals per deme (2N gene copies). With density regulation "
                    "this is the initial size.")
    demography: Literal["fixed", "regulated"] = P(
        "fixed", title="Demography", group="Population",
        help="'fixed': classic Wright–Fisher, N individuals every generation (soft selection). "
             "'regulated': Beverton–Holt growth with absolute fitness; the population can decline "
             "and go extinct (hard selection).")
    size_schedule: list[SizeChange] = P(
        [], title="Size schedule", group="Population", widget="schedule",
        help="Changes of N from a given generation onwards (fixed demography only). "
             "Used for bottlenecks: e.g. N = 10 from generation 50, N = 1000 from generation 55.")
    founders: int | None = P(None, title="Founders", unit="individuals", ge=1, le=10_000_000,
                             group="Population",
                             help="If set, generation 0 is a random sample of this many individuals drawn "
                                  "from a source population with the initial frequencies (founder event). "
                                  "Later generations have size N.")
    R0: float = P(1.5, title="Growth factor at low density", symbol="R₀", gt=0, le=100, live=True,
                  group="Population", help="Offspring per individual of fitness 1 when the population is "
                                           "small (regulated demography only).")
    K: int = P(1000, title="Carrying capacity", symbol="K", unit="individuals", ge=1, le=10_000_000,
               live=True, group="Population", help="Beverton–Holt carrying capacity per deme "
                                                   "(regulated demography only).")
    # Genetics
    alleles: int = P(2, title="Number of alleles", symbol="k", ge=2, le=8, group="Genetics",
                     help="Alleles A1 … Ak at the locus. A1 is the focal allele for selection.")
    p0: list[float] = P([0.5, 0.5], title="Initial allele frequencies", symbol="p₀", group="Genetics",
                        widget="vector:alleles",
                        help="Frequencies of A1 … Ak at generation 0 (they must sum to 1).")
    p0_demes: list[list[float]] | None = P(
        None, title="Initial frequencies per deme", group="Genetics", widget="matrix:demes:alleles",
        advanced=True, help="Optional: one row of initial frequencies per deme (overrides p₀).")
    F_init: float = P(0.0, title="Initial fixation index", symbol="F₀", ge=-1, le=1, group="Genetics",
                      help="Departure of generation 0 from Hardy–Weinberg proportions: genotype "
                           "frequencies p²(1−F)+pF, 2pq(1−F), q²(1−F)+qF. F₀ = 1: no heterozygotes.")
    F_mating: float = P(0.0, title="Inbreeding / non-random mating", symbol="F", ge=-1, le=1, live=True,
                        group="Genetics",
                        help="Wright's fixation index of zygote formation each generation "
                             "(0 = random mating; > 0 = excess of homozygotes, e.g. inbreeding).")
    # Selection
    s: float = P(0.0, title="Selection coefficient", symbol="s", ge=-1, le=10, live=True,
                 group="Selection",
                 help="Relative fitness of A1A1 is 1+s, of A1Aj is 1+hs, of other genotypes 1.")
    h: float = P(0.5, title="Dominance coefficient", symbol="h", ge=-10, le=10, live=True,
                 group="Selection",
                 help="h = 0.5 additive, h = 1 A1 dominant, h = 0 A1 recessive, "
                      "h > 1 heterozygote advantage, h < 0 heterozygote disadvantage.")
    fitness_matrix: list[list[float]] | None = P(
        None, title="Genotype fitness matrix", group="Selection", widget="matrix:alleles:alleles",
        advanced=True, help="Optional symmetric k×k matrix of genotype fitnesses w_ij (overrides s and h).")
    fd_strength: float = P(0.0, title="Frequency dependence", symbol="φ", ge=-10, le=10, live=True,
                           group="Selection",
                           help="Each allele's fitness is multiplied by 1 + φ(1/k − p_i), averaged over the "
                                "two alleles of a genotype. φ > 0 favours rare alleles (negative frequency "
                                "dependence); φ < 0 favours common alleles.")
    # Mutation
    u: float = P(0.0, title="Mutation rate A1 → A2", symbol="u", unit="per gene per generation",
                 ge=0, le=1, live=True, group="Mutation",
                 help="With k > 2 alleles: total mutation rate of every allele, spread equally over "
                      "the k−1 other alleles (k-allele model).")
    v: float = P(0.0, title="Mutation rate A2 → A1", symbol="v", unit="per gene per generation",
                 ge=0, le=1, live=True, group="Mutation", help="Back mutation (used only when k = 2).")
    # Migration
    migration_model: Literal["island", "stepping_stone", "stepping_stone_circular", "custom"] = P(
        "island", title="Migration model", group="Migration",
        help="Island: migrants go equally to all other demes. Stepping-stone: to adjacent demes "
             "(linear or circular). Custom: a full dispersal matrix.")
    m: float = P(0.0, title="Migration rate", symbol="m", unit="per generation", ge=0, le=1, live=True,
                 group="Migration", help="Fraction of each deme's offspring that disperse.")
    migration_matrix: list[list[float]] | None = P(
        None, title="Dispersal matrix", group="Migration", widget="matrix:demes:demes", advanced=True,
        help="Custom model: entry (i, j) is the fraction of offspring of deme i that settle in deme j; "
             "rows sum to 1.")

    @model_validator(mode="after")
    def _check(self) -> "WFLocusParams":
        k, d = self.alleles, self.demes

        def freq_vector(v: list[float], what: str) -> None:
            if len(v) != k:
                raise ValueError(f"{what} must have {k} values (one per allele)")
            if any(x < 0 for x in v) or abs(sum(v) - 1) > 1e-6:
                raise ValueError(f"{what} must be non-negative and sum to 1")

        freq_vector(self.p0, "p0")
        if self.p0_demes is not None:
            if len(self.p0_demes) != d:
                raise ValueError(f"p0_demes must have {d} rows (one per deme)")
            for row in self.p0_demes:
                freq_vector(row, "each row of p0_demes")
        if self.fitness_matrix is not None:
            w = np.asarray(self.fitness_matrix, dtype=float)
            if w.shape != (k, k) or not np.allclose(w, w.T) or (w < 0).any():
                raise ValueError(f"fitness_matrix must be a symmetric {k}×{k} matrix of non-negative values")
        elif 1 + self.h * self.s < 0:
            raise ValueError("1 + h·s must be ≥ 0 (heterozygote fitness cannot be negative)")
        if k == 2 and self.u + self.v > 1:
            raise ValueError("u + v must not exceed 1")
        if self.migration_model == "custom":
            if self.migration_matrix is None:
                raise ValueError("custom migration requires migration_matrix")
            mm = np.asarray(self.migration_matrix, dtype=float)
            if mm.shape != (d, d) or (mm < 0).any() or not np.allclose(mm.sum(1), 1, atol=1e-6):
                raise ValueError(f"migration_matrix must be {d}×{d}, non-negative, rows summing to 1")
        gens = [c.generation for c in self.size_schedule]
        if len(set(gens)) != len(gens):
            raise ValueError("size_schedule has two entries for the same generation")
        return self


def zygote_probs(p: np.ndarray, F: float, gi: np.ndarray, gj: np.ndarray) -> np.ndarray:
    """Genotype frequencies from allele frequencies with fixation index F (rows = demes)."""
    het = gi != gj
    P_ = np.where(het, 2 * p[..., gi] * p[..., gj] * (1 - F), p[..., gi] ** 2 * (1 - F) + p[..., gi] * F)
    P_ = np.clip(P_, 0, None)
    tot = P_.sum(-1, keepdims=True)
    return np.divide(P_, tot, out=np.zeros_like(P_), where=tot > 0)


def dispersal_matrix(prm: WFLocusParams) -> np.ndarray:
    """Forward dispersal matrix M[i, j] = fraction of deme i's offspring settling in deme j."""
    d, m = prm.demes, prm.m
    if d == 1:
        return np.ones((1, 1))
    if prm.migration_model == "custom":
        return np.asarray(prm.migration_matrix, dtype=float)
    a = np.zeros((d, d))
    if prm.migration_model == "island":
        a[:] = 1 / (d - 1)
        np.fill_diagonal(a, 0)
    else:
        for i in range(d):
            nb = [(i - 1) % d, (i + 1) % d] if prm.migration_model == "stepping_stone_circular" else \
                 [j for j in (i - 1, i + 1) if 0 <= j < d]
            for j in nb:
                a[i, j] += 1 / len(nb)
    return (1 - m) * np.eye(d) + m * a


@register
class WrightFisherLocus(Model):
    id = "wf_locus"
    version = "1.0.0"
    name = "Wright–Fisher: one locus, diploid"
    summary = ("Allele and genotype frequencies at one locus with k alleles in one or several demes, "
               "under drift, selection (with dominance and frequency dependence), mutation, migration, "
               "non-random mating, bottlenecks, founder events and optional density regulation.")
    Params = WFLocusParams
    default_plots = ["p", "H_exp", "N"]
    observables = [
        Observable("p", "Allele frequency", dims=("deme", "allele"), category="Population genetics",
                   symbol="p", description="Frequency of each allele among the 2N gene copies of each deme."),
        Observable("p_meta", "Metapopulation allele frequency", dims=("allele",), category="Population genetics",
                   description="Allele frequency pooled over all demes (weighted by gene copies)."),
        Observable("geno", "Genotype frequency", dims=("deme", "genotype"), category="Population genetics",
                   description="Observed genotype frequencies in each deme."),
        Observable("H_obs", "Observed heterozygosity", dims=("deme",), category="Diversity", symbol="Hₒ",
                   description="Proportion of heterozygous individuals."),
        Observable("H_exp", "Expected heterozygosity", dims=("deme",), category="Diversity", symbol="Hₑ",
                   description="Hardy–Weinberg expectation 1 − Σ p_i² computed from observed allele "
                               "frequencies (gene diversity)."),
        Observable("F_IS", "Fixation index F_IS", dims=("deme",), category="Diversity", symbol="F",
                   description="1 − Hₒ/Hₑ. Positive: heterozygote deficit; negative: excess."),
        Observable("hwe_chi2", "HWE χ² statistic", dims=("deme",), category="Hardy–Weinberg",
                   description="Pearson χ² of observed vs Hardy–Weinberg genotype counts "
                               "(df = k(k−1)/2). Unreliable when expected counts are below about 5."),
        Observable("hwe_p", "HWE test P-value", dims=("deme",), category="Hardy–Weinberg",
                   description="P-value of the χ² test of Hardy–Weinberg proportions. Under HWE, "
                               "about 5 % of generations give P < 0.05 by chance."),
        Observable("n_alleles", "Number of alleles present", dims=("deme",), category="Diversity",
                   unit="alleles", description="Allelic richness: alleles with at least one copy in the deme."),
        Observable("w_mean", "Mean fitness", dims=("deme",), category="Selection", symbol="w̄",
                   description="Mean genotype fitness in each deme (including frequency dependence)."),
        Observable("N", "Population size", unit="individuals", dims=("deme",), category="Demography",
                   symbol="N"),
        Observable("N_total", "Total population size", unit="individuals", category="Demography"),
        Observable("G_ST", "Differentiation G_ST", category="Population structure", symbol="G_ST",
                   description="Nei's (H_T − H_S)/H_T over occupied demes, demes weighted equally."),
    ]
    assumptions = [
        "Discrete, non-overlapping generations; diploid, monoecious individuals.",
        "Selection acts on adult genotypes as differences in gamete contribution (fertility/viability).",
        "Order of events: selection → mutation → dispersal of offspring → zygote formation → sampling of N.",
        "Zygotes form by union of gametes with fixation index F (F = 0: random mating, Hardy–Weinberg).",
        "Fixed demography: each deme contributes offspring in proportion to its size (soft selection) "
        "and has exactly N individuals each generation.",
        "Regulated demography: expected offspring R₀·Σw/(1 + N(R₀−1)/K) per deme, Poisson-distributed "
        "numbers (hard selection; extinction possible).",
        "With k > 2 alleles, A1 is the focal allele for s and h; other alleles are selectively equivalent.",
    ]
    equations = [
        {"label": "Selection", "text": "p_i′ = Σ_g n_g w_g c_i(g) / (2 Σ_g n_g w_g),  c_i(g) = copies of A_i in g"},
        {"label": "Mutation", "text": "p″ = p′ U,  U = [[1−u, u], [v, 1−v]] (k = 2)"},
        {"label": "Dispersal", "text": "p_d‴ = Σ_e o_e M_ed p_e″ / Σ_e o_e M_ed,  o_e = offspring output of deme e"},
        {"label": "Zygotes", "text": "P(A_iA_i) = p_i²(1−F) + p_iF,  P(A_iA_j) = 2p_ip_j(1−F)"},
        {"label": "Sampling", "text": "n′ ~ Multinomial(N′, P)"},
        {"label": "Drift", "text": "E[H_t] = H_0 Π_τ (1 − 1/(2N_τ))  (neutral, no mutation, F = 0)"},
    ]
    references = [
        "Hardy GH (1908) Mendelian proportions in a mixed population. Science 28:49–50. doi:10.1126/science.28.706.49",
        "Weinberg W (1908) Über den Nachweis der Vererbung beim Menschen. Jh Ver vaterl Naturk Württemberg 64:369–382.",
        "Wright S (1931) Evolution in Mendelian populations. Genetics 16:97–159. doi:10.1093/genetics/16.2.97",
        "Wright S (1951) The genetical structure of populations. Ann Eugen 15:323–354. doi:10.1111/j.1469-1809.1949.tb02451.x",
        "Kimura M (1962) On the probability of fixation of mutant genes in a population. Genetics 47:713–719. doi:10.1093/genetics/47.6.713",
        "Kimura M, Ohta T (1969) The average number of generations until fixation of a mutant gene in a finite population. Genetics 61:763–771. doi:10.1093/genetics/61.3.763",
        "Kimura M, Crow JF (1964) The number of alleles that can be maintained in a finite population. Genetics 49:725–738. doi:10.1093/genetics/49.4.725",
        "Haldane JBS (1927) A mathematical theory of natural and artificial selection, Part V: Selection and mutation. Proc Camb Philos Soc 23:838–844. doi:10.1017/S0305004100015644",
        "Nei M (1973) Analysis of gene diversity in subdivided populations. PNAS 70:3321–3323. doi:10.1073/pnas.70.12.3321",
        "Nei M, Maruyama T, Chakraborty R (1975) The bottleneck effect and genetic variability in populations. Evolution 29:1–10. doi:10.1111/j.1558-5646.1975.tb00807.x",
        "Beverton RJH, Holt SJ (1957) On the Dynamics of Exploited Fish Populations. Fishery Investigations Ser. II, 19. London: HMSO.",
    ]

    def __init__(self, params: WFLocusParams, rngs, deterministic: bool = False):
        super().__init__(params, rngs, deterministic)
        k, d = params.alleles, params.demes
        self.gi, self.gj = np.triu_indices(k)
        ng = len(self.gi)
        self.C = np.zeros((ng, k))
        np.add.at(self.C, (np.arange(ng), self.gi), 1)
        np.add.at(self.C, (np.arange(ng), self.gj), 1)
        self.het = self.gi != self.gj
        self._rebuild()
        self.N_target = params.N
        self._schedule = {c.generation: c.N for c in params.size_schedule}
        p0 = np.asarray(params.p0_demes if params.p0_demes is not None else [params.p0] * d, dtype=float)
        n0 = params.founders or params.N
        probs = zygote_probs(p0, params.F_init, self.gi, self.gj)
        if deterministic:
            counts = (n0 * probs)[None]
        elif params.founders:
            counts = np.stack([g.multinomial(n0, probs) for g in self.rngs])
        else:
            one = np.stack([self._allocate(n0, row, params.F_init) for row in p0])
            counts = np.broadcast_to(one, (self.R, *one.shape))
        self.counts = np.array(counts, dtype=float)  # (R, D, genotypes)
        self._last_p = self._freqs(self.counts)

    # ----- helpers -----------------------------------------------------------------
    def _rebuild(self) -> None:
        prm = self.params
        k = prm.alleles
        if prm.fitness_matrix is not None:
            W = np.asarray(prm.fitness_matrix, dtype=float)
        else:
            W = np.ones((k, k))
            W[0, 0] = 1 + prm.s
            W[0, 1:] = W[1:, 0] = 1 + prm.h * prm.s
        self.Wg = W[self.gi, self.gj]
        if k == 2:
            self.U = np.array([[1 - prm.u, prm.u], [prm.v, 1 - prm.v]])
        else:
            self.U = np.full((k, k), prm.u / (k - 1))
            np.fill_diagonal(self.U, 1 - prm.u)
        self.M = dispersal_matrix(prm)

    def on_param_change(self, name: str) -> None:
        if name == "N":
            self.N_target = self.params.N
        self._rebuild()

    def _allocate(self, n: int, p: np.ndarray, F: float) -> np.ndarray:
        """Deterministic integer genotype counts that match p (and F) as closely as possible."""
        if len(p) == 2:
            nA = int(round(2 * n * p[0]))
            target = 2 * n * p[0] * p[1] * (1 - F)
            hmax = min(nA, 2 * n - nA)
            cands = [h for h in range(max(0, int(target) - 2), min(hmax, int(target) + 3) + 1)
                     if (nA - h) % 2 == 0]
            nh = min(cands, key=lambda h: (abs(h - target), h)) if cands else (nA % 2)
            nAA = (nA - nh) // 2
            return np.array([nAA, nh, n - nAA - nh])
        e = n * zygote_probs(p, F, self.gi, self.gj)
        c = np.floor(e).astype(int)
        rem = n - c.sum()
        c[np.argsort(-(e - c), kind="stable")[:rem]] += 1
        return c

    def _freqs(self, counts: np.ndarray) -> np.ndarray:
        n = counts.sum(-1, keepdims=True)
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where(n > 0, (counts @ self.C) / (2 * n), np.nan)

    def _genotype_weights(self, p: np.ndarray) -> np.ndarray:
        prm = self.params
        if prm.fd_strength == 0:
            return self.Wg
        e = np.clip(1 + prm.fd_strength * (1 / prm.alleles - np.nan_to_num(p)), 0, None)
        return self.Wg * (e[..., self.gi] + e[..., self.gj]) / 2

    # ----- model interface ------------------------------------------------------------
    def dim_labels(self) -> dict[str, list[str]]:
        k = self.params.alleles
        return {"deme": [f"Deme {i + 1}" for i in range(self.params.demes)],
                "allele": [f"A{i + 1}" for i in range(k)],
                "genotype": [f"A{i + 1}A{j + 1}" for i, j in zip(self.gi, self.gj)]}

    def observe(self) -> dict[str, Any]:
        c = self.counts                       # (R, D, G)
        n = c.sum(-1)                         # (R, D)
        alive = n > 0
        p = self._freqs(c)                    # (R, D, K)
        with np.errstate(invalid="ignore", divide="ignore"):
            geno = c / n[..., None]
            H_obs = geno[..., self.het].sum(-1)
            H_exp = 1 - (p ** 2).sum(-1)
            F_IS = np.where(H_exp > 0, 1 - H_obs / H_exp, np.nan)
            w_mean = (c * self._genotype_weights(p)).sum(-1) / n
            genes = (c @ self.C).sum(1)       # (R, K)
            p_meta = genes / genes.sum(-1, keepdims=True)
            if self.deterministic:
                chi2 = pval = np.full(n.shape, np.nan)
            else:
                exp = n[..., None] * zygote_probs(p, 0.0, self.gi, self.gj)
                chi2 = np.where(exp > 0, (c - exp) ** 2 / exp, 0.0).sum(-1)
                ok = alive & (H_exp > 0)
                chi2 = np.where(ok, chi2, np.nan)
                df = self.params.alleles * (self.params.alleles - 1) // 2
                pval = special.chdtrc(df, chi2)
            na = alive.sum(1)
            HS = np.where(alive, H_exp, 0).sum(1) / na
            pbar = np.where(alive[..., None], p, 0).sum(1) / na[:, None]
            HT = 1 - (pbar ** 2).sum(-1)
            gst = np.where((na >= 2) & (HT > 1e-15), (HT - HS) / HT, np.nan)
        return {"p": p, "p_meta": p_meta, "geno": geno, "H_obs": H_obs, "H_exp": H_exp, "F_IS": F_IS,
                "hwe_chi2": chi2, "hwe_p": pval, "n_alleles": np.where(alive, (p > 0).sum(-1), np.nan), "w_mean": w_mean, "N": n, "N_total": n.sum(1), "G_ST": gst}

    def step(self) -> list[dict[str, Any]]:
        prm = self.params
        t1 = self.generation + 1
        if t1 in self._schedule:
            self.N_target = self._schedule[t1]
        c = self.counts
        n = c.sum(-1)
        p = self._freqs(c)
        cw = c * self._genotype_weights(p)
        wsum = cw.sum(-1)
        alive = wsum > 0
        with np.errstate(invalid="ignore", divide="ignore"):
            p_sel = np.where(alive[..., None], (cw @ self.C) / (2 * wsum[..., None]), 0.0)
        p_mut = p_sel @ self.U
        if prm.demography == "fixed":
            out = np.where(alive, n, 0.0)
        else:
            out = np.where(alive, prm.R0 * wsum / (1 + n * (prm.R0 - 1) / prm.K), 0.0)
        juv = out @ self.M                                          # (R, D)
        genes = np.einsum("ed,rek->rdk", self.M, out[..., None] * p_mut)
        has = juv > 0
        with np.errstate(invalid="ignore", divide="ignore"):
            p_in = np.where(has[..., None], genes / juv[..., None], 1.0 / prm.alleles)
        if prm.demography == "fixed":
            n_next = np.where(has, float(self.N_target), 0.0)
        elif self.deterministic:
            n_next = juv
        else:
            n_next = np.stack([g.poisson(j) for g, j in zip(self.rngs, juv)]).astype(float)
        probs = zygote_probs(p_in, prm.F_mating, self.gi, self.gj)
        if self.deterministic:
            self.counts = n_next[..., None] * probs
            return []
        ni = n_next.astype(np.int64)
        new = np.empty_like(self.counts)
        for r, g in enumerate(self.rngs):
            new[r] = g.multinomial(ni[r], probs[r]) if not self.extinct[r] else 0
        self.counts = new
        return self._events(n)

    def _events(self, n_prev: np.ndarray) -> list[dict[str, Any]]:
        events: list[dict[str, Any]] = []
        p_new = self._freqs(self.counts)
        n_new = self.counts.sum(-1)
        lab = self.dim_labels()
        old = self._last_p
        for r, d in np.argwhere((n_prev > 0) & (n_new == 0)):
            events.append({"type": "deme_extinction", "replicate": int(r), "deme": int(d),
                           "text": f"{lab['deme'][d]} went extinct"})
        alive = (n_new > 0)[..., None]
        for kind, mask in (("loss", alive & (old > 0) & (p_new == 0)),
                           ("fixation", alive & ~(old == 1) & (p_new == 1))):
            verb = "lost" if kind == "loss" else "fixed"
            for r, d, i in np.argwhere(mask):
                events.append({"type": kind, "replicate": int(r), "deme": int(d), "allele": int(i),
                               "text": f"{lab['allele'][i]} {verb} in {lab['deme'][d]}"})
        self._last_p = np.where(np.isnan(p_new), old, p_new)
        for r in np.flatnonzero((n_new.sum(-1) == 0) & ~self.extinct):
            self.extinct[r] = True
            events.append({"type": "extinction", "replicate": int(r), "text": "Population extinct"})
        return events

    def inspect(self, replicate: int, limit: int = 200) -> dict[str, Any]:
        lab = self.dim_labels()
        c = self.counts[replicate]
        rows = []
        for d in range(self.params.demes):
            n = c[d].sum()
            for g, name in enumerate(lab["genotype"]):
                rows.append([lab["deme"][d], name, int(c[d, g]), float(c[d, g] / n) if n else None,
                             float(self.Wg[g])])
        return {"columns": ["Deme", "Genotype", "Count", "Frequency", "Relative fitness"],
                "rows": rows[:limit],
                "note": "This model tracks genotype counts, not individual organisms."}

    # ----- theory ------------------------------------------------------------------
    @classmethod
    def theory(cls, params: WFLocusParams, generations: int, interventions=None) -> Theory:
        th = Theory()
        ivs = interventions or []
        det = cls.run_deterministic(params, generations, ivs, ["p", "geno", "H_exp", "N", "w_mean", "G_ST"])
        th.series.append(TheorySeries("p", "Deterministic (infinite population)", det["p"]))
        th.series.append(TheorySeries("geno", "Deterministic (infinite population)", det["geno"]))
        th.series.append(TheorySeries("w_mean", "Deterministic (infinite population)", det["w_mean"]))
        if params.demography == "regulated":
            th.series.append(TheorySeries("N", "Deterministic (expected) size", det["N"]))
        if params.demes > 1:
            th.series.append(TheorySeries("G_ST", "Deterministic (no drift)", det["G_ST"],
                                          note="Differentiation from initial differences, selection and "
                                               "migration only; drift adds differentiation."))

        timeline = param_timeline(params, generations, ivs)
        neutral = all(_is_neutral(q) for q in timeline)
        single_fixed = params.demes == 1 and params.demography == "fixed"
        if single_fixed and neutral:
            th.series.extend(cls._neutral_moments(params, generations, timeline, ivs))
        else:
            reasons = []
            if not single_fixed:
                reasons.append("several demes or regulated demography")
            if not neutral:
                reasons.append("selection is acting")
            th.unavailable.append("Exact drift expectation of Hₑ and Var(p) needs one deme, fixed demography "
                                  "and neutrality (not met: " + ", ".join(reasons) + ").")
        cls._analytic_values(params, generations, ivs, timeline, th, neutral, single_fixed)
        return th

    @classmethod
    def _neutral_moments(cls, params: WFLocusParams, G: int, timeline: list[WFLocusParams],
                         ivs: list) -> list[TheorySeries]:
        """Exact E[p], Var(p) and E[Hₑ] for neutral Wright–Fisher sampling with mutation and F."""
        p0 = _initial_freqs(cls, params)
        n_ivs: dict[int, int] = {}
        for g, name, value in ivs:
            if name == "N":
                n_ivs[g] = int(value)
        if params.founders:
            kf = (1 + params.F_init) / (2 * params.founders)
            S = np.outer(p0, p0) * (1 - kf) + kf * np.diag(p0)
        else:
            S = np.outer(p0, p0)
        mean = p0.copy()
        sched = {c.generation: c.N for c in params.size_schedule}
        Nt = params.N
        means, Ss = [mean], [S]
        for t in range(G):
            q = timeline[t]
            U = cls(q, None, deterministic=True).U
            if t in n_ivs:      # same order as the model: intervention at t, then schedule for t+1
                Nt = n_ivs[t]
            if t + 1 in sched:
                Nt = sched[t + 1]
            kk = (1 + q.F_mating) / (2 * Nt)
            mu = mean @ U
            S = (U.T @ S @ U) * (1 - kk) + kk * np.diag(mu)
            mean = mu
            means.append(mean)
            Ss.append(S)
        means = np.array(means)
        Ss = np.array(Ss)
        H = 1 - np.trace(Ss, axis1=1, axis2=2)
        var = np.clip(np.diagonal(Ss, axis1=1, axis2=2) - means ** 2, 0, None)
        note = "Exact expectation over replicates for neutral Wright–Fisher sampling (includes mutation and F)."
        return [
            TheorySeries("H_exp", "Expected under drift (exact)", H[:, None], kind="expectation", note=note),
            TheorySeries("p", "Expected across replicates (exact)", means[:, None, :], kind="expectation", note=note),
            TheorySeries("p", "Across-replicate variance (exact)", var[:, None, :], kind="variance", note=note),
        ]

    @classmethod
    def _analytic_values(cls, params, G, ivs, timeline, th: Theory, neutral: bool, single_fixed: bool) -> None:
        N = params.N
        p_init = _initial_freqs(cls, params)
        p = float(p_init[0])
        no_mut = all(q.u == 0 and q.v == 0 for q in timeline)
        changes_N = bool(params.size_schedule) or any(name == "N" for _, name, _ in ivs)
        if single_fixed and params.demography == "fixed":
            sizes = [params.N]
            sched = {c.generation: c.N for c in params.size_schedule}
            cur = params.N
            for t in range(1, G + 1):
                cur = sched.get(t, cur)
                sizes.append(cur)
            hm = len(sizes[1:]) / sum(1 / x for x in sizes[1:])
            th.values.append(TheoryValue(
                "Ne_harmonic", "Effective size (harmonic mean of N over the run)", hm,
                formula="N_e = t / Σ_τ (1/N_τ)", unit="individuals",
                assumptions="Ideal Wright–Fisher population with random mating; variance effective size.",
                reference="Wright S (1938) Science 87:430–431; Crow & Kimura (1970)", approximate=False))
            if neutral and params.F_mating == 0 and all(q.F_mating == 0 for q in timeline):
                H0 = 1 - float((p_init ** 2).sum())
                prod = np.prod([1 - 1 / (2 * x) for x in sizes[1:]])
                if no_mut:
                    th.values.append(TheoryValue(
                        "H_final", f"Expected Hₑ at generation {G}", H0 * prod,
                        formula="E[H_t] = H_0 Π (1 − 1/(2N_τ))",
                        assumptions="Neutral, no mutation, random mating, one deme.",
                        reference="Wright (1931); Nei, Maruyama & Chakraborty (1975)"))
        if params.founders and params.F_init == 0:
            x = np.asarray(params.p0, dtype=float)
            n2 = 2 * params.founders
            th.values.append(TheoryValue(
                "founder_alleles", "Expected number of alleles carried by the founders",
                float(np.sum(1 - (1 - x) ** n2)), unit="alleles",
                formula="Σ_i [1 − (1 − p_i)^{2n}]",
                assumptions="Founders are a random sample of n individuals from a large source population "
                            "in Hardy–Weinberg proportions.", reference="Nei, Maruyama & Chakraborty (1975)"))
            th.values.append(TheoryValue(
                "founder_H", "Expected heterozygosity of the founders", (1 - float((x ** 2).sum())) * (1 - 1 / n2),
                formula="E[H] = H_source (1 − 1/(2n))", assumptions="As above.",
                reference="Nei, Maruyama & Chakraborty (1975)"))
        if single_fixed and neutral and no_mut:
            th.values.append(TheoryValue(
                "fix_prob_A1", "Probability that A1 is eventually fixed", p,
                formula="u(p₀) = p₀ (neutral allele frequency is a martingale)",
                assumptions="Neutral, no mutation, one deme. Exact for any population size history.",
                reference="Kimura (1962)"))
            if not changes_N and params.F_mating == 0 and 0 < p < 1:
                th.values.append(TheoryValue(
                    "t_fix", "Mean time to fixation of A1, given fixation", -4 * N * (1 - p) * math.log(1 - p) / p,
                    formula="t̄₁(p) = −4N (1−p) ln(1−p) / p", unit="generations", approximate=True,
                    assumptions="Neutral, constant N, diffusion approximation.",
                    reference="Kimura & Ohta (1969)"))
                th.values.append(TheoryValue(
                    "t_loss", "Mean time to loss of A1, given loss", -4 * N * p * math.log(p) / (1 - p),
                    formula="t̄₀(p) = −4N p ln p / (1−p)", unit="generations", approximate=True,
                    assumptions="Neutral, constant N, diffusion approximation.",
                    reference="Kimura & Ohta (1969)"))
        simple_sel = (params.alleles == 2 and params.fitness_matrix is None and params.fd_strength == 0
                      and not any(name in ("s", "h", "fd_strength") for _, name, _ in ivs))
        if single_fixed and simple_sel and no_mut and not changes_N and params.F_mating == 0 \
                and params.s != 0 and 0 < p < 1:
            u = kimura_fixation(p, N, params.s, params.h)
            th.values.append(TheoryValue(
                "fix_prob_A1_sel", "Probability that A1 is eventually fixed (with selection)", u,
                formula="u(p) = ∫₀ᵖ G / ∫₀¹ G,  G(x) = exp(−2Ns[2hx + (1−2h)x²])", approximate=True,
                assumptions="Diffusion approximation; constant N, random mating, weak selection, no mutation.",
                reference="Kimura (1962)"))
        if params.demes == 1 and params.alleles == 2 and params.fitness_matrix is None and params.fd_strength == 0 \
                and not ivs:
            eq = None
            if params.u > 0 or params.v > 0 or (params.s != 0 and (params.h > 1 or params.h < 0)):
                eq = deterministic_equilibrium(params)
            if eq is not None:
                th.values.append(TheoryValue(
                    "p_eq", "Deterministic equilibrium frequency of A1", eq,
                    formula="fixed point of the selection–mutation recursion (iterated to convergence)",
                    assumptions="Infinite population; one deme; parameters constant.",
                    reference="Haldane (1927)"))
            s, h, v, u = params.s, params.h, params.v, params.u
            if s < 0 and v > 0 and u == 0:
                if h == 0:
                    th.values.append(TheoryValue(
                        "p_mut_sel", "Mutation–selection balance (recessive A1)", math.sqrt(v / -s),
                        formula="q̂ ≈ √(v/|s|)", approximate=True,
                        assumptions="A1 deleterious and fully recessive, v ≪ |s|.", reference="Haldane (1927)"))
                elif h > 0:
                    th.values.append(TheoryValue(
                        "p_mut_sel", "Mutation–selection balance (partially dominant A1)", v / (h * -s),
                        formula="q̂ ≈ v/(h|s|)", approximate=True,
                        assumptions="A1 deleterious with h > 0 not too small, v ≪ h|s|.", reference="Haldane (1927)"))
            w11, w12 = 1 + s, 1 + h * s
            if s != 0 and (h > 1 or h < 0) and (2 * w12 - w11 - 1) != 0:
                ph = (w12 - 1) / (2 * w12 - w11 - 1)
                if 0 < ph < 1:
                    kind = "stable (heterozygote advantage)" if h > 1 else "unstable (heterozygote disadvantage)"
                    th.values.append(TheoryValue(
                        "p_poly", f"Polymorphic equilibrium, {kind}", ph,
                        formula="p̂ = (w₁₂ − w₂₂)/(2w₁₂ − w₁₁ − w₂₂)",
                        assumptions="Infinite population, no mutation.", reference="Fisher (1922); Haldane (1927)"))
        if params.demes > 1 and params.migration_model == "island" and params.demography == "fixed" \
                and neutral and params.m > 0:
            th.values.append(TheoryValue(
                "Fst_island", "Equilibrium F_ST (island model)", 1 / (1 + 4 * N * params.m),
                formula="F_ST ≈ 1/(1 + 4Nm)", approximate=True,
                assumptions="Neutral, many demes, small m, no mutation; equilibrium reached after "
                            "≈ 1/(2m) + 2N generations.",
                reference="Wright (1931, 1951)"))
        if params.alleles > 2 and neutral and single_fixed and params.u > 0 and not ivs:
            theta = 4 * N * params.u
            k = params.alleles
            th.values.append(TheoryValue(
                "H_mut_drift", "Equilibrium heterozygosity (mutation–drift)", theta / (1 + theta * k / (k - 1)),
                formula="H ≈ θ/(1 + θk/(k−1)),  θ = 4Nu", approximate=True,
                assumptions="Neutral k-allele model, constant N, random mating.", reference="Kimura & Crow (1964)"))
        elif params.alleles == 2 and neutral and single_fixed and params.u > 0 and params.u == params.v and not ivs:
            theta = 4 * N * params.u
            th.values.append(TheoryValue(
                "H_mut_drift", "Equilibrium heterozygosity (mutation–drift)", theta / (1 + 2 * theta),
                formula="E[H] = 4Nu/(1 + 8Nu)  (stationary Beta(4Nu, 4Nu))", approximate=True,
                assumptions="Neutral, symmetric mutation u = v, constant N, diffusion approximation.",
                reference="Wright (1931); Kimura & Crow (1964)"))


def _initial_freqs(cls, params: WFLocusParams) -> np.ndarray:
    """Allele frequencies of generation 0 (deme 1): realised counts, or p0 for a founder sample."""
    if params.founders:
        return np.asarray(params.p0, dtype=float)
    p0 = params.p0_demes[0] if params.p0_demes is not None else params.p0
    m = cls(params.model_copy(update={"p0_demes": None, "p0": p0, "demes": 1}), None)
    return m._freqs(m.counts)[0, 0]


def _is_neutral(q: WFLocusParams) -> bool:
    if q.fd_strength != 0:
        return False
    if q.fitness_matrix is not None:
        w = np.asarray(q.fitness_matrix)
        return bool(np.all(w == w.flat[0]))
    return q.s == 0


def kimura_fixation(p: float, N: float, s: float, h: float) -> float:
    """Kimura's diffusion fixation probability for diploid selection with dominance."""
    def g(x):
        return -2 * N * s * (2 * h * x + (1 - 2 * h) * x * x)
    xs = np.linspace(0, 1, 2001)
    gmax = float(np.max(g(xs)))
    f = lambda x: math.exp(g(x) - gmax)  # noqa: E731
    num = integrate.quad(f, 0, p, limit=500)[0]
    den = num + integrate.quad(f, p, 1, limit=500)[0]
    return num / den


def deterministic_equilibrium(params: WFLocusParams, max_iter: int = 200_000, tol: float = 1e-13) -> float | None:
    s, h, u, v, F = params.s, params.h, params.u, params.v, params.F_mating
    p = float(params.p0[0])
    w11, w12 = 1 + s, 1 + h * s
    for _ in range(max_iter):
        q = 1 - p
        P11, P12, P22 = p * p * (1 - F) + p * F, 2 * p * q * (1 - F), q * q * (1 - F) + q * F
        wb = P11 * w11 + P12 * w12 + P22
        if wb <= 0:
            return None
        ps = (P11 * w11 + 0.5 * P12 * w12) / wb
        pn = ps * (1 - u) + (1 - ps) * v
        if abs(pn - p) < tol:
            return pn
        p = pn
    return None

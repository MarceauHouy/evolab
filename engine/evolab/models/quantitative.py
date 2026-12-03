"""Polygenic quantitative trait in an individual-based diploid population."""

from __future__ import annotations

import math
from typing import Any, Literal

import numpy as np
from scipy import stats

from ..core.model import Model, Observable, P, ParamsBase, Theory, TheorySeries, TheoryValue
from ..core.registry import register
from ._common import interventions_by_generation, param_timeline


class QuantParams(ParamsBase):
    # Population
    N: int = P(500, title="Population size", symbol="N", unit="individuals", ge=2, le=20000,
               group="Population", help="Fixed demography: N individuals every generation. "
                                        "Regulated: initial size.")
    demography: Literal["fixed", "regulated"] = P(
        "fixed", title="Demography", group="Population",
        help="'fixed': constant N (selection changes who reproduces, not how many). 'regulated': the "
             "number of offspring depends on absolute fitness and density (Beverton–Holt); poorly adapted "
             "populations decline and may go extinct.")
    R0: float = P(2.0, title="Growth factor at low density", symbol="R₀", gt=0, le=100, live=True,
                  group="Population", help="Offspring per individual of absolute fitness 1 at low density.")
    K: int = P(1000, title="Carrying capacity", symbol="K", ge=1, le=20000, live=True, group="Population")
    # Genetics
    loci: int = P(50, title="Number of loci", symbol="L", ge=1, le=500, group="Genetics",
                  help="Additive, unlinked (freely recombining) biallelic loci of equal effect.")
    p0: float = P(0.5, title="Initial frequency of + alleles", symbol="p₀", gt=0, lt=1, group="Genetics")
    VG0: float = P(1.0, title="Initial additive genetic variance", symbol="V_A(0)", gt=0, le=1e4,
                   group="Genetics", help="Sets the allelic effect α = √(V_A / (2Lp₀(1−p₀))).")
    VE: float = P(1.0, title="Environmental variance", symbol="V_E", ge=0, le=1e4, live=True,
                  group="Genetics", help="Variance of the non-heritable, normally distributed deviation.")
    mean0: float = P(0.0, title="Initial mean phenotype", symbol="z̄₀", ge=-1e4, le=1e4, group="Genetics")
    mu: float = P(0.0, title="Mutation rate", symbol="μ", unit="per allele per generation", ge=0, le=0.1,
                  live=True, group="Genetics", help="Symmetric: + → − and − → + at the same rate.")
    # Selection
    selection: Literal["none", "truncation", "directional", "stabilizing", "disruptive"] = P(
        "none", title="Selection regime", live=True, group="Selection",
        help="Truncation: only the top (or bottom) fraction reproduces. Directional: W = exp(β(z − θ)). "
             "Stabilizing: W = exp(−(z−θ)²/(2ω²)). Disruptive: W = 1 − c·exp(−(z−θ)²/(2ω²)).")
    truncation_fraction: float = P(0.2, title="Proportion selected", gt=0, le=1, live=True, group="Selection")
    truncation_direction: Literal["upper", "lower"] = P("upper", title="Truncation direction", live=True,
                                                        group="Selection")
    beta: float = P(0.2, title="Directional selection strength", symbol="β", ge=-10, le=10, live=True,
                    group="Selection", help="For W = exp(βz), β equals the selection gradient.")
    theta: float = P(0.0, title="Optimum / reference phenotype", symbol="θ", ge=-1e4, le=1e4, live=True,
                     group="Environment")
    theta_rate: float = P(0.0, title="Rate of change of the optimum", unit="per generation", ge=-100, le=100,
                          live=True, group="Environment", help="θ increases by this amount every generation "
                                                               "(moving optimum, environmental change).")
    omega: float = P(3.0, title="Width of the fitness function", symbol="ω", gt=0, le=1e4, live=True,
                     group="Selection", help="Larger ω = weaker stabilizing or disruptive selection.")
    disruptive_c: float = P(0.5, title="Depth of the fitness valley", symbol="c", gt=0, le=1, live=True,
                            group="Selection")


@register
class QuantitativeTraitModel(Model):
    id = "quantitative"
    version = "1.0.0"
    name = "Quantitative trait: polygenic individual-based model"
    category = "Quantitative genetics"
    summary = ("A continuous trait determined by many additive loci plus environmental noise. "
               "Truncation, directional, stabilizing and disruptive selection; moving optimum; "
               "breeder's equation versus the true response; extinction under environmental change.")
    Params = QuantParams
    individual_based = True
    default_plots = ["z_mean", "V_A", "N"]
    observables = [
        Observable("z_mean", "Mean phenotype", category="Phenotype", symbol="z̄"),
        Observable("V_P", "Phenotypic variance", category="Variance", symbol="V_P"),
        Observable("V_A", "Additive genetic variance", category="Variance", symbol="V_A",
                   description="Variance of breeding values (exact: the genotypic values are additive)."),
        Observable("V_E", "Environmental variance (realised)", category="Variance", symbol="V_E"),
        Observable("h2", "Heritability", category="Variance", symbol="h²", description="V_A / V_P."),
        Observable("S", "Selection differential", category="Selection", symbol="S",
                   description="Fitness-weighted mean phenotype minus mean phenotype = cov(w, z)/w̄ "
                               "(Robertson–Price)."),
        Observable("R_pred", "Breeder's equation prediction h²S", category="Selection", symbol="h²S",
                   description="Predicted change of mean phenotype from this generation to the next."),
        Observable("R_price", "Expected response cov(w, A)/w̄", category="Selection",
                   description="Selection differential on breeding values: the exact expected response "
                               "for additive, unbiased inheritance (not observable in real populations)."),
        Observable("beta", "Linear selection gradient", category="Selection", symbol="β", description="S / V_P."),
        Observable("gamma", "Quadratic selection gradient", category="Selection", symbol="γ",
                   description="cov(w, (z − z̄)²)/(w̄ V_P²) (Lande & Arnold 1983; assumes normal z). "
                               "Negative: stabilizing; positive: disruptive."),
        Observable("h2_po", "Offspring–midparent regression slope", category="Variance",
                   description="Slope of offspring phenotype on mid-parent phenotype for the offspring born "
                               "in this generation; an estimate of h² of the parents' generation."),
        Observable("W_mean", "Mean absolute fitness", category="Selection", symbol="W̄"),
        Observable("theta", "Optimum θ", category="Environment", symbol="θ"),
        Observable("p_mean", "Mean frequency of + alleles", category="Genetics"),
        Observable("fixed_loci", "Fixed loci", category="Genetics", unit="loci"),
        Observable("N", "Population size", unit="individuals", category="Demography", symbol="N"),
        Observable("phenotypes", "Phenotype distribution", kind="snapshot", category="Phenotype",
                   description="All phenotypes of the population at regular intervals."),
    ]
    assumptions = [
        "Discrete generations; hermaphrodite diploids; parents drawn independently with probability ∝ "
        "fitness (random mating, selfing with probability ≈ 1/N).",
        "Genotypic value = z̄₀ + α Σ_loci (number of + alleles − 2p₀): purely additive, no dominance or "
        "epistasis; loci are unlinked (free recombination).",
        "Phenotype z = G + E with E ~ Normal(0, V_E), independent of genotype (no G×E, no maternal effects).",
        "Breeder's equation R = h²S assumes a linear regression of offspring on parental phenotype; the "
        "theoretical curve also assumes constant variances (no drift, no Bulmer effect, no allele "
        "frequency change) and a normal phenotype distribution.",
    ]
    equations = [
        {"label": "Phenotype", "text": "z = G + E,  V_P = V_A + V_E,  h² = V_A/V_P"},
        {"label": "Robertson–Price", "text": "S = cov(w, z)/w̄,   Δz̄ = cov(w, A)/w̄ (additive inheritance)"},
        {"label": "Breeder's equation", "text": "R = h² S"},
        {"label": "Truncation", "text": "S = i σ_P,  i = φ(x)/P,  x = Φ⁻¹(1 − P)"},
        {"label": "Gaussian optimum", "text": "Δz̄ = V_A (θ − z̄)/(ω² + V_P)"},
        {"label": "Gradients", "text": "β = S/V_P,   γ = cov(w, (z−z̄)²)/(w̄ V_P²)"},
        {"label": "Drift", "text": "E[V_A(t)] = V_A(0)(1 − 1/(2N))^t  (neutral, no mutation)"},
    ]
    references = [
        "Lush JL (1937) Animal Breeding Plans. Ames: Collegiate Press.",
        "Falconer DS, Mackay TFC (1996) Introduction to Quantitative Genetics, 4th ed. Harlow: Longman.",
        "Price GR (1970) Selection and covariance. Nature 227:520–521. doi:10.1038/227520a0",
        "Lande R (1976) Natural selection and random genetic drift in phenotypic evolution. Evolution 30:314–334. doi:10.1111/j.1558-5646.1976.tb00911.x",
        "Lande R, Arnold SJ (1983) The measurement of selection on correlated characters. Evolution 37:1210–1226. doi:10.1111/j.1558-5646.1983.tb00236.x",
        "Bulmer MG (1971) The effect of selection on genetic variability. Am Nat 105:201–211. doi:10.1086/282718",
        "Gomulkiewicz R, Holt RD (1995) When does evolution by natural selection prevent extinction? Evolution 49:201–207. doi:10.1111/j.1558-5646.1995.tb05971.x",
    ]

    def __init__(self, params: QuantParams, rngs, deterministic: bool = False):
        if deterministic:
            raise NotImplementedError("Individual-based model; theory is analytical")
        super().__init__(params, rngs, deterministic)
        q = params
        self.alpha = math.sqrt(q.VG0 / (2 * q.loci * q.p0 * (1 - q.p0)))
        self.theta = q.theta
        self.X: list[np.ndarray] = []   # (n, L) int8: number of + alleles at each locus
        self.E: list[np.ndarray] = []
        self.h2_po = np.full(self.R, np.nan)
        for g in self.rngs:
            self.X.append(g.binomial(2, q.p0, size=(q.N, q.loci)).astype(np.int8))
            self.E.append(g.normal(0.0, math.sqrt(q.VE), q.N))
        self._cache: list[dict | None] = [None] * self.R

    def on_param_change(self, name: str) -> None:
        if name == "theta":
            self.theta = self.params.theta
        self._cache = [None] * self.R

    def _G(self, X: np.ndarray) -> np.ndarray:
        q = self.params
        return q.mean0 + self.alpha * (X.sum(1, dtype=np.int64) - 2 * q.loci * q.p0)

    def _fitness(self, z: np.ndarray, g: np.random.Generator | None) -> np.ndarray:
        q = self.params
        if q.selection == "none" or len(z) == 0:
            return np.ones(len(z))
        if q.selection == "truncation":
            k = max(1, int(round(q.truncation_fraction * len(z))))
            order = np.argsort(-z if q.truncation_direction == "upper" else z, kind="stable")
            w = np.zeros(len(z))
            w[order[:k]] = 1.0
            return w
        d = z - self.theta
        if q.selection == "directional":
            return np.exp(np.clip(q.beta * d, -700, 700))
        g2 = np.exp(-d * d / (2 * q.omega ** 2))
        return g2 if q.selection == "stabilizing" else 1 - q.disruptive_c * g2

    def _state(self, r: int) -> dict:
        if self._cache[r] is None:
            G = self._G(self.X[r])
            z = G + self.E[r]
            self._cache[r] = {"G": G, "z": z, "w": self._fitness(z, None)}
        return self._cache[r]

    def observe(self) -> dict[str, Any]:
        keys = ("z_mean", "V_P", "V_A", "V_E", "h2", "S", "R_pred", "R_price", "beta", "gamma", "W_mean",
                "p_mean", "fixed_loci", "N")
        out = {k: np.full(self.R, np.nan) for k in keys}
        for r in range(self.R):
            n = len(self.E[r])
            out["N"][r] = n
            if n == 0:
                continue
            st = self._state(r)
            G, z, w = st["G"], st["z"], st["w"]
            freqs = self.X[r].sum(0, dtype=np.int64) / (2 * n)
            out["p_mean"][r] = freqs.mean()
            out["fixed_loci"][r] = int(np.sum((freqs == 0) | (freqs == 1)))
            zm = z.mean()
            VP, VA, VE = z.var(), G.var(), self.E[r].var()
            out["z_mean"][r], out["V_P"][r], out["V_A"][r], out["V_E"][r] = zm, VP, VA, VE
            out["W_mean"][r] = w.mean()
            if VP > 0:
                out["h2"][r] = VA / VP
            if w.sum() > 0:
                wr = w / w.mean()
                S = np.mean(wr * z) - zm
                out["S"][r] = S
                out["R_price"][r] = np.mean(wr * G) - G.mean()
                if VP > 0:
                    out["R_pred"][r] = VA / VP * S
                    out["beta"][r] = S / VP
                    out["gamma"][r] = (np.mean(wr * (z - zm) ** 2) - VP) / VP ** 2
        out["h2_po"] = self.h2_po.copy()
        out["theta"] = np.full(self.R, self.theta)
        return out

    def snapshot(self) -> dict[str, list[np.ndarray]]:
        return {"phenotypes": [self._state(r)["z"] if len(self.E[r]) else np.zeros(0) for r in range(self.R)]}

    def step(self) -> list[dict[str, Any]]:
        q = self.params
        events = []
        for r, g in enumerate(self.rngs):
            n = len(self.E[r])
            if n == 0:
                continue
            st = self._state(r)
            z, w = st["z"], st["w"]
            W = w.sum()
            if q.demography == "fixed":
                n_off = q.N if W > 0 else 0
            else:
                n_off = int(g.poisson(q.R0 * W / (1 + n * (q.R0 - 1) / q.K))) if W > 0 else 0
            if n_off == 0:
                self.X[r] = self.X[r][:0]
                self.E[r] = self.E[r][:0]
                self.h2_po[r] = np.nan
                self.extinct[r] = True
                events.append({"type": "extinction", "replicate": r, "text": "Population extinct"})
                self._cache[r] = None
                continue
            prob = w / W
            mothers = g.choice(n, size=n_off, p=prob)
            fathers = g.choice(n, size=n_off, p=prob)
            L = q.loci
            X = self.X[r]
            # Mendelian transmission: a parent with x + alleles at a locus transmits + with probability x/2.
            Xn = ((g.random((n_off, L)) < X[mothers] * 0.5).astype(np.int8)
                  + (g.random((n_off, L)) < X[fathers] * 0.5).astype(np.int8))
            if q.mu > 0:  # each allele copy flips independently with probability μ
                Xn = (Xn - g.binomial(Xn, q.mu) + g.binomial(2 - Xn, q.mu)).astype(np.int8)
            En = g.normal(0.0, math.sqrt(q.VE), n_off)
            zn = self._G(Xn) + En
            mid = (z[mothers] + z[fathers]) / 2
            vm = mid.var()
            self.h2_po[r] = np.cov(mid, zn, bias=True)[0, 1] / vm if n_off > 2 and vm > 0 else np.nan
            self.X[r], self.E[r] = Xn, En
            self._cache[r] = None
        self.theta += q.theta_rate
        self._cache = [None] * self.R  # fitness depends on θ
        return events

    def inspect(self, replicate: int, limit: int = 200) -> dict[str, Any]:
        n = len(self.E[replicate])
        if n == 0:
            return {"columns": [], "rows": [], "note": "Population extinct."}
        st = self._state(replicate)
        plus = self.X[replicate].sum(1)
        rows = [[i + 1, int(plus[i]), float(st["G"][i]), float(self.E[replicate][i]), float(st["z"][i]),
                 float(st["w"][i])] for i in range(min(n, limit))]
        return {"columns": ["Individual", "+ alleles", "Breeding value A", "Environmental E", "Phenotype z",
                            "Absolute fitness W"], "rows": rows,
                "note": f"Showing {len(rows)} of {n} individuals (of {2 * self.params.loci} allele copies each)."}

    # ----- theory --------------------------------------------------------------------
    @classmethod
    def theory(cls, params: QuantParams, generations: int, interventions=None) -> Theory:
        """Infinitesimal-model projection with constant variances (Lande 1976)."""
        th = Theory()
        by_gen = interventions_by_generation(interventions)
        q = params
        VA, VE = q.VG0, q.VE
        z, theta, N = q.mean0, q.theta, float(q.N)
        zs, ns, ths, Ws = [z], [N], [theta], []
        for t in range(generations):
            if t in by_gen:
                q = type(q).model_validate({**q.model_dump(), **dict(by_gen[t])})
                if any(name == "theta" for name, _ in by_gen[t]):
                    theta = q.theta
                VE = q.VE
            VP = VA + VE
            S, W = _expected_selection(q, z, theta, VP)
            Ws.append(W)
            if q.demography == "regulated":
                N = q.R0 * W * N / (1 + N * (q.R0 - 1) / q.K) if N > 0 else 0.0
            z = z + (VA / VP) * S if VP > 0 else z
            theta += q.theta_rate
            zs.append(z)
            ns.append(N)
            ths.append(theta)
        note = ("Infinitesimal model: constant V_A, normal phenotypes, infinite population. Ignores drift, "
                "the Bulmer effect and allele-frequency change, which reduce V_A in the simulation.")
        th.series.append(TheorySeries("z_mean", "Breeder's equation projection", np.array(zs), exact=False, note=note))
        th.series.append(TheorySeries("theta", "Optimum", np.array(ths)))
        if params.demography == "regulated":
            th.series.append(TheorySeries("N", "Deterministic projection", np.array(ns), exact=False, note=note))
        timeline = param_timeline(params, generations, interventions)
        if params.demography == "fixed" and all(x.mu == 0 for x in timeline):
            t = np.arange(generations + 1)
            neutral = all(x.selection == "none" for x in timeline)
            th.series.append(TheorySeries(
                "V_A", "Expected loss to drift V_A(0)(1 − 1/(2N))^t", params.VG0 * (1 - 1 / (2 * params.N)) ** t,
                kind="expectation", exact=False,
                note="Exact for neutral additive loci in linkage equilibrium; under selection V_A falls faster "
                     "(Bulmer effect, allele-frequency change)." if neutral else
                     "Drift alone; selection also changes V_A (not included)."))
        VP0 = params.VG0 + params.VE
        th.values.append(TheoryValue("h2_0", "Initial heritability", params.VG0 / VP0, formula="h² = V_A/(V_A + V_E)"))
        th.values.append(TheoryValue("alpha", "Allelic effect", math.sqrt(params.VG0 / (2 * params.loci * params.p0 * (1 - params.p0))),
                                     formula="α = √(V_A/(2Lp₀(1−p₀)))"))
        th.values.append(TheoryValue(
            "z_max", "Maximum possible mean phenotype (all + alleles fixed)",
            params.mean0 + math.sqrt(params.VG0 / (2 * params.loci * params.p0 * (1 - params.p0))) * 2 * params.loci * (1 - params.p0),
            formula="z̄₀ + 2Lα(1 − p₀)", assumptions="Selection limit set by the standing variation (no mutation)."))
        if params.selection == "truncation":
            P_ = params.truncation_fraction
            i = stats.norm.pdf(stats.norm.ppf(1 - P_)) / P_ if P_ < 1 else 0.0
            th.values.append(TheoryValue(
                "intensity", "Selection intensity", i, formula="i = φ(x)/P, x = Φ⁻¹(1 − P)",
                assumptions="Normally distributed phenotype, large population.", reference="Falconer & Mackay (1996)"))
            th.values.append(TheoryValue(
                "R_gen0", "Predicted response in the first generation", params.VG0 / VP0 * i * math.sqrt(VP0)
                * (1 if params.truncation_direction == "upper" else -1),
                formula="R = h² i σ_P", reference="Lush (1937)"))
        if params.selection == "directional":
            th.values.append(TheoryValue("R_gen0", "Predicted response per generation", params.VG0 * params.beta,
                                         formula="R = V_A β  (W = exp(βz), normal z)", reference="Lande (1976)"))
        if params.demography == "regulated" and params.selection == "stabilizing":
            VP = VP0
            k_crit = None
            r_max = math.log(params.R0) + 0.5 * math.log(params.omega ** 2 / (params.omega ** 2 + VP))
            if r_max > 0:
                k_crit = math.sqrt(2 * r_max) * params.VG0 / math.sqrt(params.omega ** 2 + VP)
            th.values.append(TheoryValue(
                "k_crit", "Critical rate of change of the optimum", k_crit if k_crit is not None else 0.0,
                unit="trait units per generation", approximate=True,
                formula="k_c = V_A √(2 r̄_max/(ω² + V_P)),  r̄_max = ln R₀ + ½ ln(ω²/(ω² + V_P))",
                assumptions="Infinitesimal model with constant V_A, Gaussian fitness, density effects ignored "
                            "near carrying capacity; faster change leads to extinction in the long run.",
                reference="Lynch M, Lande R (1993) in Biotic Interactions and Global Change; Bürger R, Lynch M (1995) Evolution 49:151–163"))
        return th


def _expected_selection(q: QuantParams, z: float, theta: float, VP: float) -> tuple[float, float]:
    """Selection differential and mean absolute fitness for a normal phenotype N(z, VP)."""
    if q.selection == "none" or VP <= 0:
        return 0.0, 1.0
    sd = math.sqrt(VP)
    if q.selection == "truncation":
        P_ = q.truncation_fraction
        i = stats.norm.pdf(stats.norm.ppf(1 - P_)) / P_ if P_ < 1 else 0.0
        return (i * sd if q.truncation_direction == "upper" else -i * sd), P_
    d = z - theta
    if q.selection == "directional":
        return q.beta * VP, math.exp(q.beta * d + 0.5 * q.beta ** 2 * VP)
    w2 = q.omega ** 2
    g = math.sqrt(w2 / (w2 + VP)) * math.exp(-d * d / (2 * (w2 + VP)))
    if q.selection == "stabilizing":
        return -VP * d / (w2 + VP), g
    W = 1 - q.disruptive_c * g
    return q.disruptive_c * g * VP * d / ((w2 + VP) * W), W

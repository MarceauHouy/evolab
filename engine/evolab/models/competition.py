"""Two competing populations: stochastic Leslie–Gower model."""

from __future__ import annotations

from typing import Any

import numpy as np

from ..core.model import Model, Observable, P, ParamsBase, Theory, TheorySeries, TheoryValue
from ..core.registry import register


class CompetitionParams(ParamsBase):
    N1_0: int = P(20, title="Initial size of population 1", unit="individuals", ge=0, le=1_000_000,
                  group="Initial state")
    N2_0: int = P(20, title="Initial size of population 2", unit="individuals", ge=0, le=1_000_000,
                  group="Initial state")
    lambda1: float = P(2.0, title="Growth factor of population 1", symbol="λ₁", gt=0, le=100, live=True,
                       group="Population 1", help="Offspring per individual in the absence of competition.")
    lambda2: float = P(2.0, title="Growth factor of population 2", symbol="λ₂", gt=0, le=100, live=True,
                       group="Population 2")
    a11: float = P(0.002, title="Competition within population 1", symbol="α₁₁", ge=0, le=10, live=True,
                   group="Population 1", help="Effect of one individual of population 1 on population 1.")
    a12: float = P(0.001, title="Effect of population 2 on population 1", symbol="α₁₂", ge=0, le=10,
                   live=True, group="Population 1")
    a21: float = P(0.001, title="Effect of population 1 on population 2", symbol="α₂₁", ge=0, le=10,
                   live=True, group="Population 2")
    a22: float = P(0.002, title="Competition within population 2", symbol="α₂₂", ge=0, le=10, live=True,
                   group="Population 2")


@register
class CompetitionModel(Model):
    id = "competition"
    version = "1.0.0"
    name = "Two-population competition (Leslie–Gower)"
    category = "Ecology"
    summary = ("Two populations competing for shared resources, with demographic stochasticity. "
               "Coexistence, competitive exclusion and priority effects depending on intra- versus "
               "inter-population competition.")
    Params = CompetitionParams
    default_plots = ["N1", "N2", "freq1"]
    observables = [
        Observable("N1", "Size of population 1", unit="individuals", category="Demography", symbol="N₁"),
        Observable("N2", "Size of population 2", unit="individuals", category="Demography", symbol="N₂"),
        Observable("N_total", "Total size", unit="individuals", category="Demography"),
        Observable("freq1", "Relative frequency of population 1", category="Demography",
                   description="N₁/(N₁ + N₂)."),
        Observable("growth1", "Per-capita growth of population 1", category="Demography",
                   description="Expected offspring per individual N₁′/N₁ for the current densities."),
        Observable("growth2", "Per-capita growth of population 2", category="Demography"),
    ]
    assumptions = [
        "Discrete, non-overlapping generations; asexual reproduction; no evolution within populations.",
        "Expected offspring per individual of population i: λ_i/(1 + α_i1 N₁ + α_i2 N₂) (Leslie–Gower).",
        "Demographic stochasticity: offspring numbers are Poisson-distributed; extinction is possible.",
    ]
    equations = [
        {"label": "Dynamics", "text": "N_i′ ~ Poisson( λ_i N_i / (1 + α_i1 N₁ + α_i2 N₂) )"},
        {"label": "Single population", "text": "K_i = (λ_i − 1)/α_ii"},
        {"label": "Invasion", "text": "1 invades 2 at equilibrium iff λ₁ − 1 > α₁₂ K₂"},
    ]
    references = [
        "Leslie PH, Gower JC (1958) The properties of a stochastic model for two competing species. Biometrika 45:316–330. doi:10.1093/biomet/45.3-4.316",
        "Cushing JM, Levarge S, Chitnis N, Henson SM (2004) Some discrete competition models and the competitive exclusion principle. J Differ Equ Appl 10:1139–1151. doi:10.1080/10236190410001652739",
        "Gause GF (1934) The Struggle for Existence. Baltimore: Williams & Wilkins.",
    ]

    def __init__(self, params: CompetitionParams, rngs, deterministic: bool = False):
        super().__init__(params, rngs, deterministic)
        self.N = np.tile([float(params.N1_0), float(params.N2_0)], (self.R, 1))

    def _expected(self, N: np.ndarray) -> np.ndarray:
        q = self.params
        N1, N2 = N[..., 0], N[..., 1]
        g1 = q.lambda1 / (1 + q.a11 * N1 + q.a12 * N2)
        g2 = q.lambda2 / (1 + q.a21 * N1 + q.a22 * N2)
        return np.stack([g1, g2], -1)

    def observe(self) -> dict[str, Any]:
        N = self.N
        g = self._expected(N)
        tot = N.sum(-1)
        with np.errstate(invalid="ignore", divide="ignore"):
            f1 = np.where(tot > 0, N[:, 0] / tot, np.nan)
        return {"N1": N[:, 0].copy(), "N2": N[:, 1].copy(), "N_total": tot, "freq1": f1,
                "growth1": g[:, 0], "growth2": g[:, 1]}

    def step(self) -> list[dict[str, Any]]:
        lam = self.N * self._expected(self.N)
        if self.deterministic:
            self.N = lam
            return []
        events = []
        for r, g in enumerate(self.rngs):
            new = g.poisson(lam[r]).astype(float)
            for i in (0, 1):
                if self.N[r, i] > 0 and new[i] == 0:
                    events.append({"type": "extinction_population", "replicate": r, "population": i,
                                   "text": f"Population {i + 1} went extinct"})
            self.N[r] = new
            if new.sum() == 0 and not self.extinct[r]:
                self.extinct[r] = True
                events.append({"type": "extinction", "replicate": r, "text": "Both populations extinct"})
        return events

    def inspect(self, replicate: int, limit: int = 200) -> dict[str, Any]:
        N = self.N[replicate]
        g = self._expected(N)
        return {"columns": ["Population", "Individuals", "Expected offspring per individual"],
                "rows": [["1", int(N[0]), float(g[0])], ["2", int(N[1]), float(g[1])]],
                "note": "Individuals within a population are identical in this model."}

    @classmethod
    def theory(cls, params: CompetitionParams, generations: int, interventions=None) -> Theory:
        th = Theory()
        det = cls.run_deterministic(params, generations, interventions, ["N1", "N2", "N_total", "freq1"])
        for k in det:
            th.series.append(TheorySeries(k, "Deterministic Leslie–Gower", det[k]))
        q = params
        r1, r2 = q.lambda1 - 1, q.lambda2 - 1
        K1 = r1 / q.a11 if q.a11 > 0 and r1 > 0 else np.inf if r1 > 0 else 0.0
        K2 = r2 / q.a22 if q.a22 > 0 and r2 > 0 else np.inf if r2 > 0 else 0.0
        th.values.append(TheoryValue("K1", "Equilibrium of population 1 alone", K1, unit="individuals",
                                     formula="K₁ = (λ₁ − 1)/α₁₁"))
        th.values.append(TheoryValue("K2", "Equilibrium of population 2 alone", K2, unit="individuals",
                                     formula="K₂ = (λ₂ − 1)/α₂₂"))
        if np.isfinite(K1) and np.isfinite(K2) and K1 > 0 and K2 > 0:
            inv1 = q.lambda1 / (1 + q.a12 * K2)
            inv2 = q.lambda2 / (1 + q.a21 * K1)
            th.values.append(TheoryValue("invasion1", "Invasion growth factor of population 1 (2 at K₂)", inv1,
                                         formula="λ₁ / (1 + α₁₂K₂)", assumptions="> 1: population 1 can invade."))
            th.values.append(TheoryValue("invasion2", "Invasion growth factor of population 2 (1 at K₁)", inv2,
                                         formula="λ₂ / (1 + α₂₁K₁)", assumptions="> 1: population 2 can invade."))
            outcome = {(True, True): "stable coexistence", (True, False): "population 1 excludes population 2",
                       (False, True): "population 2 excludes population 1",
                       (False, False): "bistability: the initially more abundant population wins (priority effect)"}
            th.values.append(TheoryValue(
                "outcome", "Predicted outcome (deterministic)", outcome[(inv1 > 1, inv2 > 1)],
                formula="mutual invasibility criterion",
                assumptions="Deterministic model; with small populations demographic stochasticity can still "
                            "cause the extinction of a population predicted to persist.",
                reference="Cushing et al. (2004)"))
            det_ = q.a11 * q.a22 - q.a12 * q.a21
            if det_ != 0:
                n1 = (r1 * q.a22 - r2 * q.a12) / det_
                n2 = (r2 * q.a11 - r1 * q.a21) / det_
                if n1 > 0 and n2 > 0:
                    th.values.append(TheoryValue("N1_eq", "Interior equilibrium N₁*", n1, unit="individuals",
                                                 formula="solution of λ_i = 1 + α_i1 N₁ + α_i2 N₂"))
                    th.values.append(TheoryValue("N2_eq", "Interior equilibrium N₂*", n2, unit="individuals",
                                                 formula="solution of λ_i = 1 + α_i1 N₁ + α_i2 N₂"))
        return th

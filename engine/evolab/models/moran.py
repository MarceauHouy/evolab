"""Haploid two-allele population under the Moran process or Wright–Fisher sampling."""

from __future__ import annotations

import math
from typing import Any, Literal

import numpy as np
from pydantic import model_validator
from scipy.linalg import solve_banded

from ..core.model import Model, Observable, P, ParamsBase, Theory, TheorySeries, TheoryValue
from ..core.registry import register
from ._common import param_timeline


class MoranParams(ParamsBase):
    scheme: Literal["moran", "wright_fisher"] = P(
        "moran", title="Reproduction scheme", group="Population",
        help="Moran: overlapping generations, one birth and one death per event, N events per "
             "generation. Wright–Fisher: the whole population is replaced each generation.")
    N: int = P(100, title="Population size", symbol="N", unit="haploid individuals", ge=2, le=5000,
               group="Population")
    p0: float = P(0.5, title="Initial frequency of A", symbol="p₀", ge=0, le=1, group="Genetics",
                  help="Rounded to the nearest whole number of individuals.")
    r: float = P(1.0, title="Relative birth fitness of A", symbol="r", gt=0, le=10, live=True,
                 group="Selection", help="Probability of being chosen to reproduce is proportional "
                                         "to r for A and 1 for B.")
    d_A: float = P(1.0, title="Death weight of A", symbol="d_A", gt=0, le=10, live=True, group="Selection",
                   help="Moran scheme only: probability of being chosen to die is proportional to d_A "
                        "for A and d_B for B.")
    d_B: float = P(1.0, title="Death weight of B", symbol="d_B", gt=0, le=10, live=True, group="Selection",
                   help="Moran scheme only.")
    u: float = P(0.0, title="Mutation rate A → B", symbol="u", unit="per birth", ge=0, le=1, live=True,
                 group="Mutation")
    v: float = P(0.0, title="Mutation rate B → A", symbol="v", unit="per birth", ge=0, le=1, live=True,
                 group="Mutation")

    @model_validator(mode="after")
    def _check(self) -> "MoranParams":
        if self.u + self.v > 1:
            raise ValueError("u + v must not exceed 1")
        return self


@register
class MoranModel(Model):
    id = "moran"
    version = "1.0.0"
    name = "Moran and Wright–Fisher: haploid, two alleles"
    summary = ("Compares the Moran process (overlapping generations, birth–death events) with "
               "Wright–Fisher reproduction for a haploid population with alleles A and B.")
    Params = MoranParams
    default_plots = ["p", "H"]
    observables = [
        Observable("p", "Frequency of A", category="Population genetics", symbol="p"),
        Observable("H", "Heterozygosity 2p(1−p)", category="Diversity", symbol="H",
                   description="Probability that two individuals drawn with replacement differ."),
        Observable("n_A", "Number of A individuals", unit="individuals", category="Population genetics"),
        Observable("changes", "Allele-count changes", unit="events per generation", category="Dynamics",
                   description="Moran: number of birth–death events that changed the count of A "
                               "during the generation. Wright–Fisher: |Δn_A|."),
    ]
    assumptions = [
        "Haploid, asexual individuals; constant population size N.",
        "Moran: at each event one individual reproduces (probability ∝ r for A, 1 for B) and one "
        "individual dies (probability ∝ d_A, d_B), chosen independently among the N individuals present "
        "before the birth; the offspring replaces it. One generation = N events.",
        "Wright–Fisher: N offspring drawn from parents with probability ∝ r; death weights are not used.",
        "Mutation happens at birth.",
    ]
    equations = [
        {"label": "Moran transition", "text": "P(i→i+1) = a(i)·(1−δ(i)),  P(i→i−1) = (1−a(i))·δ(i)"},
        {"label": "", "text": "a(i) = b(i)(1−u) + (1−b(i))v,  b(i) = ri/(ri + N − i),  δ(i) = d_A i/(d_A i + d_B(N−i))"},
        {"label": "Moran fixation", "text": "u(i) = (1 − γ^i)/(1 − γ^N),  γ = d_A/(r·d_B)  (u = v = 0)"},
        {"label": "WF fixation", "text": "u(p) ≈ (1 − e^{−2Nsp})/(1 − e^{−2Ns}),  s = r − 1"},
        {"label": "Drift", "text": "Moran: E[H] × (1 − 2/N²) per event ≈ e^{−2t/N};  WF: E[H] × (1 − 1/N) per generation"},
    ]
    references = [
        "Moran PAP (1958) Random processes in genetics. Proc Camb Philos Soc 54:60–71. doi:10.1017/S0305004100033193",
        "Ewens WJ (2004) Mathematical Population Genetics I. Theoretical Introduction, 2nd ed. Springer.",
        "Kimura M (1962) On the probability of fixation of mutant genes in a population. Genetics 47:713–719.",
    ]

    def __init__(self, params: MoranParams, rngs, deterministic: bool = False):
        super().__init__(params, rngs, deterministic)
        self.n = np.full(self.R, float(round(params.p0 * params.N)))
        self.changes = np.zeros(self.R)
        self._last = self.n.copy()

    def observe(self) -> dict[str, Any]:
        p = self.n / self.params.N
        return {"p": p, "H": 2 * p * (1 - p), "n_A": self.n.copy(), "changes": self.changes.copy()}

    def _probs(self, i: np.ndarray | float):
        q = self.params
        N = q.N
        b = q.r * i / (q.r * i + (N - i))
        a = b * (1 - q.u) + (1 - b) * q.v
        dlt = q.d_A * i / (q.d_A * i + q.d_B * (N - i))
        return a * (1 - dlt), (1 - a) * dlt

    def step(self) -> list[dict[str, Any]]:
        q = self.params
        N = q.N
        if self.deterministic:
            if q.scheme == "moran":
                # Infinite-population limit: dx/dt = P₊(x) − P₋(x), t in generations (RK4, 20 substeps).
                def f(x):
                    up, down = self._probs(x * N)
                    return up - down
                x, h = float(self.n[0]) / N, 0.05
                for _ in range(20):
                    k1 = f(x); k2 = f(x + h * k1 / 2); k3 = f(x + h * k2 / 2); k4 = f(x + h * k3)
                    x = min(1.0, max(0.0, x + h * (k1 + 2 * k2 + 2 * k3 + k4) / 6))
                self.n[0] = x * N
            else:
                p = self.n[0] / N
                ps = q.r * p / (q.r * p + 1 - p)
                self.n[0] = N * (ps * (1 - q.u) + (1 - ps) * q.v)
            return []
        events = []
        absorbing = q.u == 0 and q.v == 0
        for r, g in enumerate(self.rngs):
            i = int(self.n[r])
            if q.scheme == "wright_fisher":
                p = i / N
                ps = q.r * p / (q.r * p + 1 - p)
                new = int(g.binomial(N, ps * (1 - q.u) + (1 - ps) * q.v))
                self.changes[r] = abs(new - i)
                i = new
            else:
                ch = 0
                if not (absorbing and i in (0, N)):
                    # Exact event-by-event simulation; probabilities depend only on the current count.
                    rN, dA, dB, uu, vv = q.r, q.d_A, q.d_B, q.u, q.v
                    for x in g.random(N).tolist():
                        b = rN * i / (rN * i + (N - i))
                        a = b * (1 - uu) + (1 - b) * vv
                        dl = dA * i / (dA * i + dB * (N - i))
                        up = a * (1 - dl)
                        if x < up:
                            i += 1
                            ch += 1
                        elif x < up + (1 - a) * dl:
                            i -= 1
                            ch += 1
                        if absorbing and (i == 0 or i == N):
                            break
                self.changes[r] = ch
            if self._last[r] > 0 and i == 0:
                events.append({"type": "loss", "replicate": r, "allele": 0, "text": "A lost"})
            elif self._last[r] < N and i == N:
                events.append({"type": "fixation", "replicate": r, "allele": 0, "text": "A fixed"})
            self.n[r] = i
            self._last[r] = i
        return events

    def inspect(self, replicate: int, limit: int = 200) -> dict[str, Any]:
        n = int(self.n[replicate])
        N = self.params.N
        return {"columns": ["Type", "Count", "Frequency"],
                "rows": [["A", n, n / N], ["B", N - n, (N - n) / N]],
                "note": "Individuals of the same type are identical in this model."}

    # ----- theory ------------------------------------------------------------------
    @classmethod
    def theory(cls, params: MoranParams, generations: int, interventions=None) -> Theory:
        th = Theory()
        ivs = interventions or []
        det = cls.run_deterministic(params, generations, ivs, ["p"])
        th.series.append(TheorySeries("p", "Deterministic (infinite population)", det["p"]))
        timeline = param_timeline(params, generations, ivs)
        neutral = all(q.r == 1 and (q.scheme == "wright_fisher" or q.d_A == q.d_B) for q in timeline)
        N = params.N
        x0 = round(params.p0 * N) / N
        if neutral:
            m1, m2 = x0, x0 * x0
            H = [2 * (m1 - m2)]
            for q in timeline:
                a, c = 1 - q.u - q.v, q.v
                if q.scheme == "wright_fisher":
                    # p_mut = c + a p; E[p'^2] = (1 − 1/N) E[p_mut²] + E[p_mut]/N
                    e1 = c + a * m1
                    e2 = c * c + 2 * a * c * m1 + a * a * m2
                    m1, m2 = e1, (1 - 1 / N) * e2 + e1 / N
                else:
                    # Per event with x = i/N: off_A = c + a x; E[Δx] = (off_A − x)/N,
                    # E[Δx²] = (off_A(1−x) + (1−off_A)x)/N², E[xΔx] = E[x off_A − x²]/N.
                    # The map (1, m1, m2) → (1, m1', m2') is affine; N events = its N-th power.
                    A = np.array([
                        [1, 0, 0],
                        [c / N, 1 + (a - 1) / N, 0],
                        [c / N ** 2, 2 * c / N + (a + 1 - 2 * c) / N ** 2, 1 + 2 * (a - 1) / N - 2 * a / N ** 2],
                    ])
                    _, m1, m2 = np.linalg.matrix_power(A, N) @ np.array([1.0, m1, m2])
                H.append(2 * (m1 - m2))
            th.series.append(TheorySeries("H", "Expected under drift (exact)", np.array(H), kind="expectation",
                                          note="Exact expectation over replicates under neutrality."))
        else:
            th.unavailable.append("Exact drift expectation of H requires neutrality (r = 1 and d_A = d_B).")
        no_mut = all(q.u == 0 and q.v == 0 for q in timeline)
        sel_const = not any(name in ("r", "d_A", "d_B") for _, name, _ in ivs)
        i0 = int(round(params.p0 * N))
        if no_mut and sel_const and 0 < i0 < N:
            if params.scheme == "moran":
                gamma = params.d_A / (params.r * params.d_B)
                u = i0 / N if gamma == 1 else (1 - gamma ** i0) / (1 - gamma ** N)
                th.values.append(TheoryValue(
                    "fix_prob_A", "Probability that A is eventually fixed", u,
                    formula="u(i) = (1 − γ^i)/(1 − γ^N),  γ = d_A/(r d_B)",
                    assumptions="Moran process, no mutation, constant parameters. Exact.",
                    reference="Moran (1958); Ewens (2004)"))
                th.values.append(TheoryValue(
                    "t_abs", "Expected time to fixation or loss", cls._absorption_time(params, i0) / N,
                    formula="solution of the birth–death first-passage equations", unit="generations",
                    assumptions="Moran process, no mutation. Exact (numerical solution).",
                    reference="Ewens (2004), §2.5"))
            else:
                s = params.r - 1
                p = i0 / N
                u = p if s == 0 else -math.expm1(-2 * N * s * p) / -math.expm1(-2 * N * s)
                th.values.append(TheoryValue(
                    "fix_prob_A", "Probability that A is eventually fixed", u,
                    formula="u(p) = (1 − e^{−2Nsp})/(1 − e^{−2Ns}),  s = r − 1" if s else "u(p) = p",
                    approximate=s != 0,
                    assumptions="Wright–Fisher haploid, no mutation; diffusion approximation when r ≠ 1.",
                    reference="Kimura (1962)"))
                if s == 0:
                    th.values.append(TheoryValue(
                        "t_abs", "Expected time to fixation or loss",
                        -2 * N * (p * math.log(p) + (1 - p) * math.log(1 - p)),
                        formula="t̄(p) = −2N [p ln p + (1−p) ln(1−p)]", unit="generations", approximate=True,
                        assumptions="Neutral haploid Wright–Fisher, diffusion approximation.",
                        reference="Kimura & Ohta (1969)"))
        th.values.append(TheoryValue(
            "Ne", "Effective population size (neutral)", N / 2 if params.scheme == "moran" else N,
            formula="N_e = N/2 (Moran) ; N_e = N (Wright–Fisher), haploid", unit="individuals",
            assumptions="Neutral; variance effective size per generation of N events.",
            reference="Moran (1958); Ewens (2004)"))
        return th

    @classmethod
    def _absorption_time(cls, params: MoranParams, i0: int) -> float:
        """Expected number of Moran events to absorption from i0 (tridiagonal system)."""
        N = params.N
        m = cls(params, None, deterministic=True)
        i = np.arange(1, N, dtype=float)
        up, down = m._probs(i)
        # (up+down) T_i − up T_{i+1} − down T_{i−1} = 1, T_0 = T_N = 0
        ab = np.zeros((3, N - 1))
        ab[0, 1:] = -up[:-1]
        ab[1] = up + down
        ab[2, :-1] = -down[1:]
        T = solve_banded((1, 1), ab, np.ones(N - 1))
        return float(T[i0 - 1])

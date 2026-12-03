"""Spatially structured population on a grid of demes (stepping-stone model)."""

from __future__ import annotations

import math
from typing import Any, Literal

import numpy as np
from pydantic import model_validator

from ..core.model import Model, Observable, P, ParamsBase, Theory, TheorySeries, TheoryValue
from ..core.registry import register

_N4 = [(-1, 0), (1, 0), (0, -1), (0, 1)]
_N8 = _N4 + [(-1, -1), (-1, 1), (1, -1), (1, 1)]


class SpatialParams(ParamsBase):
    width: int = P(30, title="Grid width", unit="cells", ge=1, le=128, group="Habitat")
    height: int = P(10, title="Grid height", unit="cells", ge=1, le=128, group="Habitat")
    K: int = P(50, title="Carrying capacity per cell", symbol="K", unit="individuals", ge=1, le=100000,
               live=True, group="Habitat")
    R0: float = P(2.0, title="Growth factor at low density", symbol="R₀", gt=0, le=100, live=True,
                  group="Population")
    m: float = P(0.2, title="Dispersal rate", symbol="m", ge=0, le=1, live=True, group="Dispersal",
                 help="Fraction of offspring that move to a neighbouring cell.")
    neighbourhood: Literal["4", "8"] = P("4", title="Neighbourhood", group="Dispersal",
                                         help="4: von Neumann (N, S, E, W). 8: Moore (with diagonals).")
    barrier: bool = P(False, title="Barrier", live=True, group="Habitat",
                      help="An unsuitable column in the middle of the grid. Migrants entering it die.")
    barrier_gap: int = P(0, title="Openings in the barrier", unit="cells", ge=0, le=64, live=True,
                         group="Habitat", help="Number of suitable cells left open in the middle of the barrier.")
    gradient: Literal["none", "linear", "step"] = P(
        "none", title="Selection gradient", live=True, group="Selection",
        help="Local selection coefficient s(x) on allele A1 along the x-axis: linear from −s_max (left) "
             "to +s_max (right), or a step from −s_max to +s_max at the centre.")
    s_max: float = P(0.0, title="Maximum selection coefficient", symbol="s_max", ge=0, le=1, live=True,
                     group="Selection", help="Fitness of A1A1 is 1+s(x), A1A2 1+h·s(x), A2A2 1.")
    h: float = P(0.5, title="Dominance coefficient", symbol="h", ge=0, le=1, live=True, group="Selection")
    initial_range: Literal["everywhere", "left_edge", "centre"] = P(
        "everywhere", title="Initially occupied cells", group="Initial state",
        help="'left_edge' and 'centre' start a range expansion from a few cells.")
    initial_pattern: Literal["uniform", "secondary_contact"] = P(
        "uniform", title="Initial allele frequencies", group="Initial state",
        help="'uniform': p₀ everywhere. 'secondary_contact': A1 fixed in the left half, A2 in the right half.")
    p0: float = P(0.5, title="Initial frequency of A1", symbol="p₀", ge=0, le=1, group="Initial state")
    u: float = P(0.0, title="Mutation rate A1 → A2", symbol="u", ge=0, le=0.5, live=True, group="Mutation")
    v: float = P(0.0, title="Mutation rate A2 → A1", symbol="v", ge=0, le=0.5, live=True, group="Mutation")

    @model_validator(mode="after")
    def _check(self) -> "SpatialParams":
        if self.width * self.height > 4096:
            raise ValueError("The grid may have at most 4096 cells")
        return self


@register
class SpatialModel(Model):
    id = "spatial"
    version = "1.0.0"
    name = "Spatial population on a grid (stepping-stone)"
    category = "Spatial evolution"
    summary = ("A landscape of demes with local density regulation, local selection along an "
               "environmental gradient, dispersal between neighbouring cells, barriers and range expansion.")
    Params = SpatialParams
    default_plots = ["cline", "N_total", "G_ST"]
    observables = [
        Observable("N_total", "Total population size", unit="individuals", category="Demography"),
        Observable("occupied", "Occupied cells", unit="cells", category="Demography"),
        Observable("front", "Range front (rightmost occupied column)", unit="cells", category="Demography"),
        Observable("p_mean", "Mean frequency of A1", category="Population genetics",
                   description="Weighted by gene copies over the whole landscape."),
        Observable("H_S", "Mean local heterozygosity", category="Diversity",
                   description="Mean of 2p(1−p) over occupied cells weighted by population size."),
        Observable("G_ST", "Differentiation G_ST", category="Population structure",
                   description="(H_T − H_S)/H_T over occupied cells, weighted by population size."),
        Observable("w_mean", "Mean relative fitness", category="Selection",
                   description="Population-weighted mean of local mean fitness (local adaptation raises it)."),
        Observable("cline", "Cline: frequency of A1 by column", dims=("column",), category="Spatial",
                   description="Frequency of A1 in each column (gene-weighted across rows)."),
        Observable("density_x", "Density by column", dims=("column",), unit="individuals per cell",
                   category="Spatial"),
        Observable("density_map", "Population density map", kind="snapshot", category="Spatial",
                   unit="individuals"),
        Observable("p_map", "Allele A1 frequency map", kind="snapshot", category="Spatial"),
    ]
    assumptions = [
        "Each cell is a Wright–Fisher deme with random mating (Hardy–Weinberg zygotes).",
        "Per generation and cell: viability selection on genotypes → mutation → Beverton–Holt "
        "reproduction R₀·w̄·N/(1 + N(R₀−1)/K) → dispersal of offspring → Poisson number of settlers "
        "and binomial sampling of their 2N genes.",
        "Dispersal: fraction m spread equally over the neighbours; shares pointing outside the grid stay "
        "home (reflecting edges); migrants entering unsuitable cells (barrier) die.",
        "Selection is hard: maladapted cells produce fewer offspring.",
    ]
    equations = [
        {"label": "Local selection", "text": "w̄ = p²(1+s) + 2pq(1+hs) + q²,  p′ = [p²(1+s) + pq(1+hs)]/w̄"},
        {"label": "Growth", "text": "λ = R₀ w̄ N / (1 + N(R₀ − 1)/K)"},
        {"label": "Dispersal", "text": "λ_in(x) = Σ_y λ(y) M(y→x),   p_in = Σ λ p′ M / λ_in"},
        {"label": "Cline width", "text": "w ≈ σ √(6/s)  (step environment, additive selection, σ² = dispersal variance)"},
        {"label": "Wave speed", "text": "v ≈ σ √(2 ln R₀)  (Fisher–KPP)"},
    ]
    references = [
        "Kimura M, Weiss GH (1964) The stepping stone model of population structure and the decrease of genetic correlation with distance. Genetics 49:561–576.",
        "Haldane JBS (1948) The theory of a cline. J Genet 48:277–284. doi:10.1007/BF02986626",
        "Slatkin M (1973) Gene flow and selection in a cline. Genetics 75:733–756. doi:10.1093/genetics/75.4.733",
        "Fisher RA (1937) The wave of advance of advantageous genes. Ann Eugen 7:355–369.",
        "Edmonds CA, Lillie AS, Cavalli-Sforza LL (2004) Mutations arising in the wave front of an expanding population. PNAS 101:975–979. doi:10.1073/pnas.0308064100",
    ]

    def __init__(self, params: SpatialParams, rngs, deterministic: bool = False):
        super().__init__(params, rngs, deterministic)
        q = params
        H, W = q.height, q.width
        self._rebuild()
        occ = np.zeros((H, W), bool)
        if q.initial_range == "everywhere":
            occ[:] = True
        elif q.initial_range == "left_edge":
            occ[:, 0] = True
        else:
            occ[H // 2, W // 2] = True
        occ &= self.hab
        N0 = np.where(occ, float(q.K), 0.0)
        p = np.full((H, W), q.p0)
        if q.initial_pattern == "secondary_contact":
            p = np.where(np.arange(W)[None, :] < W / 2, 1.0, 0.0) * np.ones((H, 1))
        self.N = np.repeat(N0[None], self.R, 0)
        A = 2 * N0 * p
        self.A = np.repeat((A if deterministic else np.round(A))[None], self.R, 0)

    def _rebuild(self) -> None:
        q = self.params
        H, W = q.height, q.width
        hab = np.ones((H, W), bool)
        if q.barrier and W >= 3:
            c = W // 2
            hab[:, c] = False
            if q.barrier_gap:
                lo = max(0, (H - q.barrier_gap) // 2)
                hab[lo:lo + q.barrier_gap, c] = True
        self.hab = hab
        x = np.arange(W)
        if q.gradient == "linear" and W > 1:
            sx = q.s_max * (2 * x / (W - 1) - 1)
        elif q.gradient == "step":
            sx = np.where(x < W / 2, -q.s_max, q.s_max)
        else:
            sx = np.zeros(W)
        self.s = np.broadcast_to(sx, (H, W))
        self.nb = _N8 if q.neighbourhood == "8" else _N4
        # Fraction of offspring staying home: 1 − m plus the shares pointing off-grid (reflecting edges).
        off = np.zeros((H, W))
        for dy, dx in self.nb:
            yy, xx = np.arange(H)[:, None] + dy, np.arange(W)[None, :] + dx
            off += ~((yy >= 0) & (yy < H) & (xx >= 0) & (xx < W))
        self.stay = 1 - q.m + q.m * off / len(self.nb)

    def on_param_change(self, name: str) -> None:
        self._rebuild()

    def _disperse(self, X: np.ndarray) -> np.ndarray:
        """Move offspring quantities X (R, H, W) with the dispersal kernel."""
        q = self.params
        out = X * self.stay
        share = X * (q.m / len(self.nb))
        H, W = q.height, q.width
        for dy, dx in self.nb:
            ys, yd = (slice(0, H - dy), slice(dy, H)) if dy >= 0 else (slice(-dy, H), slice(0, H + dy))
            xs, xd = (slice(0, W - dx), slice(dx, W)) if dx >= 0 else (slice(-dx, W), slice(0, W + dx))
            out[:, yd, xd] += share[:, ys, xs]
        return out * self.hab

    def dim_labels(self) -> dict[str, list[str]]:
        return {"column": [str(i + 1) for i in range(self.params.width)]}

    def _p(self) -> np.ndarray:
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where(self.N > 0, self.A / (2 * self.N), np.nan)

    def observe(self) -> dict[str, Any]:
        N, A = self.N, self.A
        p = self._p()
        q = self.params
        tot = N.sum(axis=(1, 2))
        with np.errstate(invalid="ignore", divide="ignore"):
            p_mean = A.sum(axis=(1, 2)) / (2 * tot)
            hloc = np.nan_to_num(2 * p * (1 - p))
            HS = (hloc * N).sum(axis=(1, 2)) / tot
            HT = 2 * p_mean * (1 - p_mean)
            gst = np.where(HT > 1e-12, (HT - HS) / HT, np.nan)
            pn = np.nan_to_num(p)
            s = self.s
            wl = pn ** 2 * (1 + s) + 2 * pn * (1 - pn) * (1 + q.h * s) + (1 - pn) ** 2
            w_mean = (wl * N).sum(axis=(1, 2)) / tot
            colN = N.sum(1)
            cline = np.where(colN > 0, A.sum(1) / (2 * colN), np.nan)
        occ = N > 0
        cols = occ.any(1)
        front = np.array([np.flatnonzero(c).max() + 1 if c.any() else 0 for c in cols], dtype=float)
        return {"N_total": tot, "occupied": occ.sum(axis=(1, 2)).astype(float), "front": front,
                "p_mean": p_mean, "H_S": HS, "G_ST": gst, "w_mean": w_mean, "cline": cline,
                "density_x": colN / q.height}

    def snapshot(self) -> dict[str, list[np.ndarray]]:
        p = self._p()
        return {"density_map": [x for x in self.N], "p_map": [x for x in p]}

    def step(self) -> list[dict[str, Any]]:
        q = self.params
        N, p = self.N, np.nan_to_num(self._p())
        s = self.s
        w11, w12 = 1 + s, 1 + q.h * s
        wbar = p * p * w11 + 2 * p * (1 - p) * w12 + (1 - p) ** 2
        with np.errstate(invalid="ignore", divide="ignore"):
            ps = np.where(wbar > 0, (p * p * w11 + p * (1 - p) * w12) / wbar, 0)
        pm = ps * (1 - q.u) + (1 - ps) * q.v
        lam = np.where((N > 0) & self.hab, q.R0 * wbar * N / (1 + N * (q.R0 - 1) / q.K), 0.0)
        lam_in = self._disperse(lam)
        gen_in = self._disperse(lam * pm)
        with np.errstate(invalid="ignore", divide="ignore"):
            p_in = np.clip(np.where(lam_in > 0, gen_in / lam_in, 0.0), 0, 1)
        if self.deterministic:
            self.N, self.A = lam_in, 2 * lam_in * p_in
            return []
        events = []
        for r, g in enumerate(self.rngs):
            n = g.poisson(lam_in[r]).astype(float)
            self.N[r] = n
            self.A[r] = g.binomial((2 * n).astype(np.int64), p_in[r])
            if n.sum() == 0 and not self.extinct[r]:
                self.extinct[r] = True
                events.append({"type": "extinction", "replicate": r, "text": "Population extinct"})
        return events

    def inspect(self, replicate: int, limit: int = 200) -> dict[str, Any]:
        q = self.params
        p = self._p()[replicate]
        rows = []
        for y in range(q.height):
            for x in range(q.width):
                if self.N[replicate, y, x] > 0:
                    rows.append([x + 1, y + 1, int(self.N[replicate, y, x]), float(p[y, x]), float(self.s[y, x])])
        return {"columns": ["Column", "Row", "Individuals", "Frequency of A1", "Local s"], "rows": rows[:limit],
                "note": f"{len(rows)} occupied cells (showing up to {limit}). Cells are demes, not individuals."}

    @classmethod
    def theory(cls, params: SpatialParams, generations: int, interventions=None) -> Theory:
        th = Theory()
        det = cls.run_deterministic(params, generations, interventions,
                                    ["cline", "N_total", "p_mean", "density_x", "occupied", "front"])
        for k in ("cline", "N_total", "p_mean", "density_x"):
            th.series.append(TheorySeries(k, "Deterministic lattice (infinite population)", det[k],
                                          note="Same life cycle with sampling replaced by expectations."))
        q = params
        sigma2 = q.m / 2 if q.neighbourhood == "4" else 3 * q.m / 4
        th.values.append(TheoryValue("sigma2", "Dispersal variance along x", sigma2, unit="cells² per generation",
                                     formula="σ² = m/2 (4 neighbours), 3m/4 (8 neighbours)",
                                     assumptions="Interior cells (no edge effect)."))
        if q.gradient == "step" and q.s_max > 0:
            th.values.append(TheoryValue(
                "cline_width", "Cline width (1 / maximum slope)", math.sqrt(sigma2 * 6 / q.s_max), unit="cells",
                formula="w = σ √(6/s)", approximate=True,
                assumptions="Continuous-space diffusion approximation of a step environment with additive "
                            "selection ±s (h = 0.5), infinite population, at equilibrium; accurate when w ≫ 1 cell.",
                reference="Haldane (1948); Slatkin (1973)"))
        if q.initial_range != "everywhere" and q.R0 > 1:
            th.values.append(TheoryValue(
                "wave_speed", "Speed of range expansion", math.sqrt(2 * math.log(q.R0) * sigma2),
                unit="cells per generation", formula="v = √(2 r σ²),  r = ln R₀", approximate=True,
                assumptions="Fisher–KPP diffusion approximation (deterministic, continuous space); "
                            "slower in small discrete populations.",
                reference="Fisher (1937)"))
        return th

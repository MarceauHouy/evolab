"""Analyses of a run, as requested by the analysis workspace.

Every numerical output is tagged with its epistemic status:
``observed`` (computed from simulated data), ``estimate`` (a statistical estimate with
uncertainty), ``theory`` (an analytical expectation, with its assumptions).
"""

from __future__ import annotations

import math
import warnings
from typing import Any

import numpy as np
from scipy import stats

from ..core.simulation import ResultSet
from . import stats as st

CAUTION = (
    "Statistical tests quantify how surprising the observed difference between replicate outcomes "
    "would be if the groups had the same distribution; the P-value depends on the number of "
    "replicates you chose and is not a measure of biological importance. In a simulated experiment the "
    "groups differ only in the parameters you set, so a difference is attributable to that change by "
    "design, not because a test is significant. Conclusions about real organisms additionally depend on "
    "the model's assumptions."
)


def _safe(o: Any) -> Any:
    if isinstance(o, dict):
        return {k: _safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_safe(v) for v in o]
    if isinstance(o, np.ndarray):
        return _safe(o.tolist())
    if isinstance(o, (np.floating, float)):
        f = float(o)
        return f if math.isfinite(f) else None
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def _groups(rs: ResultSet, groups: list[str] | None):
    gs = [g for g in rs.protocol.groups if groups is None or g.id in groups]
    if not gs:
        raise ValueError("No group selected")
    return gs


def _control(rs: ResultSet, gs):
    for g in gs:
        if g.role == "control":
            return g
    return gs[0]


def series_matrix(rs: ResultSet, gid: str, var: dict[str, Any]) -> np.ndarray:
    """(replicates, generations) matrix of one scalar component of an observable."""
    a = rs.series(gid, var["obs"])
    a = a.reshape(a.shape[0], a.shape[1], -1)
    comp = int(var.get("component", 0))
    if comp >= a.shape[2]:
        raise ValueError(f"Component {comp} does not exist for '{var['obs']}' in group '{gid}'")
    return a[:, :, comp]


def var_label(rs: ResultSet, gid: str, var: dict[str, Any]) -> str:
    meta = rs.obs_meta(var["obs"])
    labs = rs.component_labels(gid, var["obs"])
    lab = labs[int(var.get("component", 0))]
    return f"{meta.label} [{lab}]" if lab else meta.label


def summary(rs: ResultSet, var: dict[str, Any], generation: int | None = None,
            groups: list[str] | None = None, conf: float = 0.95) -> dict[str, Any]:
    gs = _groups(rs, groups)
    t = rs.generation if generation is None else int(generation)
    if not 0 <= t <= rs.generation:
        raise ValueError(f"Generation must be between 0 and {rs.generation}")
    values = {g.id: series_matrix(rs, g.id, var)[:, t] for g in gs}
    rows = [{"group": g.id, "label": g.label, "role": g.role, "kind": "estimate",
             **st.describe(values[g.id], conf)} for g in gs]
    ctrl = _control(rs, gs)
    pairwise = [{"group": g.id, "label": g.label, "versus": ctrl.id, "versus_label": ctrl.label, "kind": "estimate",
                 **st.compare_two(values[g.id], values[ctrl.id], conf)} for g in gs if g.id != ctrl.id]
    omnibus = st.compare_many([values[g.id] for g in gs]) if len(gs) >= 3 else None
    return _safe({"kind": "summary", "variable": var_label(rs, gs[0].id, var), "unit": rs.obs_meta(var["obs"]).unit,
                  "generation": t, "conf": conf, "rows": rows, "pairwise": pairwise, "omnibus": omnibus,
                  "values": {k: v for k, v in values.items()}, "caution": CAUTION})


def timeseries(rs: ResultSet, var: dict[str, Any], groups: list[str] | None = None,
               conf: float = 0.95) -> dict[str, Any]:
    gs = _groups(rs, groups)
    out = {g.id: {"label": g.label, **st.band(series_matrix(rs, g.id, var), conf)} for g in gs}
    return _safe({"kind": "timeseries", "variable": var_label(rs, gs[0].id, var), "conf": conf,
                  "generations": list(range(rs.generation + 1)), "groups": out,
                  "note": "Mean over replicates with a t-based confidence interval of the mean (estimate)."})


def replicate_slopes(X: np.ndarray, Y: np.ndarray, conf: float = 0.95) -> dict[str, Any]:
    """OLS slope of Y on X fitted separately in each replicate (row); t-based inference across replicates."""
    slopes, intercepts = [], []
    for xr, yr in zip(np.atleast_2d(X), np.atleast_2d(Y)):
        ok = np.isfinite(xr) & np.isfinite(yr)
        if ok.sum() >= 3 and np.ptp(xr[ok]) > 0:
            b, a = np.polyfit(xr[ok], yr[ok], 1)
            slopes.append(b)
            intercepts.append(a)
    sl = np.asarray(slopes)
    d = st.describe(sl, conf)
    out: dict[str, Any] = {"n_replicates": len(slopes), "slope": d["mean"], "slope_ci_low": d["ci_low"],
                           "slope_ci_high": d["ci_high"], "slope_sd": d["sd"],
                           "intercept": float(np.mean(intercepts)) if intercepts else None}
    if len(slopes) >= 2 and np.std(sl) > 0:
        t = stats.ttest_1samp(sl, 0.0)
        out.update({"t": float(t.statistic), "df": len(slopes) - 1, "p": float(t.pvalue)})
    return out


def regression_analysis(rs: ResultSet, y: dict[str, Any], x: dict[str, Any] | None = None,
                        groups: list[str] | None = None, gen_from: int = 0, gen_to: int | None = None,
                        log_y: bool = False, conf: float = 0.95) -> dict[str, Any]:
    """Linear regression of y on generation (x = None) or on another observable.

    Successive generations of one replicate are autocorrelated, so they are not independent
    observations. Inference therefore uses one least-squares slope per replicate (the independent
    units): the estimate is their mean and the confidence interval and test are t-based across
    replicates. (The mean of per-replicate OLS slopes equals the slope of the mean trajectory when
    every replicate has the same x values.) The pooled fit is reported only as a description.
    """
    gs = _groups(rs, groups)
    hi = rs.generation if gen_to is None else min(int(gen_to), rs.generation)
    lo = max(0, int(gen_from))
    if hi - lo < 2:
        raise ValueError("Choose a generation range of at least three generations")
    res = []
    for g in gs:
        Y = series_matrix(rs, g.id, y)[:, lo:hi + 1]
        X = (np.broadcast_to(np.arange(lo, hi + 1, dtype=float), Y.shape) if x is None
             else series_matrix(rs, g.id, x)[:, lo:hi + 1])
        if log_y:
            with np.errstate(all="ignore"):
                Y = np.where(Y > 0, np.log(np.where(Y > 0, Y, 1)), np.nan)
        entry: dict[str, Any] = {"group": g.id, "label": g.label, "kind": "estimate", **replicate_slopes(X, Y, conf)}
        pooled = st.regression(X.ravel(), Y.ravel(), conf)
        entry["pooled_r2"] = pooled.get("r2")
        entry["n_points"] = pooled.get("n")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            mx, my = np.nanmean(X, 0), np.nanmean(Y, 0)
        entry["points"] = {"x": np.asarray(X).ravel()[:5000], "y": np.asarray(Y).ravel()[:5000]}
        entry["mean_points"] = {"x": mx, "y": my}
        res.append(entry)
    return _safe({"kind": "regression", "y": var_label(rs, gs[0].id, y) + (" (natural log)" if log_y else ""),
                  "x": "Generation" if x is None else var_label(rs, gs[0].id, x),
                  "range": [lo, hi], "results": res,
                  "note": "One slope is fitted per replicate; the estimate is their mean, with a t-based confidence "
                          "interval and test across replicates (the independent units). Points within a replicate "
                          "are autocorrelated, so treating them as independent would make intervals far too narrow. "
                          "R² describes the pooled scatter only."})


FOCAL = {
    "wf_locus": ("p", lambda q: 0, "A1 in deme 1"),
    "moran": ("p", lambda q: 0, "A"),
    "multilocus": ("p", lambda q: q.selected_locus - 1 if q.selected_locus else None, "favoured allele"),
}


def _theory(rs: ResultSet, gid: str):
    g = next(x for x in rs.protocol.groups if x.id == gid)
    cls = rs.model_cls
    params = cls.validate_params(rs.protocol.group_params(g))
    return cls.theory(params, rs.protocol.generations, rs.interventions_applied(gid))


def fixation(rs: ResultSet, groups: list[str] | None = None, conf: float = 0.95) -> dict[str, Any]:
    mid = rs.model_cls.id
    if mid not in FOCAL:
        raise ValueError("Fixation analysis is available for single-locus and multilocus models")
    obs, comp_of, what = FOCAL[mid]
    out = []
    for g in _groups(rs, groups):
        params = rs.model_cls.validate_params(rs.protocol.group_params(g))
        comp = comp_of(params)
        if comp is None:
            out.append({"group": g.id, "label": g.label, "note": "No selected locus"})
            continue
        if mid == "wf_locus":
            comp = 0  # flattened (deme 0, allele 0)
        M = series_matrix(rs, g.id, {"obs": obs, "component": comp})
        final = M[:, -1]
        fixed = int(np.sum(final == 1))
        lost = int(np.sum(final == 0))
        seg = int(np.sum((final > 0) & (final < 1)))
        n = fixed + lost + seg
        times = []
        for row in M:
            hit = np.flatnonzero(row == 1)
            if len(hit) and row[-1] == 1:
                times.append(hit[0])
        th = _theory(rs, g.id)
        theory_vals = [{"label": v.label, "value": v.value, "formula": v.formula, "assumptions": v.assumptions,
                        "approximate": v.approximate, "reference": v.reference, "kind": "theory"}
                       for v in th.values if v.id.startswith("fix_prob") or v.id in ("t_fix", "t_abs")]
        out.append({"group": g.id, "label": g.label, "replicates": n, "fixed": fixed, "lost": lost,
                    "segregating": seg, "kind": "observed",
                    "p_fixed": {"kind": "estimate", **st.wilson(fixed, n, conf)},
                    "time_to_fixation": {"kind": "estimate", **st.describe(times, conf)},
                    "theory": theory_vals})
    return _safe({"kind": "fixation", "allele": what, "generation": rs.generation, "results": out,
                  "note": "Replicates still segregating at the end of the run are not counted as fixed; "
                          "run longer if many remain. Time to fixation is the first generation at which "
                          "the allele reached frequency 1, among replicates where it is fixed at the end."})


NE = {"wf_locus": ("H_exp", 0, 2), "moran": ("H", 0, 1), "multilocus": ("H_exp", None, 2)}


def _log_slopes(mH: np.ndarray, t: np.ndarray) -> np.ndarray:
    """Least-squares slope of ln(mH) on t for each row, ignoring non-positive entries."""
    with np.errstate(divide="ignore", invalid="ignore"):
        Y = np.where(mH > 0, np.log(np.where(mH > 0, mH, 1)), np.nan)
    M = np.isfinite(Y)
    Y0 = np.where(M, Y, 0.0)
    n = M.sum(1)
    sx, sy = (M * t).sum(1), Y0.sum(1)
    sxx, sxy = (M * t * t).sum(1), (Y0 * t).sum(1)
    den = n * sxx - sx * sx
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where((n >= 3) & (den > 0), (n * sxy - sx * sy) / den, np.nan)


def ne_estimate(rs: ResultSet, groups: list[str] | None = None, gen_from: int = 0,
                gen_to: int | None = None, conf: float = 0.95, bootstrap: int = 2000) -> dict[str, Any]:
    """Effective size from the geometric decay of mean heterozygosity: H̄_t = H̄_0 (1 − 1/(c N_e))^t.

    The confidence interval is a percentile bootstrap over replicates (the independent units),
    because successive generations of the mean trajectory are strongly autocorrelated and a
    regression CI over generations would be far too narrow.
    """
    mid = rs.model_cls.id
    if mid not in NE:
        raise ValueError("N_e estimation is available for wf_locus, moran and multilocus")
    obs, comp, c = NE[mid]
    hi = rs.generation if gen_to is None else min(int(gen_to), rs.generation)
    lo = max(0, int(gen_from))
    if hi - lo < 2:
        raise ValueError("Choose a generation range of at least three generations")

    def ne(b: float) -> float:
        return 1 / (c * (1 - math.exp(b))) if b < 0 else math.inf

    out = []
    for gi, g in enumerate(_groups(rs, groups)):
        a = rs.series(g.id, obs)
        a = a.reshape(a.shape[0], a.shape[1], -1)
        H = (a[:, :, comp] if comp is not None else a.mean(2))[:, lo:hi + 1]
        H = np.where(np.isfinite(H), H, 0.0)  # extinct replicates carry no heterozygosity
        t = np.arange(lo, hi + 1, dtype=float)
        mH = H.mean(0)
        ok = mH > 0
        r = st.regression(t[ok], np.log(mH[ok]), conf)
        census = rs.model_cls.validate_params(rs.protocol.group_params(g))
        res: dict[str, Any] = {"group": g.id, "label": g.label, "kind": "estimate", "regression": r,
                               "census_N": getattr(census, "N", None), "replicates": H.shape[0]}
        if "slope" not in r:
            res.update({"Ne": None, "note": r.get("note")})
        else:
            res["Ne"] = ne(r["slope"])
            R = H.shape[0]
            if R >= 5:
                rng = np.random.default_rng(np.random.SeedSequence(rs.protocol.seed, spawn_key=(9001, gi)))
                W = rng.multinomial(R, np.full(R, 1 / R), size=bootstrap) / R
                b = _log_slopes(W @ H, t)
                b = b[np.isfinite(b)]
                nes = np.where(b < 0, 1 / (c * (1 - np.exp(np.minimum(b, -1e-300)))), np.inf)
                q = np.quantile(nes, [(1 - conf) / 2, (1 + conf) / 2]) if len(nes) else [np.nan, np.nan]
                res.update({"Ne_low": float(q[0]), "Ne_high": float(q[1]), "ci_method": f"percentile bootstrap over replicates ({bootstrap} resamples)"})
            else:
                res.update({"Ne_low": None, "Ne_high": None, "ci_method": "none (fewer than 5 replicates)"})
        out.append(res)
    return _safe({"kind": "ne", "range": [lo, hi], "results": out,
                  "formula": f"ln H̄_t = ln H̄_0 + t ln(1 − 1/({c}N_e))",
                  "note": "Assumes neutrality, no mutation or migration, and constant size over the range. "
                          "The confidence interval resamples whole replicates (bootstrap), the independent units "
                          "of the experiment; with few replicates it is wide and itself imprecise. "
                          "An upper limit shown as ∞ means the data are compatible with no detectable decline."})


def breeder(rs: ResultSet, groups: list[str] | None = None, conf: float = 0.95) -> dict[str, Any]:
    if rs.model_cls.id != "quantitative":
        raise ValueError("The breeder's equation analysis is for the quantitative trait model")
    out = []
    for g in _groups(rs, groups):
        z = series_matrix(rs, g.id, {"obs": "z_mean"})
        pred = series_matrix(rs, g.id, {"obs": "R_pred"})[:, :-1]
        price = series_matrix(rs, g.id, {"obs": "R_price"})[:, :-1]
        S = series_matrix(rs, g.id, {"obs": "S"})[:, :-1]
        R = np.diff(z, axis=1)
        reg = replicate_slopes(pred, R, conf)
        reg_price = replicate_slopes(price, R, conf)
        # Realised heritability per replicate: slope of cumulative response on cumulative selection.
        cumS_r = np.nancumsum(np.where(np.isfinite(R), S, np.nan), axis=1)
        cumR_r = np.nancumsum(R, axis=1)
        alive = np.isfinite(R)
        realized = replicate_slopes(np.where(alive, cumS_r, np.nan), np.where(alive, cumR_r, np.nan), conf)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            cumS, cumR = np.nanmean(np.where(alive, cumS_r, np.nan), 0), np.nanmean(np.where(alive, cumR_r, np.nan), 0)
        out.append({"group": g.id, "label": g.label, "kind": "estimate",
                    "observed_R": st.band(R, conf), "predicted_R": st.band(pred, conf),
                    "price_R": st.band(price, conf), "S": st.band(S, conf),
                    "R_on_prediction": reg, "R_on_price": reg_price,
                    "realized_h2": realized, "cumulative": {"S": cumS, "R": cumR}})
    return _safe({"kind": "breeder", "results": out,
                  "note": "Observed response R_t = z̄(t+1) − z̄(t). If the breeder's equation holds on average, "
                          "the regression of R on h²S has slope 1. The Robertson–Price prediction cov(w, A) "
                          "is exact in expectation for additive inheritance; the remaining scatter is drift "
                          "and environmental sampling. Realised heritability = slope of cumulative R on "
                          "cumulative S (Falconer & Mackay 1996). All slopes are fitted within each replicate and averaged; "
                          "confidence intervals are t-based across replicates (the independent units)."})


def analyze(rs: ResultSet, request: dict[str, Any]) -> dict[str, Any]:
    kind = request.get("kind")
    args = {k: v for k, v in request.items() if k != "kind"}
    fn = {"summary": summary, "timeseries": timeseries, "regression": regression_analysis,
          "fixation": fixation, "ne": ne_estimate, "breeder": breeder}.get(kind)
    if fn is None:
        raise ValueError(f"Unknown analysis '{kind}'")
    return fn(rs, **args)

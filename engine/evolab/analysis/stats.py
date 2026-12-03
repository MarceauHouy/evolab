"""Statistical estimators used by the analysis workspace (thin, documented wrappers on SciPy)."""

from __future__ import annotations

import math
import warnings
from typing import Any

import numpy as np
from scipy import stats


def _clean(x) -> tuple[np.ndarray, int]:
    a = np.asarray(x, dtype=float).ravel()
    ok = np.isfinite(a)
    return a[ok], int((~ok).sum())


def describe(x, conf: float = 0.95) -> dict[str, Any]:
    """n, mean, SD (n−1), SE, t-based CI of the mean, median, quartiles, range."""
    a, missing = _clean(x)
    n = len(a)
    out: dict[str, Any] = {"n": n, "missing": missing, "mean": None, "sd": None, "se": None,
                           "ci_low": None, "ci_high": None, "median": None, "q1": None, "q3": None,
                           "min": None, "max": None, "conf": conf}
    if n == 0:
        return out
    out.update(mean=float(a.mean()), median=float(np.median(a)), min=float(a.min()), max=float(a.max()),
               q1=float(np.quantile(a, 0.25)), q3=float(np.quantile(a, 0.75)))
    if n >= 2:
        sd = float(a.std(ddof=1))
        se = sd / math.sqrt(n)
        tcrit = float(stats.t.ppf(0.5 + conf / 2, n - 1))
        out.update(sd=sd, se=se, ci_low=out["mean"] - tcrit * se, ci_high=out["mean"] + tcrit * se)
    return out


def wilson(k: int, n: int, conf: float = 0.95) -> dict[str, Any]:
    """Proportion k/n with the Wilson score interval (Wilson 1927)."""
    if n == 0:
        return {"k": k, "n": n, "p": None, "ci_low": None, "ci_high": None}
    z = float(stats.norm.ppf(0.5 + conf / 2))
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return {"k": k, "n": n, "p": p, "ci_low": max(0.0, centre - half), "ci_high": min(1.0, centre + half)}


def hedges_g(x: np.ndarray, y: np.ndarray, conf: float = 0.95) -> dict[str, Any]:
    """Bias-corrected standardized mean difference (x − y) with an approximate normal CI.

    Variance approximation: (n1+n2)/(n1 n2) + g²/(2(n1+n2)) (Hedges 1981; Hedges & Olkin 1985).
    """
    n1, n2 = len(x), len(y)
    if n1 < 2 or n2 < 2:
        return {"g": None, "ci_low": None, "ci_high": None}
    sp2 = ((n1 - 1) * x.var(ddof=1) + (n2 - 1) * y.var(ddof=1)) / (n1 + n2 - 2)
    if sp2 <= 0:
        return {"g": None, "ci_low": None, "ci_high": None, "note": "zero variance in both groups"}
    d = (x.mean() - y.mean()) / math.sqrt(sp2)
    J = 1 - 3 / (4 * (n1 + n2) - 9)
    g = J * d
    se = math.sqrt((n1 + n2) / (n1 * n2) + g * g / (2 * (n1 + n2)))
    z = float(stats.norm.ppf(0.5 + conf / 2))
    return {"g": float(g), "ci_low": float(g - z * se), "ci_high": float(g + z * se)}


def compare_two(x, y, conf: float = 0.95) -> dict[str, Any]:
    """Difference of means (x − y) with Welch CI and tests; also Mann–Whitney U and KS."""
    a, ma = _clean(x)
    b, mb = _clean(y)
    out: dict[str, Any] = {"n1": len(a), "n2": len(b), "missing1": ma, "missing2": mb}
    if len(a) < 2 or len(b) < 2:
        out["note"] = "At least two replicates per group are needed."
        return out
    diff = float(a.mean() - b.mean())
    v1, v2 = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    se = math.sqrt(v1 + v2)
    out["difference"] = diff
    if se > 0:
        df = (v1 + v2) ** 2 / (v1 ** 2 / (len(a) - 1) + v2 ** 2 / (len(b) - 1))
        tcrit = float(stats.t.ppf(0.5 + conf / 2, df))
        t = stats.ttest_ind(a, b, equal_var=False)
        out.update(ci_low=diff - tcrit * se, ci_high=diff + tcrit * se,
                   welch_t=float(t.statistic), welch_df=float(df), welch_p=float(t.pvalue))
    else:
        out.update(ci_low=diff, ci_high=diff, note="Both groups have zero variance; tests undefined.")
    if not (np.all(a == a[0]) and np.all(b == a[0])):
        u = stats.mannwhitneyu(a, b, alternative="two-sided")
        ks = stats.ks_2samp(a, b)
        out.update(mw_u=float(u.statistic), mw_p=float(u.pvalue), ks_d=float(ks.statistic), ks_p=float(ks.pvalue))
    out["hedges_g"] = hedges_g(a, b, conf)
    return out


def compare_many(samples: list) -> dict[str, Any]:
    """One-way ANOVA (with η²) and Kruskal–Wallis across groups."""
    clean = [_clean(s)[0] for s in samples]
    clean = [c for c in clean if len(c) >= 2]
    if len(clean) < 3:
        return {"note": "Needs at least three groups with two or more replicates."}
    allv = np.concatenate(clean)
    out: dict[str, Any] = {"k": len(clean), "n": len(allv)}
    if np.all(allv == allv[0]):
        out["note"] = "All values identical; tests undefined."
        return out
    f = stats.f_oneway(*clean)
    grand = allv.mean()
    ss_b = sum(len(c) * (c.mean() - grand) ** 2 for c in clean)
    ss_t = ((allv - grand) ** 2).sum()
    h = stats.kruskal(*clean)
    out.update(anova_f=float(f.statistic), anova_p=float(f.pvalue), eta2=float(ss_b / ss_t) if ss_t > 0 else None,
               kruskal_h=float(h.statistic), kruskal_p=float(h.pvalue))
    return out


def regression(x, y, conf: float = 0.95) -> dict[str, Any]:
    """Ordinary least squares y = a + b x with a t-based CI on the slope."""
    x = np.asarray(x, dtype=float).ravel()
    y = np.asarray(y, dtype=float).ravel()
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    n = len(x)
    if n < 3 or np.all(x == x[0]):
        return {"n": n, "note": "Needs at least three points with different x values."}
    res = stats.linregress(x, y)
    tcrit = float(stats.t.ppf(0.5 + conf / 2, n - 2))
    return {"n": n, "slope": float(res.slope), "intercept": float(res.intercept),
            "slope_se": float(res.stderr), "slope_ci_low": float(res.slope - tcrit * res.stderr),
            "slope_ci_high": float(res.slope + tcrit * res.stderr), "r2": float(res.rvalue ** 2),
            "p": float(res.pvalue), "intercept_se": float(res.intercept_stderr)}


def band(matrix, conf: float = 0.95) -> dict[str, list]:
    """Per-column mean and t-based CI of a (replicates × time) matrix, ignoring NaN."""
    m = np.asarray(matrix, dtype=float)
    n = np.isfinite(m).sum(0)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        mean = np.nanmean(m, 0)
        sd = np.where(n > 1, np.nanstd(m, 0, ddof=1), np.nan)
    tcrit = stats.t.ppf(0.5 + conf / 2, np.maximum(n - 1, 1))
    half = np.where(n > 1, tcrit * sd / np.sqrt(np.maximum(n, 1)), np.nan)
    return {"mean": mean.tolist(), "low": (mean - half).tolist(), "high": (mean + half).tolist(),
            "sd": sd.tolist(), "n": n.tolist()}

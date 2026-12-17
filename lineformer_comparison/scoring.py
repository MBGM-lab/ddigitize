"""
Common accuracy scoring for all tracing tools (ddigitize, Engauge,
WebPlotDigitizer, LineFormer).

Rules
-----
1. Each trace is compared with a true curve only over the trace's own x-range
   (no extrapolation).  Coverage = fraction of the curve's x-grid inside that
   range.
2. A trace is eligible for a curve only if its coverage is at least
   MIN_COVERAGE (50 %).  Shorter traces are counted as fragments.
3. Traces and curves are paired one-to-one by minimum total MAE (Hungarian
   algorithm).  Unpaired traces are extra (over-detections or fragments);
   unpaired curves are missing.
4. MAE is reported in % of the y-range of the true curves (``y_range``).

Usage
-----
    res = score(traces, curves, y_range=1.0)
    traces : list of (x, y) arrays (data coordinates, any order)
    curves : list of (x_grid, y_true) arrays
"""

import numpy as np
from scipy.optimize import linear_sum_assignment

MIN_COVERAGE = 0.5


def sample(trace_x, trace_y, x_grid):
    """Trace y on x_grid, NaN outside the trace's x-range."""
    x, y = np.asarray(trace_x, float), np.asarray(trace_y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    if len(x) < 2:
        return np.full(len(x_grid), np.nan)
    o = np.argsort(x, kind='stable')
    return np.interp(x_grid, x[o], y[o], left=np.nan, right=np.nan)


def score(traces, curves, y_range=1.0, min_coverage=MIN_COVERAGE):
    """Return dict with per-curve and summary results.

    matched : list of dicts (curve, trace, mae, coverage, y, resid), sorted by curve
    missing : indices of curves without an eligible trace
    extra   : indices of traces not paired with a curve
    mean_mae, mean_coverage (missing curves count as 0 coverage),
    n_detected, n_expected
    """
    nt, nc = len(traces), len(curves)
    samp = [[sample(tx, ty, cx) for cx, _ in curves] for tx, ty in traces]
    cov = np.array([[np.isfinite(samp[i][k]).mean() for k in range(nc)]
                    for i in range(nt)]).reshape(nt, nc)
    mae = np.full((nt, nc), np.inf)
    for i in range(nt):
        for k in range(nc):
            if cov[i, k] >= min_coverage:
                d = samp[i][k] - curves[k][1]
                mae[i, k] = np.nanmean(np.abs(d)) / y_range * 100
    matched = []
    if nt and nc:
        big = 1e6
        rows, cols = linear_sum_assignment(np.where(np.isfinite(mae), mae, big))
        for i, k in zip(rows, cols):
            if np.isfinite(mae[i, k]):
                matched.append(dict(curve=int(k), trace=int(i), mae=float(mae[i, k]),
                                    coverage=float(cov[i, k]), y=samp[i][k],
                                    resid=(samp[i][k] - curves[k][1]) / y_range * 100))
    matched.sort(key=lambda m: m['curve'])
    got = {m['curve'] for m in matched}
    used = {m['trace'] for m in matched}
    return dict(
        matched=matched,
        missing=[k for k in range(nc) if k not in got],
        extra=[i for i in range(nt) if i not in used],
        mean_mae=float(np.mean([m['mae'] for m in matched])) if matched else np.nan,
        mean_coverage=float(sum(m['coverage'] for m in matched) / nc) if nc else np.nan,
        n_detected=nt, n_expected=nc)

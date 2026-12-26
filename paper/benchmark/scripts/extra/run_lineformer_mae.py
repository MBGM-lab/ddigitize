"""
Compute MAE and trace-jump metrics for pre-computed LineFormer traces.

For each test figure, reads the saved _traces.json pixel-coordinate output,
converts to data coordinates using the figure's axis transform, then computes:

  mae_mean         -- mean |y_detected - y_GT| (data units, 0-1 scale),
                      averaged over Hungarian-matched trace/GT pairs
  mae_missed       -- GT curves with no matched detected trace (count)
  n_transitions_total  -- sum of GT-assignment switches across all detected traces
  transitions_per_trace -- above / n_detected

The pixel-to-data conversion re-renders each figure identically to
generate_figures.py and uses matplotlib's axis transform accounting for the
bbox_inches='tight' + pad_inches=0.1 crop applied during saving.

Output: output/quality/lineformer_mae.csv
"""

import sys, os, csv
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', '..'), os.path.join(HERE, '..')]
from common.paths import QUALITY_DIR, TRACES_DIR

import numpy as np
import matplotlib
matplotlib.use('Agg')
from scipy.optimize import linear_sum_assignment

from common.traces import load_traces
from generate_figures import X

OUTPUT_CSV = os.path.join(QUALITY_DIR, 'lineformer_mae.csv')

# Minimum consecutive points required before counting a GT-assignment switch
MIN_RUN = 8

SETS = ['bw', 'bw_solid', 'color']
FIGURES = [
    ('two_no_overlap',         2,  'none'),
    ('two_partial_overlap',    2,  'partial'),
    ('two_heavy_overlap',      2,  'heavy'),
    ('four_no_overlap',        4,  'none'),
    ('four_partial_overlap',   4,  'partial'),
    ('four_heavy_overlap',     4,  'heavy'),
    ('eight_no_overlap',       8,  'none'),
    ('eight_partial_overlap',  8,  'partial'),
    ('eight_heavy_overlap',    8,  'heavy'),
    ('twelve_no_overlap',      12, 'none'),
    ('twelve_partial_overlap', 12, 'partial'),
    ('twelve_heavy_overlap',   12, 'heavy'),
]


# ── Metrics ───────────────────────────────────────────────────────────────────

def compute_mae_pair(trace_data, y_gt):
    """
    MAE between a detected trace (data-coord array (N,2)) and a GT curve
    (y values at positions X).  Clips to the trace's x range.
    """
    if len(trace_data) == 0:
        return np.nan
    x_det = trace_data[:, 0]
    y_det = trace_data[:, 1]
    y_gt_at_x = np.interp(x_det, X, y_gt)
    return float(np.mean(np.abs(y_det - y_gt_at_x)))


def count_transitions(labels, min_run=MIN_RUN):
    """
    Count stable GT-assignment changes in a label sequence.
    A switch A→B is counted only when B persists for at least min_run consecutive
    points (suppresses noise near curve crossings).
    """
    if len(labels) == 0:
        return 0
    current, pending, pen_count, n_switch = labels[0], None, 0, 0
    for lbl in labels[1:]:
        if lbl == current:
            pending, pen_count = None, 0
        else:
            if lbl == pending:
                pen_count += 1
                if pen_count >= min_run:
                    n_switch += 1
                    current, pending, pen_count = lbl, None, 0
            else:
                pending, pen_count = lbl, 1
    return n_switch


def assign_nearest_gt(trace_data, gt_curves):
    """
    For each point of a trace, return the index of the nearest GT curve
    (by |y_detected - y_GT(x)|) and the distance.
    """
    if len(trace_data) == 0:
        return np.empty(0, dtype=int), np.empty(0)
    x_det = trace_data[:, 0]
    y_det = trace_data[:, 1]
    dists = np.stack([np.abs(y_det - np.interp(x_det, X, y_gt))
                      for y_gt in gt_curves], axis=1)   # (N, ng)
    labels  = dists.argmin(axis=1)
    min_d   = dists[np.arange(len(x_det)), labels]
    return labels, min_d


def score_figure(data_traces, gt_curves):
    """
    Compute MAE and transition metrics for one figure.

    Returns a dict with:
      n_detected, mae_mean, mae_missed,
      n_transitions_total, transitions_per_trace
    """
    nd = len(data_traces)
    ng = len(gt_curves)

    if nd == 0:
        return dict(n_detected=0, mae_mean=np.nan, mae_missed=ng,
                    n_transitions_total=0, transitions_per_trace=np.nan)

    # ── Hungarian matching for MAE ──────────────────────────────────────────
    cost = np.full((nd, ng), np.inf)
    for i, tr in enumerate(data_traces):
        for j, y_gt in enumerate(gt_curves):
            mae = compute_mae_pair(tr, y_gt)
            if not np.isnan(mae):
                cost[i, j] = mae

    if nd <= ng:
        ri, ci = linear_sum_assignment(cost)
    else:
        ci, ri = linear_sum_assignment(cost.T)

    matched_maes = [cost[i, j] for i, j in zip(ri, ci) if cost[i, j] < np.inf]
    mae_mean   = float(np.mean(matched_maes)) if matched_maes else np.nan
    mae_missed = ng - len(matched_maes)

    # ── Transition count (all detected traces) ──────────────────────────────
    n_trans_total = 0
    for tr in data_traces:
        labels, _ = assign_nearest_gt(tr, gt_curves)
        n_trans_total += count_transitions(labels)

    tpt = n_trans_total / nd

    return dict(
        n_detected            = nd,
        mae_mean              = round(mae_mean, 5) if not np.isnan(mae_mean) else '',
        mae_missed            = mae_missed,
        n_transitions_total   = n_trans_total,
        transitions_per_trace = round(tpt, 2),
    )


# ── Main ──────────────────────────────────────────────────────────────────────

rows = []
for set_key in SETS:
    for (stem, n_expected, overlap) in FIGURES:
        json_path = os.path.join(TRACES_DIR, set_key, stem + '_traces.json')
        if not os.path.exists(json_path):
            print(f'MISSING: {json_path}')
            continue

        gt_curves, data_traces = load_traces(stem, set_key)

        sc = score_figure(data_traces, gt_curves)
        row = dict(set=set_key, figure=stem + '.png',
                   n_expected=n_expected, overlap=overlap, **sc)
        rows.append(row)
        print(f"{set_key}/{stem}: det={sc['n_detected']}, "
              f"mae={sc['mae_mean']}, missed={sc['mae_missed']}, "
              f"trans={sc['n_transitions_total']} "
              f"({sc['transitions_per_trace']:.1f}/trace)")

os.makedirs(os.path.dirname(OUTPUT_CSV), exist_ok=True)
with open(OUTPUT_CSV, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys())
    w.writeheader()
    w.writerows(rows)

print(f'\nSaved: {OUTPUT_CSV}')

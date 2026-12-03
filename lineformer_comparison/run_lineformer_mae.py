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

Output: lineformer_results/lineformer_mae.csv
"""

import sys, os, csv, json
sys.path.insert(0, os.path.dirname(__file__))

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
from scipy.optimize import linear_sum_assignment

from generate_figures import MULTI, STYLES, X, FIG_SIZE, FIG_DPI, overlap_metrics

TRACES_DIR = "/home/HDD-drive/Repos/lineformer_results_black"
OUTPUT_CSV = "/home/HDD-drive/Repos/lineformer_results/lineformer_mae.csv"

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


# ── Coordinate transform ───────────────────────────────────────────────────────

def build_img_to_data(gt_curves, style_fn):
    """
    Re-render the figure identically to render_figure() and return a function
    mapping saved-image pixel coordinates (origin top-left) to data coordinates.

    Must match render_figure() exactly — including the title — so the tight bbox
    and axis transform agree with the saved PNG that LineFormer processed.
    Accounts for bbox_inches='tight' (returned in inches by get_tightbbox)
    and the default pad_inches=0.1 added by savefig.
    """
    n = len(gt_curves)
    _, score = overlap_metrics(gt_curves)
    fig, ax = plt.subplots(figsize=FIG_SIZE)
    fig.patch.set_facecolor('white')
    ax.set_facecolor('white')
    ax.spines[['top', 'right']].set_visible(False)
    labels = [chr(65 + i) for i in range(n)]
    for i, (y, lbl) in enumerate(zip(gt_curves, labels)):
        ax.plot(X, y, label=lbl, **style_fn(i, n))
    ax.set_xlabel('Time (s)')
    ax.set_ylabel('Amplitude')
    ax.set_xlim(-0.5, 10.5)
    ax.xaxis.set_major_locator(ticker.MultipleLocator(2))
    ax.xaxis.set_minor_locator(ticker.NullLocator())
    ax.yaxis.set_major_locator(ticker.MultipleLocator(0.2))
    ax.yaxis.set_minor_locator(ticker.NullLocator())
    # Title is part of render_figure() and affects the tight bbox height
    n_label = f'{n} curve{"s" if n != 1 else ""}'
    ax.set_title(f'{n_label}  |  overlap={score:.2f}')
    if n > 1:
        ax.legend(loc='upper right', ncol=2 if n >= 8 else 1, fontsize='x-small')

    fig.canvas.draw()
    renderer  = fig.canvas.get_renderer()
    tb        = fig.get_tightbbox(renderer)       # tight bbox in INCHES
    scale     = FIG_DPI / fig.dpi                 # 150 / 100 = 1.5
    pad_px    = 0.1 * FIG_DPI                     # default pad_inches=0.1 → 15 px
    tb_x0_px  = tb.x0 * fig.dpi                   # left edge of tight bbox in display px
    tb_y1_px  = tb.y1 * fig.dpi                   # top edge of tight bbox in display px
    trans_inv = ax.transData.inverted()

    # Convert all traces while figure is still open (trans_inv may be lazy)
    def convert(img_pts):
        """img_pts: (N, 2) array of (img_x, img_y)."""
        disp_x = (img_pts[:, 0] - pad_px) / scale + tb_x0_px
        disp_y = tb_y1_px - (img_pts[:, 1] - pad_px) / scale
        return trans_inv.transform(np.column_stack([disp_x, disp_y]))

    plt.close(fig)
    return convert


def convert_traces(raw_traces, img_to_data_fn):
    """
    Convert a list of [{x, y}] pixel-coord traces to (N, 2) data-coord arrays.
    Returns a list of numpy arrays sorted by x within the GT x range [X[0], X[-1]].
    """
    out = []
    for ds in raw_traces:
        if not ds:
            out.append(np.empty((0, 2)))
            continue
        pts = np.array([[p['x'], p['y']] for p in ds], dtype=float)
        data = img_to_data_fn(pts)
        # Sort by x and keep only points within the GT domain
        order = np.argsort(data[:, 0])
        data  = data[order]
        mask  = (data[:, 0] >= X[0]) & (data[:, 0] <= X[-1])
        out.append(data[mask])
    return out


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
    style_fn = STYLES[set_key]
    for (stem, n_expected, overlap) in FIGURES:
        json_path = os.path.join(TRACES_DIR, set_key, stem + '_traces.json')
        if not os.path.exists(json_path):
            print(f'MISSING: {json_path}')
            continue

        with open(json_path) as f:
            raw_traces = json.load(f)

        gt_curves   = MULTI[stem]
        img_to_data = build_img_to_data(gt_curves, style_fn)
        data_traces = convert_traces(raw_traces, img_to_data)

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

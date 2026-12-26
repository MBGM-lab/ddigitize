"""
Combined residual example: bw (top) and bw_solid (bottom) for one stem,
aligned in shared columns (bw has 4 traces, bw_solid has 5; bw col 5 = empty).

Usage:
  python make_residual_example.py [stem]
  default: four_partial_overlap

Output: output/residual_plots/<stem>_combined_example.png
"""

import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from common.paths import RESIDUAL_DIR as OUT_DIR

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import matplotlib.ticker as ticker
import numpy as np

from common.traces import load_traces
from generate_figures import MULTI, STYLES, X
from common.scoring import score


TRACE_COLORS = [
    '#e41a1c', '#377eb8', '#4daf4a', '#984ea3',
    '#ff7f00', '#f781bf', '#a65628', '#999999',
    '#17becf', '#bcbd22', '#9467bd', '#8c564b',
]

STEM = sys.argv[1] if len(sys.argv) > 1 else 'four_partial_overlap'
SETS = ['bw', 'bw_solid']
SET_LABELS = {'bw': 'BW Dashed', 'bw_solid': 'BW Solid'}


def match_trace(tr, gt):
    x_lo = max(tr[:,0].min(), X[0]); x_hi = min(tr[:,0].max(), X[-1])
    mask = (X >= x_lo) & (X <= x_hi)
    y_tr = np.interp(X[mask], tr[:,0], tr[:,1])
    maes = [float(np.mean(np.abs(y_tr - yg[mask]))) for yg in gt]
    best = int(np.argmin(maes))
    return best, y_tr - gt[best][mask], maes[best], mask


# ── Load and sort results for each set ────────────────────────────────────────

gt = MULTI[STEM]
n_gt = len(gt)

all_results = {}
for SET_KEY in SETS:
    _, traces = load_traces(STEM, SET_KEY)
    valid = [(ti, tr) for ti, tr in enumerate(traces) if len(tr) >= 5]
    # Common scoring (scoring.py): one-to-one matching, MAE over the trace's own
    # x-range, traces covering < 50 % of a curve are not matched.
    sc = score([(tr[:, 0], tr[:, 1]) for _, tr in valid], [(X, y) for y in gt])
    results = []
    for m in sc['matched']:
        ti, tr = valid[m['trace']]
        mask = np.isfinite(m['resid'])
        results.append((ti, tr, m['curve'], m['resid'][mask] / 100, m['mae'] / 100, mask))
    # Unmatched (extra) traces: residual shown against the nearest curve, no MAE
    for i in sc['extra']:
        ti, tr = valid[i]
        best, residual, _, mask = match_trace(tr, gt)
        results.append((ti, tr, best, residual, None, mask))
    all_results[SET_KEY] = results

n_data_cols = max(len(r) for r in all_results.values())
n_cols = n_data_cols  # bw's shorter row leaves the last column empty naturally

all_residuals = [np.max(np.abs(r[3])) for res in all_results.values() for r in res]
r_max_global = max(all_residuals) * 1.15 * 100 if all_residuals else 10.0
r_max_global = max(r_max_global, 2.0)
r_maxes = {sk: r_max_global for sk in SETS}


# PLOS: Arial in figures (set only after load_traces, whose transform re-renders
# the test figures with the default font)
plt.rcParams.update({'font.family': 'Arial', 'mathtext.fontset': 'custom', 'mathtext.rm': 'Arial', 'mathtext.it': 'Arial:italic', 'mathtext.bf': 'Arial:bold'})

# ── Build figure ──────────────────────────────────────────────────────────────

# Drawn at final print size (PLOS: 8-12 pt text); the composite is 180 mm wide
COL_W, ROW_H = 1.42, 0.72
n_sets = len(SETS)
# 2 rows per set + spacer between sets
hr = []
for si in range(n_sets):
    hr += [2, 1.4]
    if si < n_sets - 1:
        hr.append(0.8)

fig = plt.figure(figsize=(COL_W * n_cols, ROW_H * 2 * n_sets + 0.45 * (n_sets - 1)))
fig.patch.set_facecolor('white')
gs = gridspec.GridSpec(len(hr), n_cols, figure=fig,
                       height_ratios=hr, wspace=0.12, hspace=0.55)

set_first_top_axes = []

for si, SET_KEY in enumerate(SETS):
    results  = all_results[SET_KEY]
    r_max    = r_maxes[SET_KEY]
    style_fn = STYLES[SET_KEY]
    gs_top   = si * 3
    gs_bot   = gs_top + 1

    # Build axes for this set row; share x and y within row
    top_axes, bot_axes = [], []
    for col in range(n_cols):
        sh_x = top_axes[0] if top_axes else None
        sh_yt = top_axes[0] if top_axes else None
        sh_yb = bot_axes[0] if bot_axes else None
        top_axes.append(fig.add_subplot(gs[gs_top, col], sharex=sh_x, sharey=sh_yt))
        bot_axes.append(fig.add_subplot(gs[gs_bot, col], sharex=sh_x, sharey=sh_yb))
        if col == 0:
            set_first_top_axes.append(top_axes[0])

    for col, (ti, tr, best, residual, mae, mask) in enumerate(results):
        ax_top = top_axes[col]
        ax_bot = bot_axes[col]
        trace_color = TRACE_COLORS[col % len(TRACE_COLORS)]

        for gi, yg in enumerate(gt):
            ax_top.plot(X, yg, zorder=2, **{**style_fn(gi, n_gt), 'lw': 0.8})
        ax_top.plot(tr[:,0], tr[:,1], color=trace_color, lw=1.0,
                    alpha=0.95, zorder=4)
        ax_top.set_title(f'LF {ti} → GT {chr(65+best)}' if mae is not None else f'LF {ti} (extra)',
                         fontsize=8, color=trace_color, pad=2)
        ax_top.set_xlim(-0.5, 10.5)
        ax_top.set_ylim(-0.05, 1.08)
        ax_top.spines[['top', 'right']].set_visible(False)
        ax_top.xaxis.set_major_locator(ticker.MultipleLocator(5))
        ax_top.yaxis.set_major_locator(ticker.MultipleLocator(0.5))
        ax_top.tick_params(labelsize=8, length=2.5, pad=1.5, labelbottom=False)
        if col == 0:
            ax_top.set_ylabel('Amplitude', fontsize=8, labelpad=2)
        else:
            ax_top.tick_params(labelleft=False)

        ax_bot.axhline(0, color='#aaaaaa', lw=0.5, ls='--', zorder=1)
        ax_bot.plot(X[mask], residual * 100, color=trace_color, lw=0.7, zorder=2)
        ax_bot.text(0.5, 1.0, f'MAE {mae*100:.2f}%' if mae is not None else 'not scored',
                    transform=ax_bot.transAxes, fontsize=8,
                    va='bottom', ha='center', color=trace_color)
        ax_bot.set_ylim(-r_max, r_max)
        ax_bot.yaxis.set_major_locator(ticker.MultipleLocator(50))
        ax_bot.spines[['top', 'right']].set_visible(False)
        ax_bot.xaxis.set_major_locator(ticker.MultipleLocator(5))
        ax_bot.tick_params(labelsize=8, length=2.5, pad=1.5)
        ax_bot.set_xlabel('Time (s)', fontsize=8, labelpad=1)
        if col == 0:
            ax_bot.set_ylabel('Resid. (%)', fontsize=8, labelpad=2)
        else:
            ax_bot.tick_params(labelleft=False)

    # Empty columns
    for col in range(len(results), n_cols):
        top_axes[col].set_axis_off()
        bot_axes[col].set_axis_off()
        # Anchor point to keep column in bbox
        top_axes[col].plot([10.5], [0.5], alpha=0, color='white')


fig.align_ylabels()

# Compute section boundaries for panel labels in composite
# get_tightbbox returns INCHES; get_position returns normalized (0-1) figure coords
fig.canvas.draw()
_renderer = fig.canvas.get_renderer()
_tb = fig.get_tightbbox(_renderer)   # inches
_dpi = 300
_pad_px = 0.05 * _dpi  # pad_inches * dpi
_fw = fig.get_figwidth(); _fh = fig.get_figheight()  # inches
_boundaries = {}
for si, SET_KEY in enumerate(SETS):
    _pos = set_first_top_axes[si].get_position()  # normalized figure coords
    # Convert axis top/left to saved-image pixels (origin = top-left of image)
    _y_px = (_tb.y1 - _pos.y1 * _fh) * _dpi + _pad_px
    _x_px = (_pos.x0 * _fw - _tb.x0) * _dpi + _pad_px
    _boundaries[SET_KEY] = {'y': int(_y_px), 'x': int(_x_px)}

os.makedirs(OUT_DIR, exist_ok=True)
with open(os.path.join(OUT_DIR, f'{STEM}_section_boundaries.json'), 'w') as _f:
    json.dump(_boundaries, _f)

out_path = os.path.join(OUT_DIR, f'{STEM}_combined_example.png')
fig.savefig(out_path, dpi=300, bbox_inches='tight', pad_inches=0.05)
plt.close()
print(f'Saved: {out_path}')

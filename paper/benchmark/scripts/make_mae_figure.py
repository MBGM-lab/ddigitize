"""
Manuscript-style MAE heatmap with detection counts.

3-panel layout: BW Dashed | BW Solid | Color
Rows = overlap level (A=none, B=partial, C=heavy)
Cols = n GT curves (2, 4, 8, 12)

Each cell (scored with scoring.score: one-to-one matching, MAE over each
trace's own x-range, traces covering < 50 % of a curve not matched):
  bold   -- mean MAE of matched curves (% of y-range)
  small  -- n_detected / n_expected  (red=over, blue=under, black=equal)
            and mean coverage of the expected curves (missing curves = 0 %)

Output: figures/mae_figure.png
"""

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from common.paths import FIGURES_DIR, MAE_DIR as OUT_DIR, TRACES_DIR

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import numpy as np

from common.traces import load_traces
from generate_figures import X
from common.scoring import score


OVERLAPS   = ['no_overlap', 'partial_overlap', 'heavy_overlap']
OV_LABELS  = ['WS', 'PO', 'HO']
SETS       = ['bw', 'bw_solid', 'color']
SET_LABELS = ['BW Dashed', 'BW Solid', 'Color']
N_CURVES   = [2, 4, 8, 12]
PREFIX     = {2: 'two', 4: 'four', 8: 'eight', 12: 'twelve'}


# ── Collect data ───────────────────────────────────────────────────────────────
# data[set_key][oi][ni] = (mean_mae, n_detected, n_expected)

data = {sk: [[None]*len(N_CURVES) for _ in OVERLAPS] for sk in SETS}

for sk in SETS:
    for oi, ov in enumerate(OVERLAPS):
        for ni, n in enumerate(N_CURVES):
            stem = f'{PREFIX[n]}_{ov}'
            json_path = os.path.join(TRACES_DIR, sk, f'{stem}_traces.json')
            if not os.path.exists(json_path):
                continue
            gt, traces = load_traces(stem, sk)
            valid = [tr for tr in traces if len(tr) >= 5]
            if not valid:
                continue
            r = score([(tr[:, 0], tr[:, 1]) for tr in valid], [(X, y) for y in gt])
            data[sk][oi][ni] = (r['mean_mae'], len(traces), n, r['mean_coverage'])
            print(f'  {sk}/{stem}: n_det={len(traces)}, mae={r["mean_mae"]:.2f}%, '
                  f'cov={r["mean_coverage"]:.0%}, missing={len(r["missing"])}, '
                  f'extra={len(r["extra"])}')

print('Data collected — plotting...')

# PLOS: Arial in figures (set only after the transforms above, which re-render
# the test figures with the default font)
plt.rcParams.update({'font.family': 'Arial', 'mathtext.fontset': 'custom', 'mathtext.rm': 'Arial', 'mathtext.it': 'Arial:italic', 'mathtext.bf': 'Arial:bold'})


# ── Plot ───────────────────────────────────────────────────────────────────────

VMAX = 20.0
cmap = mcolors.LinearSegmentedColormap.from_list('mae', ['#ffffff', '#fddbc7', '#f4a582', '#d6604d', '#b2182b'])

# Drawn at final print size (PLOS: 8-12 pt text)
fig, axes = plt.subplots(1, 3, figsize=(6.5, 2.7), sharey=True,
                         gridspec_kw={'wspace': 0.12, 'left': 0.06,
                                      'right': 0.89, 'top': 0.90, 'bottom': 0.15})
fig.patch.set_facecolor('white')

norm = mcolors.Normalize(vmin=0, vmax=VMAX)

for col, (sk, sk_lbl) in enumerate(zip(SETS, SET_LABELS)):
    ax = axes[col]
    mat = np.full((len(OVERLAPS), len(N_CURVES)), np.nan)
    for oi in range(len(OVERLAPS)):
        for ni in range(len(N_CURVES)):
            d = data[sk][oi][ni]
            if d is not None:
                mat[oi, ni] = d[0]

    im = ax.imshow(mat, cmap=cmap, norm=norm, aspect='auto')

    for oi in range(len(OVERLAPS)):
        for ni in range(len(N_CURVES)):
            d = data[sk][oi][ni]
            if d is None:
                continue
            mae, n_det, n_exp, cov = d
            # MAE label
            ax.text(ni, oi - 0.27, f'{mae:.1f}%',
                    ha='center', va='center', fontsize=8,
                    fontweight='bold', color='black')
            # Count label
            count_color = '#cc0000' if n_det > n_exp else ('#0055cc' if n_det < n_exp else 'black')
            ax.text(ni, oi + 0.03, f'{n_det}/{n_exp}',
                    ha='center', va='center', fontsize=8,
                    color=count_color)
            ax.text(ni, oi + 0.31, f'{cov:.0%}',
                    ha='center', va='center', fontsize=8, color='0.3')

    ax.set_xticks(range(len(N_CURVES)))
    ax.set_xticklabels([str(n) for n in N_CURVES], fontsize=8)
    ax.set_xlabel('Expected curves', fontsize=8, labelpad=2)
    ax.set_title(sk_lbl, fontsize=8, fontweight='bold', pad=3, loc='left')

    if col != 0:
        ax.tick_params(labelleft=False)

    for oi in range(len(OVERLAPS)):
        for ni in range(len(N_CURVES)):
            ax.add_patch(plt.Rectangle((ni-0.5, oi-0.5), 1, 1,
                         fill=False, edgecolor='#cccccc', linewidth=1.0))

    # panel border
    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_linewidth(1.2)
        spine.set_edgecolor('#888888')

# Set y-tick labels after loop so sharey doesn't wipe them
axes[0].set_yticks(range(len(OVERLAPS)))
axes[0].set_yticklabels(OV_LABELS, fontsize=8)

# colorbar
cbar_ax = fig.add_axes([0.905, 0.15, 0.015, 0.75])
cb = fig.colorbar(matplotlib.cm.ScalarMappable(norm=norm, cmap=cmap), cax=cbar_ax)
cb.set_ticks([0, 5, 10, 15, 20])
cb.set_label('MAE (% of y-range)', fontsize=8)
cb.ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f'{v:.0f}%'))
cb.ax.tick_params(labelsize=8, length=2)

os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(FIGURES_DIR, exist_ok=True)
out_path = os.path.join(FIGURES_DIR, 'mae_figure.png')

# Save x boundary of first heatmap panel for composite alignment
fig.canvas.draw()
_renderer = fig.canvas.get_renderer()
_tb = fig.get_tightbbox(_renderer)   # inches
_save_dpi = 300; _pad_inches = 0.1   # default pad for bbox_inches='tight'
_ax_win = axes[0].get_window_extent(_renderer)  # display pixels at display DPI
_disp_dpi = fig.get_dpi()
_x_px = int((_ax_win.x0 / _disp_dpi - _tb.x0) * _save_dpi + _pad_inches * _save_dpi)
with open(os.path.join(OUT_DIR, 'mae_figure_boundaries.json'), 'w') as _f:
    import json as _json
    _json.dump({'bw_x': _x_px}, _f)

fig.savefig(out_path, dpi=300, bbox_inches='tight')
plt.close()
print(f'Saved: {out_path}')

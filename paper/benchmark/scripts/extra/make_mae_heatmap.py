"""
MAE heatmap summarising all LineFormer results.

Rows:    12 figure types  (n_curves × overlap, grouped by n_curves)
Columns: 3 input styles   (bw / bw_solid / color)
Cell:    mean matched-GT MAE (%) across all traces for that (stem, style)

Output
------
  output/mae_barcharts/mae_heatmap.png
"""

import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', '..'), os.path.join(HERE, '..')]
from common.paths import MAE_DIR as OUT_DIR, TRACES_DIR

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from common.traces import load_traces
from generate_figures import X


OVERLAPS = ['no_overlap', 'partial_overlap', 'heavy_overlap']
OV_SHORT = ['No\noverlap', 'Partial\noverlap', 'Heavy\noverlap']
SETS     = ['bw', 'bw_solid', 'color']
SET_LABELS = ['BW\ndashed', 'BW\nsolid', 'Color']
N_CURVES = [2, 4, 8, 12]
PREFIX   = {2: 'two', 4: 'four', 8: 'eight', 12: 'twelve'}


def trace_mae(tr, gt):
    x_lo = max(tr[:,0].min(), X[0]); x_hi = min(tr[:,0].max(), X[-1])
    mask = (X >= x_lo) & (X <= x_hi)
    y_tr = np.interp(X[mask], tr[:,0], tr[:,1])
    return min(float(np.mean(np.abs(y_tr - yg[mask]))) for yg in gt) * 100


# ── Build matrix ───────────────────────────────────────────────────────────────
# rows: N_CURVES × OVERLAPS  (12 rows)
# cols: SETS                  (3 cols)

n_rows = len(N_CURVES) * len(OVERLAPS)   # 12
n_cols = len(SETS)                        # 3
matrix = np.full((n_rows, n_cols), np.nan)

row_labels = []
for ni, n in enumerate(N_CURVES):
    for oi, ov in enumerate(OVERLAPS):
        stem = f'{PREFIX[n]}_{ov}'
        row  = ni * len(OVERLAPS) + oi
        row_labels.append(f'{n} curves\n{OV_SHORT[oi]}')
        for ci, sk in enumerate(SETS):
            json_path = os.path.join(TRACES_DIR, sk, f'{stem}_traces.json')
            if not os.path.exists(json_path):
                continue
            gt, traces = load_traces(stem, sk)
            maes = [trace_mae(tr, gt) for tr in traces if len(tr) >= 5]
            if maes:
                matrix[row, ci] = np.mean(maes)

print('Matrix built.')


# ── Plot ───────────────────────────────────────────────────────────────────────

fig, ax = plt.subplots(figsize=(5, 9))
fig.patch.set_facecolor('white')

im = ax.imshow(matrix, aspect='auto', cmap='YlOrRd',
               vmin=0, vmax=np.nanpercentile(matrix, 95))

# cell annotations
for r in range(n_rows):
    for c in range(n_cols):
        v = matrix[r, c]
        if not np.isnan(v):
            # pick white or black text depending on cell brightness
            norm_v = v / np.nanpercentile(matrix, 95)
            txt_color = 'white' if norm_v > 0.6 else 'black'
            ax.text(c, r, f'{v:.2f}%', ha='center', va='center',
                    fontsize=8.5, color=txt_color, fontweight='bold')

# axes
ax.set_xticks(range(n_cols))
ax.set_xticklabels(SET_LABELS, fontsize=10)
ax.set_yticks(range(n_rows))
ax.set_yticklabels(row_labels, fontsize=8.5)

# separator lines between n_curves groups
for ni in range(1, len(N_CURVES)):
    y = ni * len(OVERLAPS) - 0.5
    ax.axhline(y, color='white', lw=2)

# colourbar
cbar = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
cbar.set_label('Mean MAE (% of y-range)', fontsize=9)

ax.set_title('LineFormer MAE — all conditions', fontsize=12, fontweight='bold', pad=10)
ax.tick_params(top=True, bottom=False, labeltop=True, labelbottom=False)
ax.xaxis.set_label_position('top')

fig.tight_layout()
os.makedirs(OUT_DIR, exist_ok=True)
out_path = os.path.join(OUT_DIR, 'mae_heatmap.png')
fig.savefig(out_path, dpi=150, bbox_inches='tight')
plt.close()
print(f'Saved: {out_path}')

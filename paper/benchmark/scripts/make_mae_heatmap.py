"""
MAE heatmap summarising all LineFormer results.

Rows:    12 figure types  (n_curves × overlap, grouped by n_curves)
Columns: 3 input styles   (bw / bw_solid / color)
Cell:    mean matched-GT MAE (%) across all traces for that (stem, style)

Output
------
  mae_barcharts/mae_heatmap.png
"""

import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np

from generate_figures import MULTI, STYLES, X, FIG_SIZE, FIG_DPI, overlap_metrics

TRACES_DIR = 'lineformer_results'
OUT_DIR    = 'mae_barcharts'

OVERLAPS = ['no_overlap', 'partial_overlap', 'heavy_overlap']
OV_SHORT = ['No\noverlap', 'Partial\noverlap', 'Heavy\noverlap']
SETS     = ['bw', 'bw_solid', 'color']
SET_LABELS = ['BW\ndashed', 'BW\nsolid', 'Color']
N_CURVES = [2, 4, 8, 12]
PREFIX   = {2: 'two', 4: 'four', 8: 'eight', 12: 'twelve'}


# ── Coordinate transform ───────────────────────────────────────────────────────

def build_transform(gt_curves, style_fn):
    n = len(gt_curves)
    _, score = overlap_metrics(gt_curves)
    fig, ax = plt.subplots(figsize=FIG_SIZE, dpi=FIG_DPI)
    fig.patch.set_facecolor('white'); ax.set_facecolor('white')
    ax.spines[['top', 'right']].set_visible(False)
    for i, (y, lbl) in enumerate(zip(gt_curves, [chr(65+i) for i in range(n)])):
        ax.plot(X, y, label=lbl, **style_fn(i, n))
    ax.set_xlabel('Time (s)'); ax.set_ylabel('Amplitude'); ax.set_xlim(-0.5, 10.5)
    ax.xaxis.set_major_locator(ticker.MultipleLocator(2))
    ax.xaxis.set_minor_locator(ticker.NullLocator())
    ax.yaxis.set_major_locator(ticker.MultipleLocator(0.2))
    ax.yaxis.set_minor_locator(ticker.NullLocator())
    ax.legend(loc='upper right', ncol=2 if n >= 8 else 1, fontsize='x-small')
    ax.set_title(f'{n} curves  |  overlap={score:.2f}')
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    tb = fig.get_tightbbox(renderer)
    pad_px = 0.1 * FIG_DPI; tb_x0_px = tb.x0 * FIG_DPI; tb_y1_px = tb.y1 * FIG_DPI
    trans_inv = ax.transData.inverted(); plt.close(fig)
    def convert(pts):
        return trans_inv.transform(np.column_stack(
            [(pts[:,0]-pad_px)+tb_x0_px, tb_y1_px-(pts[:,1]-pad_px)]))
    return convert

def load_traces(stem, set_key):
    gt = MULTI[stem]
    convert = build_transform(gt, STYLES[set_key])
    with open(os.path.join(TRACES_DIR, set_key, f'{stem}_traces.json')) as f:
        raw = json.load(f)
    out = []
    for ds in raw:
        pts = np.array([[p['x'], p['y']] for p in ds], dtype=float)
        d = convert(pts); order = np.argsort(d[:,0]); d = d[order]
        mask = (d[:,0] >= X[0]-0.05) & (d[:,0] <= X[-1]+0.05)
        d = d[mask]; d[:,0] = np.clip(d[:,0], X[0], X[-1])
        out.append(d)
    return gt, out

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

"""
Combined residual example: bw (top) and bw_solid (bottom) for one stem,
aligned in shared columns (bw has 4 traces, bw_solid has 5; bw col 5 = empty).

Usage:
  python make_residual_example.py [stem]
  default: four_partial_overlap

Output: residual_plots/<stem>_combined_example.png
"""

import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import matplotlib.ticker as ticker
import numpy as np

from generate_figures import MULTI, STYLES, X, FIG_SIZE, FIG_DPI, overlap_metrics
from scoring import score

TRACES_DIR = 'lineformer_results'
OUT_DIR    = 'residual_plots'

TRACE_COLORS = [
    '#e41a1c', '#377eb8', '#4daf4a', '#984ea3',
    '#ff7f00', '#f781bf', '#a65628', '#999999',
    '#17becf', '#bcbd22', '#9467bd', '#8c564b',
]

STEM = sys.argv[1] if len(sys.argv) > 1 else 'four_partial_overlap'
SETS = ['bw', 'bw_solid']
SET_LABELS = {'bw': 'BW Dashed', 'bw_solid': 'BW Solid'}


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
        disp_x = (pts[:,0]-pad_px)+tb_x0_px
        disp_y = tb_y1_px-(pts[:,1]-pad_px)
        return trans_inv.transform(np.column_stack([disp_x, disp_y]))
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

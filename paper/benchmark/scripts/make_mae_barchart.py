"""
MAE bar-chart summary for LineFormer, one figure per n-curves count.

For each of n_curves ∈ {2, 4, 8, 12} produces a bar chart with:
  - 3 overlap-level groups  (no / partial / heavy)
  - 3 bars per group        (bw / bw_solid / color)
  - bar height = mean matched-GT MAE across all traces for that (stem, style)
  - dots = individual trace MAEs (jittered)
  - bar label = mean value

Matching: each trace is assigned to the GT curve with minimum overall MAE
(independent per trace; same logic as make_residual_summary.py).

Output
------
  mae_barcharts/mae_ncurves_<N>.png   (4 files)
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np

from generate_figures import MULTI, STYLES, X, FIG_SIZE, FIG_DPI, overlap_metrics

TRACES_DIR = 'lineformer_results'
OUT_DIR    = 'mae_barcharts'

OVERLAPS   = ['no_overlap', 'partial_overlap', 'heavy_overlap']
OVERLAP_LABELS = ['No overlap', 'Partial overlap', 'Heavy overlap']
SETS       = ['bw', 'bw_solid', 'color']
SET_LABELS = ['BW dashed', 'BW solid', 'Color']
N_CURVES   = [2, 4, 8, 12]

# one colour per style
BAR_COLORS = ['#4393c3', '#2166ac', '#4dac26']

# ── Coordinate transform ───────────────────────────────────────────────────────

def build_transform(gt_curves, style_fn):
    n = len(gt_curves)
    _, score = overlap_metrics(gt_curves)
    fig, ax = plt.subplots(figsize=FIG_SIZE, dpi=FIG_DPI)
    fig.patch.set_facecolor('white')
    ax.set_facecolor('white')
    ax.spines[['top', 'right']].set_visible(False)
    for i, (y, lbl) in enumerate(zip(gt_curves, [chr(65 + i) for i in range(n)])):
        ax.plot(X, y, label=lbl, **style_fn(i, n))
    ax.set_xlabel('Time (s)')
    ax.set_ylabel('Amplitude')
    ax.set_xlim(-0.5, 10.5)
    ax.xaxis.set_major_locator(ticker.MultipleLocator(2))
    ax.xaxis.set_minor_locator(ticker.NullLocator())
    ax.yaxis.set_major_locator(ticker.MultipleLocator(0.2))
    ax.yaxis.set_minor_locator(ticker.NullLocator())
    ax.legend(loc='upper right', ncol=2 if n >= 8 else 1, fontsize='x-small')
    ax.set_title(f'{n} curves  |  overlap={score:.2f}')
    fig.canvas.draw()
    renderer  = fig.canvas.get_renderer()
    tb        = fig.get_tightbbox(renderer)
    pad_px    = 0.1 * FIG_DPI
    tb_x0_px  = tb.x0 * FIG_DPI
    tb_y1_px  = tb.y1 * FIG_DPI
    trans_inv = ax.transData.inverted()
    plt.close(fig)

    def convert(pts):
        disp_x = (pts[:, 0] - pad_px) + tb_x0_px
        disp_y = tb_y1_px - (pts[:, 1] - pad_px)
        return trans_inv.transform(np.column_stack([disp_x, disp_y]))

    return convert


def load_traces(stem, set_key):
    gt       = MULTI[stem]
    convert  = build_transform(gt, STYLES[set_key])
    with open(os.path.join(TRACES_DIR, set_key, f'{stem}_traces.json')) as f:
        raw = json.load(f)
    out = []
    for ds in raw:
        pts   = np.array([[p['x'], p['y']] for p in ds], dtype=float)
        d     = convert(pts)
        order = np.argsort(d[:, 0])
        d     = d[order]
        mask  = (d[:, 0] >= X[0] - 0.05) & (d[:, 0] <= X[-1] + 0.05)
        d     = d[mask]
        d[:, 0] = np.clip(d[:, 0], X[0], X[-1])
        out.append(d)
    return gt, out


def trace_mae(tr, gt):
    """MAE between trace and its nearest GT curve, as % of y-range (0–100)."""
    x_lo = max(tr[:, 0].min(), X[0])
    x_hi = min(tr[:, 0].max(), X[-1])
    mask = (X >= x_lo) & (X <= x_hi)
    y_tr = np.interp(X[mask], tr[:, 0], tr[:, 1])
    maes = [float(np.mean(np.abs(y_tr - yg[mask]))) for yg in gt]
    return min(maes) * 100


# ── Build data ─────────────────────────────────────────────────────────────────

# data[n][overlap][set_key] = list of per-trace MAEs
data = {n: {ov: {sk: [] for sk in SETS} for ov in OVERLAPS} for n in N_CURVES}

for n in N_CURVES:
    prefix = {2: 'two', 4: 'four', 8: 'eight', 12: 'twelve'}[n]
    for ov in OVERLAPS:
        stem = f'{prefix}_{ov}'
        for set_key in SETS:
            json_path = os.path.join(TRACES_DIR, set_key, f'{stem}_traces.json')
            if not os.path.exists(json_path):
                continue
            gt, traces = load_traces(stem, set_key)
            for tr in traces:
                if len(tr) >= 5:
                    data[n][ov][set_key].append(trace_mae(tr, gt))

print('Data loaded.')

# ── Plot ───────────────────────────────────────────────────────────────────────

os.makedirs(OUT_DIR, exist_ok=True)

for n in N_CURVES:
    fig, ax = plt.subplots(figsize=(10, 5))
    fig.patch.set_facecolor('white')

    n_sets   = len(SETS)
    bar_w    = 0.22
    group_w  = n_sets * bar_w + 0.15   # space between overlap groups
    rng      = np.random.default_rng(42)

    for ov_idx, (ov, ov_lbl) in enumerate(zip(OVERLAPS, OVERLAP_LABELS)):
        x_group = ov_idx * group_w
        for sk_idx, (sk, sk_lbl, color) in enumerate(zip(SETS, SET_LABELS, BAR_COLORS)):
            maes = data[n][ov][sk]
            if not maes:
                continue
            x_bar = x_group + sk_idx * bar_w
            mean_mae = float(np.mean(maes))

            ax.bar(x_bar, mean_mae, width=bar_w * 0.85,
                   color=color, zorder=2,
                   label=sk_lbl if ov_idx == 0 else '_nolegend_')

            # individual trace dots (jittered)
            jitter = rng.uniform(-bar_w * 0.3, bar_w * 0.3, len(maes))
            ax.scatter(x_bar + jitter, maes,
                       color='k', s=14, zorder=3, alpha=0.6)

            # mean annotation above bar
            ax.text(x_bar, mean_mae + ax.get_ylim()[1] * 0.01,
                    f'{mean_mae:.2f}%',
                    ha='center', va='bottom', fontsize=7.5, color='#333333')

        # overlap group label below x-axis
        x_mid = x_group + (n_sets - 1) * bar_w / 2
        ax.text(x_mid, -0.005, ov_lbl,
                ha='center', va='top', fontsize=9,
                transform=ax.get_xaxis_transform())

    ax.set_xlim(-bar_w, (len(OVERLAPS) - 1) * group_w + n_sets * bar_w + bar_w)
    ax.set_xticks([])
    ax.set_ylabel('MAE (% of y-range)', fontsize=10)
    ax.set_title(f'LineFormer accuracy — {n} curves', fontsize=12, fontweight='bold')
    ax.spines[['top', 'right', 'bottom']].set_visible(False)
    ax.yaxis.grid(True, linestyle='--', alpha=0.5, zorder=0)
    ax.set_axisbelow(True)
    ax.legend(fontsize=9, loc='upper left', framealpha=0.9)

    # re-annotate now that ylim is settled
    # (annotations placed above bars are already text objects; ylim may need a second pass)
    fig.tight_layout(rect=[0, 0.04, 1, 1])
    out_path = os.path.join(OUT_DIR, f'mae_ncurves_{n:02d}.png')
    fig.savefig(out_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f'Saved: {out_path}')

print(f'\nDone — 4 files in {OUT_DIR}/')

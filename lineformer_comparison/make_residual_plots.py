"""
Generate per-trace residual plots for all LineFormer results.

For each detected trace produces a 2-panel figure:
  - Top:    all GT curves (solid, coloured) + detected trace (black dashed)
  - Bottom: signed residual  y_trace(t) - y_GT_i(t)  for each GT curve i,
            legend shows the overall MAE for each GT curve

The residual panel reveals which GT curve the trace is tracking (residual ≈ 0)
and where the largest errors occur.

Output
------
  residual_plots/<stem>/<set_key>/trace_<ti>.png   (one file per trace)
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
OUT_DIR    = 'residual_plots'

GT_COLORS = [
    '#377eb8', '#4daf4a', '#a65628', '#999999',
    '#e41a1c', '#984ea3', '#ff7f00', '#f781bf',
    '#17becf', '#bcbd22', '#9467bd', '#8c564b',
]

STEMS = [
    'two_no_overlap',    'two_partial_overlap',    'two_heavy_overlap',
    'four_no_overlap',   'four_partial_overlap',   'four_heavy_overlap',
    'eight_no_overlap',  'eight_partial_overlap',  'eight_heavy_overlap',
    'twelve_no_overlap', 'twelve_partial_overlap', 'twelve_heavy_overlap',
]
SETS = ['bw', 'bw_solid', 'color']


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
    style_fn = STYLES[set_key]
    convert  = build_transform(gt, style_fn)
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


# ── Plot ───────────────────────────────────────────────────────────────────────

def plot_residuals(stem, set_key, ti, tr, gt):
    n_gt = len(gt)

    # Interpolate trace onto the common X grid (within the trace's x range)
    x_lo = max(tr[:, 0].min(), X[0])
    x_hi = min(tr[:, 0].max(), X[-1])
    mask_X = (X >= x_lo) & (X <= x_hi)
    X_plt  = X[mask_X]
    y_tr   = np.interp(X_plt, tr[:, 0], tr[:, 1])

    # Residuals and MAE for every GT curve
    residuals = []
    maes      = []
    for yg in gt:
        res = y_tr - yg[mask_X]
        residuals.append(res)
        maes.append(float(np.mean(np.abs(res))))

    ncols_leg = 2 if n_gt >= 8 else 1

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(9, 5.5), sharex=True,
        gridspec_kw={'height_ratios': [2, 1], 'hspace': 0.08},
    )
    fig.patch.set_facecolor('white')

    # ── Top: GT curves + trace ────────────────────────────────────────────────
    for gi, yg in enumerate(gt):
        ax1.plot(X, yg, color=GT_COLORS[gi % len(GT_COLORS)], lw=1.5,
                 alpha=0.75, zorder=2, label=chr(65 + gi))
    ax1.plot(tr[:, 0], tr[:, 1], color='black', lw=1.8, ls='--',
             alpha=0.9, zorder=4, label=f'LF {ti}')
    ax1.set_xlim(-0.5, 10.5)
    ax1.set_ylim(-0.05, 1.08)
    ax1.set_ylabel('Amplitude', fontsize=9)
    ax1.spines[['top', 'right']].set_visible(False)
    ax1.legend(fontsize=7, loc='upper right', ncol=ncols_leg)
    ax1.set_title(
        f'{stem}  |  {set_key}  |  trace {ti}',
        fontsize=9,
    )
    ax1.yaxis.set_major_locator(ticker.MultipleLocator(0.2))

    # ── Bottom: residuals ─────────────────────────────────────────────────────
    ax2.axhline(0, color='#aaaaaa', lw=0.8, ls='--', zorder=1)
    for gi, (res, mae) in enumerate(zip(residuals, maes)):
        ax2.plot(X_plt, res, color=GT_COLORS[gi % len(GT_COLORS)], lw=1.0,
                 alpha=0.85, zorder=2,
                 label=f'{chr(65 + gi)} MAE={mae:.4f}')

    ax2.set_xlim(-0.5, 10.5)
    ax2.set_xlabel('Time (s)', fontsize=9)
    ax2.set_ylabel('Residual', fontsize=9)
    ax2.spines[['top', 'right']].set_visible(False)
    ax2.legend(fontsize=6.5, loc='upper right', ncol=ncols_leg)
    ax2.xaxis.set_major_locator(ticker.MultipleLocator(2))

    # symmetric y limits for residual panel
    r_max = max(np.max(np.abs(r)) for r in residuals) * 1.15
    ax2.set_ylim(-r_max, r_max)

    fig.tight_layout()
    return fig


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    n_total = 0
    for stem in STEMS:
        for set_key in SETS:
            json_path = os.path.join(TRACES_DIR, set_key, f'{stem}_traces.json')
            if not os.path.exists(json_path):
                continue
            gt, traces = load_traces(stem, set_key)
            out_dir    = os.path.join(OUT_DIR, stem, set_key)
            os.makedirs(out_dir, exist_ok=True)

            for ti, tr in enumerate(traces):
                if len(tr) < 5:
                    continue
                fig = plot_residuals(stem, set_key, ti, tr, gt)
                fig.savefig(os.path.join(out_dir, f'trace_{ti:02d}.png'),
                            dpi=120, bbox_inches='tight')
                plt.close()
                n_total += 1

            if n_total % 50 == 0:
                print(f'  {n_total}...')

    print(f'Done — {n_total} files in {OUT_DIR}/')


if __name__ == '__main__':
    main()

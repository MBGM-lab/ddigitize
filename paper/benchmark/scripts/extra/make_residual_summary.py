"""
Generate per-(figure, style) residual summary plots with Hungarian-style GT matching.

For each (stem, set_key) produces a single figure where:
  - Each column = one detected trace
  - Top row: all GT curves (thin, coloured) + detected trace (black dashed)
             matched GT curve highlighted (thick, coloured, dashed)
  - Bottom row: signed residual  y_trace(t) - y_matched_GT(t)
               legend shows the matched GT label and overall MAE

Matching: for each trace, the GT curve with minimum overall MAE is chosen
(independent per trace; multiple traces may match the same GT curve).

Columns wrap at MAX_COLS per row-group so very wide figures are avoided.

Output
------
  output/residual_summary/<stem>_<set_key>.png   (one file per figure × style)
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', '..'), os.path.join(HERE, '..')]
from common.paths import OUTPUT_DIR, TRACES_DIR

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np

from common.traces import load_traces
from generate_figures import X

OUT_DIR    = os.path.join(OUTPUT_DIR, 'residual_summary')
MAX_COLS   = 5    # max trace columns per row-group before wrapping
COL_W      = 4.0  # inches per column
ROW_H      = 4.0  # inches per 2-row group (top + bottom)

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


# ── Analysis ───────────────────────────────────────────────────────────────────

def match_trace(tr, gt):
    """Return (matched_gt_index, residual_on_X, mae, X_valid_mask)."""
    x_lo = max(tr[:, 0].min(), X[0])
    x_hi = min(tr[:, 0].max(), X[-1])
    mask = (X >= x_lo) & (X <= x_hi)
    y_tr = np.interp(X[mask], tr[:, 0], tr[:, 1])
    maes = [float(np.mean(np.abs(y_tr - yg[mask]))) for yg in gt]
    best = int(np.argmin(maes))
    residual = y_tr - gt[best][mask]
    return best, residual, maes[best], mask


# ── Plotting ───────────────────────────────────────────────────────────────────

def plot_group(ax_top, ax_bot, ti, tr, gt, best, residual, mae, mask,
               is_first_col, is_last_row, r_max=None):
    """Fill one column (top + bottom axes) for a single trace."""
    n_gt = len(gt)

    # ── Top: GT curves (thin) + matched GT (thick dashed) + trace ─────────────
    for gi, yg in enumerate(gt):
        lw = 1.0; alpha = 0.4; zorder = 2
        ax_top.plot(X, yg, color=GT_COLORS[gi % len(GT_COLORS)],
                    lw=lw, alpha=alpha, zorder=zorder)
    # matched GT highlighted
    ax_top.plot(X, gt[best],
                color=GT_COLORS[best % len(GT_COLORS)],
                lw=2.0, ls='--', alpha=0.9, zorder=3,
                label=f'GT {chr(65 + best)}')
    # detected trace
    ax_top.plot(tr[:, 0], tr[:, 1],
                color='black', lw=1.6, ls='-',
                alpha=0.9, zorder=4, label=f'LF {ti}')

    ax_top.set_xlim(-0.5, 10.5)
    ax_top.set_ylim(-0.05, 1.08)
    ax_top.spines[['top', 'right']].set_visible(False)
    ax_top.set_title(f'trace {ti}', fontsize=9, pad=3)
    ax_top.yaxis.set_major_locator(ticker.MultipleLocator(0.2))
    ax_top.xaxis.set_major_locator(ticker.MultipleLocator(2))
    ax_top.tick_params(labelsize=7)
    if is_first_col:
        ax_top.set_ylabel('Amplitude', fontsize=9)
    ax_top.legend(fontsize=7, loc='upper right')

    # ── Bottom: residual ───────────────────────────────────────────────────────
    ax_bot.axhline(0, color='#aaaaaa', lw=0.8, ls='--', zorder=1)
    ax_bot.plot(X[mask], residual,
                color=GT_COLORS[best % len(GT_COLORS)], lw=1.2, zorder=2,
                label=f'{chr(65 + best)} MAE={mae:.4f}')
    if r_max is None:
        r_max = max(np.max(np.abs(residual)) * 1.2, 0.02)
    ax_bot.set_xlim(-0.5, 10.5)
    ax_bot.set_ylim(-r_max, r_max)
    ax_bot.spines[['top', 'right']].set_visible(False)
    ax_bot.xaxis.set_major_locator(ticker.MultipleLocator(2))
    ax_bot.tick_params(labelsize=7)
    ax_bot.legend(fontsize=7.5, loc='upper right')
    if is_first_col:
        ax_bot.set_ylabel('Residual', fontsize=9)
    if is_last_row:
        ax_bot.set_xlabel('Time (s)', fontsize=9)


def make_summary_figure(stem, set_key, gt, traces):
    """
    Build a figure with all valid traces as columns (wrapped at MAX_COLS).
    Returns the figure.
    """
    valid = [(ti, tr) for ti, tr in enumerate(traces) if len(tr) >= 5]
    if not valid:
        return None

    # Pre-compute match for every trace so we can sort
    matched = []
    for ti, tr in valid:
        best, residual, mae, mask = match_trace(tr, gt)
        matched.append((ti, tr, best, residual, mae, mask))

    # Sort by matched GT index (fast → slow), then by MAE (best first)
    matched.sort(key=lambda m: (m[2], m[4]))

    n_traces = len(matched)
    # wrap into groups of MAX_COLS; n_cols = width of the grid (may be < MAX_COLS for small figures)
    n_cols   = min(n_traces, MAX_COLS)
    groups   = [matched[i:i + n_cols] for i in range(0, n_traces, n_cols)]
    n_groups = len(groups)

    # 2 rows per group-block; residual rows share y within the same group
    n_rows = n_groups * 2
    fig_w  = max(COL_W * n_cols, 8)
    fig_h  = ROW_H * n_groups + 0.6
    fig, axes = plt.subplots(
        n_rows, n_cols,
        figsize=(fig_w, fig_h),
        squeeze=False,
        gridspec_kw={'height_ratios': [2, 1] * n_groups},
    )

    # shared residual y-limit per group (match already computed)
    group_r_max = []
    for group in groups:
        r_max = 0.02
        for _ti, _tr, _best, residual, _mae, _mask in group:
            r_max = max(r_max, np.max(np.abs(residual)) * 1.2)
        group_r_max.append(r_max)
    fig.patch.set_facecolor('white')

    for g_idx, group in enumerate(groups):
        row_top = g_idx * 2
        row_bot = g_idx * 2 + 1
        is_last_group = (g_idx == n_groups - 1)

        r_max = group_r_max[g_idx]
        for col_idx in range(n_cols):
            ax_top = axes[row_top, col_idx]
            ax_bot = axes[row_bot, col_idx]
            if col_idx < len(group):
                ti, tr, best, residual, mae, mask = group[col_idx]
                plot_group(ax_top, ax_bot, ti, tr, gt,
                           best, residual, mae, mask,
                           is_first_col=(col_idx == 0),
                           is_last_row=is_last_group,
                           r_max=r_max)
            else:
                # empty padding axes
                ax_top.set_visible(False)
                ax_bot.set_visible(False)

    fig.suptitle(f'{stem}  |  {set_key}', fontsize=10, fontweight='bold', y=1.005)
    fig.tight_layout(rect=[0, 0, 1, 1])
    return fig


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    n_total = 0
    for stem in STEMS:
        for set_key in SETS:
            json_path = os.path.join(TRACES_DIR, set_key, f'{stem}_traces.json')
            if not os.path.exists(json_path):
                continue
            gt, traces = load_traces(stem, set_key)
            fig = make_summary_figure(stem, set_key, gt, traces)
            if fig is None:
                continue
            out_path = os.path.join(OUT_DIR, f'{stem}_{set_key}.png')
            fig.savefig(out_path, dpi=100, bbox_inches='tight')
            plt.close()
            n_total += 1
            print(f'  {stem}/{set_key}')

    print(f'\nDone — {n_total} files in {OUT_DIR}/')


if __name__ == '__main__':
    main()

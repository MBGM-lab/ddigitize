"""
Render the LineFormer MAE heatmap (mae_heatmap.png).

Reads lineformer_mae.csv produced by run_lineformer_mae.py and writes a
three-panel heatmap matching the layout of quality_heatmap.png.

Each cell shows:
  bold   -- MAE as a percentage of the full amplitude range (0–1)
  small  -- detected / expected  (over-detection visible as n > expected)

Usage:
  python make_mae_heatmap.py \\
      [--input  lineformer_results/lineformer_mae.csv] \\
      [--output lineformer_results]
"""

import argparse
import csv
import os

import matplotlib
matplotlib.use('Agg')
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
import numpy as np

SETS       = ['bw', 'bw_solid', 'color']
SET_LABELS = {'bw': 'BW Dashed', 'bw_solid': 'BW Solid', 'color': 'Color'}
COUNTS     = [2, 4, 8, 12]
OVERLAPS   = ['none', 'partial', 'heavy']
OV_LABELS  = {'none': 'A', 'partial': 'B', 'heavy': 'C'}


def load_csv(path):
    data = {s: {n: {o: None for o in OVERLAPS} for n in COUNTS} for s in SETS}
    with open(path) as f:
        for row in csv.DictReader(f):
            s   = row['set']
            n   = int(row['n_expected'])
            ov  = row['overlap']
            mae = row['mae_mean']
            if n in COUNTS:
                data[s][n][ov] = {
                    'n_detected': int(row['n_detected']),
                    'n_expected': n,
                    'mae':        float(mae) if mae != '' else float('nan'),
                    'mae_missed': int(row['mae_missed']),
                }
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--input',
                        default='/home/HDD-drive/Repos/lineformer_results/lineformer_mae.csv')
    parser.add_argument('--output',
                        default='/home/HDD-drive/Repos/Bezier_curve_and_svgpathtool/App/Manuscript/Figures')
    args = parser.parse_args()

    data = load_csv(args.input)

    plt.rcParams.update({'font.family': 'sans-serif'})
    mae_cmap = mcolors.LinearSegmentedColormap.from_list(
        'mae', ['#f5f7fa', '#fdd0a2', '#e34948'])

    fig, axes = plt.subplots(1, 3, figsize=(10.5, 3.4), sharey=True,
                             gridspec_kw={'right': 0.91})
    fig.patch.set_facecolor('white')
    cbar_ax = fig.add_axes([0.93, 0.18, 0.020, 0.62])

    vmax = 0.14   # 14 % — matches the observed range

    for ax, set_key in zip(axes, SETS):
        mae_mat = np.full((len(OVERLAPS), len(COUNTS)), np.nan)
        for i, ov in enumerate(OVERLAPS):
            for j, n in enumerate(COUNTS):
                d = data[set_key][n][ov]
                if d is not None and not np.isnan(d['mae']):
                    mae_mat[i, j] = d['mae']

        im = ax.imshow(mae_mat, cmap=mae_cmap, vmin=0, vmax=vmax, aspect='auto')

        for i in range(len(OVERLAPS)):
            for j in range(len(COUNTS)):
                d = data[set_key][COUNTS[j]][OVERLAPS[i]]
                if d is None:
                    continue

                mae_pct = d['mae'] * 100 if not np.isnan(d['mae']) else float('nan')
                det, exp = d['n_detected'], d['n_expected']

                # Bold line: MAE %
                ax.text(j, i - 0.08, f'{mae_pct:.1f}%',
                        ha='center', va='center',
                        fontsize=10, color='#0c1117', fontweight='bold')

                # Small line: detected / expected  (flag over/under detection)
                det_label = f'{det}/{exp}'
                if det > exp:
                    det_color = '#c62828'   # red for over-detection
                elif det < exp:
                    det_color = '#1565c0'   # blue for under-detection
                else:
                    det_color = '#0c1117'

                ax.text(j, i + 0.30, det_label,
                        ha='center', va='center',
                        fontsize=7.5, color=det_color, alpha=0.92,
                        fontweight='bold' if det != exp else 'normal')

        ax.set_xticks(range(len(COUNTS)))
        ax.set_xticklabels([str(n) for n in COUNTS], fontsize=9)
        ax.set_xlabel('Expected curves', fontsize=9, labelpad=4)
        ax.set_title(SET_LABELS[set_key], fontsize=11, fontweight='600',
                     pad=7, loc='left')

        if ax is axes[0]:
            ax.set_yticks(range(len(OVERLAPS)))
            ax.set_yticklabels([OV_LABELS[o] for o in OVERLAPS],
                               fontsize=11, fontweight='bold')

        for i in range(len(OVERLAPS)):
            for j in range(len(COUNTS)):
                ax.add_patch(plt.Rectangle(
                    (j - 0.5, i - 0.5), 1, 1,
                    fill=False, edgecolor='white', linewidth=1.5))

    cb = fig.colorbar(im, cax=cbar_ax)
    cb.set_label('MAE\n(fraction of y-range)', fontsize=8)
    cb.ax.yaxis.set_major_formatter(
        matplotlib.ticker.FuncFormatter(lambda v, _: f'{v*100:.0f}%'))
    cb.ax.tick_params(labelsize=8)

    fig.suptitle(
        'Tracing accuracy: MAE vs ground truth  '
        '(small text = detected/expected, red = over-detected, blue = under-detected)',
        fontsize=9, y=1.02, x=0.45)

    plt.tight_layout()
    os.makedirs(args.output, exist_ok=True)
    out = os.path.join(args.output, 'mae_heatmap.png')
    fig.savefig(out, format='png', bbox_inches='tight', dpi=150)
    plt.close()
    print(f'Saved: {out}')


if __name__ == '__main__':
    main()

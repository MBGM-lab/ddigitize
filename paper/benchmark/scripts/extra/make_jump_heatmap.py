"""
Regenerate the LineFormer jump/transition heatmap using the corrected algorithm
(crossing suppression + min-settle threshold from make_jump_plots_v2.py).

Two 3×3 panel grids saved to output/jump_plots/transition_heatmap.png:
  Top:    mean confirmed jumps / trace
  Bottom: mean transition region duration / trace (s)

Rows = overlap level (none / partial / heavy)
Cols = n GT curves (2 / 4 / 8 / 12)
Panels = style (BW Dashed / BW Solid / Color)
"""

import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', '..'), os.path.join(HERE, '..')]
from common.paths import OUTPUT_DIR, TRACES_DIR

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import numpy as np

from common.jumps import (
    find_gt_crossings,
    find_transition_regions,
    get_jumps,
    merge_short_runs,
    pure_labels,
    remove_bounces,
    remove_crossing_transitions,
)
from common.traces import load_traces

OUT_PATH   = os.path.join(OUTPUT_DIR, 'jump_plots', 'transition_heatmap.png')


SETS       = ['bw', 'bw_solid', 'color']
SET_LABELS = ['BW Dashed', 'BW Solid', 'Color']
N_CURVES   = [2, 4, 8, 12]
OVERLAPS   = ['no_overlap', 'partial_overlap', 'heavy_overlap']
OV_LABELS  = ['A (none)', 'B (partial)', 'C (heavy)']
PREFIX     = {2: 'two', 4: 'four', 8: 'eight', 12: 'twelve'}


def trace_metrics(tr, gt, gt_crossings):
    pure = pure_labels(tr, gt)
    tregions = find_transition_regions(pure, tr[:,0])
    clean = remove_bounces(merge_short_runs(pure, tr[:,0]), tr[:,0])
    clean2 = remove_crossing_transitions(clean, tr[:,0], gt_crossings)
    n_jumps = len(get_jumps(clean2))
    turb_t  = sum(x1-x0 for x0,x1,_ in tregions)
    return n_jumps, turb_t


# ── Collect data ───────────────────────────────────────────────────────────────

# results[set_key][ov_idx][n_idx] = (mean_jumps, mean_turb, n_traces)
results = {sk: [[None]*len(N_CURVES) for _ in OVERLAPS] for sk in SETS}

for sk in SETS:
    for oi, ov in enumerate(OVERLAPS):
        for ni, n in enumerate(N_CURVES):
            stem = f'{PREFIX[n]}_{ov}'
            json_path = os.path.join(TRACES_DIR, sk, f'{stem}_traces.json')
            if not os.path.exists(json_path):
                continue
            gt, traces = load_traces(stem, sk)
            gt_crossings = find_gt_crossings(gt)
            jumps_list = []; turb_list = []
            for tr in traces:
                if len(tr) < 5: continue
                nj, tt = trace_metrics(tr, gt, gt_crossings)
                jumps_list.append(nj); turb_list.append(tt)
            if jumps_list:
                results[sk][oi][ni] = (np.mean(jumps_list), np.mean(turb_list), len(jumps_list))
            print(f'  {sk}/{stem}: {len(jumps_list)} traces, '
                  f'mean jumps={np.mean(jumps_list):.1f}, '
                  f'mean turb={np.mean(turb_list):.2f}s')

print('Data collected — plotting...')


# ── Plot ───────────────────────────────────────────────────────────────────────

jump_cmap = mcolors.LinearSegmentedColormap.from_list('jump', ['#eaf4fb','#2b7bba','#08306b'])
turb_cmap = mcolors.LinearSegmentedColormap.from_list('turb', ['#fff5eb','#fd8d3c','#b30000'])

fig, axes = plt.subplots(2, 3, figsize=(15, 7.5))
fig.patch.set_facecolor('white')
fig.subplots_adjust(right=0.88)
fig.suptitle(
    'LineFormer transition metrics  (merge<0.1s, bounce<0.3s, crossing-suppressed)\n'
    'Top: confirmed jumps per trace   |   Bottom: transition region duration per trace (s)',
    fontsize=10, y=1.01
)

vmax_jump = max(r[0] for sk in SETS for oi in range(len(OVERLAPS))
                for ni in range(len(N_CURVES)) if (r := results[sk][oi][ni]) is not None)
vmax_turb = max(r[1] for sk in SETS for oi in range(len(OVERLAPS))
                for ni in range(len(N_CURVES)) if (r := results[sk][oi][ni]) is not None)

for col, sk in enumerate(SETS):
    for row, (cmap, vmax, unit) in enumerate([(jump_cmap, vmax_jump, ''),
                                               (turb_cmap, vmax_turb, 's')]):
        ax = axes[row, col]
        mat = np.full((len(OVERLAPS), len(N_CURVES)), np.nan)
        counts = np.full((len(OVERLAPS), len(N_CURVES)), 0, dtype=int)
        for oi in range(len(OVERLAPS)):
            for ni in range(len(N_CURVES)):
                r = results[sk][oi][ni]
                if r is not None:
                    mat[oi, ni] = r[row]
                    counts[oi, ni] = r[2]

        im = ax.imshow(mat, cmap=cmap, vmin=0, vmax=vmax, aspect='auto')

        for oi in range(len(OVERLAPS)):
            for ni in range(len(N_CURVES)):
                v = mat[oi, ni]
                if np.isnan(v): continue
                norm_v = v / vmax if vmax > 0 else 0
                txt_color = 'white' if norm_v > 0.55 else 'black'
                val_str = f'{v:.1f}{unit}'
                ax.text(ni, oi-0.14, val_str, ha='center', va='center',
                        fontsize=11, color=txt_color, fontweight='bold')
                ax.text(ni, oi+0.28, f'n={counts[oi,ni]}', ha='center', va='center',
                        fontsize=8, color=txt_color, alpha=0.85)

        ax.set_xticks(range(len(N_CURVES)))
        ax.set_xticklabels([str(n) for n in N_CURVES], fontsize=9)
        ax.set_xlabel('GT curves', fontsize=9)
        if col == 0:
            ax.set_yticks(range(len(OVERLAPS)))
            ax.set_yticklabels(OV_LABELS, fontsize=10, fontweight='bold')
        else:
            ax.set_yticks([])

        if row == 0:
            ax.set_title(SET_LABELS[col], fontsize=12, fontweight='bold', pad=8)

        # cell borders
        for oi in range(len(OVERLAPS)):
            for ni in range(len(N_CURVES)):
                ax.add_patch(plt.Rectangle((ni-0.5, oi-0.5), 1, 1,
                             fill=False, edgecolor='white', linewidth=1.5))

# colorbars
cbar_ax_top = fig.add_axes([0.90, 0.54, 0.018, 0.36])
cbar_ax_bot = fig.add_axes([0.90, 0.10, 0.018, 0.36])
fig.colorbar(matplotlib.cm.ScalarMappable(
    norm=mcolors.Normalize(0, vmax_jump), cmap=jump_cmap),
    cax=cbar_ax_top, label='Mean jumps / trace')
fig.colorbar(matplotlib.cm.ScalarMappable(
    norm=mcolors.Normalize(0, vmax_turb), cmap=turb_cmap),
    cax=cbar_ax_bot, label='Mean transition region (s) / trace')

os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
fig.savefig(OUT_PATH, dpi=150, bbox_inches='tight')
plt.close()
print(f'Saved: {OUT_PATH}')

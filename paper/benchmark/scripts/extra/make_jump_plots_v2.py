"""
Generate per-trace jump plots with GT-crossing suppression for all LineFormer results.

Same as make_jump_plots.py but additionally suppresses false-positive jumps that
occur near GT curve crossings, using two-condition filtering:
  1. The jump A→B must occur within CROSS_WINDOW seconds of a real GT A-B crossing
     (crossings at x < MIN_CROSS_X are ignored — all curves start at 0 and cross
     trivially there, which would falsely suppress early real jumps)
  2. The trace settles on the new curve for less than MIN_SETTLE seconds
     (a genuinely settled trace stays longer, so crossing-induced flips are short)

Suppression is iterative (re-merge): after absorbing a crossing-induced segment,
the resulting label sequence is re-checked, which eliminates the return leg
(e.g. E→D after D→E is suppressed because E was absorbed back into D).

Output
------
  output/jump_plots_v2/<stem>/<set_key>/trace_<ti>.png   (one file per trace)
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', '..'), os.path.join(HERE, '..')]
from common.paths import OUTPUT_DIR, TRACES_DIR

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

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
from generate_figures import MULTI, X


OUT_DIR    = os.path.join(OUTPUT_DIR, 'jump_plots_v2')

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


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    n_total = 0
    for stem in STEMS:
        gt_crossings = find_gt_crossings(MULTI[stem])
        for set_key in SETS:
            json_path = os.path.join(TRACES_DIR, set_key, f'{stem}_traces.json')
            if not os.path.exists(json_path):
                continue
            gt, traces = load_traces(stem, set_key)
            n_gt       = len(gt)
            out_dir    = os.path.join(OUT_DIR, stem, set_key)
            os.makedirs(out_dir, exist_ok=True)

            for ti, tr in enumerate(traces):
                if len(tr) < 5:
                    continue
                pure     = pure_labels(tr, gt)
                tregions = find_transition_regions(pure, tr[:, 0])
                clean    = remove_bounces(merge_short_runs(pure, tr[:, 0]), tr[:, 0])
                clean2   = remove_crossing_transitions(clean, tr[:, 0], gt_crossings)
                jumps    = get_jumps(clean2)
                n_sup    = len(get_jumps(clean)) - len(jumps)

                fig, ax = plt.subplots(figsize=(8, 4))
                fig.patch.set_facecolor('white')

                for gi, yg in enumerate(gt):
                    ax.plot(X, yg, color=GT_COLORS[gi % len(GT_COLORS)], lw=1.5, ls='-',
                            alpha=0.75, zorder=2, label=f'GT {chr(65 + gi)}')

                for x0, x1, gts in tregions:
                    ax.axvspan(x0, x1, color='#ffe680', alpha=0.5, zorder=3)
                    ax.text((x0 + x1) / 2, 0.02,
                            'transition\n' + ','.join(chr(65 + g) for g in gts),
                            transform=ax.get_xaxis_transform(), fontsize=5.5,
                            color='#7a6000', ha='center', va='bottom',
                            bbox=dict(boxstyle='round,pad=0.1', fc='#fffde0',
                                      ec='#c8a800', alpha=0.85))

                ax.plot(tr[:, 0], tr[:, 1], color='black', lw=1.6, ls='--',
                        alpha=0.9, zorder=4, label=f'LF trace {ti}')

                for si, (pt_idx, frm, to) in enumerate(jumps):
                    xj   = tr[pt_idx, 0]
                    ypos = 0.97 - 0.09 * (si % 6)
                    ax.axvline(xj, color='red', lw=1.1, ls='-', alpha=0.8, zorder=5)
                    ax.text(xj + 0.1, ypos, f'{chr(65 + frm)}→{chr(65 + to)}',
                            transform=ax.get_xaxis_transform(), fontsize=8, color='red',
                            va='top', ha='left',
                            bbox=dict(boxstyle='round,pad=0.1', fc='white', ec='none', alpha=0.7))

                ax.set_xlim(-0.5, 10.5)
                ax.set_ylim(-0.05, 1.08)
                ax.set_xlabel('Time (s)', fontsize=9)
                ax.set_ylabel('Amplitude', fontsize=9)
                ax.spines[['top', 'right']].set_visible(False)
                ax.legend(fontsize=7, loc='upper right', ncol=2 if n_gt >= 8 else 1)

                turb_t = sum(x1 - x0 for x0, x1, _ in tregions)
                jstr   = ', '.join(f'{chr(65+f)}→{chr(65+t)}' for _, f, t in jumps) or 'none'
                ax.set_title(
                    f'{stem}  |  {set_key}  |  trace {ti}\n'
                    f'jumps: {jstr}   suppressed: {n_sup}   transition region: {turb_t:.2f}s',
                    fontsize=8.5,
                )
                fig.tight_layout()
                fig.savefig(os.path.join(out_dir, f'trace_{ti:02d}.png'),
                            dpi=120, bbox_inches='tight')
                plt.close()
                n_total += 1

    print(f'Done — {n_total} files in {OUT_DIR}/')


if __name__ == '__main__':
    main()

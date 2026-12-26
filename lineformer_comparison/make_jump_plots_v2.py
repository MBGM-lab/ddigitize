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
  jump_plots_v2/<stem>/<set_key>/trace_<ti>.png   (one file per trace)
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

MERGE_SPAN   = 0.1   # merge runs shorter than this (seconds)
BOUNCE_SPAN  = 0.3   # remove A→B→A if B span < this (seconds)
TURB_MIN_GT  = 2     # min distinct GT curves to call a region a transition region
CROSS_WINDOW = 0.5   # seconds: a jump must be within this of a GT crossing to be suppressed
MIN_CROSS_X  = 0.5   # ignore GT crossings at x < this (all curves start at 0 — trivial)
MIN_SETTLE   = 1.0   # seconds: only suppress if the trace settled < this long on the new curve

TRACES_DIR = 'lineformer_results'
OUT_DIR    = 'jump_plots_v2'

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
    # Render at FIG_DPI so tight bbox matches the saved PNG exactly (scale = 1)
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
        # Slightly wider clip so edge points just outside [0,10] aren't lost
        mask = (d[:, 0] >= X[0] - 0.05) & (d[:, 0] <= X[-1] + 0.05)
        d    = d[mask]
        d[:, 0] = np.clip(d[:, 0], X[0], X[-1])
        out.append(d)
    return gt, out


# ── GT-assignment helpers ──────────────────────────────────────────────────────

def pure_labels(tr, gt):
    x, y  = tr[:, 0], tr[:, 1]
    gt_y  = np.stack([np.interp(x, X, yg) for yg in gt], axis=1)
    return np.abs(y[:, None] - gt_y).argmin(axis=1)


def get_runs(labels, x):
    runs = []
    i = 0
    while i < len(labels):
        j = i
        while j < len(labels) and labels[j] == labels[i]:
            j += 1
        runs.append([i, j, int(labels[i])])
        i = j
    return runs


def find_transition_regions(pure, x):
    runs    = get_runs(pure, x)
    regions = []
    i = 0
    while i < len(runs):
        s, e, lbl = runs[i]
        if x[e - 1] - x[s] < MERGE_SPAN:
            j   = i
            gts = set()
            while j < len(runs) and x[runs[j][1] - 1] - x[runs[j][0]] < MERGE_SPAN:
                gts.add(runs[j][2])
                j += 1
            if len(gts) >= TURB_MIN_GT:
                regions.append((x[runs[i][0]], x[runs[j - 1][1] - 1], sorted(gts)))
            i = j
        else:
            i += 1
    return regions


def merge_short_runs(labels, x):
    labels = labels.copy()
    while True:
        runs = get_runs(labels, x)
        best_ri, best_span = None, MERGE_SPAN
        for ri, (s, e, lbl) in enumerate(runs):
            span = x[e - 1] - x[s]
            if span < best_span:
                best_span = span
                best_ri   = ri
        if best_ri is None:
            break
        s, e, _ = runs[best_ri]
        prev_span = (x[runs[best_ri - 1][1] - 1] - x[runs[best_ri - 1][0]]) if best_ri > 0 else -1
        next_span = (x[runs[best_ri + 1][1] - 1] - x[runs[best_ri + 1][0]]) if best_ri < len(runs) - 1 else -1
        if best_ri == 0:
            replace = runs[1][2]
        elif best_ri == len(runs) - 1:
            replace = runs[-2][2]
        elif prev_span >= next_span:
            replace = runs[best_ri - 1][2]
        else:
            replace = runs[best_ri + 1][2]
        labels[s:e] = replace
    return labels


def remove_bounces(labels, x):
    labels  = labels.copy()
    changed = True
    while changed:
        changed = False
        runs    = get_runs(labels, x)
        for ri in range(1, len(runs) - 1):
            s, e, lbl = runs[ri]
            if runs[ri - 1][2] == runs[ri + 1][2] and lbl != runs[ri - 1][2]:
                if x[e - 1] - x[s] < BOUNCE_SPAN:
                    labels[s:e] = runs[ri - 1][2]
                    changed     = True
                    break
    return labels


def get_jumps(cleaned):
    return [
        (i + 1, int(cleaned[i]), int(cleaned[i + 1]))
        for i in range(len(cleaned) - 1)
        if cleaned[i + 1] != cleaned[i]
    ]


# ── GT crossing suppression ────────────────────────────────────────────────────

def find_gt_crossings(gt):
    """Return (gi, gj, x_cross) for all pairs, excluding trivial x≈0 start crossings."""
    crossings = []
    gt_arr    = np.array(gt)
    for i in range(len(gt)):
        for j in range(i + 1, len(gt)):
            diff = gt_arr[i] - gt_arr[j]
            for k in np.where(np.diff(np.sign(diff)))[0]:
                d0, d1  = diff[k], diff[k + 1]
                x_cross = X[k] - d0 * (X[k + 1] - X[k]) / (d1 - d0)
                if x_cross >= MIN_CROSS_X:
                    crossings.append((i, j, x_cross))
    return crossings


def remove_crossing_transitions(labels, x, gt_crossings):
    """
    Iteratively re-merge segments that:
      (a) transition from a GT curve whose pair has a real crossing within CROSS_WINDOW, AND
      (b) settle on the new curve for less than MIN_SETTLE seconds.
    Re-merging cascade: after absorbing D→E, E→D disappears because E is now D.
    """
    labels  = labels.copy()
    changed = True
    while changed:
        changed = False
        runs    = get_runs(labels, x)
        for ri in range(1, len(runs)):
            s, e, lbl     = runs[ri]
            prev_lbl      = runs[ri - 1][2]
            settle_span   = x[e - 1] - x[s]
            if settle_span >= MIN_SETTLE:
                continue
            is_cross = any(
                {gi, gj} == {prev_lbl, lbl} and abs(x_c - x[s]) < CROSS_WINDOW
                for gi, gj, x_c in gt_crossings
            )
            if is_cross:
                labels[s:e] = prev_lbl
                changed     = True
                break
    return labels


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

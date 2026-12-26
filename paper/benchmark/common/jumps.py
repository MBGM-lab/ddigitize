"""
Detect jumps of a trace between ground-truth (GT) curves, with suppression of
false positives near GT crossings. See NOTES.md for the algorithm.
"""
import numpy as np

from generate_figures import X

MERGE_SPAN   = 0.1   # merge runs shorter than this (seconds)
BOUNCE_SPAN  = 0.3   # remove A→B→A if B span < this (seconds)
TURB_MIN_GT  = 2     # min distinct GT curves to call a region a transition region
CROSS_WINDOW = 0.5   # seconds: a jump must be within this of a GT crossing to be suppressed
MIN_CROSS_X  = 0.5   # ignore GT crossings at x < this (all curves start at 0 — trivial)
MIN_SETTLE   = 1.0   # seconds: only suppress if the trace settled < this long on the new curve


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

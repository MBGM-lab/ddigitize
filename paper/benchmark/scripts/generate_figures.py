"""
Generate synthetic multi-curve line chart figures for evaluating automated
line-extraction methods (e.g. LineFormer).

Three curve families span a range of visual overlap:
  no_overlap      -- sigmoid step functions at distinct y-bands (zero overlap)
  partial_overlap -- alpha-function waveforms (t·exp(-t/τ)) with varying τ and
                     amplitude, all starting at t=0
  heavy_overlap   -- exponential decays with τ in [1.5, 3.45] and amplitude
                     in [1.0, 0.88]

Three visual styles are produced for each figure:
  color    -- distinct solid colours
  bw       -- grayscale with varied line styles (solid/dashed/dotted/dash-dot)
  bw_solid -- solid black lines, uniform line width

Additionally, annotated versions mark overlap regions in red. They are a visual
check only and are kept apart from the test images.
An overlap_scores.csv is written with per-figure metrics.

Usage:
  python generate_figures.py [--out OUT_DIR] [--annotated-out DIR]
  (defaults: data/images and output/annotated)
"""

import sys
import argparse
import csv
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from common.paths import IMAGES_DIR, OUTPUT_DIR

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np

# ── Global parameters ──────────────────────────────────────────────────────────
OVERLAP_THRESHOLD = 0.02   # fraction of y-range: curves within this are "overlapping"
N_SAMPLES         = 500    # number of x-points used for overlap metric
FIG_DPI           = 150
FIG_SIZE          = (6, 4)

X = np.linspace(0, 10, N_SAMPLES)


# ── Curve families ─────────────────────────────────────────────────────────────

def make_separated_traces(n):
    """
    n sigmoid step functions at distinct y-bands — guaranteed zero overlap.
    Each curve rises from the bottom of its band to the top via a sigmoid,
    with the step centred at a different x position per curve.
    Returned highest-level first so curve A is the topmost trace.
    """
    band      = 1.0 / n
    margin    = 0.08 * band          # gap scales with band; larger for small n
    step      = band - 2 * margin
    # steepness tied to centre spacing so transitions sharpen as n grows
    steepness = min(0.5, 0.333 * (3.0 / max(n - 1, 1)) ** 0.08)
    centers   = np.linspace(1.5, 8.5, n)
    ys = []
    for i in range(n):
        baseline = i * band + margin
        y = baseline + step / (1.0 + np.exp(-(X - centers[i]) / steepness))
        ys.append(y)
    return list(reversed(ys))  # highest y first → curve A


def make_partial_overlap_alpha(n):
    """
    n alpha-function waveforms y = t·exp(−t/τ), all starting at t=0.
    τ ranges from 1.5 (fastest, peaks early) to 7.0 (slowest, peaks late).
    Peak amplitude decreases linearly from 1.0 to 0.5 with increasing τ.
    """
    taus = np.linspace(1.5, 7.0, n)
    amps = np.linspace(1.0, 0.5, n)
    ys = []
    for tau, amp in zip(taus, amps):
        y = X * np.exp(-X / tau)
        ys.append(amp * y / y.max())
    return ys  # fastest (smallest τ, highest amplitude) first → curve A


def make_heavy_overlap_expdecay(n):
    """
    n exponential decays, τ evenly spaced over [1.5, 3.45].  Amplitude
    decreases linearly from 1.0 to 0.88 with τ, so only the fastest curve
    (A, τ=1.5) passes through (0, 1); the slowest (τ=3.45) starts at 0.88.
    Curves cross each other near t=0, producing heavy visual overlap.
    """
    taus = np.linspace(1.5, 3.45, n)
    amps = np.linspace(1.0, 0.88, n)
    return [amp * np.exp(-X / tau) for amp, tau in zip(amps, taus)]


# ── Figure catalogue ───────────────────────────────────────────────────────────

SINGLES = {
    'single_sigmoid':  [1.0 / (1.0 + np.exp(-(X - 5.0) / 0.5))],
    'single_expdecay': [np.exp(-X / 2.0)],
    'single_alpha':    [X * np.exp(-X / 2.0) / (2.0 * np.exp(-1.0))],
}

MULTI = {}
for _n, _prefix in [(2, 'two'), (4, 'four'), (8, 'eight'), (12, 'twelve')]:
    MULTI[f'{_prefix}_no_overlap']      = make_separated_traces(_n)
    MULTI[f'{_prefix}_partial_overlap'] = make_partial_overlap_alpha(_n)
    MULTI[f'{_prefix}_heavy_overlap']   = make_heavy_overlap_expdecay(_n)

ALL_FIGURES = {**SINGLES, **MULTI}


# ── Visual style functions ─────────────────────────────────────────────────────

_COLORS = ['#377eb8', '#4daf4a', '#a65628', '#999999', '#e41a1c',
           '#984ea3', '#ff7f00', '#f781bf', '#1b9e77', '#d95f02',
           '#66c2a5', '#fc8d62']

_LINESTYLES = ['-', '--', ':', '-.']


def _gray(i, n):
    """Shade from black (i=0) to mid-gray (i=n-1)."""
    return str(round(i / max(n - 1, 1) * 0.72, 3))


def color_style(i, n):
    return dict(color=_COLORS[i % len(_COLORS)], lw=1.8, ls='-')


def bw_style(i, n):
    return dict(color=_gray(i, n), lw=1.8, ls=_LINESTYLES[i % len(_LINESTYLES)])


def bw_solid_style(i, n):
    return dict(color='black', lw=1.8, ls='-')


STYLES = {
    'color':    color_style,
    'bw':       bw_style,
    'bw_solid': bw_solid_style,
}


# ── Overlap metrics ────────────────────────────────────────────────────────────

def overlap_metrics(curves):
    """
    Returns (n_overlap_events, overlap_score) where:
      overlap_score     -- fraction of x-positions where any pair is within
                           OVERLAP_THRESHOLD of the global y-range AND at least
                           one of the pair is above the noise floor
      n_overlap_events  -- number of distinct contiguous overlap intervals
    """
    if len(curves) < 2:
        return 0, 0.0

    ys      = np.array(curves)
    y_range = ys.max() - ys.min()
    if y_range == 0:
        return 0, 0.0
    thr = OVERLAP_THRESHOLD * y_range

    # Only count overlap where at least one curve is meaningfully active
    any_active = ys.max(axis=0) > thr

    any_overlap = np.zeros(N_SAMPLES, dtype=bool)
    for i in range(len(curves)):
        for j in range(i + 1, len(curves)):
            any_overlap |= any_active & (np.abs(ys[i] - ys[j]) < thr)

    overlap_score = float(any_overlap.mean())

    events, in_event = 0, False
    for v in any_overlap:
        if v and not in_event:
            events += 1
            in_event = True
        elif not v:
            in_event = False

    return events, round(overlap_score, 4)


# ── Rendering ──────────────────────────────────────────────────────────────────

def render_figure(curves, style_fn, out_path, overlap_score=None, annotate=False):
    n = len(curves)
    fig, ax = plt.subplots(figsize=FIG_SIZE)
    fig.patch.set_facecolor('white')
    ax.set_facecolor('white')
    ax.spines[['top', 'right']].set_visible(False)

    if annotate and n >= 2:
        ys      = np.array(curves)
        y_range = ys.max() - ys.min()
        thr     = OVERLAP_THRESHOLD * y_range if y_range > 0 else 0.0
        any_active  = ys.max(axis=0) > thr
        any_overlap = np.zeros(N_SAMPLES, dtype=bool)
        for i in range(n):
            for j in range(i + 1, n):
                any_overlap |= any_active & (np.abs(ys[i] - ys[j]) < thr)

        in_event, start = False, None
        for k, (v, x) in enumerate(zip(any_overlap, X)):
            if v and not in_event:
                start = x
                in_event = True
            elif not v and in_event:
                ax.axvspan(start, X[k - 1], alpha=0.25, color='red', lw=0)
                in_event = False
        if in_event:
            ax.axvspan(start, X[-1], alpha=0.25, color='red', lw=0)

    labels = [chr(65 + i) for i in range(n)]
    for i, (y, label) in enumerate(zip(curves, labels)):
        ax.plot(X, y, label=label, **style_fn(i, n))

    ax.set_xlabel('Time (s)')
    ax.set_ylabel('Amplitude')
    ax.set_xlim(-0.5, 10.5)
    ax.xaxis.set_major_locator(ticker.MultipleLocator(2))
    ax.xaxis.set_minor_locator(ticker.NullLocator())
    ax.yaxis.set_major_locator(ticker.MultipleLocator(0.2))
    ax.yaxis.set_minor_locator(ticker.NullLocator())

    if n > 1:
        ax.legend(loc='upper right', ncol=2 if n >= 8 else 1, fontsize='x-small')

    if overlap_score is not None:
        n_label = f'{n} curve{"s" if n != 1 else ""}'
        ax.set_title(f'{n_label}  |  overlap={overlap_score:.2f}')

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    fig.savefig(out_path, dpi=FIG_DPI, bbox_inches='tight')
    plt.close(fig)


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out', default=IMAGES_DIR,
                        help='Root output directory (default: data/images)')
    parser.add_argument('--annotated-out', default=os.path.join(OUTPUT_DIR, 'annotated'),
                        help='Directory for the annotated versions '
                             '(default: output/annotated)')
    args = parser.parse_args()
    out = args.out

    rows = []
    for name, curves in ALL_FIGURES.items():
        print(f'{name}  ({len(curves)} curve(s))')
        events, score = overlap_metrics(curves)
        rows.append({
            'figure':           name + '.png',
            'n_curves':         len(curves),
            'n_overlap_events': events,
            'overlap_score':    score,
        })

        for style_key, style_fn in STYLES.items():
            path = os.path.join(out, style_key, name + '.png')
            render_figure(curves, style_fn, path, overlap_score=score)

        path = os.path.join(args.annotated_out, name + '.png')
        render_figure(curves, color_style, path, overlap_score=score, annotate=True)

    csv_path = os.path.join(out, 'overlap_scores.csv')
    with open(csv_path, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)

    print(f'\nOverlap scores  -> {csv_path}')
    print(f'Figures         -> {out}/{{color,bw,bw_solid}}/')
    print(f'Annotated       -> {args.annotated_out}/')


if __name__ == '__main__':
    main()

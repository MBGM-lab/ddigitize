"""
Load LineFormer traces and convert them from image pixels to data coordinates.

The transform re-renders each test figure exactly as generate_figures.py does;
see NOTES.md for the derivation. Call this before changing matplotlib's
default font, which would shift the axes.
"""
import json
import os

import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np

from common.paths import TRACES_DIR
from generate_figures import MULTI, STYLES, X, FIG_SIZE, FIG_DPI, overlap_metrics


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
        if not ds:
            out.append(np.empty((0, 2)))
            continue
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

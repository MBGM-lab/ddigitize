"""
Regenerate the LineFormer jump/transition heatmap using the corrected algorithm
(crossing suppression + min-settle threshold from make_jump_plots_v2.py).

Two 3×3 panel grids saved to jump_plots/transition_heatmap.png:
  Top:    mean confirmed jumps / trace
  Bottom: mean transition region duration / trace (s)

Rows = overlap level (none / partial / heavy)
Cols = n GT curves (2 / 4 / 8 / 12)
Panels = style (BW Dashed / BW Solid / Color)
"""

import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import numpy as np
import matplotlib.ticker as ticker

from generate_figures import MULTI, STYLES, X, FIG_SIZE, FIG_DPI, overlap_metrics

TRACES_DIR = 'lineformer_results'
OUT_PATH   = 'jump_plots/transition_heatmap.png'

MERGE_SPAN   = 0.1
BOUNCE_SPAN  = 0.3
TURB_MIN_GT  = 2
CROSS_WINDOW = 0.5
MIN_CROSS_X  = 0.5
MIN_SETTLE   = 1.0

SETS       = ['bw', 'bw_solid', 'color']
SET_LABELS = ['BW Dashed', 'BW Solid', 'Color']
N_CURVES   = [2, 4, 8, 12]
OVERLAPS   = ['no_overlap', 'partial_overlap', 'heavy_overlap']
OV_LABELS  = ['A (none)', 'B (partial)', 'C (heavy)']
PREFIX     = {2: 'two', 4: 'four', 8: 'eight', 12: 'twelve'}


# ── Coordinate transform ───────────────────────────────────────────────────────

def build_transform(gt_curves, style_fn):
    n = len(gt_curves)
    _, score = overlap_metrics(gt_curves)
    fig, ax = plt.subplots(figsize=FIG_SIZE, dpi=FIG_DPI)
    fig.patch.set_facecolor('white'); ax.set_facecolor('white')
    ax.spines[['top', 'right']].set_visible(False)
    for i, (y, lbl) in enumerate(zip(gt_curves, [chr(65+i) for i in range(n)])):
        ax.plot(X, y, label=lbl, **style_fn(i, n))
    ax.set_xlabel('Time (s)'); ax.set_ylabel('Amplitude'); ax.set_xlim(-0.5, 10.5)
    ax.xaxis.set_major_locator(ticker.MultipleLocator(2))
    ax.xaxis.set_minor_locator(ticker.NullLocator())
    ax.yaxis.set_major_locator(ticker.MultipleLocator(0.2))
    ax.yaxis.set_minor_locator(ticker.NullLocator())
    ax.legend(loc='upper right', ncol=2 if n >= 8 else 1, fontsize='x-small')
    ax.set_title(f'{n} curves  |  overlap={score:.2f}')
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    tb = fig.get_tightbbox(renderer)
    pad_px = 0.1 * FIG_DPI; tb_x0_px = tb.x0 * FIG_DPI; tb_y1_px = tb.y1 * FIG_DPI
    trans_inv = ax.transData.inverted(); plt.close(fig)
    def convert(pts):
        return trans_inv.transform(np.column_stack(
            [(pts[:,0]-pad_px)+tb_x0_px, tb_y1_px-(pts[:,1]-pad_px)]))
    return convert

def load_traces(stem, set_key):
    gt = MULTI[stem]
    convert = build_transform(gt, STYLES[set_key])
    with open(os.path.join(TRACES_DIR, set_key, f'{stem}_traces.json')) as f:
        raw = json.load(f)
    out = []
    for ds in raw:
        pts = np.array([[p['x'], p['y']] for p in ds], dtype=float)
        d = convert(pts); order = np.argsort(d[:,0]); d = d[order]
        mask = (d[:,0] >= X[0]-0.05) & (d[:,0] <= X[-1]+0.05)
        d = d[mask]; d[:,0] = np.clip(d[:,0], X[0], X[-1])
        out.append(d)
    return gt, out


# ── Algorithm (from make_jump_plots_v2.py) ────────────────────────────────────

def pure_labels(tr, gt):
    x, y = tr[:,0], tr[:,1]
    gt_y = np.stack([np.interp(x, X, yg) for yg in gt], axis=1)
    return np.abs(y[:,None] - gt_y).argmin(axis=1)

def get_runs(labels, x):
    runs = []; i = 0
    while i < len(labels):
        j = i
        while j < len(labels) and labels[j] == labels[i]: j += 1
        runs.append([i, j, int(labels[i])]); i = j
    return runs

def find_transition_regions(pure, x):
    runs = get_runs(pure, x); regions = []; i = 0
    while i < len(runs):
        s, e, lbl = runs[i]
        if x[e-1]-x[s] < MERGE_SPAN:
            j = i; gts = set()
            while j < len(runs) and x[runs[j][1]-1]-x[runs[j][0]] < MERGE_SPAN:
                gts.add(runs[j][2]); j += 1
            if len(gts) >= TURB_MIN_GT:
                regions.append((x[runs[i][0]], x[runs[j-1][1]-1], sorted(gts)))
            i = j
        else:
            i += 1
    return regions

def merge_short_runs(labels, x):
    labels = labels.copy()
    while True:
        runs = get_runs(labels, x); best_ri, best_span = None, MERGE_SPAN
        for ri, (s, e, lbl) in enumerate(runs):
            if x[e-1]-x[s] < best_span: best_span = x[e-1]-x[s]; best_ri = ri
        if best_ri is None: break
        s, e, _ = runs[best_ri]
        prev_span = (x[runs[best_ri-1][1]-1]-x[runs[best_ri-1][0]]) if best_ri > 0 else -1
        next_span = (x[runs[best_ri+1][1]-1]-x[runs[best_ri+1][0]]) if best_ri < len(runs)-1 else -1
        if best_ri == 0:               replace = runs[1][2]
        elif best_ri == len(runs)-1:   replace = runs[-2][2]
        elif prev_span >= next_span:   replace = runs[best_ri-1][2]
        else:                          replace = runs[best_ri+1][2]
        labels[s:e] = replace
    return labels

def remove_bounces(labels, x):
    labels = labels.copy(); changed = True
    while changed:
        changed = False; runs = get_runs(labels, x)
        for ri in range(1, len(runs)-1):
            s, e, lbl = runs[ri]
            if runs[ri-1][2] == runs[ri+1][2] and lbl != runs[ri-1][2]:
                if x[e-1]-x[s] < BOUNCE_SPAN:
                    labels[s:e] = runs[ri-1][2]; changed = True; break
    return labels

def find_gt_crossings(gt):
    crossings = []; gt_arr = np.array(gt)
    for i in range(len(gt)):
        for j in range(i+1, len(gt)):
            diff = gt_arr[i] - gt_arr[j]
            for k in np.where(np.diff(np.sign(diff)))[0]:
                d0, d1 = diff[k], diff[k+1]
                xc = X[k] - d0*(X[k+1]-X[k])/(d1-d0)
                if xc >= MIN_CROSS_X: crossings.append((i, j, xc))
    return crossings

def remove_crossing_transitions(labels, x, gt_crossings):
    labels = labels.copy(); changed = True
    while changed:
        changed = False; runs = get_runs(labels, x)
        for ri in range(1, len(runs)):
            s, e, lbl = runs[ri]; prev_lbl = runs[ri-1][2]
            if x[e-1]-x[s] >= MIN_SETTLE: continue
            if any({gi,gj}=={prev_lbl,lbl} and abs(xc-x[s])<CROSS_WINDOW
                   for gi,gj,xc in gt_crossings):
                labels[s:e] = prev_lbl; changed = True; break
    return labels

def get_jumps(labels):
    return [(i+1, int(labels[i]), int(labels[i+1]))
            for i in range(len(labels)-1) if labels[i+1] != labels[i]]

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
fig.savefig(OUT_PATH, dpi=150, bbox_inches='tight')
plt.close()
print(f'Saved: {OUT_PATH}')

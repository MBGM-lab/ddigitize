# Benchmark — tracing synthetic figures

Compares ddigitize, Engauge, WebPlotDigitizer and LineFormer on synthetic
figures with known ground-truth curves, and generates the manuscript figures.
See [NOTES.md](NOTES.md) for the pixel-to-data transform and the
crossing-suppression algorithm.

## Layout

| Path | Contents |
|------|----------|
| `common/` | Shared code: `paths.py` (all locations), `traces.py` (trace loading, axis transform), `jumps.py` (jump detection), `scoring.py` (accuracy scoring for all tools) |
| `scripts/` | Figure generation, LineFormer inference, analysis and plotting |
| `data/images/` | Synthetic test figures and `overlap_scores.csv` |
| `data/tracings/` | Manual tracings of `data/images/bw_solid/`, by tool: `ddigitize/`, `engauge/`, `wpd/` |
| `data/lineformer/` | LineFormer output per style: `<stem>_traces.json` (image pixels, origin top left) and an overlay `<stem>.png` |
| `figures/` | Final figures (tracked) |
| `output/` | Everything regenerable (gitignored) |
| `archive/` | Superseded jump-plot scripts, kept runnable with their own copies of the algorithm |

## Environments

Scripts can be started from any directory. Most need only Python 3 with
numpy, scipy, matplotlib and Pillow. Scripts marked **LF** below import
LineFormer code and need its conda environment:

```bash
git clone https://github.com/TheJaeLal/LineFormer.git
cd LineFormer
conda create -n LineFormer python=3.8
conda activate LineFormer
bash install.sh
```

Then place `iter_3000.pth` from the
[LineFormer checkpoint](https://drive.google.com/drive/folders/1K_zLZwgoUIAJtfjwfCU5Nv33k17R0O5T?usp=sharing)
in the `LineFormer/` root. The analysis scripts do **not** need to be copied there.

Two external folders are expected next to the ddigitize repository; override
them with environment variables if yours are elsewhere:

| Variable | Default | Used for |
|----------|---------|----------|
| `LINEFORMER_DIR` | `../LineFormer` | LineFormer code and weights |
| `MANUSCRIPT_DIR` | `../Bezier_curve_and_svgpathtool/App/Manuscript` | Supplementary PDFs (written there directly) |

## Final figures

```bash
python scripts/make_mae_figure.py         # figures/mae_figure.png
python scripts/make_residual_example.py   # output/residual_plots/four_partial_overlap_combined_example.png
python scripts/make_composite_figure.py   # figures/four_partial_overlap_composite.png (needs both above)
```

## Script index

`output/` paths are relative to this folder.

| Script | Purpose | Writes |
|--------|---------|--------|
| `generate_figures.py` | Synthetic test figures; also defines the ground-truth curves | `data/images/`, `output/annotated/` |
| `run_batch_black.py` **LF** | Inference on all styles, black overlays + JSON | `data/lineformer/` |
| `run_batch.py` **LF** | Inference on every image under `data/images/`, coloured overlays | `data/lineformer/` |
| `replot_color_from_json.py` **LF** | Redraw overlays in distinct colours, no inference | `data/lineformer/` |
| `replot_contrast_from_json.py` **LF** | Redraw overlays with high contrast (black on colour, colour on BW), no inference | `data/lineformer/` |
| `run_gt_comparison.py` **LF** | Inference, then switches between ground-truth curves | `output/quality/gt_comparison.csv` |
| `show_csr_transitions.py` **LF** | CSR transition points for one figure | `output/quality/` |
| `run_lineformer_mae.py` | MAE and transition counts | `output/quality/lineformer_mae.csv` |
| `run_quality.py` | Kink count and curvature spike ratio (CSR) | `output/quality/quality_scores.csv` |
| `make_quality_heatmap.py`, `make_quality_plot.py` | Plots of `quality_scores.csv` (run `run_quality.py` first) | `output/quality/` |
| `make_kink_figure.py`, `show_kink.py` | Kink and CSR illustrations on synthetic traces | `output/quality/` |
| `make_mae_figure.py` | MAE heatmap with detection counts (final figure) | `figures/`, `output/mae_barcharts/` |
| `make_mae_heatmap.py`, `make_mae_barchart.py` | Other MAE summaries | `output/mae_barcharts/` |
| `make_residual_example.py`, `make_residual_plots.py` | Residuals for one figure / every trace | `output/residual_plots/` |
| `make_residual_summary.py` | Residuals per figure and style | `output/residual_summary/` |
| `make_composite_figure.py` | Residual example + MAE heatmap (final figure) | `figures/` |
| `make_jump_plots_v2.py` | Jump plots with crossing suppression | `output/jump_plots_v2/` |
| `make_jump_heatmap.py` | Jump and transition-region heatmap | `output/jump_plots/` |
| `make_pdf_overview.py` | Overview PDF of all tracings | `output/overview.pdf` |
| `make_pdf_overview_2x2.py` | 2×2 overview PDF; reads `output/lineformer_results_contrast/` | `$MANUSCRIPT_DIR/S2_File.pdf` |
| `make_comparison_pdf.py` | Example-data comparison PDF | `$MANUSCRIPT_DIR/S1_example_data_and_usage.pdf` |

The overlay scripts all write to the same tracked PNGs, so the last one run
determines what `data/lineformer/` shows. The committed overlays come from
`replot_contrast_from_json.py`.

### Quality metrics

| Metric | Description |
|--------|-------------|
| **Kink count** | Number of turning angles > 45° along a trace (subsampled every 10 px). |
| **Curvature Spike Ratio (CSR)** | `max(|θᵢ₊₁ − θᵢ₋₁| / 2) / (median + 1°)`. Smooth curves yield CSR ≈ 1–5; stitched traces yield CSR >> 6. |

## Synthetic test figures

The figures are committed; regenerate them only to change the parameters:

```bash
python scripts/generate_figures.py --out <dir>   # default: data/images/
```

Output layout:

```
data/images/
  color/           # distinct solid colours
  bw/              # grayscale, varied line styles (solid / dashed / dotted / dash-dot)
  bw_solid/        # grayscale, solid lines only
  overlap_scores.csv
output/annotated/  # colour figures with overlap regions in red (visual check only)
```

### Figure catalogue

Fifteen figures per visual style (45 total):

| Stem | Curve family | Curves |
|------|-------------|--------|
| `single_sigmoid` | sigmoid (Boltzmann) | 1 |
| `single_expdecay` | exponential decay | 1 |
| `single_alpha` | alpha-function waveform | 1 |
| `*_no_overlap` | sigmoid steps in separate horizontal bands (overlap condition **A**) | 2 / 4 / 8 / 12 |
| `*_partial_overlap` | alpha-function waveforms, all starting at t = 0, with different time constants and amplitudes (condition **B**) | 2 / 4 / 8 / 12 |
| `*_heavy_overlap` | exponential decays sharing a common fast initial transient (condition **C**) | 2 / 4 / 8 / 12 |

### Overlap metrics (`overlap_scores.csv`)

| Column | Description |
|--------|-------------|
| `figure` | Filename |
| `n_curves` | Number of curves |
| `n_overlap_events` | Contiguous x-intervals where any pair is within 2 % of the y-range |
| `overlap_score` | Fraction of x-positions where any pair is within 2 % of the y-range |

Key parameters in `generate_figures.py`:

```python
OVERLAP_THRESHOLD = 0.02   # vertical proximity threshold (fraction of y-range)
N_SAMPLES         = 500    # x-resolution for overlap metric
FIG_DPI           = 150
FIG_SIZE          = (7, 4)
```

## Is inference deterministic?

LineFormer uses a Swin-Transformer backbone followed by convolutional heads. **On CPU with fixed model weights, inference is deterministic** — running the same script twice produces identical output. GPU inference may introduce minor floating-point non-determinism depending on the CUDA version and hardware.

The trace *ordering* within a figure (which line gets index 0, 1, …) can vary between runs if mmdet's post-processing involves any non-stable sort.

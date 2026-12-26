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
| `archive/` | Superseded jump-plot scripts, kept runnable with their own copies of the algorithm, and the former Fig 3 (`synthetic_multicurve_example`) |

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

## Scripts needed for the manuscript

Scripts marked (ms) are in the manuscript folder, not in this repository.
Figs 1 and 2, the user manual (S1 File) and S1 Video use nothing from this folder.

| Manuscript item | Made by | Uses from this folder |
|-----------------|---------|-----------------------|
| Fig 3, example test figures | `Figures/make_synthetic_examples.py` (ms) | `scripts/generate_figures.py` (curves and styles) |
| Fig 4, dose-response | `dose_response_comparison.py` (ms) | `common/scoring.py` |
| Figs 5 and 6, electrophysiology and time series | `trace_comparison_supplement.py` (ms) | `common/scoring.py` |
| **Fig 7, LineFormer accuracy** | `make_mae_figure.py`, `make_residual_example.py`, `make_composite_figure.py` | `data/lineformer/` |
| Figs 8 and 9, accuracy benchmark | `accuracy_benchmark.py` (ms) | `scripts/generate_figures.py`, `common/scoring.py`, `data/tracings/` |
| S1 Fig, S1 Table | `build_S_figs.py` (ms) | nothing |
| S2 Fig, 12-curve accuracy | `accuracy_benchmark.py`, then `build_S_figs.py` (ms) | as Figs 8 and 9 |
| S2 File, LineFormer tracings | `build_S2_pdf.py` (ms) | `data/images/`, `data/lineformer/` |

Figs 4–6 also use [`../example_figures/`](../example_figures/README.md).

### Fig 7

Run in this order; the composite combines the output of the first two:

```bash
python scripts/make_mae_figure.py         # panel c: figures/mae_figure.png
python scripts/make_residual_example.py   # panels a-b: output/residual_plots/four_partial_overlap_combined_example.png
python scripts/make_composite_figure.py   # figures/four_partial_overlap_composite.png
```

Copy the composite to `Figures/figure_LineFormer_results_composite.png` in the
manuscript folder.

### Regenerating the data

Only needed if the test figures or LineFormer itself change; the results are
committed. Run in this order:

| Script | Purpose | Writes |
|--------|---------|--------|
| `generate_figures.py` | Synthetic test figures; also defines the ground-truth curves | `data/images/`, `output/annotated/` |
| `run_batch_black.py` **LF** | Inference on all styles: trace JSONs + black overlays | `data/lineformer/` |
| `replot_contrast_from_json.py` **LF** | Redraws the overlays as shown in S2 File (black on colour, colour on BW) | `data/lineformer/` |

## Extra scripts

Exploratory analyses and alternative plots. Nothing in the manuscript uses them.

| Script | Purpose | Writes |
|--------|---------|--------|
| **Accuracy and residuals** | | |
| `make_mae_heatmap.py`, `make_mae_barchart.py` | Other MAE summaries (nearest-curve MAE, not the common scoring) | `output/mae_barcharts/` |
| `make_residual_plots.py` | Residuals for every trace | `output/residual_plots/` |
| `make_residual_summary.py` | Residuals per figure and style | `output/residual_summary/` |
| `run_lineformer_mae.py` | MAE and transition counts | `output/quality/lineformer_mae.csv` |
| **Jumps between curves** | | |
| `make_jump_plots_v2.py` | Jump plots with crossing suppression | `output/jump_plots_v2/` |
| `make_jump_heatmap.py` | Jump and transition-region heatmap | `output/jump_plots/` |
| `run_gt_comparison.py` **LF** | Inference, then switches between ground-truth curves | `output/quality/gt_comparison.csv` |
| **Kinks and curvature** | | |
| `run_quality.py` | Kink count and curvature spike ratio (CSR) | `output/quality/quality_scores.csv` |
| `make_quality_heatmap.py`, `make_quality_plot.py` | Plots of `quality_scores.csv` (run `run_quality.py` first) | `output/quality/` |
| `make_kink_figure.py`, `show_kink.py` | Kink and CSR illustrations on synthetic traces | `output/quality/` |
| `show_csr_transitions.py` **LF** | CSR transition points for one figure | `output/quality/` |
| **Overlays and PDFs** | | |
| `run_batch.py` **LF** | Inference on every image under `data/images/`, coloured overlays | `data/lineformer/` |
| `replot_color_from_json.py` **LF** | Redraws the overlays in distinct colours | `data/lineformer/` |
| `make_pdf_overview.py` | Overview PDF of all tracings | `output/overview.pdf` |
| `make_pdf_overview_2x2.py` | Older version of `build_S2_pdf.py` | `$MANUSCRIPT_DIR/S2_File.pdf` |
| `make_comparison_pdf.py` | Example-data comparison PDF, no longer a supplement | `$MANUSCRIPT_DIR/S1_example_data_and_usage.pdf` |

> **These overwrite files the manuscript uses:** `run_batch.py` and
> `replot_color_from_json.py` replace the overlays in `data/lineformer/` (run
> `replot_contrast_from_json.py` to restore them), and
> `make_pdf_overview_2x2.py` replaces `S2_File.pdf`.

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

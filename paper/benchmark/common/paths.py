"""
Locations used by the benchmark scripts, independent of the working directory.

Two external folders are looked up next to the ddigitize repository by
default; set the environment variables to override them:

  LINEFORMER_DIR  LineFormer checkout with the model weights (inference only)
  MANUSCRIPT_DIR  manuscript folder that receives the supplementary PDFs
"""
import os
from os.path import abspath, dirname, join

BENCHMARK_DIR = dirname(dirname(abspath(__file__)))
REPOS_DIR     = dirname(dirname(dirname(BENCHMARK_DIR)))

IMAGES_DIR   = join(BENCHMARK_DIR, 'data', 'images')       # synthetic test figures
TRACES_DIR   = join(BENCHMARK_DIR, 'data', 'lineformer')   # <set>/<stem>_traces.json + overlay PNG
TRACINGS_DIR = join(BENCHMARK_DIR, 'data', 'tracings')     # ddigitize / engauge / wpd
FIGURES_DIR  = join(BENCHMARK_DIR, 'figures')              # final figures (tracked)
OUTPUT_DIR   = join(BENCHMARK_DIR, 'output')               # regenerable (gitignored)

MAE_DIR        = join(OUTPUT_DIR, 'mae_barcharts')
RESIDUAL_DIR   = join(OUTPUT_DIR, 'residual_plots')
QUALITY_DIR    = join(OUTPUT_DIR, 'quality')
CONTRAST_DIR   = join(OUTPUT_DIR, 'lineformer_results_contrast')

LINEFORMER_DIR = os.environ.get('LINEFORMER_DIR', join(REPOS_DIR, 'LineFormer'))
LINEFORMER_CKPT   = join(LINEFORMER_DIR, 'iter_3000.pth')
LINEFORMER_CONFIG = join(LINEFORMER_DIR, 'lineformer_swin_t_config.py')

MANUSCRIPT_DIR = os.environ.get(
    'MANUSCRIPT_DIR',
    join(REPOS_DIR, 'Bezier_curve_and_svgpathtool', 'App', 'Manuscript'))

"""
Composite figure: residual example (top) + MAE heatmap (bottom).

Output: figures/four_partial_overlap_composite.png
"""

import sys
import json, os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from common.paths import FIGURES_DIR, MAE_DIR, RESIDUAL_DIR
from PIL import Image, ImageDraw, ImageFont

STEM      = 'four_partial_overlap'
TOP       = f'{RESIDUAL_DIR}/{STEM}_combined_example.png'
BOUNDS    = f'{RESIDUAL_DIR}/{STEM}_section_boundaries.json'
BOT       = f'{FIGURES_DIR}/mae_figure.png'
OUT       = f'{FIGURES_DIR}/four_partial_overlap_composite.png'
GAP       = 60    # px white gap between panels
LEFT      = 60    # px left margin for the panel letters

with open(BOUNDS) as f:
    bounds = json.load(f)

top = Image.open(TOP).convert('RGB')
bot_orig = Image.open(BOT).convert('RGB')

# Both parts are drawn at final print size, so neither is rescaled here
# (rescaling would push the 8 pt text below the PLOS minimum).
bot = bot_orig
bot_scale = 1.0

# Align first heatmap y-axis with first residual-plot column left edge
with open(f'{MAE_DIR}/mae_figure_boundaries.json') as _f:
    mae_bounds = json.load(_f)
heatmap_first_x = mae_bounds['bw_x'] * bot_scale
bot_x = int(bounds['bw']['x'] - heatmap_first_x)   # offset so axes align
top_x = max(0, -bot_x) + LEFT
bot_x = max(0, bot_x) + LEFT

width = max(top_x + top.width, bot_x + bot.width)
composite = Image.new('RGB', (width, top.height + GAP + bot.height), (255, 255, 255))
composite.paste(top, (top_x, 0))
composite.paste(bot, (bot_x, top.height + GAP))
bot_h = bot.height

# Scale to A4 portrait usable width (180mm at 300 DPI)
OUT_DPI  = 300
target_w = int(180 / 25.4 * OUT_DPI)   # ~2126 px
scale    = target_w / composite.width
target_h = int(composite.height * scale)
composite = composite.resize((target_w, target_h), Image.LANCZOS)

# ── Panel labels a, b, c via PIL ──────────────────────────────────────────────
FONT_PATH = '/usr/share/fonts/truetype/msttcorefonts/arialbd.ttf'
FONT_SIZE = 42   # px in final 300 DPI image ≈ 10 pt
font = ImageFont.truetype(FONT_PATH, FONT_SIZE)

# All labels share the same x — close to the left edge of the image
x_label = 4

labels = [
    ('a', int(bounds['bw']['y'] * scale)),
    ('b', int(bounds['bw_solid']['y'] * scale)),
    ('c', int((top.height + GAP + 10) * scale)),
]

draw = ImageDraw.Draw(composite)
for letter, y in labels:
    # Place letter bottom at axis top; letter extends up into padding area
    draw.text((x_label, max(4, y - FONT_SIZE - 2)), letter, font=font, fill=(0, 0, 0))

os.makedirs(os.path.dirname(OUT), exist_ok=True)
composite.save(OUT, dpi=(OUT_DPI, OUT_DPI))
print(f'Saved: {OUT}  ({target_w} x {target_h} px @ {OUT_DPI} dpi)')

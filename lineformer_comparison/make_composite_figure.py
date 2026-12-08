"""
Composite figure: residual example (top) + MAE heatmap (bottom).

Output: residual_plots/four_partial_overlap_composite.png
"""

import json, os
from PIL import Image, ImageDraw, ImageFont

STEM      = 'four_partial_overlap'
TOP       = f'residual_plots/{STEM}_combined_example.png'
BOUNDS    = f'residual_plots/{STEM}_section_boundaries.json'
BOT       = 'mae_barcharts/mae_figure.png'
OUT       = 'residual_plots/four_partial_overlap_composite.png'
GAP       = 30    # px white gap between panels
BOT_SCALE = 0.90  # shrink heatmap relative to top width

with open(BOUNDS) as f:
    bounds = json.load(f)

top = Image.open(TOP).convert('RGB')
bot_orig = Image.open(BOT).convert('RGB')

# Scale bot to BOT_SCALE of top width
bot_w = int(top.width * BOT_SCALE)
bot_scale = bot_w / bot_orig.width
bot_h = int(bot_orig.height * bot_scale)
bot = bot_orig.resize((bot_w, bot_h), Image.LANCZOS)

# Align first heatmap y-axis with first residual-plot column left edge
with open('mae_barcharts/mae_figure_boundaries.json') as _f:
    mae_bounds = json.load(_f)
heatmap_first_x = mae_bounds['bw_x'] * bot_scale   # px in scaled bot
bot_x = int(bounds['bw']['x'] - heatmap_first_x)   # offset so axes align

composite = Image.new('RGB', (top.width, top.height + GAP + bot_h), (255, 255, 255))
composite.paste(top, (0, 0))
composite.paste(bot, (bot_x, top.height + GAP))

# Scale to A4 portrait usable width (180mm at 300 DPI)
OUT_DPI  = 300
target_w = int(180 / 25.4 * OUT_DPI)   # ~2126 px
scale    = target_w / composite.width
target_h = int(composite.height * scale)
composite = composite.resize((target_w, target_h), Image.LANCZOS)

# ── Panel labels a, b, c via PIL ──────────────────────────────────────────────
FONT_PATH = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
FONT_SIZE = 42   # px in final 300 DPI image ≈ 10 pt
font = ImageFont.truetype(FONT_PATH, FONT_SIZE)

# All labels share the same x — close to the left edge of the image
x_label = 40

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

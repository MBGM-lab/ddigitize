#!/usr/bin/env python3
"""
Generate contrast-maximised tracing images from pre-computed JSON trace data.

  color figures   → black traces   (high contrast on bright/coloured background)
  bw / bw_solid   → coloured traces (high contrast on white/grey background)

No model inference required — reads JSON produced by run_batch_black.py.

Reads:  data/lineformer/<set>/<stem>_traces.json
        data/images/<set>/<stem>.png
Writes: data/lineformer/<set>/<stem>.png  (tracked overlays, also used in S2_File.pdf)
"""
import sys, os, glob, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from common.paths import IMAGES_DIR as TEST_DIR, LINEFORMER_DIR, TRACES_DIR
sys.path.insert(0, LINEFORMER_DIR)

import cv2
import numpy as np
import line_utils

SMOOTH_SIGMA = 3   # Gaussian smoothing sigma in pixels (0 = off)


def smooth_line(line, sigma=SMOOTH_SIGMA):
    if sigma <= 0 or len(line) < 4:
        return line
    from scipy.ndimage import gaussian_filter1d
    pts = np.array(line, dtype=float)
    pts[:, 0] = gaussian_filter1d(pts[:, 0], sigma)
    pts[:, 1] = gaussian_filter1d(pts[:, 1], sigma)
    return pts.tolist()

JSON_DIR      = TRACES_DIR
OUTPUT_DIR    = TRACES_DIR
SETS          = ["bw", "bw_solid", "color"]
LINE_THICKNESS = 2
DOT_RADIUS    = 2   # px
DOT_GAP       = 6   # px between dot centres


def draw_dotted(img, line, color, radius=DOT_RADIUS, gap=DOT_GAP):
    """Draw a dotted polyline by placing filled circles at regular intervals."""
    dist = 0.0
    for i in range(len(line) - 1):
        x0, y0 = float(line[i][0]),   float(line[i][1])
        x1, y1 = float(line[i+1][0]), float(line[i+1][1])
        seg = ((x1-x0)**2 + (y1-y0)**2) ** 0.5
        if seg == 0:
            continue
        t = (gap - dist) / seg
        while t <= 1.0:
            px = int(round(x0 + t * (x1 - x0)))
            py = int(round(y0 + t * (y1 - y0)))
            cv2.circle(img, (px, py), radius, color, -1, lineType=cv2.LINE_AA)
            t += gap / seg
        dist = (t - 1.0) * seg  # carry-over into next segment

# ColorBrewer Set1-9, ordered as given, BGR (OpenCV order)
TABLEAU10_BGR = [
    (0x1c, 0x1a, 0xe4),  # #e41a1c  red
    (0xb8, 0x7e, 0x37),  # #377eb8  blue
    (0x4a, 0xaf, 0x4d),  # #4daf4a  green
    (0xa3, 0x4e, 0x98),  # #984ea3  purple
    (0x00, 0x7f, 0xff),  # #ff7f00  orange
    (0x33, 0xff, 0xff),  # #ffff33  yellow
    (0x28, 0x56, 0xa6),  # #a65628  brown
    (0xbf, 0x81, 0xf7),  # #f781bf  pink
    (0x99, 0x99, 0x99),  # #999999  grey
]

for set_name in SETS:
    json_paths = sorted(glob.glob(os.path.join(JSON_DIR, set_name, "*_traces.json")))
    for json_path in json_paths:
        stem = os.path.basename(json_path).replace("_traces.json", "")
        img_path = os.path.join(TEST_DIR, set_name, stem + ".png")
        out_path = os.path.join(OUTPUT_DIR, set_name, stem + ".png")
        os.makedirs(os.path.dirname(out_path), exist_ok=True)

        img = cv2.imread(img_path)
        if img is None:
            print(f"SKIP (missing original): {img_path}")
            continue

        with open(json_path) as f:
            dataseries = json.load(f)

        lines = line_utils.points_to_array(dataseries)

        if set_name == "color":
            # Black traces on colour image
            out = img.copy()
            for line in lines:
                for i in range(len(line) - 1):
                    cv2.line(out, (int(line[i][0]), int(line[i][1])),
                             (int(line[i+1][0]), int(line[i+1][1])),
                             (0, 0, 0), LINE_THICKNESS, lineType=cv2.LINE_AA)
        else:
            # Coloured traces on BW image
            out = img.copy()
            for li, line in enumerate(lines):
                color = TABLEAU10_BGR[li % len(TABLEAU10_BGR)]
                for i in range(len(line) - 1):
                    cv2.line(out, (int(line[i][0]), int(line[i][1])),
                             (int(line[i+1][0]), int(line[i+1][1])),
                             color, LINE_THICKNESS, lineType=cv2.LINE_AA)

        cv2.imwrite(out_path, out)
        print(f"OK  {set_name}/{stem}  ({len(lines)} lines)")

print(f"\nDone. Results in {OUTPUT_DIR}")

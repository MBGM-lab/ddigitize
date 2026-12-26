import sys
import os
import glob

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from common.paths import IMAGES_DIR as INPUT_DIR, LINEFORMER_CKPT as CKPT, LINEFORMER_CONFIG as CONFIG, LINEFORMER_DIR, TRACES_DIR as OUTPUT_DIR
sys.path.insert(0, LINEFORMER_DIR)
import cv2
import infer
import line_utils


DEVICE = "cpu"

print("Loading model...")
infer.load_model(CONFIG, CKPT, DEVICE)
print("Model loaded.\n")

image_paths = sorted(glob.glob(os.path.join(INPUT_DIR, "**", "*.png"), recursive=True))
image_paths += sorted(glob.glob(os.path.join(INPUT_DIR, "**", "*.jpg"), recursive=True))

for img_path in image_paths:
    rel_path = os.path.relpath(img_path, INPUT_DIR)
    out_path = os.path.join(OUTPUT_DIR, rel_path)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    img = cv2.imread(img_path)
    if img is None:
        print(f"SKIP (unreadable): {rel_path}")
        continue

    try:
        line_dataseries = infer.get_dataseries(img, to_clean=False)
        n = len(line_dataseries)
        result_img = line_utils.draw_lines(img, line_utils.points_to_array(line_dataseries))
        cv2.imwrite(out_path, result_img)
        print(f"OK  {rel_path}  ({n} lines detected) -> {out_path}")
    except Exception as e:
        print(f"ERROR {rel_path}: {e}")

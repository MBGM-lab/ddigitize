# LineFormer Comparison — Notes

## Pixel-to-data coordinate transform

LineFormer outputs trace points in **pixel coordinates** of the saved PNG (origin top-left).
To convert these to data coordinates (Time s, Amplitude 0–1) the transform works as follows.

### Step 1 — Re-render the figure identically

The figure is re-rendered with the same `figsize`, `dpi`, curves, legend, title, axis limits and
tick locators as when the PNG was originally saved. This ensures the axis box lands at the same
pixel position as when LineFormer processed the image.

### Step 2 — Find the tight bounding box

```python
fig.canvas.draw()
tb = fig.get_tightbbox(renderer)   # tight bbox in inches
```

This matches the `bbox_inches='tight'` argument used in `savefig`.

### Step 3 — Account for savefig padding

`savefig` adds `pad_inches=0.1` around the tight bbox by default, so the saved PNG is slightly
larger than the tight bbox. By rendering the reference figure at `dpi=FIG_DPI` (the same DPI
used when saving), the display-pixel scale is 1:1 — no scale factor is needed:

```python
pad_px   = 0.1 * FIG_DPI       # 15 px padding in the saved image
tb_x0_px = tb.x0 * FIG_DPI     # tight bbox left edge in display pixels
tb_y1_px = tb.y1 * FIG_DPI     # tight bbox top edge in display pixels
```

### Step 4 — Convert to data coordinates

```python
disp_x = (img_x - pad_px) + tb_x0_px
disp_y = tb_y1_px - (img_y - pad_px)
data   = ax.transData.inverted().transform([disp_x, disp_y])
```

The `y` axis is flipped because image coordinates have origin top-left while matplotlib display
coordinates have origin bottom-left.

### Potential sources of misalignment

- Reference figure rendered at a different DPI than `FIG_DPI` (would re-introduce a scale factor)
- `pad_inches` assumption is wrong if a non-default value was used at save time
- Title or legend affecting the tight bbox differently than expected (e.g. figure title missing)

## GT-crossing suppression

False-positive jumps occur in partial/heavy overlap figures where GT curves cross.
The trace may briefly follow the wrong curve near a crossing, then return.

### Algorithm (`make_jump_plots_v2.py`)

After `merge_short_runs` + `remove_bounces`, apply `remove_crossing_transitions`:

A transition A→B at position `x_trans` is **suppressed** (B absorbed into A) if:
1. GT curves A and B have a crossing at `x_c` with `x_c >= MIN_CROSS_X` and
   `|x_c - x_trans| < CROSS_WINDOW`
2. The trace settles on B for less than `MIN_SETTLE` seconds

Suppression is **iterative** (re-merge cascade): after absorbing D→E, the
subsequent E→D transition disappears because E was merged back into D.

### Why MIN_CROSS_X matters

All curves in every test figure start at y≈0, so every pair "crosses" at x≈0.
Without `MIN_CROSS_X`, real early jumps (e.g. B→C at x=0.4) would be suppressed
because the nearest B-C crossing is at x=0, which is 0.4s away — within window.
Setting `MIN_CROSS_X=0.5` excludes all trivial start crossings.

### Parameters

| Parameter     | Value | Meaning |
|---------------|-------|---------|
| CROSS_WINDOW  | 0.5 s | Jump must be within this of a crossing |
| MIN_CROSS_X   | 0.5 s | Ignore crossings at x < this |
| MIN_SETTLE    | 1.0 s | Only suppress if settled < this long |

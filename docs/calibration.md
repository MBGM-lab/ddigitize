# Coordinate System Calibration

Calibration maps pixel positions on the canvas to physical units and is optional;
without it, exported coordinates are in raw image pixels.

Click **Coordinate System** in the toolbar to open the calibration panel. The panel
can remain open while you work; clicking elsewhere on the canvas while the panel is open
does *not* place anchor points. Axes save automatically; close the panel with **Close** when finished.

## Standard calibration (two points per axis)

1. Opening the panel starts with the X axis (the **X-axis** button is highlighted green
   while that axis is active). Enter the real-world X values in the **P1** and **P2** fields.
2. Click two points of known X value on the image (e.g. two labelled tick marks). The points
   are shown as coloured circles joined by an overlay line. As soon as the second point is
   placed, the X axis is saved and the panel moves on to the Y axis.
3. Repeat for the Y axis, then click **Close**.

You can also click the points first and type the values afterwards: the axis is saved as
soon as both points and valid values are present. If the values are invalid (missing,
equal, or ≤ 0 on a log axis) the status line says why and the axis is not saved.

To adjust an axis later, click **X-axis** or **Y-axis**. Its two points become
draggable again, and dragging them or editing **P1**/**P2** updates the saved axis
immediately. Values can be edited at any time while the panel is open, even when the
other axis is active.

## Scale-bar / origin mode

If the natural axis intersection is not visible or inconvenient to click (e.g. bar charts,
figures with the origin outside the plot area), use the origin mode:

1. Calibrate X and Y axes as above, but use any two convenient reference marks on each
   axis — their pixel span sets the scale factor (value span ÷ pixel length); their
   absolute positions do not matter.
2. Enter the real-world value of your reference point in the **X** and **Y** fields next to
   **Set Origin** (default $(0, 0)$; for example $-85$ and $0$).
3. Click **Set Origin** and click that point on the image.

The values can also be changed after the point is placed; the calibration updates
immediately. On a logarithmic axis the origin is not used.

When an origin is set, exported coordinates are computed as
$X_\text{origin} + (x_\text{pixel} - x_\text{origin}) \times \text{scale}_x$ and
$Y_\text{origin} - (y_\text{pixel} - y_\text{origin}) \times \text{scale}_y$, where
$(X_\text{origin}, Y_\text{origin})$ are the values you entered (pixel y runs downwards).
The origin crosshair can be repositioned by dragging it while the calibration panel is open.

## Logarithmic axes

Check **Log X** or **Log Y** in the calibration panel to apply logarithmic interpolation
between the two reference values on that axis. Both reference values must be strictly
positive. Log mode is compatible with all other calibration options.

## Tilted axes

By default, *ddigitize* uses only the horizontal pixel component for X and the vertical
pixel component for Y (axis-aligned mode). If the image axes are rotated or skewed
relative to the screen, check **Tilted axes** to switch to full vector projection: the
pixel coordinate is projected onto the actual direction vector of each calibration line.

## Axis display options

In the calibration panel:

- **Axis colour pickers** — change the overlay line colour for the X axis (default red)
  and Y axis (default green) independently.
- **Axis line width** — adjusts the thickness of the overlay lines (0.5–10 px, default 2 px).

## Clearing the calibration

Click **Clear Axes** in the toolbar (visible only when a calibration is set) to remove
the coordinate system and revert to pixel coordinates. A confirmation dialog is shown.
Alternatively, **Reset to Default** inside the calibration panel performs the same action.

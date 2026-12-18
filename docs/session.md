# Session Persistence

A JSON file exported from *ddigitize* contains everything needed to fully restore a
digitization session: the coordinate system calibration and, for every path, the anchor
positions and Bézier control points stored in raw image-pixel coordinates (`pixel_points`
and `pixel_segments`). This allows work to be saved and resumed across browser sessions,
shared between collaborators, or extended with additional traces at a later date.

## Saving a session

Click **JSON** in the toolbar to download the current session. The exported file serves
both as a data file (calibrated x, y values for analysis) and as a session file
(pixel-space representation for restoration). No separate "save" step is needed.

## Loading a session

Click **Load session** in the toolbar and select a previously exported JSON file.
*ddigitize* will:

1. Restore the coordinate system calibration stored in the file (X and Y axes, log scale
   flags, origin, tilted-axes mode). Files saved before the tilted-axes setting was stored keep
   whatever is currently ticked, so tick **Tilted axes** again if you used it.
2. Recreate every path with its name, colour, anchor positions, and smooth Bézier curves,
   all in image-pixel space.

!!! warning
    Restoring saved pixel positions requires the *same image* to be loaded first. The pixel-space
    coordinates in the JSON are meaningless without the original image; *ddigitize* does
    not embed image data in the exported file. Load the image as usual before clicking
    **Load session**. For a different crop or scan, see below.

## Loading onto a different crop or scan of the figure

If the figure is split across several images (for example a plot clipped in two), or you
have a new scan at a different size, the saved pixel positions no longer line up. In that
case:

1. Load the new image and calibrate its axes first (**Coordinate System**).
2. Click **Load session** and choose the JSON file.
3. Because the image is already calibrated, *ddigitize* asks how to place the curves.
   Choose **Map onto current axes**.

Each curve is then converted from the saved calibration to real-world values and placed
at the matching position on the new image's axes. This corrects for any shift, scale,
or crop between the two images, including on log axes. The current calibration is kept.
Choose **Use saved calibration** to get the old behaviour (restore the file's
calibration and pixel positions), or **Cancel** to load nothing.

Parts of a curve that fall outside the new image are kept, just drawn off-canvas.

After loading, all paths and calibration are immediately editable. You can add new paths,
insert or remove anchor points, re-run image fitting, and re-export as you would in a
fresh session.

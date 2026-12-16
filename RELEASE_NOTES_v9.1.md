# Logo to STL Tool 9.1

## Fixed: false colors along blended edges

Some black/cream transition pixels were being assigned to an unrelated olive
palette color. This produced thin green outlines and small green islands, even
on a clear three-color logo. Removing small components could not fix long
strands or artifacts attached to a larger region.

Color analysis now checks uncertain pixels against confident source colors on
opposite sides of the edge. A correction requires a substantially better local
two-color blend match. The check is restricted to a small visible neighborhood;
it cannot borrow a color across a background hole. Confident real palette pixels
are protected, including one-pixel lines and dots.

The correction is automatic during **(Start) Analyze Colors** and its pixel count
is shown in the analysis status. It introduces no new runtime dependency or
extra setting.

## Fixed: detected shades remain individually assignable

Calculate previously replaced all detected shades sharing a print group with a
single representative shade ID. Reassigning one of the original shades later
could therefore have no effect. Source shade IDs now remain intact wherever
the calculated print-group ownership did not change. AUTO and cleanup results
still receive their resolved labels.

## Fixed: triangle orientation on nearly straight edges

The full-size export test also exposed an orientation error on tiny, nearly
collinear cap triangles. Export now uses GEOS's robust orientation predicate.
It retains the existing contours, vertices and faces; no color area is removed.
Mesh diagnostics now report inconsistent face directions as well as open or
overused edges, while still writing the STL files.

## Preserved behavior

- Brush and Line edits remain drafts until Calculate.
- Manual print strokes and Background keep their existing protections.
- Min. Island Area remains a separate size-based cleanup during Calculate;
  use 0 when automatically detected tiny details must be retained.
- Preview and STL generation use the same frozen final color map.
- Output stays in `<ProjectName>_STL`, with English filenames.

## Update

1. Extract this pack into a fresh folder.
2. On Windows, run `build_exe.bat` to build
   `dist/Logo to STL Tool 9.1.exe`, or use `start_app.bat` to run the source.
3. Load the original image and click **(Start) Analyze Colors** again. The new
   edge correction cannot be applied merely by calculating an old analysis.
4. Assign the detected shades, inspect Manual and Calculate, then export.

Existing profile/settings files continue to use `~/.logo_inlay_tool/`.

## Validation

The original reported defect was reproduced against unchanged V9.0, then tested
with this version using the supplied image and original synthetic regression
fixtures. The package includes the runnable tests and
[TEST_REPORT_V9_1.md](TEST_REPORT_V9_1.md), with actual results and limitations.

No proprietary sample logos or screenshots are included. The Windows executable
and native Windows window layout were not executed in the Linux test environment.

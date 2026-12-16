# Logo to STL Tool

A Windows desktop application that turns a raster logo into separate STL files for multi-color 3D printing, plus matching cutout bodies.

## Current version: 9.1

Version 9.1 fixes false-color fringes at image edges. A mixed pixel between black and cream can be numerically closer to olive than to either endpoint. A global nearest-color classifier can therefore create a thin green line where the source has only a black/cream transition.

Analysis now checks uncertain edge pixels against nearby, confident source colors. It corrects a third-color assignment only when a local two-color blend explains the source pixel substantially better. Close matches to real palette colors are preserved, including one-pixel details. Background is excluded from the color evidence.

The correction runs during **(Start) Analyze Colors**. Re-analyze an image in 9.1 to get the new result; pressing Calculate on an old analysis cannot redo source-color recognition. Re-analysis resets grouping and manual edits.

See [RELEASE_NOTES_v9.1.md](RELEASE_NOTES_v9.1.md) and [TEST_REPORT_V9_1.md](TEST_REPORT_V9_1.md) for the changes, measured regression results and test limitations.

## Workflow

1. Select a PNG, JPG/JPEG, WEBP or BMP logo and click **(Start) Analyze Colors**. Choose the number of real source colors under **Colors to detect**.
2. Below the Edit preview, click **Show** for a detected shade, then a color button to assign its print group. Several shades can share a group. Use **AUTO** when a shade needs to become different neighboring colors in different places; use **BG** to remove it.
3. In **Manual**, use Brush, Line, Fill Area or Eyedropper for corrections. Brush defaults to one pixel. Your strokes appear immediately; other tabs keep the last calculated result until you click **Calculate**.
4. Click **Calculate** to resolve AUTO and commit the edited map. Check **STL Preview** and, if useful, **Final Preview** for placement on a target surface.
5. Click **(Finish) Generate STLs**. The output folder defaults to `<ProjectName>_STL` next to the source image. **Folder** selects a different parent directory.

SVG input is not supported. Export it to a raster format before loading.

## One final color map

The V9 architecture remains: **after Calculate, color ownership is frozen**.

- Manual strokes are edits to a draft; Calculate commits the result.
- AUTO uses only print colors sharing real horizontal or vertical edges with its connected region.
- Background remains empty and cannot be filled by AUTO or STL generation.
- The committed map is read-only. STL Preview, Final Preview and export share that map.
- Every final pixel becomes an exact rectangular cell in the geometry. Adjacent colors share boundaries; export does not independently smooth or recolor them.

Small raster steps can still be visible on curves. Analysis Resolution is an upper limit, not an upscaler: increasing it beyond the source image size does not invent detail. A clear, sufficiently large source logo gives the best starting point.

## Color recognition and cleanup

**Blended edge correction** is automatic during analysis. It uses both source RGB values and nearby color evidence; it does not simply delete every narrow component or replace it with the most common global color. The analysis status reports how many pixels were corrected.

**Min. Island Area (mm²)** is a separate optional cleanup during Calculate. Components below this physical area may be reassigned to a stable, directly adjacent print color, using shared edges and then local majority. Setting it to **0** disables this size-based cleanup and preserves small detected details. Manually painted print pixels are protected even when the threshold is larger than their area.

**Group similar colors automatically** merges close detected shades during analysis. If disabled, separate detected shades begin in separate numbered groups. Color Distance controls this merge, not edge correction.

An isolated AUTO region without an edge-adjacent print color produces a clear calculation error. It needs a manual assignment; no remote palette color is silently substituted.

The program cannot infer artistic intent from every ambiguous pixel. For example, a real gray line can have the same RGB value as a black/white edge blend. Clear palette matches are deliberately kept; complex gradients and heavily compressed or very small images can still need manual work.

## Manual tools

- **Brush** and **Line** draw with the selected print color, AUTO or BG.
- **Fill Area** changes the connected area under the pointer.
- **Eyedropper** selects a group's drawing target.
- **Undo** and **Reset** revert draft changes.
- Mouse wheel zooms; the middle button pans.
- **Background Color** changes only the Manual display background.
- **Calculate** applies pending changes to the other previews and export.

## Dimensions and target surface

Logo Width and Logo Height control the exact final STL footprint, ignoring removed/transparent outer margins. With **Lock aspect ratio** enabled, editing either dimension updates the other. With it disabled, both dimensions are independent.

Part Height controls the printed colors. Cutout Depth controls the cutout bodies. Clearance expands the negative cutout's outer boundary; 0 makes an exact footprint match.

Target surface dimensions and color are used by Final Preview for placement. They do not change the source color detection.

## Compact display support

The Quick Workflow and left settings sections can collapse. Drag the visible **DRAG TO RESIZE PREVIEW / COLORS** grip to make more room for the detected colors; the Edit image scales with its pane. Settings, detected colors and STL Preview support scrolling.

File & Export, Logo & Analysis and Color Analysis open by default. Profile, Target Surface & Fit and Geometry & Cleanup start collapsed.

## Output

An example project produces English filenames:

```text
my_project_color_01_black.stl
my_project_color_02_white.stl
my_project_color_03_green.stl
my_project_complete_cutout.stl
my_project_negative_clearance_0_08mm.stl
my_project_preview.png
my_project_info.json
my_project_original.png
```

The original copy keeps its source extension. The JSON records dimensions, files, area checks and mesh warnings. Mesh diagnostics do not block STL output; a slicer can still repair a mesh when necessary.

## Run from source

Use Python 3.10 or later with Tkinter available:

```bash
python -m pip install -r requirements.txt
python logo_inlay_app.py
```

On Windows you can also run `start_app.bat`.

## Build the Windows executable

Run `build_exe.bat` on Windows. The script locates Python, installs the requirements and runs PyInstaller. The result is:

```text
dist/Logo to STL Tool 9.1.exe
```

Python is needed on the build computer. The bundled executable is intended to run on compatible Windows computers without a separate Python installation. Build for the Windows architecture you intend to distribute. This release's Windows build and interactive Windows GUI need local verification; they were not run in the Linux test environment.

## Settings and profiles

Settings and named profiles retain the existing location for compatibility:

```text
~/.logo_inlay_tool/settings.json
~/.logo_inlay_tool/profiles.json
```

On Windows, `~` is your user profile directory. The profile section's **Save** button saves the current settings as a named profile. Source filenames remain `logo_inlay_app.py` and `logo_inlay_core.py` so existing repository files can be replaced directly.

## Reproducible tests

The package includes synthetic regression tests; no proprietary sample logos are distributed.

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

See the test report for which checks use real core/app handlers and which require an interactive display. A passing test run is evidence for those cases, not a guarantee about every possible logo or slicer.

## Development and license

Created by **Florian Hofmann Hesse** with development assistance from **ChatGPT by OpenAI**.

MIT License. See [LICENSE](LICENSE). No rights to third-party logos are included.

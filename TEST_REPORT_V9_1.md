# Test report: Logo to STL Tool 9.1

Date: 16 December 2026

## Scope and actual result

The reported third-color edge defect was reproduced against unchanged V9.0. This release adds local source-color blend checks during analysis, preserves detected shade IDs during Calculate when ownership stays unchanged, and fixes a numerical cap-orientation issue found during the full-size STL export test.

Final combined execution: **39 passed, 1 skipped in 2.46 seconds**.

The skipped test requires a real Tk window. This report does **not** claim a live Windows UI test or an executed Windows EXE build.

## Baseline provenance and regression proof

The baseline V9.0 package was compared with the current public GitHub repository contents. Both Python source files matched the repository's Git blob hashes:

| File | V9.0 Git blob SHA-1 |
| --- | --- |
| logo_inlay_core.py | 7b3217803d3c1c71b1517fab563586cda315d4ea |
| logo_inlay_app.py | 1e1ba996ef05cbc197c18cfdfb41eb7042fb2bfd |

Exactly the same 30 core/mesh regression cases were run on both versions:

| Source version | Passed | Failed |
| --- | ---: | ---: |
| Unmodified V9.0 | 16 | 14 |
| Fixed V9.1 | 30 | 0 |

The V9.0 failures cover blended straight and diagonal edges, PNG/WebP/JPEG and downscaled inputs, separately assignable detected shades, a source-to-STL thin-detail case, numerical triangle orientation and its missing diagnostic warning. These are behavioral regressions, not tests that merely assert that new helpers exist.

The remaining nine passing cases exercise application handlers and workers. A separate native-window test is skipped when no display is available.

## Reported SKYJO input

The supplied original file was used locally and is not included in this package.

- Source: RGBA WEBP, **2048 × 695 pixels**.
- SHA-256: 8e8ab64d6cda5734654d62bb64b6a8d203e12b06e8c7c74d6289cca522eb8584.
- Colors to detect: **3**.
- Analysis Resolution: **3000**, so this smaller source is not upscaled.
- Background: **Remove outer connected color**.
- Similar-color merge: enabled, distance **18**.
- Print groups: White, Black, Green.
- Width/Height: **30 × 30 mm**, aspect lock disabled.
- Min. Island Area: **0.01 mm²** (15 source pixels at this size).

The screenshots show a different raster size. The figures below refer to the supplied original file identified above, not to an assumed reconstruction of the screenshot's exact pixel map.

### Measured color result

| Check | V9.0 | V9.1 |
| --- | ---: | ---: |
| Green components immediately after analysis | 3,253 | 11 |
| Green components after Calculate | 40 | **6** |
| Green pixels on two inspected black/cream J-edge samples | 178 | **0** |
| Pixels moved by the separate island cleanup | 5,309 | **5** |

Analysis corrects **7,459** uncertain edge assignments. The remaining five isolated one-pixel components are handled by the existing area cleanup. The six large original green components are preserved pixel-for-pixel, with areas of **164,559; 20,002; 18,100; 5,950; 3,591; and 2,563 pixels**. Source visibility and final Background masks are unchanged.

The J samples are zero-based source coordinates x = 1320 and x = 1417, with 320 <= y < 411. These measurements concern deliberately inspected black/cream boundaries, not an assertion that every possible pixel in any image has known artistic intent.

The same input was also tested at two smaller analysis limits:

| Analysis limit | Actual analysis raster | Green components after Calculate, V9.0 → V9.1 |
| --- | --- | ---: |
| 3000 | 2048 × 695 | 40 → **6** |
| 1600 | 1600 × 543 | 49 → **6** |
| 800 | 800 × 271 | 95 → **6** |

Repeated Calculate calls produce identical maps at these three resolutions. Additional 600-pixel analysis checks with 3, 4, 8 and 12 requested colors maintain valid contiguous cluster IDs, consistent swatch/count mappings and the exact visible-pixel total.

### Source → final map → geometry → STL

For the native-size input, every cropped pixel center was checked against every print-group polygon: **3,879,210 ownership comparisons**, all matching the final color map.

- Missing area: **0.0 mm²**.
- Numerically measured overlap: **4.66 × 10⁻¹² mm²**, floating-point roundoff.
- The saved preview PNG is pixel-identical to the preview rendered from the final map.
- The final map remains unchanged after preview and export.
- Color mesh volumes match their exact two-dimensional areas × part height within STL serialization tolerance.

All five files were actually written and reloaded:

| File | Watertight | Consistent face directions |
| --- | --- | --- |
| White color STL | Yes | Yes |
| Black color STL | Yes | Yes |
| Green color STL | Yes | Yes |
| Complete cutout STL | Yes | Yes |
| Negative cutout STL, 0.08 mm clearance | Yes | Yes |

No mesh warnings were returned for this export. The color parts used 0.8 mm height and the cutout bodies 0.82 mm depth. No slicer application was executed, so these checks do not claim compatibility testing in every slicer.

The full-size export exposed the additional triangle-orientation bug: an almost-collinear clockwise cap triangle's absolute-coordinate shoelace sum rounded to zero. Using GEOS's robust orientation predicate fixed the directions while preserving all vertices, faces, contours and color ownership. A compact, original five-vertex numerical polygon reproduces this failure independently of the proprietary logo and is included in the tests.

Approximate single-run times in this environment: analysis **0.62 s**, Calculate **0.07 s**, geometry/preview **0.56 s**, five-file export with diagnostics **2.84 s**. These measurements are observations, not Windows performance guarantees.

## Packaged tests

### Color and final-map regressions — 28 cases

The synthetic patterns cover:

- Black/cream edge blends at different coverage fractions and angles.
- One- and three-pixel transitions, including image resizing.
- PNG, WEBP and JPEG inputs.
- Genuine one-pixel olive lines, dots and diagonal contours.
- Genuine gray third-color details, including a high requested palette size.
- Exact one- and two-color inputs.
- Deterministic analysis and unchanged source arrays.
- Transparent evidence exclusion, BG barriers, semi-transparent real colors and fully transparent input handling.
- Manual locks, explicit Background holes and AUTO's real-edge adjacency rules.
- Separately reassigning two detected shades after they temporarily shared a print group.
- Resolved AUTO/cleanup labels reaching Manual correctly.
- Exact geometric ownership and unchanged frozen maps.
- A real one-pixel source line and dot through analysis, Calculate with cleanup disabled, geometry, five exported STLs and STL reload.

The one-pixel source detail test deliberately uses **Min. Island Area = 0**. The new edge correction protects confident palette matches; the separate, explicitly enabled area cleanup can still remove automatically detected components below its threshold. Manually painted pixels remain protected.

### Mesh regressions — 2 cases

- A nearly collinear cap fixture preserves all **16 faces and 10 vertices**, its original polygon and exact raw volume, while producing consistent winding before and after STL serialization.
- An intentionally reversed face in a closed cube is reported as a winding warning. The STL is still written, preserving the requested repair-in-slicer fallback.

### Application-handler integration — 9 cases

These use real App initialization, Tcl variables/traces, application handlers, background threads, callback queue, Pillow rendering, the color pipeline and STL exporter. Visible widgets, dialogs and PhotoImage are substituted at the display boundary. The tests do **not** prove native screen layout or physical mouse input.

Coverage includes asynchronous Analyze and recovery from an intentional worker error; Show/group/Calculate state; exact one-pixel Brush and live draft overlay; Line/Undo/Reset/Eyedropper/zoom/pan; Fill Area; AUTO/BG/manual-lock commitment; Final Preview refresh; STL Preview's frozen input; pending-edit preview/export guards; project-named output folders; and actual worker export from an independent snapshot.

The handler export fixture also writes and reloads five valid STL meshes at the requested **60 × 30 mm** footprint.

## Environment and reproduction

Executed on Linux with Python **3.12.16**, NumPy **2.3.5**, Pillow **13.0.0**, OpenCV **5.1.0** (headless package), Shapely **2.2.0**, trimesh **5.2.5**, pytest **9.2.0**, and Tcl **9.0**.

The production requirements are unchanged. No new runtime package is introduced; pytest is listed separately for development.

Run from the extracted package root:

    python -m pip install -r requirements-dev.txt
    python -m pytest -q

The final recorded run disabled unrelated, environment-installed pytest plugins with PYTEST_DISABLE_PLUGIN_AUTOLOAD=1. This setting is optional in a clean environment. It avoids an unrelated deprecation warning from an externally installed anyio pytest plugin.

To compare the color/mesh cases against another checkout, set LOGO_TEST_SOURCE to that checkout and run only tests/test_color_regression.py and tests/test_mesh_orientation.py.

Source syntax compilation also passed. The Windows build/start scripts were reviewed for version/name consistency but not executed.

## Explicit limits

- Native Windows UI, keyboard/mouse interaction, Windows packaging and launching the EXE were not executed here.
- The optional live-Tk test is explicitly skipped because a usable display is unavailable.
- The conservative local edge check cannot determine artistic intent in every ambiguous image. Genuine palette matches remain protected; extremely compressed images, real gradients or small multicolored details can still need editing.
- No proprietary logos or screenshots are distributed in this package. All packaged image fixtures are generated original geometric patterns.

## Tested source checksums

- logo_inlay_core.py — SHA-256 3e16beba26b5e71ae7cefed10468e059b4585864a39d89bcb372bf6650794cbf
- logo_inlay_app.py — SHA-256 e434cf07c583622506a89c5e62bb630b8589ec45c8bc7c3b9a6e079f6efa5d79


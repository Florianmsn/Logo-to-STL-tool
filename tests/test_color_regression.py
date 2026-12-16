"""Behavioral regression tests for logo-color boundaries and committed output.

Run against any checkout without copying private example logos:
    LOGO_TEST_SOURCE=/path/to/checkout python -m pytest -q test_color_regression.py
All image fixtures below are programmatically generated original test patterns.
"""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from shapely.geometry import Point


DEFAULT_SOURCE = Path(__file__).resolve().parents[1]
if not (DEFAULT_SOURCE / "logo_inlay_core.py").is_file():
    DEFAULT_SOURCE /= "Logo-to-STL-tool-v9.1-GitHub"
SOURCE = Path(os.environ.get("LOGO_TEST_SOURCE", DEFAULT_SOURCE))
spec = importlib.util.spec_from_file_location("color_regression_core", SOURCE / "logo_inlay_core.py")
core = importlib.util.module_from_spec(spec)
spec.loader.exec_module(core)

BLACK = np.array([1, 1, 1], dtype=np.uint8)
CREAM = np.array([252, 233, 194], dtype=np.uint8)
OLIVE = np.array([128, 145, 43], dtype=np.uint8)


def blend(a, b, coverage):
    return np.rint(a.astype(float) * (1 - coverage) + b.astype(float) * coverage).astype(np.uint8)


def fixture_image():
    """Large palette regions with a separated black/cream boundary."""
    rgb = np.empty((144, 200, 3), dtype=np.uint8)
    rgb[:] = BLACK
    rgb[8:136, 8:48] = OLIVE
    rgb[8:136, 80:190] = CREAM
    return rgb


def analyze(tmp_path, rgb, **kwargs):
    path = tmp_path / "synthetic_colors.png"
    Image.fromarray(rgb).save(path)
    defaults = dict(working_pixels=3000, detect_colors=3, auto_merge=False)
    defaults.update(kwargs)
    return core.analyze_colors(path, **defaults)


def cluster_for(result, color):
    centers = np.asarray(result["centers"], dtype=float)
    return int(np.argmin(np.sum((centers - color) ** 2, axis=1)))


def canonical_map(result):
    out = np.full(result["label_img"].shape, -1, dtype=np.int16)
    for i, color in enumerate((BLACK, CREAM, OLIVE)):
        out[result["label_img"] == cluster_for(result, color)] = i
    return out


@pytest.mark.parametrize("coverage, expected", [(0.35, 0), (0.45, 0), (0.55, 1), (0.65, 1)])
def test_long_blended_edge_uses_one_of_actual_neighbor_colors(tmp_path, coverage, expected):
    rgb = fixture_image()
    rgb[8:136, 80] = blend(BLACK, CREAM, coverage)
    result = analyze(tmp_path, rgb)
    mapped = canonical_map(result)
    # Exclude two corner rows: this assertion concerns a straight two-color edge.
    assert np.all(mapped[12:132, 80] == expected), (
        "A black/cream transition must not introduce the remote olive palette color."
    )
    assert np.all(mapped[12:132, 79] == 0)
    assert np.all(mapped[12:132, 81] == 1)


def test_corner_and_diagonal_antialias_do_not_introduce_remote_color(tmp_path):
    rgb = fixture_image()
    yy, xx = np.indices(rgb.shape[:2])
    region = (yy >= 12) & (yy < 132) & (xx >= 65)
    signed = xx - (90 + (yy - 12) * 0.25)
    coverage = np.clip(signed + 0.5, 0, 1)
    diagonal = np.rint(BLACK + (CREAM.astype(float) - BLACK) * coverage[..., None]).astype(np.uint8)
    rgb[region] = diagonal[region]
    mapped = canonical_map(analyze(tmp_path, rgb))
    assert not np.any(mapped[region] == 2)


def test_true_single_pixel_color_line_and_dot_are_preserved(tmp_path):
    rgb = fixture_image()
    rgb[20:125, 120] = OLIVE
    rgb[70, 165] = OLIVE
    result = analyze(tmp_path, rgb)
    mapped = canonical_map(result)
    assert np.all(mapped[20:125, 120] == 2)
    assert mapped[70, 165] == 2
    assert np.all(mapped[20:125, 119] == 1)
    assert np.all(mapped[20:125, 121] == 1)


def test_real_olive_detail_and_false_olive_blend_can_coexist(tmp_path):
    rgb = fixture_image()
    rgb[8:136, 80] = blend(BLACK, CREAM, 0.45)
    rgb[15:130, 120] = OLIVE
    rgb[70, 165] = OLIVE
    mapped = canonical_map(analyze(tmp_path, rgb))
    assert not np.any(mapped[12:132, 80] == 2)
    assert np.all(mapped[15:130, 120] == 2)
    assert mapped[70, 165] == 2


def test_exact_gray_third_color_is_not_mistaken_for_blended_edge(tmp_path):
    gray = blend(BLACK, CREAM, 0.5)
    rgb = fixture_image()
    rgb[np.all(rgb == OLIVE, axis=2)] = gray
    rgb[20:125, 120] = gray
    rgb[70, 165] = gray
    result = analyze(tmp_path, rgb)
    gray_id = cluster_for(result, gray)
    assert np.all(result["label_img"][20:125, 120] == gray_id)
    assert result["label_img"][70, 165] == gray_id


def test_analysis_is_deterministic_and_does_not_change_source(tmp_path):
    rgb = fixture_image()
    rgb[8:136, 80] = blend(BLACK, CREAM, 0.45)
    before = rgb.copy()
    a = analyze(tmp_path, rgb)
    b = analyze(tmp_path, rgb)
    np.testing.assert_array_equal(a["label_img"], b["label_img"])
    np.testing.assert_array_equal(a["centers"], b["centers"])
    np.testing.assert_array_equal(rgb, before)


def test_transparent_pixels_cannot_act_as_color_evidence(tmp_path):
    rgba = np.dstack((fixture_image(), np.full((144, 200), 255, dtype=np.uint8)))
    rgba[45:80, 110:150, :3] = OLIVE
    rgba[45:80, 110:150, 3] = 0
    result = analyze(tmp_path, rgba)
    assert np.all(result["label_img"][45:80, 110:150] == core.BG_ID)
    assert not np.any(result["visible_mask"][45:80, 110:150])


def test_true_edge_alpha_does_not_make_olive_disappear(tmp_path):
    rgba = np.dstack((fixture_image(), np.full((144, 200), 255, dtype=np.uint8)))
    rgba[8:136, 8, 3] = 128
    result = analyze(tmp_path, rgba)
    olive_id = cluster_for(result, OLIVE)
    assert np.all(result["label_img"][12:132, 8] == olive_id)


@pytest.mark.parametrize("palette_size", [1, 2])
def test_exact_one_and_two_color_inputs_are_unchanged(tmp_path, palette_size):
    rgb = np.empty((48, 96, 3), dtype=np.uint8)
    rgb[:] = BLACK
    if palette_size == 2:
        rgb[:, 48:] = CREAM
    result = analyze(tmp_path, rgb, detect_colors=palette_size)
    reconstructed = np.asarray(result["centers"])[result["label_img"]]
    np.testing.assert_array_equal(reconstructed, rgb)


def test_high_requested_palette_keeps_genuine_one_pixel_gray_feature(tmp_path):
    rgb = fixture_image()
    gray = blend(BLACK, CREAM, 0.5)
    rgb[20:125, 120] = gray
    rgb[70, 165] = gray
    # Request exceeds actual unique colors. The thin line is the only gray
    # feature, so a "no thick interior = noise" rule would destroy real data.
    result = analyze(tmp_path, rgb, detect_colors=12)
    gray_id = cluster_for(result, gray)
    assert np.all(result["label_img"][20:125, 120] == gray_id)
    assert result["label_img"][70, 165] == gray_id
    assert len(result["colors"]) == 4
    np.testing.assert_array_equal(result["centers"][gray_id], gray)


def test_no_visible_pixels_raise_meaningful_error(tmp_path):
    rgba = np.zeros((40, 100, 4), dtype=np.uint8)
    rgba[:, :, :3] = OLIVE
    with pytest.raises(ValueError, match="No visible pixels"):
        analyze(tmp_path, rgba)


def test_local_edge_evidence_does_not_cross_transparent_barrier(tmp_path):
    rgba = np.dstack((fixture_image(), np.full((144, 200), 255, dtype=np.uint8)))
    rgba[8:136, 80, :3] = blend(BLACK, CREAM, 0.65)
    rgba[8:136, 81, 3] = 0
    result = analyze(tmp_path, rgba)
    cream_id = cluster_for(result, CREAM)
    assert not np.any(result["label_img"][14:130, 80] == cream_id), (
        "A nearby white seed separated by transparent background must not be used."
    )
    assert np.all(result["label_img"][8:136, 81] == core.BG_ID)


def test_genuine_thin_olive_contour_is_preserved_in_every_direction(tmp_path):
    rgb = fixture_image()
    mask = np.zeros(rgb.shape[:2], dtype=bool)
    # Diamond is only a single source pixel thick, including diagonal contacts.
    for offset in range(1, 25):
        for x, y in ((133 + offset, 72 - 25 + offset),
                     (133 + 25 - offset, 72 + offset),
                     (133 - offset, 72 + 25 - offset),
                     (133 - 25 + offset, 72 - offset)):
            mask[y, x] = True
    rgb[mask] = OLIVE
    result = analyze(tmp_path, rgb)
    assert np.all(result["label_img"][mask] == cluster_for(result, OLIVE))


@pytest.mark.parametrize("suffix, save_options", [
    (".png", {}), (".webp", {"quality": 95}), (".jpg", {"quality": 95}),
])
def test_encoded_gradient_edges_do_not_gain_unrelated_color(tmp_path, suffix, save_options):
    rgb = fixture_image()
    # Three coverage samples represent an anti-aliased boundary in a resized
    # graphic. Compression may perturb values; the touching black and cream
    # surfaces remain the only credible owners of this edge.
    for x, coverage in ((79, .2), (80, .5), (81, .8)):
        rgb[8:136, x] = blend(BLACK, CREAM, coverage)
    path = tmp_path / ("synthetic_gradient" + suffix)
    Image.fromarray(rgb).save(path, **save_options)
    result = core.analyze_colors(path, working_pixels=3000, detect_colors=3, auto_merge=False)
    olive_id = cluster_for(result, OLIVE)
    assert not np.any(result["label_img"][18:126, 78:83] == olive_id)


def test_downscaled_antialias_edge_does_not_gain_unrelated_color(tmp_path):
    rgb = fixture_image()
    # Shift boundary off the downsampling grid, making LANCZOS create a mixed
    # source pixel at the exact edge.
    rgb[8:136, 80:83] = BLACK
    result = analyze(tmp_path, rgb, working_pixels=100)
    olive_id = cluster_for(result, OLIVE)
    assert result["label_img"].shape == (72, 100)
    assert not np.any(result["label_img"][10:62, 38:46] == olive_id)


def color_plan():
    return [
        {"cluster": 0, "group": "schwarz", "rgb": BLACK.tolist(), "enabled": True},
        {"cluster": 1, "group": "weiss", "rgb": CREAM.tolist(), "enabled": True},
        {"cluster": 2, "group": "gruen", "rgb": OLIVE.tolist(), "enabled": True},
        {"cluster": 3, "group": "auto verteilen", "rgb": [130, 130, 130], "enabled": True},
    ]


def test_locked_manual_single_pixel_and_background_hole_survive_calculate():
    labels = np.zeros((30, 60), dtype=np.int32)
    labels[:, 30:] = 1
    labels[10, 40] = 2
    locked = np.zeros_like(labels, dtype=bool)
    locked[10, 40] = True
    bg = np.zeros_like(labels, dtype=bool)
    bg[15:17, 15:17] = True
    result = core.finalize_color_map(labels, color_plan(), bg, locked, min_area_mm2=8, target_width_mm=60)
    assert result["final_group_map"][10, 40] == 2
    assert np.all(result["final_group_map"][bg] == core.BG_ID)
    assert np.count_nonzero(result["final_group_map"] == 2) == 1


def test_auto_cannot_use_non_touching_palette_color():
    labels = np.zeros((20, 50), dtype=np.int32)
    labels[:, 25:] = 1
    labels[5:15, 23:27] = 3
    labels[3:17, 3:10] = 2
    result = core.finalize_color_map(labels, color_plan(), min_area_mm2=0, target_width_mm=50)
    assert set(np.unique(result["final_group_map"][5:15, 23:27])) <= {0, 1}
    assert not np.any(result["final_group_map"] == core.AUTO_ID)


def test_diagonal_only_auto_contact_does_not_jump_across_background():
    labels = np.full((5, 5), -1, dtype=np.int32)
    labels[1, 1] = 2
    labels[2, 2] = 3
    labels[4, 4] = 1
    with pytest.raises(ValueError, match="AUTO"):
        core.finalize_color_map(labels, color_plan(), min_area_mm2=0)


def test_calculate_preserves_detected_color_identity_for_later_regrouping():
    # Two distinct detected reds initially share a print color. After Calculate,
    # the user can still select and reassign only the darker detected red.
    labels = np.zeros((20, 60), dtype=np.int32)
    labels[:, 20:40] = 1
    labels[:, 40:] = 2
    plan = [
        {"cluster": 0, "group": "schwarz", "rgb": [1, 1, 1]},
        {"cluster": 1, "group": "rot", "rgb": [220, 30, 30]},
        {"cluster": 2, "group": "rot", "rgb": [150, 15, 15]},
    ]
    first = core.finalize_color_map(labels, plan, min_area_mm2=0)
    np.testing.assert_array_equal(first["resolved_label_img"], labels)
    changed_plan = [dict(p) for p in plan]
    changed_plan[2]["group"] = "gruen"
    second = core.finalize_color_map(first["resolved_label_img"], changed_plan, min_area_mm2=0)
    assert np.all(second["final_group_map"][:, 20:40] == 1)
    assert np.all(second["final_group_map"][:, 40:] == 2)


def test_resolved_manual_labels_still_publish_auto_and_cleanup_changes():
    labels = np.zeros((30, 60), dtype=np.int32)
    labels[:, 30:] = 1
    labels[6:10, 40:44] = 3  # AUTO inside cream.
    labels[15, 45] = 2  # A one-pixel unprotected print-color artifact.
    result = core.finalize_color_map(labels, color_plan(), min_area_mm2=2, target_width_mm=60)
    final_map = result["final_group_map"]
    resolved = result["resolved_label_img"]
    assert np.all(resolved[6:10, 40:44] == 1)
    assert resolved[15, 45] == 1
    reconstructed = core._labels_to_group_map(resolved, core._build_group_model(color_plan()))
    np.testing.assert_array_equal(reconstructed, final_map)


def test_calculate_and_geometry_do_not_mutate_input_or_reclassify_pixels():
    labels = np.zeros((20, 50), dtype=np.int32)
    labels[:, 25:] = 1
    labels[4:16, 8:18] = 2
    labels[7:11, 35:39] = -1
    before = labels.copy()
    final = core.finalize_color_map(labels, color_plan(), min_area_mm2=0, target_width_mm=50)
    final_map = final["final_group_map"]
    frozen = final_map.copy()
    final_map.setflags(write=False)
    geometry = core.build_exact_geometry(final_map, final["group_defs"], width_mm=50, height_mm=20, keep_aspect=False)
    preview = core.build_partition_preview(final_map, final["group_defs"], manual_width_mm=50, manual_height_mm=20, keep_aspect=False)
    np.testing.assert_array_equal(labels, before)
    np.testing.assert_array_equal(final_map, frozen)
    np.testing.assert_array_equal(preview["label_img"], final_map)
    assert geometry["overlap_area_mm2"] < 1e-8
    assert geometry["total"].area == np.count_nonzero(final_map >= 0)
    for item in final["group_defs"]:
        if not item["present"]:
            continue
        geom = geometry["geoms"][item["name"]]
        assert geom.area == np.count_nonzero(final_map == item["id"])
        # All pixel centers, not just area totals, retain the exact color owner.
        for y in range(final_map.shape[0]):
            for x in range(final_map.shape[1]):
                assert geom.contains(Point(x + .5, final_map.shape[0] - y - .5)) == bool(final_map[y, x] == item["id"])


def test_real_source_one_pixel_details_survive_analysis_to_stl_when_cleanup_off(tmp_path):
    """The edge repair must not erase genuine fine details from the source."""
    rgb = fixture_image()
    rgb[8:136, 80] = blend(BLACK, CREAM, 0.45)
    rgb[20:125, 120] = OLIVE
    rgb[70, 165] = OLIVE
    analyzed = analyze(tmp_path, rgb)
    names = ("schwarz", "weiss", "gruen")
    palette = np.asarray((BLACK, CREAM, OLIVE), dtype=float)
    plan = []
    for row in analyzed["colors"]:
        target = int(np.argmin(np.sum((palette - row["rgb"]) ** 2, axis=1)))
        plan.append(dict(row, group=names[target]))
    final = core.finalize_color_map(
        analyzed["label_img"], plan, min_area_mm2=0,
        target_width_mm=200, target_height_mm=144, keep_aspect=False,
    )
    final_map = final["final_group_map"]
    green_id = next(item["id"] for item in final["group_defs"] if item["name"] == "gruen")
    assert np.all(final_map[20:125, 120] == green_id)
    assert final_map[70, 165] == green_id
    assert not np.any(final_map[12:132, 80] == green_id)
    frozen = final_map.copy()
    final_map.setflags(write=False)

    geometry = core.build_exact_geometry(
        final_map, final["group_defs"], width_mm=200, height_mm=144,
        keep_aspect=False, center_output=False,
    )
    green = geometry["geoms"]["gruen"]
    assert green.contains(Point(120.5, 144 - 20.5))
    assert green.contains(Point(165.5, 144 - 70.5))
    assert not green.contains(Point(119.5, 144 - 20.5))
    assert not green.contains(Point(164.5, 144 - 70.5))
    expected_area = 128 * 40 + 105 + 1
    assert green.area == expected_area

    out_dir = tmp_path / "fine_details_STL"
    metadata = core.generate_logo_stls(
        tmp_path / "synthetic_colors.png", out_dir, "fine_details",
        final_map, final["group_defs"], manual_width_mm=200,
        manual_height_mm=144, keep_aspect=False, height_mm=0.8,
        center_output=False,
    )
    green_file = next(item["file"] for item in metadata["colors"] if item["group"] == "gruen")
    mesh = core.trimesh.load(out_dir / green_file, force="mesh", process=True)
    assert mesh.is_watertight
    assert mesh.is_winding_consistent
    assert mesh.volume == pytest.approx(expected_area * 0.8, rel=1e-6)
    # Inspect the isolated source dot directly in the written STL, avoiding
    # optional ray-casting dependencies. One source pixel is exactly 1 x 1 mm.
    dot_vertices = mesh.vertices[(mesh.vertices[:, 0] >= 165) & (mesh.vertices[:, 0] <= 166)]
    assert len(dot_vertices) >= 8
    np.testing.assert_allclose(np.ptp(dot_vertices, axis=0), [1, 1, 0.8], atol=1e-6)
    assert len(metadata["files"]) == 5
    assert all((out_dir / filename).is_file() for filename in metadata["files"])
    np.testing.assert_array_equal(final_map, frozen)


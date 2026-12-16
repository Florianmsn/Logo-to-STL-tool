"""Numerical STL-orientation regressions; no source-logo fixtures required."""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path

import numpy as np
import pytest
from shapely.geometry import Polygon
import trimesh


SOURCE = Path(os.environ.get("LOGO_TEST_SOURCE", Path(__file__).resolve().parents[1]))
spec = importlib.util.spec_from_file_location("mesh_regression_core", SOURCE / "logo_inlay_core.py")
core = importlib.util.module_from_spec(spec)
spec.loader.exec_module(core)


def test_nearly_collinear_cap_keeps_consistent_winding_after_stl_roundtrip(tmp_path):
    # A five-point numerical polygon with almost-collinear A/B/C. Scaling a
    # raster grid and centering its coordinates is enough to trigger floating
    # cancellation in the old shoelace orientation calculation. The overall
    # polygon has substantial area; just one triangulated cap is almost flat.
    points = [(130, 353), (131, 353), (131, 352), (136, 348), (237, 246)]
    polygon = Polygon([(x * (30 / 1910) - 15, y * (30 / 677) - 15)
                       for x, y in points])
    assert polygon.is_valid and polygon.area > 0.03
    original_wkb = polygon.wkb
    mesh = core._extrude_polygon_manifold(polygon, .8)
    assert mesh.is_watertight
    assert mesh.is_winding_consistent
    assert mesh.volume == pytest.approx(polygon.area * .8, abs=1e-12)
    # No cap or boundary face may be discarded to hide an orientation failure.
    assert len(mesh.faces) == 16
    assert len(mesh.vertices) == 10
    assert polygon.wkb == original_wkb

    output = tmp_path / "numerical_polygon.stl"
    warning = core.export_repaired_stl(mesh, output)
    assert warning is None
    loaded = trimesh.load_mesh(output, process=True)
    assert loaded.is_watertight
    assert loaded.is_winding_consistent
    assert len(loaded.faces) == 16
    # Binary STL stores float32 coordinates; tolerate only serialization error.
    assert loaded.volume == pytest.approx(polygon.area * .8, abs=1e-5)
    assert np.isfinite(loaded.vertices).all()


def test_inconsistent_face_directions_are_reported_but_stl_is_still_written(tmp_path):
    mesh = trimesh.creation.box(extents=(1, 1, 1))
    faces = mesh.faces.copy()
    faces[0] = faces[0][::-1]
    mesh.faces = faces
    assert mesh.is_watertight and not mesh.is_winding_consistent

    output = tmp_path / "repairable_winding.stl"
    warning = core.export_repaired_stl(mesh, output)
    assert output.is_file() and output.stat().st_size > 84
    assert warning is not None
    assert warning["watertight"] is True
    assert warning["raw_winding_consistent"] is False
    assert warning["winding_consistent"] is False


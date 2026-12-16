"""Application-handler integration tests, with an explicit optional live-Tk test.

The headless tests use a real Tcl interpreter, Tk variables/traces, App handlers,
background threads, the UI callback queue, Pillow rendering, the color pipeline
and actual STL export. Only visible widgets, dialogs and PhotoImage are replaced
at the display boundary. These tests do not claim to validate desktop layout or
native mouse input. ``test_live_tk_window_and_analysis`` covers a real Tk window
when a display is available and otherwise reports SKIPPED.

The generated fixture is an original geometric pattern, not a third-party logo.
Run from the repository root with ``python -m pytest -q tests/test_gui_workflow.py``.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace

import numpy as np
from PIL import Image
import pytest
import tkinter as tk

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import logo_inlay_app as gui
import logo_inlay_core as core


class DisplayWidget:
    """Record widget calls; no image processing or application logic lives here."""

    def __init__(self, parent=None, **options):
        self.parent = parent
        self.options = dict(options)
        self.children = []
        self.bindings = {}
        self.items = {}
        self.next_item = 0
        self.scroll_calls = []
        if isinstance(parent, DisplayWidget):
            parent.children.append(self)

    def pack(self, *args, **kwargs):
        return None

    grid = pack
    columnconfigure = pack
    rowconfigure = pack

    def configure(self, **kwargs):
        self.options.update(kwargs)

    config = configure

    def cget(self, name):
        return self.options.get(name)

    def bind(self, event, callback=None, *args, **kwargs):
        if callback is not None:
            self.bindings[event] = callback
        return self.bindings.get(event)

    def winfo_children(self):
        return list(self.children)

    def winfo_width(self):
        return 800

    def winfo_height(self):
        return 480

    def winfo_rootx(self):
        return 0

    winfo_rooty = winfo_rootx

    def destroy(self):
        if isinstance(self.parent, DisplayWidget) and self in self.parent.children:
            self.parent.children.remove(self)
        self.children.clear()

    def invoke(self):
        return self.options["command"]()

    def create_line(self, *args, **kwargs):
        self.next_item += 1
        self.items[self.next_item] = (args, kwargs)
        return self.next_item

    create_image = create_line
    create_rectangle = create_line
    create_text = create_line
    create_oval = create_line

    def delete(self, target):
        if target == "all":
            self.items.clear()
        else:
            self.items.pop(target, None)

    def coords(self, item, *args):
        if args and item in self.items:
            self.items[item] = (args, self.items[item][1])
        return self.items.get(item, ((), {}))[0]

    def itemconfigure(self, item, **kwargs):
        if item in self.items:
            self.items[item][1].update(kwargs)

    def yview_scroll(self, *args):
        self.scroll_calls.append(args)

    def yview(self):
        return (0.0, 0.5)


class DisplayNotebook:
    def __init__(self):
        self.current = "Edit"

    def select(self, value=None):
        if value is not None:
            self.current = value
        return self.current

    def tab(self, tab, option):
        assert option == "text"
        return tab


class PhotoBoundary:
    def __init__(self, image, *args, **kwargs):
        self.image = image.copy()


def make_original_fixture(path):
    arr = np.zeros((100, 200, 4), dtype=np.uint8)
    arr[10:90, 10:190] = (128, 145, 43, 255)
    arr[18:82, 18:182] = (1, 1, 1, 255)
    arr[26:74, 60:150] = (252, 233, 194, 255)
    # Mixed black/cream edge samples used to become the unrelated green color.
    arr[26:74, 59] = (108, 105, 83, 255)
    arr[26:74, 150] = (152, 141, 120, 255)
    # A true thin green detail must not be confused with the blended samples.
    arr[35:65, 120] = (128, 145, 43, 255)
    arr[40:50, 25:35] = (0, 0, 0, 0)
    Image.fromarray(arr).save(path)
    return arr


def wait_for_ui(app, predicate, timeout=20.0):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        app.update()
        if predicate():
            app.update()
            return
        time.sleep(0.005)
    pytest.fail(f"Application worker did not finish: {app.status.get()}")


@pytest.fixture
def handler_app(tmp_path, monkeypatch):
    """Initialize the real App, replacing only its display boundary."""
    interpreter = tk.Tcl()
    monkeypatch.setattr(tk, "_default_root", interpreter)

    def attach_interpreter(self, *args, **kwargs):
        self.tk = interpreter.tk
        self._w = "."
        self.children = {}
        self._tclCommands = []
        self._last_child_ids = {}

    monkeypatch.setattr(tk.Tk, "__init__", attach_interpreter)
    for method in ("title", "geometry", "minsize", "protocol"):
        monkeypatch.setattr(gui.App, method, lambda self, *a, **k: None)
    for constructor in ("Frame", "Label", "LabelFrame", "Button", "Checkbutton"):
        monkeypatch.setattr(gui.ttk, constructor, DisplayWidget)
    monkeypatch.setattr(tk, "Canvas", DisplayWidget)
    monkeypatch.setattr(tk, "Button", DisplayWidget)
    monkeypatch.setattr(gui.ImageTk, "PhotoImage", PhotoBoundary)

    config_dir = tmp_path / "isolated_settings"
    monkeypatch.setattr(gui, "APP_DIR", config_dir)
    monkeypatch.setattr(gui, "SETTINGS_FILE", config_dir / "settings.json")
    monkeypatch.setattr(gui, "PROFILES_FILE", config_dir / "profiles.json")

    def display_boundary(self):
        self.preview = DisplayWidget()
        self.colors_inner = DisplayWidget()
        self.colors_canvas = DisplayWidget()
        self.manual_canvas = DisplayWidget()
        self.manual_bg_swatch = DisplayWidget()
        self.manual_target_buttons_frame = DisplayWidget()
        self.deck_preview = DisplayWidget()
        self.notebook = DisplayNotebook()
        self.tab_stl = "STL Preview"
        self.tab_manual = "Manual"
        self.tab_deck = "Final Preview"
        self.group_status = tk.StringVar(value="")
        self.manual_pending_text = tk.StringVar(value="")
        self.final_preview_status = tk.StringVar(value="")
        self.stl_scroll = SimpleNamespace(inner=DisplayWidget(), rebound=False)
        self.stl_scroll.bind_mousewheel_recursive = lambda widget=None: setattr(
            self.stl_scroll, "rebound", True
        )
        self.test_buttons = {
            "Analyze": DisplayWidget(command=self.start_analyze),
            "Calculate": DisplayWidget(command=self.calculate_manual_result),
            "Generate": DisplayWidget(command=self.start_generate),
        }

    monkeypatch.setattr(gui.App, "build_ui", display_boundary)
    messages = []
    for name in ("showerror", "showwarning", "showinfo"):
        monkeypatch.setattr(
            gui.messagebox, name,
            lambda *a, kind=name, **k: messages.append((kind, a)),
        )
    monkeypatch.setattr(gui.messagebox, "askyesno", lambda *a, **k: True)
    app = gui.App()
    app.test_messages = messages
    app.min_area.set(0.0)
    app.detect_colors.set(3)
    app.working_pixels.set(300)
    app.target_w.set(60.0)
    image_path = tmp_path / "geometric_fixture.png"
    make_original_fixture(image_path)
    monkeypatch.setattr(gui.filedialog, "askopenfilename", lambda **k: str(image_path))
    app.choose_image()
    assert app.analysis is None
    assert app.preview_photo is not None
    app.test_buttons["Analyze"].invoke()
    wait_for_ui(app, lambda: not app.analysis_busy)
    assert app.analysis is not None, messages
    assert app.committed_final_group_map is not None, messages

    yield app

    # Finish workers before allowing patched UI boundaries to disappear.
    wait_for_ui(
        app,
        lambda: not (app.analysis_busy or app.generate_busy or app.final_preview_busy),
    )
    app._closing = True
    for after_id in app.tk.splitlist(app.tk.call("after", "info")):
        app.after_cancel(after_id)
    for command in list(app._tclCommands or []):
        app.deletecommand(command)


def assign_standard_groups(app):
    expected = {
        "weiss": np.array([252, 233, 194]),
        "schwarz": np.array([1, 1, 1]),
        "gruen": np.array([128, 145, 43]),
    }
    for row in app.color_rows:
        group = min(expected, key=lambda g: np.linalg.norm(np.array(row["rgb"]) - expected[g]))
        app.toggle_highlight(row["cluster"])
        app.assign_selected_to_named_group(group)
    assert app.manual_changes_pending
    assert app.test_buttons["Calculate"].invoke()
    return {item["name"]: item["id"] for item in app.committed_group_defs}


def mouse_event(app, x, y):
    ox, oy = app.manual_offset
    return SimpleNamespace(
        x=ox + (x + 0.5) * app.manual_scale,
        y=oy + (y + 0.5) * app.manual_scale,
    )


def paint_dab(app, x, y, group):
    app.set_manual_target(group)
    app.manual_tool.set("Brush")
    app.manual_brush_size.set(1)
    app.update_manual_preview()
    event = mouse_event(app, x, y)
    app.manual_mouse_down(event)
    app.manual_mouse_up(event)


def test_analysis_queue_and_grouping_require_calculate(handler_app):
    app = handler_app
    assert app.manual_brush_size.get() == 1
    assert len(app.color_rows) == 3
    assert not app.manual_changes_pending
    assert not app.committed_final_group_map.flags.writeable
    assert app.manual_photo is not None
    assert app.deckel_photo is not None
    assert app.deck_preview.cget("text") == ""
    assert not [m for m in app.test_messages if m[0] == "showerror"]
    # Exercise a real Show command stored by render_colors.
    show = app.colors_inner.children[0].children[0]
    assert show.cget("text") == "Show"
    show.invoke()
    assert app._highlighted == app.color_rows[0]["cluster"]
    app.assign_selected_to_named_group("weiss")
    assert app.manual_changes_pending
    assert app.committed_final_group_map is None
    assert app.test_buttons["Calculate"].invoke()
    assert not app.manual_changes_pending
    assert not app.committed_final_group_map.flags.writeable


def test_brush_one_pixel_is_live_draft_until_calculate(handler_app):
    app = handler_app
    gids = assign_standard_groups(app)
    before = app.committed_final_group_map.copy()
    draft_before = app.manual_label_img.copy()
    final_preview_before = np.asarray(app.deckel_photo.image).copy()
    app.manual_target_buttons["gruen"].invoke()
    event = mouse_event(app, 100, 40)
    app.manual_mouse_down(event)
    assert np.count_nonzero(app.manual_label_img != draft_before) == 1
    assert app._manual_brush_overlay_id is not None
    assert app.manual_locked_mask[40, 100]
    assert app.manual_changes_pending
    assert np.array_equal(before, app.committed_final_group_map)
    assert np.array_equal(final_preview_before, np.asarray(app.deckel_photo.image))
    app.manual_mouse_up(event)
    assert np.array_equal(app.manual_preview_array()[40, 100], gui.GROUP_PREVIEW_COLORS["gruen"])
    assert np.array_equal(before, app.committed_final_group_map)
    assert app.test_buttons["Calculate"].invoke()
    assert app.committed_final_group_map[40, 100] == gids["gruen"]
    assert np.count_nonzero(before != app.committed_final_group_map) == 1
    assert not np.array_equal(final_preview_before, np.asarray(app.deckel_photo.image))
    with pytest.raises(ValueError):
        app.committed_final_group_map[40, 100] = 100


def test_line_undo_reset_eyedropper_zoom_and_pan(handler_app):
    app = handler_app
    assign_standard_groups(app)
    before = app.manual_label_img.copy()
    app.set_manual_target("gruen")
    app.manual_tool.set("Line")
    start = mouse_event(app, 80, 55)
    end = mouse_event(app, 100, 55)
    app.manual_mouse_down(start)
    app.manual_mouse_drag(end)
    assert np.array_equal(before, app.manual_label_img)
    assert app._manual_line_preview_id is not None
    app.manual_mouse_up(end)
    assert np.count_nonzero(before != app.manual_label_img) == 21
    assert np.all(app.manual_locked_mask[55, 80:101])
    assert app.manual_changes_pending
    app.manual_undo_once()
    assert np.array_equal(before, app.manual_label_img)
    assert not np.any(app.manual_locked_mask)
    paint_dab(app, 100, 40, "gruen")
    assert app.calculate_manual_result()
    committed = app.manual_label_img.copy()
    paint_dab(app, 105, 42, "schwarz")
    app.manual_reset()
    assert np.array_equal(committed, app.manual_label_img)
    assert not app.manual_changes_pending
    app.manual_tool.set("Eyedropper")
    app.manual_mouse_down(mouse_event(app, 100, 40))
    assert app.manual_target.get() == "gruen"
    app.manual_zoom_wheel(SimpleNamespace(delta=120, num=None))
    assert app.manual_zoom == pytest.approx(1.25)
    app.manual_pan_start(SimpleNamespace(x=100, y=100))
    app.manual_pan_move(SimpleNamespace(x=120, y=130))
    app.manual_pan_end(None)
    assert app.manual_pan_x == 20.0 and app.manual_pan_y == 30.0
    app.manual_zoom_reset()
    assert app.manual_zoom == 1.0 and app.manual_pan_x == app.manual_pan_y == 0.0


def test_auto_background_and_manual_lock_survive_calculate(handler_app):
    app = handler_app
    gids = assign_standard_groups(app)
    old = app.committed_final_group_map.copy()
    paint_dab(app, 100, 40, "auto verteilen")
    paint_dab(app, 105, 40, "zu Hintergrund")
    paint_dab(app, 110, 40, "gruen")
    assert app.manual_label_img[40, 100] == gui.MANUAL_AUTO_LABEL
    assert np.array_equal(app.manual_preview_array()[40, 100], (150, 150, 150))
    assert app.manual_background_mask[40, 105]
    assert np.array_equal(old, app.committed_final_group_map)
    assert app.calculate_manual_result()
    assert app.committed_final_group_map[40, 100] == gids["weiss"]
    assert app.committed_final_group_map[40, 105] == core.BG_ID
    assert app.committed_final_group_map[40, 110] == gids["gruen"]
    assert app.manual_locked_mask[40, 110]
    assert not np.any(app.manual_label_img == gui.MANUAL_AUTO_LABEL)
    assert not np.any(np.all(app.manual_preview_array() == (150, 150, 150), axis=2))
    assert app.committed_finalize_stats["auto_resolved_pixels"] == 1
    # Background is display-only, and does not change the frozen ownership map.
    frozen = app.committed_final_group_map.copy()
    app.manual_bg_color.set("#a06020")
    app.update_manual_preview()
    assert np.array_equal(app.manual_preview_array()[40, 105], (160, 96, 32))
    assert np.array_equal(frozen, app.committed_final_group_map)


def test_fill_area_only_edits_connected_draft_region(handler_app):
    app = handler_app
    assign_standard_groups(app)
    frozen = app.committed_final_group_map.copy()
    old_draft = app.manual_label_img.copy()
    old_bg = app.manual_background_mask.copy()
    app.set_manual_target("schwarz")
    app.manual_tool.set("Fill Area")
    app.manual_mouse_down(mouse_event(app, 100, 40))
    assert app.manual_changes_pending
    changed = app.manual_label_img != old_draft
    assert np.count_nonzero(changed) > 500
    assert not np.any(changed[old_draft < 0])
    assert not np.any(changed[35:65, 120])
    assert np.array_equal(old_bg, app.manual_background_mask)
    assert np.array_equal(frozen, app.committed_final_group_map)
    assert np.all(app.manual_locked_mask[changed])
    app.manual_undo_once()
    assert np.array_equal(old_draft, app.manual_label_img)


def test_stl_preview_receives_frozen_result_and_updates(handler_app, monkeypatch):
    app = handler_app
    gids = assign_standard_groups(app)
    paint_dab(app, 100, 40, "gruen")
    assert app.calculate_manual_result()
    captured = []
    render = app.render_final_preview

    def capture(data):
        captured.append(data)
        render(data)

    monkeypatch.setattr(app, "render_final_preview", capture)
    app.start_final_preview(force=True)
    wait_for_ui(app, lambda: not app.final_preview_busy)
    assert len(captured) == 1
    data = captured[0]
    cropped = app.committed_final_group_map[10:90, 10:190]
    assert np.array_equal(data["label_img"], cropped)
    assert data["label_img"][30, 90] == gids["gruen"]
    assert data["missing_area_mm2"] < 1e-8
    assert data["overlap_area_mm2"] < 1e-8
    assert not app.final_preview_dirty
    assert "up to date" in app.final_preview_status.get()
    assert len(app.stl_scroll.inner.children) == 5
    assert app.stl_scroll.rebound


def test_pending_manual_changes_block_preview_and_declined_export(handler_app, monkeypatch):
    app = handler_app
    assign_standard_groups(app)
    frozen = app.committed_final_group_map.copy()
    paint_dab(app, 100, 40, "gruen")
    app.start_final_preview(force=True)
    assert not app.final_preview_busy
    assert "Calculate first" in app.final_preview_status.get()
    prompts = []
    monkeypatch.setattr(gui.messagebox, "askyesno", lambda *a, **k: prompts.append(a) or False)
    app.test_buttons["Generate"].invoke()
    assert len(prompts) == 1
    assert not app.generate_busy
    assert app.manual_changes_pending
    assert np.array_equal(frozen, app.committed_final_group_map)


def test_actual_export_worker_snapshot_names_dimensions_and_meshes(handler_app, monkeypatch):
    app = handler_app
    assign_standard_groups(app)
    app.project.set("GUI Test")
    app.keep_aspect.set(False)
    app.target_w.set(60.0)
    app.target_h.set(30.0)
    assert app.calculate_manual_result()
    frozen = app.committed_final_group_map.copy()
    received = []
    export = gui.generate_logo_stls

    def capture_export(**params):
        received.append(params)
        return export(**params)

    monkeypatch.setattr(gui, "generate_logo_stls", capture_export)
    app.test_buttons["Generate"].invoke()
    # A new draft stroke must not mutate the snapshot already sent to export.
    paint_dab(app, 100, 40, "gruen")
    wait_for_ui(app, lambda: not app.generate_busy)
    assert len(received) == 1
    assert np.array_equal(received[0]["final_group_map"], frozen)
    assert not np.shares_memory(received[0]["final_group_map"], app.committed_final_group_map)
    destination = Path(app.out_dir.get())
    assert destination.name == "GUI Test_STL"
    meta = json.loads((destination / "gui_test_info.json").read_text())
    assert meta["final_logo_width_mm"] == 60.0
    assert meta["final_logo_height_mm"] == 30.0
    assert meta["settings"]["colors_frozen_after_calculate"] is True
    assert meta["settings"]["partition_missing_area_mm2"] == 0.0
    assert meta["settings"]["partition_overlap_area_mm2"] == 0.0
    assert len(meta["files"]) == 5
    names = [entry["file"] for entry in meta["colors"]]
    assert any("_white.stl" in name for name in names)
    assert any("_black.stl" in name for name in names)
    assert any("_green.stl" in name for name in names)
    import trimesh
    for filename in meta["files"]:
        mesh = trimesh.load(destination / filename, force="mesh")
        assert not mesh.is_empty
        assert mesh.is_watertight
        assert mesh.is_winding_consistent
        assert mesh.volume > 0
    assert not [m for m in app.test_messages if m[0] == "showerror"]


def test_worker_failure_is_delivered_and_busy_flag_cleared(handler_app, monkeypatch):
    app = handler_app
    actual_analyze = gui.analyze_colors

    def fail_analysis(*args, **kwargs):
        raise ValueError("Intentional analysis failure for queue regression")

    monkeypatch.setattr(gui, "analyze_colors", fail_analysis)
    app.start_analyze()
    wait_for_ui(app, lambda: not app.analysis_busy)
    assert app.status.get() == "Color analysis failed."
    assert any("Intentional analysis failure" in str(args) for kind, args in app.test_messages)
    monkeypatch.setattr(gui, "analyze_colors", actual_analyze)
    app.start_analyze()
    wait_for_ui(app, lambda: not app.analysis_busy)
    assert app.committed_final_group_map is not None
    assert not app.manual_changes_pending


def test_live_tk_window_and_analysis(tmp_path, monkeypatch):
    """Optional real-window smoke test; a missing display is an explicit skip."""
    if sys.platform != "win32" and not os.environ.get("DISPLAY"):
        pytest.skip("No desktop display available; handler tests do not validate native UI layout.")
    try:
        probe = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"A real Tk display is unavailable: {exc}")
    else:
        probe.destroy()
    config = tmp_path / "live_settings"
    monkeypatch.setattr(gui, "APP_DIR", config)
    monkeypatch.setattr(gui, "SETTINGS_FILE", config / "settings.json")
    monkeypatch.setattr(gui, "PROFILES_FILE", config / "profiles.json")
    messages = []
    monkeypatch.setattr(gui.messagebox, "showerror", lambda *a, **k: messages.append(a))
    path = tmp_path / "live_fixture.png"
    make_original_fixture(path)
    monkeypatch.setattr(gui.filedialog, "askopenfilename", lambda **k: str(path))
    app = gui.App()
    try:
        app.choose_image()
        app.min_area.set(0)
        app.detect_colors.set(3)
        app.start_analyze()
        wait_for_ui(app, lambda: not app.analysis_busy)
        assert not messages
        assert app.committed_final_group_map is not None
        assert app.deckel_photo is not None
        assert str(app.deck_preview.cget("text")) == ""
        app.notebook.select(app.tab_stl)
        app.update()
        wait_for_ui(app, lambda: not app.final_preview_busy)
        assert not app.final_preview_dirty
    finally:
        wait_for_ui(app, lambda: not (app.analysis_busy or app.final_preview_busy))
        app.on_close()

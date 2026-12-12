"""验证同一强度标尺、受限曲面抽样、视角保留和可失效的排版复用。"""
import numpy as np
import pytest
from PySide6.QtWidgets import QApplication
from gaussian_lab.gui import MainWindow, Job
from gaussian_lab.model import Project, Element, Mode
from gaussian_lab.optics import simulate
from gaussian_lab.plot_export import capture_plot


@pytest.fixture
def desk():
    app = QApplication.instance() or QApplication([])
    window = MainWindow(False, "2d")
    window.auto_preview.setChecked(False)
    p = Project(grid=256, samples=17, elements=[Element(clear_diameter=.001)])
    window.fill_project(p)
    window.resize(1060, 700)
    window.show()
    window.job = Job("simulate", p)
    window.job_done(simulate(p))
    app.processEvents()
    yield window
    window.confirm_project_replacement = lambda: True
    window.close()
    window.deleteLater()
    app.processEvents()


@pytest.mark.parametrize("storage", ["disk", "ram"])
def test_volume_peak_includes_refined_focus(storage):
    p = Project(grid=256, samples=17, storage_mode=storage)
    r = simulate(p)
    assert len(r.z) > 17
    assert r.volume_peak == float(np.max(r.intensity))
    assert r.volume_peak > np.max(r.intensity[0])


def test_locked_scale_updates_intensity_and_extent_but_not_result(desk):
    r = desk.result
    before = r.intensity.copy()
    desk.plane_slider.setValue(0)
    assert desk.spot_plot.ax.images[0].get_array().max() == pytest.approx(1)
    desk.lock_scale.setChecked(True)
    ax = desk.spot_plot.ax
    fixed = ax.get_xlim()
    np.testing.assert_allclose(ax.images[0].get_array(), r.intensity[0]/r.volume_peak, rtol=2e-6)
    assert ax.images[0].get_array().max() < .5
    desk.plane_slider.setValue(r.focus_index)
    assert desk.spot_plot.ax.get_xlim() == fixed
    desk.log_scale.setChecked(True)
    expected = 10*np.log10(np.maximum(r.intensity[r.focus_index]/r.volume_peak, 1e-6))
    np.testing.assert_allclose(desk.spot_plot.ax.images[0].get_array(), expected, atol=1e-5)
    desk.tabs.setCurrentIndex(1)
    desk.plane_slider.setValue(0)
    assert desk.profile_plot.ax.get_xlim() == fixed
    np.testing.assert_allclose(desk.profile_plot.ax.lines[0].get_ydata(), r.intensity[0,128]/r.volume_peak)
    desk.lock_scale.setChecked(False)
    assert desk.profile_plot.ax.lines[0].get_ydata().max() == pytest.approx(1.)
    np.testing.assert_array_equal(before, r.intensity)


def test_surface_retains_orientation_and_export_view(desk, tmp_path):
    desk.tabs.setCurrentIndex(2)
    plot = desk.surface_plot
    plot.ax.view_init(elev=59, azim=107, roll=5)
    desk.plane_slider.setValue(0)
    assert (plot.ax.elev, plot.ax.azim, plot.ax.roll) == (59,107,5)
    desk.lock_scale.setChecked(True)
    assert (plot.ax.elev, plot.ax.azim, plot.ax.roll) == (59,107,5)
    snap = capture_plot(desk, "surface")
    plot.ax.view_init(20,-25)
    from gaussian_lab.charts import PlotCanvas
    restored = PlotCanvas(surface=True)
    snap._draw(restored)
    assert (restored.ax.elev, restored.ax.azim, restored.ax.roll) == (59,107,5)
    assert restored.ax.get_zlim() == pytest.approx((0,1))
    assert "全程" in restored.ax.get_zlabel()
    assert snap.save(tmp_path/"surface.png").stat().st_size > 1000
    restored.close()


def test_sample_grid_includes_peak_axis_and_edges():
    from gaussian_lab.rendering import surface_grid
    x = np.arange(-512,512)*.001
    image = np.zeros((len(x),len(x)), np.float32)
    image[398,653] = 3
    image[500,504] = 5
    image[0,0] = 12
    for limit, samples in ((.25,41),(.49,23),(.49,65)):
        xx, yy, heights = surface_grid(x, image, limit, 12., samples)
        assert max(heights.shape) <= samples
        assert heights.max() == pytest.approx(5/12)
        assert 0. in xx and 0. in yy
        assert xx.min() == pytest.approx(-limit) and yy.max() == pytest.approx(limit)
        assert (xx[np.unravel_index(heights.argmax(), heights.shape)],
                yy[np.unravel_index(heights.argmax(), heights.shape)]) == pytest.approx((-.008,-.012))


def test_layout_reuses_same_view_and_recalculates_after_resize(desk, monkeypatch):
    plot = desk.spot_plot
    layout = plot.figure.get_layout_engine()
    assert layout is not None
    calls = []
    original = layout.execute
    monkeypatch.setattr(layout, "execute", lambda fig: calls.append(1) or original(fig))
    desk.lock_scale.setChecked(True)
    plot.draw()
    calls.clear()
    for i in (1,2,3,4):
        desk.plane_slider.setValue(i)
        plot.draw()
    assert not calls
    desk.resize(1340,820)
    QApplication.processEvents()
    plot.draw()
    assert calls and plot.figure.get_layout_engine() is layout
    rendered = plot.ax.images[0].get_array()
    np.testing.assert_allclose(rendered, desk.result.intensity[4]/desk.result.volume_peak)


@pytest.mark.parametrize("key", ["spot", "profile", "surface"])
def test_shared_scale_frozen_in_export_snapshot(desk, tmp_path, key):
    from gaussian_lab.export_worker import _pack, _unpack
    from gaussian_lab.charts import PlotCanvas
    import threading
    desk.lock_scale.setChecked(True)
    desk.plane_slider.setValue(0)
    desk.tabs.setCurrentIndex({"spot":0, "profile":1, "surface":2}[key])
    snap = capture_plot(desk, key)
    desk.lock_scale.setChecked(False)
    _pack(snap, tmp_path, threading.Event())
    recovered = _unpack(tmp_path)
    canvas = PlotCanvas(surface=key=="surface")
    recovered._draw(canvas)
    ratio = float(desk.result.intensity[0].max())/desk.result.volume_peak
    if key == "spot":
        assert canvas.ax.images[0].get_array().max() == pytest.approx(ratio)
    elif key == "profile":
        assert canvas.ax.lines[0].get_ydata().max() == pytest.approx(ratio)
    else:
        assert "全程" in canvas.ax.get_zlabel()
    canvas.close()


def test_adaptive_samples_resolve_narrow_waist_in_wide_view():
    from gaussian_lab.rendering import surface_grid
    x = np.linspace(-1, 1, 1001)
    profile = np.exp(-2*(x/.035)**2)
    image = np.outer(profile,profile)
    for limit in (23,41):
        xx, yy, heights = surface_grid(x, image, 1., 1., limit)
        assert np.sum(np.abs(xx[0]) < .035) >= limit//5
        assert np.sum(np.abs(yy[:,0]) < .035) >= limit//5
        assert xx.min() == -1 and yy.max() == 1
        assert max(heights.shape) <= limit
        np.testing.assert_allclose(heights, np.exp(-2*((xx/.035)**2+(yy/.035)**2)))


def test_manual_surface_rebuilds_mesh_and_restores_field(desk, monkeypatch):
    desk.tabs.setCurrentIndex(2)
    plot = desk.surface_plot
    plot.ax.view_init(23,72)
    vertices = []
    original = plot.ax.plot_surface

    def capture(xx, yy, *args, **kwargs):
        vertices.append((xx.min(),xx.max()))
        return original(xx, yy, *args, **kwargs)

    monkeypatch.setattr(plot.ax, "plot_surface", capture)
    plot.set_axis_ranges(0, {"x": (.2,.4)})
    assert vertices and .2 <= vertices[-1][0] < vertices[-1][1] <= .4
    plot.set_axis_ranges(0, {"x": None})
    assert vertices[-1][0] < 0
    assert (plot.ax.elev, plot.ax.azim) == (23,72)


def test_small_surface_layout_fits_after_rotation(desk):
    import warnings
    desk.tabs.setCurrentIndex(2)
    plot = desk.surface_plot
    QApplication.processEvents()
    for angles in [(28,-55), (48,-120), (20,25)]:
        plot.ax.view_init(*angles)
        with warnings.catch_warnings():
            warnings.filterwarnings("error", "constrained_layout not applied")
            plot.draw()
        renderer = plot.get_renderer()
        bbox = plot.ax.get_tightbbox(renderer)
        width, height = plot.figure.bbox.size
        assert bbox.x0 >= 0 and bbox.x1 <= width
        assert bbox.y0 >= 0 and bbox.y1 <= height - 26*plot.devicePixelRatioF()


def test_restore_all_axes_rebuilds_surface_without_closing_editor(desk):
    desk.tabs.setCurrentIndex(2)
    plot = desk.surface_plot
    plot.edit_axes()
    editor = plot.axis_editor
    auto, low, high, *_ = editor.fields["x"]
    auto.setChecked(False)
    low.setText("0.1")
    high.setText("0.4")
    editor.apply()
    assert editor.isVisible()
    actor = plot._surface_artist
    editor.restore()
    assert editor.isVisible() and plot._surface_artist is not actor
    assert plot.ax.get_xlim()[0] < 0
    editor.close()


def test_screen_samples_contain_off_axis_peak_and_center():
    from gaussian_lab.rendering import screen_samples
    x = np.arange(-512,512)/512
    image = np.zeros((1024,1024), dtype=np.float32)
    image[499,532] = 1.
    image[0,0] = 2.
    for half in (.3, .9):
        indices = screen_samples(x, image, half, 257)
        assert np.all(np.abs(x[indices]) <= half)
        assert len(indices) <= 257 and np.all(np.diff(indices) > 0)
        assert {499,512,532}.issubset(indices)

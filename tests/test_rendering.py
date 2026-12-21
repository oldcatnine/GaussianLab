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


def test_nearest_planes_matches_dense_nonuniform_and_ties():
    """保留距离相等时优先取较小索引的约定，也允许两个方案的平面数不同。"""
    from gaussian_lab.rendering import nearest_planes
    rng = np.random.default_rng(121)
    for a,b in [(np.array([.5]),np.array([.1,.9])),
                (np.array([0.,1.,1.,2.]),np.array([-.5,.5,1.,1.5,2.,3.])),
                (np.sort(rng.random(739)), np.sort(rng.random(631)))]:
        expected = np.abs(a[:,None]-b[None,:]).argmin(axis=0)
        np.testing.assert_array_equal(nearest_planes(a,b),expected)


def test_comparison_slices_before_normalizing():
    """直接索取中心行。整张图不提供算术接口，防止再次生成整面临时副本。"""
    from types import SimpleNamespace
    from gaussian_lab.rendering import comparison_line

    class LazyPlane:
        def __getitem__(self, key):
            assert key == 2048
            return np.arange(4096, dtype=np.float32)
    r = SimpleNamespace(project=Project(grid=4096), intensity=[LazyPlane()],
                        provenance={"input_power_integral": 2.3e-7})
    np.testing.assert_equal(comparison_line(r,0), np.arange(4096, dtype=np.float32)/2.3e-7/1e6)


@pytest.mark.parametrize("view", [0,1,2])
def test_comparison_displays_signed_changes_in_all_views(desk,view):
    """读数采用 B 减 A，透过率差用百分点，两方案允许不同网格和不同平面。"""
    a = desk.result
    b = simulate(Project(grid=128,samples=17,elements=[]))
    i, j = a.focus_index, 0
    plot = desk.compare_plot
    plot.compare(a,i,b,j,"各自最小光斑面",view)
    title = plot.figure.texts[0].get_text()
    assert "B − A" in title
    assert f"{(b.r86[j]-a.r86[i])*1e6:+.4g} μm" in title
    assert f"{(b.transmission[j]-a.transmission[i])*100:+.4g} 个百分点" in title
    assert f"{(b.z[j]-a.z[i])*1e3:+.4g} mm" in title
    if view == 1:
        for line, r, k in zip(plot.data_axes()[0].lines,(a,b),(i,j)):
            expected = r.intensity[k][r.project.grid//2]/r.provenance["input_power_integral"]/1e6
            np.testing.assert_array_equal(line.get_ydata(),expected)


def test_comparison_heading_fits_below_toolbar_when_resized(desk):
    from gaussian_lab.charts import PlotCanvas
    chart = PlotCanvas()
    try:
        r = desk.result
        chart.compare(r,0,r,r.focus_index,"各自最小光斑面",1)
        chart.show()
        for width in (415,720,425,990):
            chart.resize(width,330)
            QApplication.processEvents()
            chart.draw()
            renderer = chart.get_renderer()
            box = chart.figure.texts[0].get_window_extent(renderer)
            toolbar = chart.figure.bbox.height - 28*chart.devicePixelRatioF()
            assert box.y1 <= toolbar and box.x0 >= 0 and box.x1 <= chart.figure.bbox.width
            assert chart.data_axes()[0].get_tightbbox(renderer).y1 < box.y0
            assert ("\n" in chart.figure.texts[0].get_text()) == (width <= 520)
    finally:
        chart.close()
        chart.deleteLater()


def test_comparison_hides_roundoff_without_masking_weak_signal():
    """透过率接近一时忽略末位舍入误差，弱信号有真实相对变化时仍给出读数。"""
    from types import SimpleNamespace
    from gaussian_lab.rendering import comparison_title
    r = SimpleNamespace(z=np.zeros(4),r86=np.ones(4),transmission=[1.,1.-2e-16,1e-16,2e-16])
    assert "透过率 +0 个百分点" in comparison_title(r,0,r,1,"同一观察面")
    assert "透过率 +1e-14 个百分点" in comparison_title(r,2,r,3,"同一观察面")


def test_f1_handbook_opens_local_bundle_without_using_current_directory(desk, monkeypatch, tmp_path):
    from pathlib import Path
    from gaussian_lab import gui
    requests, notices = [], []
    monkeypatch.setattr(gui.QDesktopServices, "openUrl", lambda url: requests.append(url) or True)
    monkeypatch.setattr(desk, "show_error", notices.append)
    monkeypatch.chdir(tmp_path)
    assert desk.handbook_button.shortcut().toString() == "F1"
    desk.handbook_button.click()
    assert len(requests) == 1 and requests[0].isLocalFile()
    assert Path(requests[0].toLocalFile()) == Path(gui.__file__).resolve().parents[1]/"docs/项目学习手册.html"
    root = tmp_path / "GaussianLab 便携版 #4"
    (root/"docs").mkdir(parents=True)
    monkeypatch.setattr(gui.sys, "frozen", True, raising=False)
    monkeypatch.setattr(gui.sys, "executable", str(root/"GaussianLab.exe"))
    desk.handbook_button.click()
    assert len(requests) == 1 and "完整解压" in notices[-1]
    local = root/"docs/项目学习手册.html"
    local.write_text("<title>测试</title>",encoding="utf8")
    desk.handbook_button.click()
    assert len(requests) == 2 and Path(requests[-1].toLocalFile()) == local
    assert not requests[-1].hasFragment()
    monkeypatch.setattr(gui.QDesktopServices, "openUrl", lambda url: False)
    desk.handbook_button.click()
    assert str(local) in notices[-1]


@pytest.mark.parametrize("refined",[False, True])
def test_diagnostic_help_uses_the_visible_page_with_optional_comparison(desk,monkeypatch,tmp_path,refined):
    """可选对照和地图切换不能把 F1 指向相邻页。"""
    from PySide6.QtGui import QDesktopServices
    from gaussian_lab import gui
    from gaussian_lab.diagnostics import DiagnosticDialog
    from gaussian_lab.optics import convergence

    root = tmp_path/"便携程序 # 5"
    (root/"docs").mkdir(parents=True)
    page = root/"docs/项目学习手册.html"
    page.write_text("<title>本机手册</title>",encoding="utf8")
    report = convergence(desk.result.project) if refined else None
    requests, errors = [], []
    monkeypatch.setattr(gui.sys,"frozen",True,raising=False)
    monkeypatch.setattr(gui.sys,"executable",str(root/"GaussianLab.exe"))
    monkeypatch.setattr(QDesktopServices,"openUrl",lambda url: requests.append(url) or True)
    monkeypatch.setattr(desk,"show_error",errors.append)
    expected = {"采样与焦面":"sampling","元件与能量":"power","圆孔试算":"aperture",
                "单模耦合":"coupling","独立核验":"reference"}
    if refined:
        expected["加密对照"]="convergence"
    d = DiagnosticDialog(desk,desk.result,report)
    try:
        assert d.guide_shortcut.key().toString()=="F1"
        assert not d.guide_shortcut.autoRepeat()
        assert d.tabs.count()==len(expected)
        for k in range(d.tabs.count()):
            d.tabs.setCurrentIndex(k)
            name = d.tabs.tabText(k)
            d.guide_button.click()
            assert page.samefile(requests[-1].toLocalFile())
            assert requests[-1].fragment()=="diagnose-"+expected[name]
            if name=="单模耦合":
                d.coupling_view.map_button.click()
                d.guide_shortcut.activated.emit()
                assert requests[-1].fragment()=="diagnose-alignment"
        assert len(requests)==len(expected)+1 and not errors
        assert d.result()==0
        desk.handbook_button.click()
        assert not requests[-1].hasFragment()
    finally:
        d.close()
        d.shutdown()
        d.deleteLater()

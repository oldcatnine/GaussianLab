"""验证图像导出不预绘隐藏页面，并在成功或失败时释放临时画布。"""
import numpy as np
import pytest
from matplotlib.figure import Figure
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication
from shiboken6 import isValid

from gaussian_lab.charts import PlotCanvas
from gaussian_lab.gui import MainWindow, Job
from gaussian_lab.model import Project
from gaussian_lab.optics import simulate


@pytest.fixture
def window():
    app = QApplication.instance() or QApplication([])
    w = MainWindow(False, "2d")
    p = Project(grid=128, samples=17)
    w.fill_project(p)
    w.job = Job("simulate", p)
    w.job_done(simulate(p))
    w.plane_slider.setValue(0)
    yield w
    w.confirm_project_replacement = lambda: True
    w.close()
    w.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()


def test_cancel_export_does_not_draw_hidden_surface(window, monkeypatch):
    assert not window.surface_plot.figure.axes
    monkeypatch.setattr(window, "choose_path", lambda *_: "")
    window.export_named("surface")
    assert not window.surface_plot.figure.axes


def test_hidden_profile_saved_once_from_original_plane(window, tmp_path, monkeypatch):
    target = tmp_path / "profile"
    image = window.result.intensity[0]
    expected = image[64] / image.max()
    original = Figure.savefig
    exported = []

    def choose(*_):
        window.plane_slider.setValue(5)
        return str(target)

    def save(figure, *args, **kwargs):
        exported.append(figure.axes[0].lines[0].get_ydata().copy())
        return original(figure, *args, **kwargs)

    monkeypatch.setattr(window, "choose_path", choose)
    monkeypatch.setattr(Figure, "savefig", save)
    window.export_named("profile")
    assert target.with_suffix(".png").read_bytes().startswith(b"\x89PNG")
    assert len(exported) == 1
    np.testing.assert_allclose(exported[0], expected)
    assert not window.profile_plot.figure.axes


def test_render_failure_releases_canvas_and_keeps_file(window, tmp_path, monkeypatch):
    window.tabs.setCurrentIndex(1)
    target = tmp_path / "profile.png"
    target.write_bytes(b"original")
    canvas, errors = [], []

    def fail(plot, *_):
        canvas.append(plot)
        raise RuntimeError("模拟曲线绘制失败")

    monkeypatch.setattr(PlotCanvas, "profile", fail)
    monkeypatch.setattr(window, "choose_path", lambda *_: str(target))
    monkeypatch.setattr(window, "show_error", errors.append)
    window.export_named("current")
    assert errors == ["模拟曲线绘制失败"]
    assert target.read_bytes() == b"original"
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    assert len(canvas) == 1 and not isValid(canvas[0])
    assert isValid(window.profile_plot)


def test_captured_scan_survives_table_replacement_and_cannot_be_edited(window, tmp_path):
    """点击导出后发起新扫描，旧快照仍保留原扫描数据及物理量。"""
    from gaussian_lab.plot_export import capture_plot
    window.scan_project = window.result.project
    window.scan_options = (0, .1, .14, 3)
    window.scan_rows = [dict(value_m=v, min_r86_m=1e-4, transmission=.9, status="ok")
                        for v in (.1, .12, .14)]
    snapshot = capture_plot(window, "scan")
    window.scan_rows[0]["value_m"] = .4
    window.scan_rows.clear()
    rows, kind = snapshot.args
    assert kind == "lens" and rows[0]["value_m"] == .1
    with pytest.raises(TypeError):
        rows[0]["value_m"] = .3
    assert snapshot.save(tmp_path / "scan.svg").stat().st_size > 1000

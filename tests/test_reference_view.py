"""从光场诊断进入独立核验，检查换面、停止、数据与图像快照。"""
import json
from pathlib import Path
import threading
import time

import numpy as np
import pytest
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication, QMessageBox

from gaussian_lab.diagnostics import DiagnosticDialog
from gaussian_lab.gui import MainWindow, Job
from gaussian_lab.model import Element, Mode, Project, load_project
from gaussian_lab.optics import simulate


def wait_for(predicate):
    end = time.monotonic()+15
    while not predicate() and time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(.01)
    assert predicate()


@pytest.fixture
def window():
    app = QApplication.instance() or QApplication([])
    desk = MainWindow(False, "2d")
    desk.auto_preview.setChecked(False)
    p = Project(grid=256,samples=17,probe_z=.22,elements=[Element(clear_diameter=.001,spherical_waves=.075)])
    desk.fill_project(p)
    desk.show()
    desk.job = Job("simulate",p)
    desk.job_done(simulate(p))
    desk.plane_slider.setValue(0)
    app.processEvents()
    yield desk
    for d in desk.findChildren(DiagnosticDialog):
        d.close()
    desk.confirm_project_replacement = lambda: True
    desk.close()
    desk.deleteLater()
    QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
    app.processEvents()


def open_view(window, result=None):
    dialog = DiagnosticDialog(window, result or window.result, current_index=window.plane_slider.value())
    dialog.show()
    assert dialog.reference_view is None
    assert dialog.tabs.tabText(dialog.tabs.count()-1) == "独立核验"
    dialog.tabs.setCurrentIndex(dialog.tabs.count()-1)
    return dialog, dialog.reference_view


def test_observer_shortcuts_and_difference_plot(window):
    d, v = open_view(window)
    wait_for(lambda: v.report is not None)
    assert v.report.z_m == 0 and v.report.ref.method == "gaussian"
    v.position.setCurrentIndex(v.position.findData(int(np.searchsorted(window.result.z,.22))))
    wait_for(lambda: v.report is not None and v.report.z_m == .22)
    v.span.setCurrentIndex(v.span.findData("full"))
    wait_for(lambda: v.report is not None and v.report.span == "full")
    report = v.report
    assert report.ref.method == "collins"
    axes = v.chart.data_axes()
    assert len(axes) == 2
    np.testing.assert_allclose(axes[0].lines[0].get_ydata(),report.ref.intensity/report.ref.intensity.max())
    np.testing.assert_allclose(axes[0].lines[1].get_ydata(),report.calculated/report.ref.intensity.max())
    np.testing.assert_allclose(axes[1].lines[0].get_ydata(),report.difference*100)
    assert v.image_button.isEnabled() and v.csv_button.isEnabled()
    assert window.plane_slider.value() == 0
    d.close()
    assert v.queue._closed


def test_reference_unavailable_clears_old_values_and_recovers(window):
    p = window.result.project.clone()
    p.elements.append(Element("aperture",.25,.001))
    d, v = open_view(window,simulate(p))
    wait_for(lambda: v.report is not None)
    v.position.setCurrentIndex(v.position.findData(len(v.result.z)-1))
    wait_for(lambda: "多个有限圆瞳" in v.notice.text())
    assert v.report is None and not v.csv_button.isEnabled() and not v.image_button.isEnabled()
    assert not v.chart.figure.axes
    v.position.setCurrentIndex(v.position.findData(0))
    wait_for(lambda: v.report is not None)
    assert v.report.ref.method == "gaussian"
    d.close()


def test_high_order_mode_explains_alternative(window):
    p = Project(grid=128,samples=17,modes=[Mode("LG",0,2)])
    d,v = open_view(window,simulate(p))
    wait_for(lambda: "基模" in v.notice.text())
    assert "加密" in v.notice.text() and not v.csv_button.isEnabled()
    d.close()


def test_switch_and_close_cancels_active_reference(window,monkeypatch):
    from gaussian_lab import jobs
    started = threading.Event()
    finished = threading.Event()
    def compute(r, selection, cancel):
        started.set()
        if cancel.wait(3):
            finished.set()
        jobs.check_cancel(cancel)
    monkeypatch.setattr(jobs,"compare_reference",compute)
    d,v = open_view(window)
    wait_for(started.is_set)
    v.span.setCurrentIndex(1)
    d.reject()
    assert finished.is_set() and not v.queue._pending and v.queue._running is None
    assert v.report is None


def test_reference_csv_guards_sidecars_and_uses_inspected_project(window,tmp_path,monkeypatch):
    d,v = open_view(window)
    wait_for(lambda: v.report is not None)
    target = tmp_path/"当前面.csv"
    metadata = Path(str(target)+".meta.json")
    metadata.write_text("原内容",encoding="utf8")
    monkeypatch.setattr(window,"choose_path",lambda *a: str(target))
    monkeypatch.setattr(window,"ask_question",lambda *a: QMessageBox.No)
    v.csv_button.click()
    assert not target.exists() and metadata.read_text(encoding="utf8") == "原内容"
    monkeypatch.setattr(window,"ask_question",lambda *a: QMessageBox.Yes)
    old = window.result.project
    window.result = simulate(Project(grid=128,samples=17))
    v.csv_button.click()
    assert json.loads(metadata.read_text(encoding="utf8"))["z_m"] == 0
    assert load_project(target.with_suffix(".project.json")) == old
    d.close()


def test_plot_snapshot_preserves_data_axes_and_preview(window,tmp_path):
    from gaussian_lab.export_worker import _pack, _unpack
    window.result.provenance["quality"] = "preview"
    d,v = open_view(window)
    wait_for(lambda: v.report is not None)
    v.chart.set_axis_ranges(0, {"x": (.0,.25)})
    snapshot = v.capture_plot()
    assert snapshot.preview and "快速预览" in snapshot.title
    _pack(snapshot,tmp_path)
    with np.load(tmp_path/"arrays.npz",allow_pickle=False) as values:
        assert all(values[key].ndim == 1 for key in values.files)
    restored = _unpack(tmp_path)
    assert restored.limits == snapshot.limits
    assert restored.label == "独立核验"
    d.close()
    for ext in ("png","svg","pdf"):
        assert restored.save(tmp_path/("核验."+ext)).stat().st_size > 1500


def test_background_reference_image_can_finish_after_dialog_close(window, tmp_path, monkeypatch):
    d,v = open_view(window)
    wait_for(lambda: v.report is not None)
    target = tmp_path/"核验.png"
    errors = []
    monkeypatch.setattr(window,"show_error",errors.append)
    monkeypatch.setattr(window,"choose_path",lambda *a: str(target))
    v.image_button.click()
    assert window.export_task
    d.close()
    wait_for(lambda: window.export_task is None)
    assert not errors and target.stat().st_size > 1500


def test_resize_does_not_grow_beyond_screen_or_overlap_toolbar(window):
    import warnings
    d, v = open_view(window)
    wait_for(lambda: v.report is not None)
    QApplication.processEvents()
    for width, height in ((725,535), (890,645), (740,560)):
        d.resize(width,height)
        QApplication.processEvents()
        assert d.height() <= height
        with warnings.catch_warnings():
            warnings.filterwarnings("error", "constrained_layout not applied")
            v.chart.draw()
        bbox = v.chart.ax.get_tightbbox(v.chart.get_renderer())
        assert bbox.y1 <= v.chart.figure.bbox.height - 26*v.chart.devicePixelRatioF()
    d.close()


def test_expand_only_changes_project_after_opt_in(window,monkeypatch,tmp_path):
    from gaussian_lab.export_worker import _pack, _unpack
    before = window.read_project()
    saved = window.saved_project
    window.plane_slider.setValue(window.plane_slider.maximum())
    d,v = open_view(window)
    wait_for(lambda: v.report is not None)
    v.expand_button.click()
    wait_for(lambda: v.report.expanded is not None)
    assert window.read_project() == before and "采用" in v.expand_button.text()
    assert "扩窗" in v.reading.text()
    assert "\\n" not in v.explanation.text() and "\n" in v.explanation.text()
    v.chart.draw()
    legend = v.chart.ax.get_legend().get_window_extent(v.chart.get_renderer())
    assert legend.y0 >= v.chart.ax.bbox.y1
    assert len(v.chart.ax.lines) == 3
    snapshot = v.capture_plot()
    _pack(snapshot,tmp_path)
    restored = _unpack(tmp_path)
    assert len(restored.args) == 6
    assert restored.save(tmp_path/"前后.svg").stat().st_size > 1500
    observations = []
    monkeypatch.setattr(window,"compute",lambda **kw: observations.append(window.read_project()))
    v.expand_button.click()
    assert not d.isVisible() and len(observations) == 1
    expected = before.clone()
    expected.window *= 2
    expected.grid *= 2
    assert observations[0] == expected
    assert window.saved_project == saved and window.dirty


@pytest.mark.parametrize("preview", [True,False])
def test_no_application_when_preview_or_project_changed(window,monkeypatch,preview):
    if preview:
        window.result.provenance["quality"] = "preview"
    d,v = open_view(window)
    wait_for(lambda: v.report is not None)
    v.expand_button.click()
    wait_for(lambda: v.report.expanded is not None)
    if not preview:
        window.waist.setValue(.63)
    before = window.read_project()
    monkeypatch.setattr(window,"compute",lambda: pytest.fail("过期或预览项目不能被改写"))
    v.expand_button.click()
    assert d.isVisible() and window.read_project() == before
    assert "重新" in v.feedback.text() or "完整计算" in v.feedback.text()
    d.close()


def test_cancel_expansion_retains_current_reference(window,monkeypatch):
    from gaussian_lab import jobs
    started = threading.Event()
    def compute(report, cancel=None):
        started.set()
        cancel.wait(4)
        jobs.check_cancel(cancel)
    monkeypatch.setattr(jobs,"expand_reference",compute)
    d,v = open_view(window)
    wait_for(lambda: v.report is not None)
    before = v.report
    v.expand_button.click()
    wait_for(started.is_set)
    v.expand_button.click()
    wait_for(lambda: v.queue._running is None)
    assert v.report is before and v.report.expanded is None
    assert v.csv_button.isEnabled() and "取消" not in v.expand_button.text()
    d.close()


def test_use_expanded_window_recomputes_and_reopens_inspected_plane(window):
    window.plane_slider.setValue(window.plane_slider.maximum())
    d,v = open_view(window)
    wait_for(lambda: v.report is not None)
    v.expand_button.click()
    wait_for(lambda: v.report.expanded is not None)
    expected = v.report.expanded.calculated.copy()
    z = v.report.z_m
    v.expand_button.click()
    wait_for(lambda: window.result.project.grid == 512 and window._awaiting_delivery is None)
    i = window.plane_slider.value()
    assert window.result.z[i] == z == window.result.project.length
    assert window.result.project.probe_z == .22
    values = window.result.intensity[i,256,256:256+len(expected)]
    np.testing.assert_allclose(values,expected,rtol=2e-6)


def test_coupling_lazy_selection_cache_and_export(window, tmp_path):
    dialog, reference = open_view(window)
    assert dialog.coupling_view is None
    dialog.tabs.setCurrentWidget(dialog._coupling_tab)
    view = dialog.coupling_view
    view.mfd.setValue(900)
    wait_for(lambda: view.report is not None)
    assert view.report.total == pytest.approx(1)
    assert view.report.z_m == 0 and view.chart.ax.lines
    view.x_shift.setValue(-200)
    view.x_shift.setValue(450)
    assert view.report is None and not view.csv_button.isEnabled()
    wait_for(lambda: view.report is not None)
    assert view.report.total == pytest.approx(np.exp(-1))
    window.choose_path = lambda *a, **k: str(tmp_path/"耦合.csv")
    view.csv_button.click()
    assert load_project(tmp_path/"耦合.project.json") == window.result.project
    window.choose_path = lambda *a, **k: str(tmp_path/"耦合.png")
    view.image_button.click()
    assert window.export_task is not None
    view.mfd.setValue(1)
    wait_for(lambda: "像素" in view.notice.text())
    assert not view.csv_button.isEnabled() and view.report is None
    wait_for(lambda: window.export_task is None)
    assert (tmp_path/"耦合.png").stat().st_size>5000
    dialog.close()
    assert view.study is None and view.queue._closed


def test_coupling_switch_to_reference_and_no_stale_result(window):
    dialog = DiagnosticDialog(window,window.result,current_index=0)
    dialog.show()
    dialog.tabs.setCurrentWidget(dialog._coupling_tab)
    view = dialog.coupling_view
    view.position.setCurrentIndex(view.position.findData(len(window.result.z)-1))
    view.mfd.setValue(800)
    wait_for(lambda: view.report is not None)
    assert view.report.z_m == window.result.z[-1]
    dialog.tabs.setCurrentWidget(dialog._reference_tab)
    assert dialog.reference_view is not None
    view.mfd.setValue(750)
    dialog.close()
    assert not view.timer.isActive() and view.study is None


def test_coupling_detail_zoom_keeps_consistent_snapshot_and_invalidates(window):
    """放大和导出使用同一份数据，修改参数后不沿用旧余量。"""
    result = simulate(Project(grid=256, samples=17, elements=[], modes=[Mode("HG",1,0)]))
    dialog, _ = open_view(window, result)
    dialog.tabs.setCurrentWidget(dialog._coupling_tab)
    view = dialog.coupling_view
    view.mfd.setValue(900)
    view.x_shift.setValue(10)
    wait_for(lambda: view.report is not None)
    assert view.detail_button.isEnabled()
    view.detail_button.click()
    snapshot = view.capture_plot()
    assert "局部" in snapshot.title
    assert view.chart.ax.get_xlim()[1] == pytest.approx(2.17588678, abs=1e-5)
    assert .04 < view.chart.ax.get_ylim()[1] < .1
    assert snapshot.args[0][-1] == pytest.approx(view.chart.ax.get_xlim()[1])
    view.x_shift.setValue(.01)
    wait_for(lambda: view.report is not None)
    assert view.report.total > 0
    assert "e-08%" in view.reading.text() and "e-08%" in view.capture_plot().title
    view.x_shift.setValue(0)
    assert not view.detail_button.isEnabled() and view.report is None
    wait_for(lambda: view.report is not None)
    assert not view.detail_button.isEnabled() and not view.detail_button.isChecked()
    assert view.chart.ax.get_xlim()[1] == pytest.approx(1350)
    dialog.close()

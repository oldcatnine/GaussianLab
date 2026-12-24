"""实测扫描点选、回填与绘图导出始终指向同一次计算。"""
import json
import time
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QApplication

from gaussian_lab.gui import MainWindow, Job
from gaussian_lab.model import Project, Element
from gaussian_lab.optics import scan
from gaussian_lab.plot_export import capture_plot


@pytest.fixture
def desk():
    app = QApplication.instance() or QApplication([])
    window = MainWindow(False, "2d")
    window.auto_preview.setChecked(False)
    window.fill_project(Project(grid=128, samples=17, probe_z=.22))
    window.show()
    window.workspace.setCurrentIndex(2)
    app.processEvents()
    yield window
    window.confirm_project_replacement = lambda: True
    window.close()
    window.deleteLater()
    app.processEvents()


def finish(window):
    errors = []
    window.show_error = errors.append
    deadline = time.monotonic() + 15
    while window.job and (window.job.isRunning() or window.cancel_button.isEnabled()) and time.monotonic() < deadline:
        QApplication.processEvents()
        time.sleep(.01)
    QApplication.processEvents()
    assert not errors and not window.job.isRunning() and not window.cancel_button.isEnabled()


def diameter_scan(desk):
    desk.scan_parameter.setCurrentIndex(desk.scan_parameter.findData("clear_diameter"))
    desk.scan_low.setValue(.5)
    desk.scan_high.setValue(1.5)
    desk.scan_count.setValue(3)
    desk.scan_button.click()
    finish(desk)
    assert len(desk.scan_rows) == 3
    assert desk.scan_rows[0]["parameter"] == "clear_diameter"


def test_diameter_plot_probe_and_apply_exact_selection(desk):
    diameter_scan(desk)
    assert "口径" in desk.scan_plot.ax.get_xlabel()
    assert desk.scan_table.columnCount() == 7
    assert "指定面" in desk.scan_table.horizontalHeaderItem(5).text()
    assert len(desk.scan_plot.ax.lines[1].get_ydata()) == 3
    assert desk.export_target.currentData() == "scan"
    desk.pick_scan_point(SimpleNamespace(inaxes=desk.scan_plot.figure.axes[1], xdata=.97, button=1))
    assert desk.scan_table.currentRow() == 1 and desk.scan_review.index == 1
    assert desk.scan_review.apply_button.isEnabled()
    desk.scan_review.apply_button.click()
    finish(desk)
    assert desk.workspace.currentIndex() == 0
    assert desk.export_target.currentData() != "scan"
    element = desk.result.project.elements[0]
    assert element.clear_diameter == .001 and element.value == .12
    assert desk.result.transmission[-1] == pytest.approx(desk.scan_rows[1]["transmission"])
    assert desk.result.z[desk.plane_slider.value()] == .22
    desk.workspace.setCurrentIndex(2)
    desk.scan_table.setCurrentCell(2, 0)
    assert desk.scan_review.index == 2 and desk.scan_review.apply_button.isEnabled()
    desk.scan_review.apply_button.click()
    finish(desk)
    assert desk.result.project.elements[0].clear_diameter == .0015


def test_scan_tip_distinguishes_exit_quality_from_missing_measurement():
    """扫描行不应用入口值或零代替无效的出射值。"""
    from gaussian_lab.scan_view import _spot_tip
    item = {"input_m2_x": 1., "input_m2_y": 1., "output_m2_x": 2.75, "output_m2_y": None}
    for axis in "xy":
        item[f"min_d4sigma_{axis}_m"] = .0002
        item[f"min_d4sigma_{axis}_z_m"] = .11
    tip = _spot_tip(item)
    assert "出射 M² 2.75" in tip and "出射 M² —" in tip


def test_filters_and_stale_scan_never_override_edit(desk):
    diameter_scan(desk)
    review = desk.scan_review
    review.minimum.setValue(100)
    review.choose()
    assert review.index is None and not review.apply_button.isEnabled()
    assert "未找到" in review.summary.text()
    review.minimum.setValue(0)
    review.objective.setCurrentIndex(review.objective.findData("transmission"))
    review.choose()
    assert review.index == 2
    desk.table.item(0, 2).setText("132")
    assert not review.apply_button.isEnabled()
    desk.apply_scan_point()
    p = desk.read_project()
    assert p.elements[0].value == .132 and p.elements[0].clear_diameter is None
    assert "重新扫描" in desk.status.text()
    desk.table.item(0, 2).setText("120")
    assert review.apply_button.isEnabled()
    desk.table.item(0, 2).setText("")
    assert not review.apply_button.isEnabled()


def test_scan_snapshot_keeps_parameter_after_control_changes(desk, tmp_path, monkeypatch):
    diameter_scan(desk)
    desk.scan_table.setCurrentCell(1, 0)
    desk.scan_parameter.setCurrentIndex(desk.scan_parameter.findData("z"))
    assert desk.scan_high.value() <= desk.length.value()
    rows, kind = capture_plot(desk, "scan").args
    assert kind == "clear_diameter" and rows[1]["selected"]
    assert rows[1]["probe_r86_m"] == desk.scan_rows[1]["probe_r86_m"]
    path = tmp_path / "扫描.csv"
    monkeypatch.setattr(desk, "choose_path", lambda *_: str(path))
    desk.export_data(scan=True)
    metadata = json.loads((tmp_path / "扫描.csv.meta.json").read_text(encoding="utf8"))
    assert metadata["parameter"] == "clear_diameter" and metadata["project"]["probe_z"] == .22
    assert metadata["count"] == 3
    assert capture_plot(desk, "scan").save(tmp_path / "scan.svg").stat().st_size > 1000


def test_aperture_position_and_compute_only_selection(desk):
    desk.fill_project(Project(grid=128, samples=17, elements=[Element("aperture", .07, .001)]))
    assert desk.scan_parameter.findData("clear_diameter") == -1
    desk.scan_parameter.setCurrentIndex(desk.scan_parameter.findData("z"))
    desk.scan_low.setValue(0)
    desk.scan_high.setValue(100)
    desk.scan_count.setValue(3)
    desk.display_mode.setCurrentIndex(desk.display_mode.findData("none"))
    desk.start_scan()
    finish(desk)
    assert desk.bottom.currentWidget() is desk.scan_table
    assert desk.scan_review.objective.findData("probe_r86_m") == -1
    desk.scan_table.setCurrentCell(0, 0)
    desk.apply_scan_point()
    finish(desk)
    assert desk.result.project.elements[0].z == 0
    assert desk.result.project.elements[0].value == .001


def test_cannot_apply_failed_point(desk):
    p = desk.read_project()
    desk.job = Job("scan", p, (0, -.1, .1, 3))
    desk.job_done(scan(p, 0, -.1, .1, 3))
    desk.scan_table.setCurrentCell(1, 0)
    assert not desk.scan_review.apply_button.isEnabled()
    desk.apply_scan_point()
    assert desk.read_project() == p

def test_scan_text_compact_warnings_and_previous_result_state(desk):
    desk.workspace.setCurrentIndex(0)
    desk.compute()
    finish(desk)
    before = desk.result_state.text()
    assert "完整计算" in before
    desk.workspace.setCurrentIndex(2)
    diameter_scan(desk)
    assert "000000" not in desk.scan_low.text()
    desk.scan_low.setValue(.500000007)
    assert desk.scan_low.value() == pytest.approx(.500000007, abs=1e-12)
    assert "500000007" in desk.scan_low.text()
    assert desk.scan_review.more_button.isVisible()
    desk.scan_review.more_button.click()
    assert desk.scan_review.details.isVisible() and "二阶矩" in desk.scan_review.details.text()
    desk.workspace.setCurrentIndex(1)
    assert desk.result_state.text() == before
    desk.workspace.setCurrentIndex(2)
    assert "主场景" in desk.result_state.text()

def test_probe_editor_in_scan_uses_project_value_and_roundtrips(desk):
    assert desk.scan_probe.isVisible()
    assert float(desk.scan_probe.text()) == 220
    desk.scan_probe.setText("231.123456789")
    assert desk.read_project().probe_z == .231123456789
    assert desk.probe_edit.text() == desk.scan_probe.text()
    desk.probe_edit.clear()
    assert not desk.scan_probe.text() and desk.read_project().probe_z is None
    desk.scan_probe.setText("230")
    diameter_scan(desk)
    assert desk.scan_rows[0]["probe_z_m"] == .23
    desk.scan_probe.setText("236")
    assert not desk.scan_review.apply_button.isEnabled()

def test_editing_probe_preserves_cursor_and_undo(desk):
    field = desk.scan_probe
    field.setText("215")
    field.setCursorPosition(1)
    field.insert(".")
    assert field.text() == "2.15" and field.cursorPosition() == 2
    assert field.isUndoAvailable()
    field.undo()
    assert field.text() == desk.probe_edit.text() == "215"

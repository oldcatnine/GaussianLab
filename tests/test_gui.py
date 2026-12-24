"""真实 Qt/VTK 渲染与应用状态冒烟测试，需要可用桌面和图形驱动。"""
import pytest
import gc
import json
import time
from pathlib import Path
import numpy as np
from PySide6.QtCore import QCoreApplication, QEvent, QEventLoop, QPoint, QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QPushButton
from gaussian_lab.gui import MainWindow, Job
from gaussian_lab.model import MAX_ELEMENTS, preset, load_project, save_project
from gaussian_lab.optics import simulate, scan


@pytest.mark.parametrize("integer", [False, True])
def test_chevron_stepper_keeps_click_keyboard_and_limits(app, integer):
    """新步进外观保留递增、递减、边界和键盘行为。"""
    from gaussian_lab.gui import NumericDoubleSpinBox, NumericSpinBox, STYLE
    from PySide6.QtWidgets import QStyle, QStyleOptionSpinBox
    widget = NumericSpinBox() if integer else NumericDoubleSpinBox()
    widget.setStyleSheet(STYLE)
    widget.setRange(0, 2)
    widget.setValue(1)
    widget.resize(200, 40)
    widget.show()
    app.processEvents()
    try:
        def click(control):
            option = QStyleOptionSpinBox()
            widget.initStyleOption(option)
            rect = widget.style().subControlRect(QStyle.CC_SpinBox, option, control, widget)
            assert rect.width() >= 20 and rect.height() > 0
            QTest.mouseClick(widget, Qt.LeftButton, pos=rect.center())
        click(QStyle.SC_SpinBoxUp)
        assert widget.value() == 2
        click(QStyle.SC_SpinBoxUp)
        assert widget.value() == 2
        click(QStyle.SC_SpinBoxDown)
        assert widget.value() == 1
        QTest.keyClick(widget, Qt.Key_Down)
        assert widget.value() == 0
        widget.setEnabled(False)
        assert not widget.grab().isNull()
    finally:
        widget.close()
        widget.deleteLater()


@pytest.fixture(scope="session")
def app():
    application = QApplication.instance() or QApplication([])
    yield application
    application.closeAllWindows()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    application.processEvents()
    gc.collect()


@pytest.fixture
def window(app):
    w = MainWindow(auto_compute=False, display_mode="3d")
    w.backend_choice.setCurrentIndex(w.backend_choice.findData("cpu"))
    p = preset("单透镜聚焦")
    p.grid, p.samples = 128, 17
    w.fill_project(p)
    w.show()
    app.processEvents()
    w.job = Job("simulate", w.read_project())
    w.job_done(simulate(p))
    app.processEvents()
    yield w
    w.confirm_project_replacement = lambda: True
    w.close()
    w.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()
    gc.collect()


def test_render_tabs_observer_and_animation(window, app, tmp_path):
    assert window.result is not None
    assert not window.dirty
    assert window.scene.screen_actor is not None
    assert "横向放大 25 倍" in window.scene.toolTip()
    window.plane_slider.setValue(0)
    assert "0.00 mm" in window.plane_label.text()
    for i in range(4):
        window.tabs.setCurrentIndex(i)
        app.processEvents()
    assert window.surface_plot.ax.name == "3d"
    assert window.energy_plot.ax.get_ylim() == (0, 101)
    assert "括区宽" in window.cards[1].toolTip()
    window.toggle_play()
    assert window.play_timer.isActive()
    window.advance_plane()
    assert window.plane_slider.value() > 0
    window.toggle_play()
    window.scene.screenshot(str(tmp_path/"scene.png"))
    assert (tmp_path/"scene.png").stat().st_size > 5000


def test_edits_save_and_export_snapshot(window, monkeypatch, tmp_path):
    old = window.result.project.waist
    window.waist.setValue(1.1)
    assert window.dirty
    assert window.result.project.waist == old
    path = tmp_path/"project.json"
    monkeypatch.setattr(window, "choose_path", lambda *a, **k: str(path))
    window.save_file()
    assert load_project(path).waist == pytest.approx(.0011)
    csv = tmp_path/"data.csv"
    monkeypatch.setattr(window, "choose_path", lambda *a, **k: str(csv))
    window.export_data()
    assert csv.is_file()
    assert load_project(tmp_path/"data.project.json").waist == old
    metadata = json.loads((tmp_path/"data.csv.meta.json").read_text(encoding="utf-8"))
    assert metadata["project"]["waist"] == old
    assert metadata["metrics"]["theta86_rad"] == window.result.theta86
    assert metadata["convergence"] is None
    assert (tmp_path/"data.energy.csv").is_file()


def test_scan_gui_keeps_snapshot_and_exports(window, monkeypatch, tmp_path):
    p = window.result.project
    rows = scan(p, 0, .1, .14, 3)
    window.job = Job("scan", p, (0, .1, .14, 3))
    window.job_done(rows)
    assert window.scan_table.rowCount() == 3
    assert window.bottom.currentIndex() == 1
    assert "主场景" in window.result_state.text()
    assert window.scan_plot.figure.axes[1].get_ylim() == (0, 105)
    path = tmp_path/"scan.csv"
    monkeypatch.setattr(window, "choose_path", lambda *a, **k: str(path))
    window.export_data()
    assert (tmp_path/"scan.csv.meta.json").is_file()
    metadata = json.loads((tmp_path/"scan.csv.meta.json").read_text(encoding="utf-8"))
    assert metadata["metric"] == "末片透镜后粗搜索与局部细化的最小 r86；警告点需复核"
    assert window.export_csv_button.text() == "导出扫描表"
    window.workspace.setCurrentIndex(0)
    path = tmp_path / "propagation.csv"
    window.export_data()
    assert window.export_csv_button.text() == "导出传播数据"
    assert (tmp_path / "propagation.energy.csv").is_file()


def test_csv_sidecar_collision_requires_confirmation_before_writing(window, monkeypatch, tmp_path):
    csv = tmp_path / "export.csv"
    sidecars = [tmp_path / name for name in ("export.project.json", "export.csv.meta.json", "export.energy.csv")]
    for path in sidecars:
        path.write_text("已有实验", encoding="utf-8")
    monkeypatch.setattr(window, "choose_path", lambda *_: str(csv))

    def reject(_title, message, _buttons, default):
        assert all(path.name in message for path in sidecars)
        assert default == QMessageBox.No
        return QMessageBox.No

    monkeypatch.setattr(window, "ask_question", reject)
    window.export_data()
    assert not csv.exists()
    assert all(path.read_text(encoding="utf-8") == "已有实验" for path in sidecars)
    monkeypatch.setattr(window, "ask_question", lambda *_: QMessageBox.Yes)
    window.export_data()
    assert csv.exists() and load_project(sidecars[0]) == window.result.project


def test_scan_export_keeps_batch_selected_before_dialog(window, monkeypatch, tmp_path):
    p = window.read_project()
    first, second = (0, .1, .14, 5), (0, .09, .11, 3)
    window.job = Job("scan", p, first)
    window.job_done(scan(p, *first))
    path = tmp_path / "scan.csv"

    def finish_new_scan(*_):
        window.job = Job("scan", p, second)
        window.job_done(scan(p, *second))
        return str(path)

    monkeypatch.setattr(window, "choose_path", finish_new_scan)
    window.export_data()
    assert len(window.scan_rows) == 3
    assert len(path.read_text(encoding="utf-8-sig").splitlines()) == 6
    metadata = json.loads((tmp_path / "scan.csv.meta.json").read_text(encoding="utf8"))
    assert (metadata["low_m"], metadata["high_m"], metadata["count"]) == (.1, .14, 5)


def test_scan_table_has_one_csv_export_after_switching_workspaces(window, app, monkeypatch, tmp_path):
    p = window.read_project()
    options = (0, .1, .14, 3)
    window.job = Job("scan", p, options)
    window.job_done(scan(p, *options))
    window.bottom.setCurrentIndex(2)
    window.workspace.setCurrentIndex(1)
    assert not window.bottom.isTabVisible(2)
    window.workspace.setCurrentIndex(2)
    app.processEvents()
    assert window.scan_table.isVisible()
    assert not window.bottom.cornerWidget().isVisible()
    path = tmp_path / "scan-table.csv"
    monkeypatch.setattr(window, "choose_path", lambda *_: str(path))
    QTest.mouseClick(window.export_csv_button, Qt.LeftButton)
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    assert len(lines) == 4 and lines[0].startswith("value_m,")


def test_workspace_tabs_follow_task_and_restore_each_selection(window):
    def pages():
        return [i for i in range(window.bottom.count()) if window.bottom.isTabVisible(i)]

    result = window.result
    window.workspace.setCurrentIndex(1)
    assert pages() == [0, window.compare_tab, 4]
    window.bottom.setCurrentIndex(4)
    window.workspace.setCurrentIndex(2)
    assert pages() == [1, 2]
    assert window.bottom.currentWidget() is window.scan_plot
    assert window.bottom.cornerWidget().isVisible()
    window.display_mode.setCurrentIndex(window.display_mode.findData("none"))
    assert pages() == [2]
    assert window.bottom.currentWidget() is window.scan_table
    window.display_mode.setCurrentIndex(window.display_mode.findData("2d"))
    assert window.bottom.currentWidget() is window.scan_plot
    window.workspace.setCurrentIndex(1)
    assert window.bottom.currentIndex() == 4
    window.job = Job("simulate", result.project)
    window.job_done(result)
    assert window.bottom.currentIndex() == 4
    assert window.result is result


def test_projected_metrics_show_full_width_and_plot_radius_in_micrometres(window):
    """用非对称读数区分直径、半径、边界最小值和不可用的输入品质。"""
    result = simulate(window.result.project)
    result.beam_axes = {
        "x": dict(input_m2=3., output_m2=4.25, diameter_m=np.full(len(result.z), 120e-6),
                  min_diameter_m=120e-6, min_z_m=.125, boundary_minimum=False, half_angle_rad=.003),
        "y": dict(input_m2=None, output_m2=None, diameter_m=np.full(len(result.z), 80e-6),
                  min_diameter_m=80e-6, min_z_m=.4, boundary_minimum=True, half_angle_rad=.002),
    }
    window.job = Job("simulate", result.project)
    window.job_done(result)
    assert window.axis_summary.isHidden()
    window.workspace.setCurrentIndex(1)
    assert window.axis_summary.isVisible()
    x, y = ([label.text() for label in window.axis_values[axis]] for axis in ("x", "y"))
    assert list(map(float, x)) == pytest.approx([3, 4.25, 120, 125, 3])
    assert y[:2] == ["—", "—"] and "边界" in y[3] and "400" in y[3]
    curves = {line.get_label(): line.get_ydata() for line in window.beam_plot.ax.lines}
    np.testing.assert_allclose(curves["x · D4σ/2"], 60)
    np.testing.assert_allclose(curves["y · D4σ/2"], 40)
    legacy = simulate(result.project)
    legacy.beam_axes = {}
    window.job = Job("simulate", legacy.project)
    window.job_done(legacy)
    assert all(label.text() == "—" for row in window.axis_values.values() for label in row)
    assert len(window.beam_plot.ax.get_legend().get_texts()) == 2


@pytest.mark.parametrize("case", ["光阑衍射", "有限口径截光"])
def test_output_m2_distinguishes_manual_reference_and_sampling(app, case):
    """硬边提示和出射值随计算快照更新，窄窗口也能同时读取两轴指标。"""
    w = MainWindow(auto_compute=False, display_mode="2d")
    try:
        w.resize(1060, 700)
        w.workspace.setCurrentIndex(1)
        w.show()
        project = preset(case)
        project.grid, project.samples = 256, 17
        project.input_m2_x = 2.75
        for enabled in (True, False):
            project.elements[0].enabled = enabled
            w.fill_project(project)
            result = simulate(project)
            w.job = Job("simulate", project)
            w.job_done(result)
            app.processEvents()
            assert ("采样" in w.axis_summary.title()) == enabled
            assert w.axis_summary.isVisible() and w.width() <= 1060
            assert w.manual_m2_summary.isVisible() and "x M²=2.75" in w.manual_m2_summary.text()
            for axis, row in w.axis_values.items():
                assert row[0].text() == "1"
                output = float(row[1].text())
                assert output == pytest.approx(result.beam_axes[axis]["output_m2"], rel=5e-5)
                assert (output > 2) == enabled
                assert all(label.isVisible() and label.width() >= label.sizeHint().width() for label in row)
    finally:
        w.confirm_project_replacement = lambda: True
        w.close()
        w.deleteLater()
        app.processEvents()


def test_scan_rows_explain_projected_widths_without_hiding_status(window):
    p = window.result.project
    options = (0, .1, .14, 3)
    rows = scan(p, *options)
    rows[0].update(min_d4sigma_x_m=123e-6, min_d4sigma_x_z_m=.15, d4sigma_x_boundary_minimum=True,
                   min_d4sigma_y_m=85e-6, min_d4sigma_y_z_m=.16, d4sigma_y_boundary_minimum=False)
    window.job = Job("scan", p, options)
    window.job_done(rows)
    hint = window.scan_table.item(0, 1).toolTip()
    assert all(value in hint for value in ("D4σ", "123", "μm", "150", "mm", "边界", "85", "160"))
    assert window.scan_table.item(0, 4).text() in ("成功", "警告")


def test_export_refuses_sidecar_appearing_after_confirmation_check(window, monkeypatch, tmp_path):
    from gaussian_lab import gui

    path = tmp_path / "data.csv"
    sidecar = path.with_suffix(".project.json")
    messages = []
    export = gui.export_result

    def concurrent_export(result, filename, report, **kwargs):
        sidecar.write_text("先完成的另一组结果", encoding="utf8")
        return export(result, filename, report, **kwargs)

    monkeypatch.setattr(window, "choose_path", lambda *_: str(path))
    monkeypatch.setattr(window, "show_error", messages.append)
    monkeypatch.setattr(gui, "export_result", concurrent_export)
    window.export_data()
    assert not path.exists()
    assert sidecar.read_text(encoding="utf8") == "先完成的另一组结果"
    assert messages and "确认后发生变化" in messages[-1]


def test_expired_queued_job_signals_do_not_update_new_task(window, app, monkeypatch):
    import sys
    from threading import Event
    from gaussian_lab import jobs

    previous = window.result
    previous_rows = window.scan_rows
    received_errors = []
    can_finish = Event()
    original_scan = jobs.scan

    def delayed_scan(*args, **kwargs):
        if not can_finish.wait(15):
            raise TimeoutError("测试未释放扫描线程")
        return original_scan(*args, **kwargs)

    monkeypatch.setattr(jobs, "scan", delayed_scan)
    monkeypatch.setattr(sys, "excepthook", lambda _type, error, _trace: received_errors.append(error))
    window.auto_preview.setChecked(False)
    window.waist.setValue(.75)
    window.compute()
    older = window.job
    assert older.wait(15000)
    window.scan_count.setValue(3)
    window.start_scan()
    newer = window.job
    try:
        app.processEvents()
        assert newer is not older and newer.isRunning()
        assert window.result is previous and window.scan_rows is previous_rows
        assert window.progress.value() == 0 and window.cancel_button.isEnabled()
        assert not window.run_button.isEnabled() and not received_errors
    finally:
        can_finish.set()
    wait_until(app, lambda: window.run_button.isEnabled() and len(window.scan_rows) == 3)
    assert window.scan_project.waist == pytest.approx(.00075)
    assert not received_errors


def test_scan_cancel_at_final_progress_does_not_publish_rows():
    p = preset("单透镜聚焦")
    p.grid, p.samples = 128, 17
    job = Job("scan", p, (0, .1, .14, 3))
    outcomes = []
    job.progress.connect(lambda percent: job.cancel.set() if percent == 100 else None)
    job.completed.connect(lambda _: outcomes.append("完成"))
    job.failed.connect(outcomes.append)
    job.run()
    assert outcomes == ["计算已取消；保留上一次完成的结果"]


def test_scan_cancel_discards_completion_already_in_gui_queue(window, app):
    old_rows = window.scan_rows
    window.scan_count.setValue(3)
    window.start_scan()
    assert window.job.wait(15000)
    window.cancel_job()
    app.processEvents()
    assert window.scan_rows is old_rows
    assert "计算已取消" in window.status.text()
    assert window.run_button.isEnabled()


def test_unsaved_project_cancel_save_and_discard(window, monkeypatch, tmp_path):
    from gaussian_lab.model import save_project
    original = window.read_project()
    incoming = tmp_path / "incoming.json"
    save_project(preset("双透镜扩束"), incoming)
    saved = tmp_path / "saved.json"
    window.waist.setValue(.75)
    window.presets.setCurrentText("光阑衍射")
    monkeypatch.setattr(window, "ask_question", lambda *_: QMessageBox.Cancel)
    monkeypatch.setattr(window, "choose_path", lambda *_, saving=True: "")
    window.load_preset()
    assert window.waist.value() == .75
    assert not window.close() and not window.closing
    monkeypatch.setattr(window, "choose_path", lambda *args: str(saved if len(args) == 3 else incoming))
    window.open_file()
    assert window.waist.value() == .75
    monkeypatch.setattr(window, "ask_question", lambda *_: QMessageBox.Save)
    monkeypatch.setattr(window, "choose_path", lambda *_: "")
    window.load_preset()
    assert window.waist.value() == .75
    monkeypatch.setattr(window, "choose_path", lambda *_: str(saved))
    monkeypatch.setattr(window, "compute", lambda: None)
    window.load_preset()
    assert load_project(saved).waist == pytest.approx(.00075)
    assert window.read_project().name == "光阑衍射"
    assert window.confirm_project_replacement()
    window.waist.setValue(original.waist * 1e3)
    monkeypatch.setattr(window, "ask_question", lambda *_: QMessageBox.Discard)
    monkeypatch.setattr(window, "choose_path", lambda *_: str(incoming))
    window.open_file()
    assert window.read_project().name == "双透镜扩束"


def test_open_project_with_unusable_recent_directory(window, monkeypatch, tmp_path):
    from gaussian_lab.model import save_project
    recent = tmp_path / "recent"
    recent.write_text("文件已占用此路径", encoding="utf-8")
    window.last_directory = str(recent)
    incoming = tmp_path / "project.json"
    save_project(preset("双透镜扩束"), incoming)
    errors = []

    def choose(_window, _title, directory, _filters, **_kwargs):
        assert Path(directory) == Path.cwd()
        return str(incoming), "JSON (*.json)"

    monkeypatch.setattr(QFileDialog, "getOpenFileName", choose)
    monkeypatch.setattr(window, "compute", lambda: None)
    monkeypatch.setattr(window, "show_error", errors.append)
    window.open_file()
    assert not errors
    assert window.read_project().name == "双透镜扩束"
    assert window.last_directory == str(tmp_path)

    def fail(*_args, **_kwargs):
        raise OSError("模拟无法打开文件选择器")

    monkeypatch.setattr(QFileDialog, "getOpenFileName", fail)
    window.open_file()
    assert errors == ["模拟无法打开文件选择器"]


def test_open_project_preserves_exact_endpoint_and_lens_values(window, monkeypatch, tmp_path):
    project = window.read_project()
    project.length = project.elements[0].z = .0131
    project.elements[0].value = .047799999999999995
    project.elements[0].clear_diameter = .0021000000000000003
    incoming = tmp_path / "endpoint.json"
    saved = tmp_path / "saved.json"
    save_project(project, incoming)
    monkeypatch.setattr(window, "choose_path", lambda *_: str(incoming))
    results = []
    monkeypatch.setattr(window, "compute", lambda: results.append(simulate(window.read_project())))
    window.open_file()
    assert window.read_project() == project
    assert results[0].z[-1] == project.length

    window.table.item(0, 1).setText("13.100")
    assert window.read_project().elements[0].z == project.length
    monkeypatch.setattr(window, "choose_path", lambda *_: str(saved))
    assert window.save_file()
    assert load_project(saved) == project


def test_open_project_with_invalid_name_keeps_form_editable(window, monkeypatch, tmp_path):
    project = window.read_project()
    incoming = tmp_path / "invalid.json"
    save_project(project, incoming)
    payload = json.loads(incoming.read_text(encoding="utf-8"))
    payload["project"]["name"] = 123
    incoming.write_text(json.dumps(payload), encoding="utf-8")
    monkeypatch.setattr(window, "choose_path", lambda *_: str(incoming))
    errors = []
    monkeypatch.setattr(window, "show_error", errors.append)
    before = window.revision
    window.open_file()
    assert errors == ["项目名称须为文本"]
    assert not window.loading and window.read_project() == project
    assert window.revision == before

    window.waist.setValue(.8)
    assert window.read_project().waist == .0008
    assert window.revision > before


@pytest.mark.parametrize("mode", ["2d", "3d"])
def test_screenshot_io_error_updates_status_and_allows_retry(window, mode, tmp_path, monkeypatch):
    window.display_mode.setCurrentIndex(window.display_mode.findData(mode))
    destination = tmp_path / "removed" / "scene.png"
    monkeypatch.setattr(window, "choose_path", lambda *_: str(destination))
    errors = []
    monkeypatch.setattr(window, "show_error", errors.append)
    window.status.setText("已保存场景：旧截图")
    window.screenshot()
    assert len(errors) == 1 and errors[0].startswith("无法保存场景截图：")
    assert window.status.text() == "场景截图保存失败"
    assert not destination.exists()

    destination.parent.mkdir()
    window.screenshot()
    assert len(errors) == 1
    assert destination.read_bytes().startswith(b"\x89PNG")
    assert window.status.text().startswith("已保存场景：")


@pytest.mark.parametrize("mode", ["2d", "3d"])
def test_screenshot_keeps_clicked_plane_during_playback(window, mode, tmp_path, monkeypatch):
    window.display_mode.setCurrentIndex(window.display_mode.findData(mode))
    destination = tmp_path / "scene.png"
    window.plane_slider.setValue(0)
    captured = []
    renderer = window.scene if mode == "3d" else window.schematic_plot.figure
    method = "screenshot" if mode == "3d" else "savefig"
    original = getattr(renderer, method)

    def capture(*args, **kwargs):
        captured.append(window.plane_slider.value())
        return original(*args, **kwargs)

    def choose(*_args):
        loop = QEventLoop()
        window.play_timer.timeout.connect(loop.quit)
        QTimer.singleShot(2000, loop.quit)
        try:
            loop.exec()
        finally:
            window.play_timer.timeout.disconnect(loop.quit)
        assert window.plane_slider.value() == 1
        return str(destination)

    monkeypatch.setattr(renderer, method, capture)
    monkeypatch.setattr(window, "choose_path", choose)
    errors = []
    monkeypatch.setattr(window, "show_error", errors.append)
    window.toggle_play()
    window.screenshot()
    assert not errors and captured == [0]
    assert destination.read_bytes().startswith(b"\x89PNG")
    assert window.play_timer.isActive()


def test_close_checks_open_table_editor(window, app, monkeypatch):
    item = window.table.item(0, 2)
    window.table.editItem(item)
    app.processEvents()
    editor = window.focusWidget()
    QTest.keyClick(editor, Qt.Key_A, Qt.ControlModifier)
    QTest.keyClicks(editor, "121")
    assert float(item.text()) == 120
    monkeypatch.setattr(window, "ask_question", lambda *_: QMessageBox.Cancel)
    assert not window.close()
    assert float(item.text()) == 121


def test_open_keeps_selected_file_when_save_targets_same_path(window, monkeypatch, tmp_path):
    from gaussian_lab.model import save_project
    target = tmp_path / "incoming.json"
    incoming = preset("双透镜扩束")
    save_project(incoming, target)
    window.waist.setValue(.75)
    messages = []
    monkeypatch.setattr(window, "show_error", messages.append)
    monkeypatch.setattr(window, "choose_path", lambda *_: str(target))
    monkeypatch.setattr(window, "ask_question", lambda *_: QMessageBox.Save)
    window.open_file()
    assert load_project(target) == incoming
    assert window.read_project().waist == pytest.approx(.00075)
    assert messages and "保存位置与正在打开的项目相同" in messages[-1]
    assert window.read_project() != window.saved_project


def test_unsaved_warning_has_chinese_labels_and_cancel_default(window, monkeypatch):
    window.waist.setValue(.75)

    def inspect(dialog):
        assert dialog.button(QMessageBox.Save).text() == "保存"
        assert dialog.button(QMessageBox.Discard).text() == "放弃修改"
        assert dialog.button(QMessageBox.Cancel).text() == "取消"
        assert dialog.defaultButton() is dialog.button(QMessageBox.Cancel)
        return QMessageBox.Cancel

    monkeypatch.setattr(QMessageBox, "exec", inspect)
    assert window.confirm_project_replacement() is False


def test_comparison_recomputes_after_backend_request_changes(window, app):
    window.auto_preview.setChecked(False)
    window.pin_baseline()
    window.compare_mode.setCurrentIndex(1)
    window.backend_choice.setCurrentIndex(window.backend_choice.findData("auto"))
    window.compare_results()
    wait_until(app, lambda: window.comparison is not None)
    first, _, second, _, _ = window.comparison
    assert first.provenance["backend"]["requested"] == "cpu"
    assert second.provenance["backend"]["requested"] == "auto"
    assert second.provenance["backend"]["used"] == "cpu"
    assert "后端 AUTO → CPU" in window.compare_details.text()


def test_compare_runs_after_explicitly_cancelling_active_scan(window, app):
    window.auto_preview.setChecked(False)
    window.pin_baseline()
    window.compare_mode.setCurrentIndex(1)
    window.waist.setValue(.75)
    window.scan_count.setValue(21)
    window.start_scan()
    assert window.job.isRunning()
    QTest.mouseClick(window.cancel_button, Qt.LeftButton)
    wait_until(app, lambda: not window.cancel_button.isEnabled())
    assert not window.scan_rows
    window.compare_results()
    deadline = time.monotonic() + 10
    while window.comparison is None and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.01)
    assert window.comparison is not None
    assert window.comparison[2].project.waist == pytest.approx(.00075)


def test_gui_add_remove_and_validation(window):
    window.add_element("aperture")
    assert len(window.read_project().elements) == 2
    window.table.selectRow(1)
    window.remove_element()
    assert len(window.read_project().elements) == 1
    window.table.item(0, 2).setText("0")
    with pytest.raises(ValueError):
        window.read_project()


def test_scan_button_runs_worker_and_populates_both_tabs(window, app, monkeypatch):
    """验证单次光场计算与参数扫描是独立任务，并检查真实按钮触发链路。"""
    assert window.result is not None
    assert window.scan_rows == []
    assert window.scan_table.rowCount() == 0
    assert window.scan_plot.ax is None
    errors = []
    monkeypatch.setattr(window, 'show_error', errors.append)
    window.scan_count.setValue(3)
    window.scan_low.setValue(100)
    window.scan_high.setValue(140)
    window.workspace.setCurrentIndex(2)
    QTest.mouseClick(window.scan_button, Qt.LeftButton)
    assert window.job.kind == 'scan'
    deadline = time.monotonic() + 15
    while (window.job.isRunning() or window.scan_table.rowCount() != 3) and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.01)  # 显式释放全局解释器锁，使 Python 工作线程能够继续执行。
        if errors:
            break
    assert not errors
    assert not window.job.isRunning()
    assert window.scan_table.rowCount() == 3
    assert window.scan_table.columnCount() == 6
    assert window.scan_plot.ax is not None
    assert len(window.scan_plot.ax.lines[0].get_xdata()) == 3
    assert window.bottom.currentIndex() == 1
    window.bottom.setCurrentIndex(2)
    assert float(window.scan_table.item(0, 0).text()) == 100
    assert float(window.scan_table.item(2, 0).text()) == 140
    assert all(window.scan_table.item(i, 4).text() in ('成功', '警告') for i in range(3))


def test_convergence_preserves_scene_snapshot_and_marks_its_scope(window, tmp_path):
    from gaussian_lab.optics import convergence
    p = window.result.project.clone()
    p.waist *= 1.2
    previous = window.result
    window.last_directory = str(tmp_path)
    window.job = Job("convergence", p)
    window.job_done(convergence(p))
    assert window.result is previous
    assert "主场景仍为上次光场结果" in window.result_state.text()
    assert "焦区 r86" in window.status.text()
    assert "透过率" in window.convergence_text
    assert len(list((tmp_path / "convergence").glob("*.json"))) == 1



def test_active_energy_curve_can_be_exported(window, app, monkeypatch, tmp_path):
    window.tabs.setCurrentIndex(3)
    app.processEvents()
    path = tmp_path / "energy.png"
    monkeypatch.setattr(window, "choose_path", lambda *args, **kwargs: str(path))
    window.export_plot()
    assert path.is_file() and path.stat().st_size > 5000



def test_ab_energy_axis_shows_both_r86_values_for_different_windows(window):
    narrow = window.read_project()
    narrow.elements = []
    narrow.window, narrow.waist = .2e-3, 10e-3
    wide = narrow.clone()
    wide.window = 1e-3
    a, b = simulate(narrow), simulate(wide)
    assert b.r86[0] > wide.window / 2

    window.compare_plot.compare(a, 0, b, 0, "共用观察面", view=2)

    ax = window.compare_plot.data_axes()[0]
    assert ax.get_xlim()[1] > b.r86[0] * 1e3
    assert len(ax.lines) == 2
    for line, result in zip(ax.lines, (a, b)):
        radii, fraction = line.get_data()
        assert radii[np.searchsorted(fraction, 86)] == pytest.approx(result.r86[0] * 1e3)


@pytest.mark.parametrize("width", [1180, 1400])
def test_result_splitter_keeps_both_views_accessible_at_each_edge(window, app, width):
    window.resize(width, 800)
    app.processEvents()
    splitter = window.main_views
    handle = splitter.handle(1)
    widths = []
    for target in (0, splitter.width() - 1):
        start = handle.rect().center()
        end = handle.mapFrom(splitter, QPoint(target, handle.pos().y() + start.y()))
        QTest.mousePress(handle, Qt.LeftButton, pos=start)
        QTest.mouseMove(handle, end)
        QTest.mouseRelease(handle, Qt.LeftButton)
        app.processEvents()
        assert all(size > 0 for size in splitter.sizes())
        for pane in (window.scene_frame, window.tabs):
            assert splitter.rect().contains(pane.geometry())
        assert window.tabs.tabText(0) == "光斑"
        widths.append(splitter.sizes()[0])
    assert widths[0] < widths[1]


def test_parameters_remain_accessible_at_minimum_window_height(window, app):
    window.resize(1180, 780)
    app.processEvents()
    assert window.height() <= 800
    window.parameter_scroll.ensureWidgetVisible(window.convergence_button)
    app.processEvents()
    scroll = window.parameter_scroll.verticalScrollBar()
    assert scroll.value() > 0
    viewport = window.parameter_scroll.viewport()
    position = window.convergence_button.mapTo(viewport, window.convergence_button.rect().center())
    assert viewport.rect().contains(position)


@pytest.mark.parametrize("field, read", [("grid", "currentIndex"), ("samples", "value"), ("length", "value")])
def test_wheel_over_parameter_scrolls_sidebar_without_editing(window, app, field, read):
    window.resize(1180, 780)
    window.sampling_toggle.setChecked(True)
    window.advanced_toggle.click()
    window.samples.setValue(65)
    widget = getattr(window, field)
    widget.setFocus()
    sidebar = window.parameter_scroll
    sidebar.ensureWidgetVisible(widget)
    app.processEvents()
    scrollbar = sidebar.verticalScrollBar()
    assert scrollbar.value() < scrollbar.maximum()
    initial = getattr(widget, read)()
    for delta in (-120, 120):
        previous_scroll = scrollbar.value()
        position = widget.mapTo(window, widget.rect().center())
        QTest.wheelEvent(window.windowHandle(), position, QPoint(0, delta))
        app.processEvents()
        assert getattr(widget, read)() == initial
        assert (scrollbar.value() - previous_scroll) * delta < 0


def test_open_mode_dropdown_scrolls_its_list_and_allows_selection(window, app):
    window.mode_toggle.click()
    combo = window.mode_preset
    sidebar = window.parameter_scroll
    app.processEvents()
    sidebar.ensureWidgetVisible(combo)
    app.processEvents()
    combo.showPopup()
    view = combo.view()
    popup = view.window()
    try:
        assert QTest.qWaitForWindowExposed(popup, 3000) and popup.windowType() == Qt.Popup
        viewport = view.viewport()
        point = popup.mapFromGlobal(viewport.mapToGlobal(viewport.rect().center()))
        scrollbar = view.verticalScrollBar()
        initial_scroll = scrollbar.value()
        sidebar_scroll = sidebar.verticalScrollBar().value()
        selected = combo.currentIndex()
        QTest.wheelEvent(popup.windowHandle(), point, QPoint(0, -120))
        app.processEvents()
        assert scrollbar.value() > initial_scroll
        assert sidebar.verticalScrollBar().value() == sidebar_scroll
        assert combo.currentIndex() == selected
        visible_options = [combo.model().index(row, 0) for row in range(combo.count()) if row != selected]
        option = next((index for index in visible_options
                       if viewport.rect().contains(view.visualRect(index).center())), None)
        assert option is not None
        position = view.visualRect(option).center()
        QTest.mouseMove(viewport, position)
        QTest.mouseClick(viewport, Qt.LeftButton, pos=position)
        assert combo.currentIndex() == option.row()
        assert not popup.isVisible()
    finally:
        combo.hidePopup()


def test_sidebar_sections_open_in_place_and_show_their_next_action(window, app):
    advanced, modes = window.advanced_toggle, window.mode_toggle
    for toggle in (advanced, modes, window.sampling_toggle):
        closed_arrow = toggle.icon().pixmap(16, 16)
        assert not closed_arrow.isNull() and "展开" in toggle.text()
        QTest.mouseClick(toggle, Qt.LeftButton)
        open_arrow = toggle.icon().pixmap(16, 16)
        assert not open_arrow.isNull() and "收起" in toggle.text()
        assert open_arrow.toImage() != closed_arrow.toImage()
    app.processEvents()

    def y(widget):
        return widget.mapTo(window.parameter_scroll.widget(), QPoint()).y()

    assert y(advanced) < y(window.performance_panel) < y(modes) < y(window.mode_panel)
    assert y(window.sampling_toggle) < y(window.grid)
    QTest.mouseClick(advanced, Qt.LeftButton)
    assert not window.performance_panel.isVisible() and window.mode_panel.isVisible()
    assert "展开" in advanced.text()
    QTest.mouseClick(window.sampling_toggle, Qt.LeftButton)
    assert not window.grid.isVisible() and window.manual_m2_inputs["x"].isVisible()


def test_restore_parameters_after_dragging_sidebar_closed(window, app):
    window.resize(1180, 780)
    app.processEvents()
    splitter = window.parameter_scroll.parentWidget()
    handle = splitter.handle(1)
    window.manual_m2_inputs["x"].setText("2.75")

    for workspace in (0, 1, 2):
        start = handle.rect().center()
        end = handle.mapFrom(splitter, QPoint(0, handle.pos().y() + start.y()))
        QTest.mousePress(handle, Qt.LeftButton, pos=start)
        QTest.mouseMove(handle, end)
        QTest.mouseRelease(handle, Qt.LeftButton)
        app.processEvents()
        assert splitter.sizes()[0] == 0

        window.workspace.setCurrentIndex(workspace)
        app.processEvents()
        entry = next((item for item in window.findChildren(QPushButton)
                      if item.text() == "展开参数栏"), None)
        assert entry is not None and entry.isVisible()
        QTest.mouseClick(entry, Qt.LeftButton)
        app.processEvents()
        assert splitter.sizes()[0] >= window.parameter_scroll.minimumWidth()
        assert not entry.isVisible()
        assert window.manual_m2_inputs["x"].text() == "2.75"



def test_all_plot_types_export_white_images_without_switching_tabs(window, app, monkeypatch, tmp_path):
    """逐类检查导出、白底和结果快照，包含未打开过的分析标签。"""
    import numpy as np
    from PIL import Image
    from gaussian_lab.theme import INTENSITY_CMAP
    p = window.result.project
    rows = scan(p, 0, .1, .14, 3)
    window.job = Job("scan", p, (0, .1, .14, 3))
    window.job_done(rows)
    window.tabs.setCurrentIndex(0)
    window.plane_slider.setValue(0)
    window.waist.setValue(1.2)
    errors = []
    monkeypatch.setattr(window, "show_error", errors.append)
    for key in ("spot", "profile", "surface", "energy", "beam", "scan"):
        window.export_target.setCurrentIndex(window.export_target.findData(key))
        path = tmp_path / (key + ".png")
        monkeypatch.setattr(window, "choose_path", lambda *args, selected=path, **kwargs: str(selected))
        window.export_plot()
        assert path.is_file(), (key, errors)
        with Image.open(path) as image:
            rgba = image.convert("RGBA")
            for point in ((0, 0), (image.width-1, 0), (0, image.height-1), (image.width-1, image.height-1)):
                assert rgba.getpixel(point) == (255, 255, 255, 255), key
            pixels = np.array(rgba)
            for edge in (pixels[0], pixels[-1], pixels[:, 0], pixels[:, -1]):
                assert np.all(edge == 255), (key, "文字或图形不应触及图片边界")
        assert window.tabs.currentIndex() == 0
    assert not errors
    np.testing.assert_allclose(INTENSITY_CMAP(0)[:3], [1, 1, 1])
    np.testing.assert_allclose(window.scene.background_color.float_rgb, [232/255, 237/255, 242/255])
    np.testing.assert_allclose(window.profile_plot.figure.get_facecolor(), [1, 1, 1, 1])
    assert not window.profile_plot.figure.axes
    window.workspace.setCurrentIndex(0)
    window.tabs.setCurrentIndex(1)
    intensity = window.result.intensity[0]
    np.testing.assert_allclose(window.profile_plot.ax.lines[0].get_ydata(), intensity[p.grid//2] / intensity.max())
    assert window.result.project.waist == p.waist


@pytest.mark.parametrize("suffix", ["svg", "pdf"])
def test_white_vector_plot_exports(window, monkeypatch, tmp_path, suffix):
    path = tmp_path / ("energy." + suffix)
    window.export_target.setCurrentIndex(window.export_target.findData("energy"))
    monkeypatch.setattr(window, "choose_path", lambda *args, **kwargs: str(path))
    window.export_plot()
    assert path.is_file() and path.stat().st_size > 1000
    if suffix == "svg":
        text = path.read_text(encoding="utf-8")
        assert "#ffffff" in text and "<svg" in text
    else:
        assert path.read_bytes().startswith(b"%PDF")


def test_plot_export_reports_missing_scan_and_cancel_does_not_write(window, monkeypatch, tmp_path):
    errors = []
    monkeypatch.setattr(window, "show_error", errors.append)
    window.export_target.setCurrentIndex(window.export_target.findData("scan"))
    window.export_plot()
    assert errors == ["请先完成参数扫描"]
    window.export_target.setCurrentIndex(window.export_target.findData("profile"))
    monkeypatch.setattr(window, "choose_path", lambda *args, **kwargs: "")
    window.export_plot()
    assert not list(tmp_path.iterdir())


def wait_until(app, predicate, seconds=120):
    deadline = time.monotonic() + seconds
    while not predicate() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.01)
    app.processEvents()
    assert predicate()


@pytest.mark.parametrize("samples, expected_grid", [(17, 512), (65, 256)])
def test_preview_uses_own_ram_budget_and_preserves_scan_tab(window, app, samples, expected_grid):
    window.samples.setValue(samples)
    window.storage_mode.setCurrentIndex(window.storage_mode.findData("ram"))
    window.memory_limit.setValue(32)
    window.grid.setCurrentText("2048")
    window.workspace.setCurrentIndex(2)
    window.bottom.setCurrentIndex(2)
    window.auto_preview.setChecked(True)
    window.request_preview()
    wait_until(app, lambda: window.result.provenance.get("quality") == "preview")
    assert window.result.project.grid == expected_grid and not window.dirty
    assert window.bottom.currentIndex() == 2
    with pytest.raises(ValueError, match="32 MiB"):
        window.read_project()


def test_enabling_preview_keeps_current_full_result(window):
    result = window.full_snapshot()
    revision = window.revision
    window.auto_preview.setChecked(True)
    assert window.full_snapshot() is result
    assert revision == window.revision and not window.preview_timer.isActive()


def test_obsolete_manual_result_clears_running_status(window):
    old = window.read_project()
    window.job = Job("simulate", old, revision=window.revision)
    window.waist.setValue(.6)
    window.progress.setValue(100)
    window.job_done(simulate(old))
    assert "本次结果已丢弃" in window.status.text()
    assert window.progress.value() == 0


def test_small_aperture_has_positive_default_scan_range(window):
    from gaussian_lab.model import Element

    project = window.read_project()
    project.elements = [Element("aperture", .1, 7e-7, "A1")]
    window.fill_project(project)
    assert window.scan_default_range == pytest.approx((.00035, .00105))


def test_comparison_view_closes_previous_axis_editor(window):
    window.pin_baseline()
    window.compare_mode.setCurrentIndex(1)
    window.compare_results()
    window.compare_plot.edit_axes()
    editor = window.compare_plot.axis_editor
    assert editor.isVisible()
    window.compare_view.setCurrentIndex(2)
    assert not editor.isVisible()
    assert window.compare_plot.data_axes()[0].get_ylim() == (0, 101)


@pytest.mark.parametrize("kind", ["spot", "scene2d"])
def test_failed_png_overwrite_preserves_old_image(window, tmp_path, monkeypatch, kind):
    from PIL import ImageFile

    window.display_mode.setCurrentIndex(window.display_mode.findData("2d"))
    target = tmp_path / "previous.png"
    errors = []
    monkeypatch.setattr(window, "choose_path", lambda *_: str(target))
    monkeypatch.setattr(window, "show_error", errors.append)
    save = window.screenshot if kind == "scene2d" else lambda: window.export_named("spot")
    save()
    previous = target.read_bytes()
    assert previous.startswith(b"\x89PNG")

    def fail(*_args, **_kwargs):
        raise OSError("模拟磁盘空间不足")

    monkeypatch.setattr(ImageFile, "_save", fail)
    save()
    assert errors and "模拟磁盘空间不足" in errors[0]
    assert target.read_bytes() == previous
    assert list(tmp_path.iterdir()) == [target]


def test_open_during_preview_uses_file_dialog(window, monkeypatch):
    job = Job("preview", window.read_project())
    monkeypatch.setattr(job, "isRunning", lambda: True)
    calls = []
    monkeypatch.setattr(window, "choose_path", lambda *args: calls.append(args) or "")
    window.job = job
    window.open_file()
    assert calls[0][0] == "打开光学项目"


def test_weak_spot_and_sampled_surface_use_full_plane_peak(window, monkeypatch):
    from mpl_toolkits.mplot3d.axes3d import Axes3D
    from gaussian_lab.model import Element, Mode

    project = window.read_project()
    project.grid = 512
    project.modes = [Mode("LG", 0, 5)]
    project.elements = [Element("lens", .1, .12, clear_diameter=.0006)]
    result = simulate(project)
    plane = int(np.abs(result.z - .35).argmin())
    image = result.intensity[plane]
    image *= 1e-32
    window.spot_plot.spot(result, plane)
    assert window.spot_plot.ax.images[0].get_array().max() == pytest.approx(1)
    window.spot_plot.spot(result, plane, log=True)
    assert window.spot_plot.ax.images[0].get_array().max() == pytest.approx(0)

    original = Axes3D.plot_surface
    peaks = []

    def capture(axes, xx, yy, heights, *args, **kwargs):
        peaks.append(float(heights.max()))
        return original(axes, xx, yy, heights, *args, **kwargs)

    monkeypatch.setattr(Axes3D, "plot_surface", capture)
    window.surface_plot.intensity_surface(result, plane)
    assert peaks[0] == pytest.approx(1.)
    # 将更强的峰值放在视野之外，图上所示部分须继续使用全平面标尺。
    image[0, 0] = 2 * image.max()
    window.surface_plot.intensity_surface(result, plane, scale=(.95, float(image.max())))
    assert peaks[1] == pytest.approx(.5)


def test_auto_preview_coalesces_edits_and_reuses_identical_result(window, app, monkeypatch):
    errors = []
    monkeypatch.setattr(window, "show_error", errors.append)
    window.auto_preview.setChecked(True)
    for value in (.6, .7):
        window.waist.setValue(value)
    window.waist.lineEdit().setFocus()
    window.waist.lineEdit().selectAll()
    QTest.keyClicks(window.waist.lineEdit(), "0.8")
    revision = window.revision
    wait_until(app, lambda: window.result.project.waist == .0008 and not window.job.isRunning())
    assert window.job.revision == revision and window.job.kind == "preview"
    assert "快速预览" in window.result_state.text()
    assert window.result.provenance["quality"] == "preview"
    window.compute()
    wait_until(app, lambda: window.job.kind == "simulate" and not window.job.isRunning())
    assert "完整计算" in window.result_state.text()
    window.compute()
    wait_until(app, lambda: not window.job.isRunning())
    assert window.job.cache_hit and "复用缓存" in window.result_state.text()
    assert not errors


def test_late_preview_cannot_overwrite_newer_inputs(window):
    previous = window.result
    old = window.read_project()
    revision = window.revision
    window.waist.setValue(.9)
    window.job = Job("preview", old, revision=revision)
    window.job_done(simulate(old))
    assert window.result is previous
    assert window.dirty


def test_running_preview_is_cancelled_and_only_latest_inputs_are_presented(window, app, monkeypatch):
    from gaussian_lab import jobs
    import threading
    entered = threading.Event()
    release = threading.Event()
    original = jobs.simulate
    def delayed(p, cancel, progress, backend):
        if not entered.is_set():
            entered.set()
            release.wait(5)
        return original(p, cancel, progress, backend=backend)
    monkeypatch.setattr(jobs, "simulate", delayed)
    window.auto_preview.setChecked(True)
    window.request_preview()
    try:
        wait_until(app, entered.is_set)
        old = window.job
        window.waist.setValue(.85)
        assert old.cancel.is_set()
    finally:
        release.set()
    wait_until(app, lambda: window.result.project.waist == .00085 and not window.job.isRunning())
    assert window.job is not old and window.job.revision == window.revision


def test_invalid_auto_input_waits_without_dialog_and_can_be_disabled(window, app, monkeypatch):
    errors = []
    monkeypatch.setattr(window, "show_error", errors.append)
    window.auto_preview.setChecked(True)
    window.table.item(0, 2).setText("")
    window.request_preview()
    assert "等待有效参数" in window.status.text()
    assert not errors
    window.auto_preview.setChecked(False)
    assert not window.preview_timer.isActive() and not window.pending_preview


def test_observer_reuses_beam_axes_and_unchanged_scene_plane(window):
    axes = window.beam_plot.ax
    window.plane_slider.setValue(0)
    assert window.beam_plot.ax is axes
    actor = window.scene.screen_actor
    window.draw_plane()
    assert window.scene.screen_actor is actor


def test_source_edits_reuse_scene_geometry_and_preserve_camera(window):
    camera = np.array(list(window.scene.camera_position), dtype=float)
    p = window.result.project.clone()
    p.waist *= 1.2
    p.focus_refinement = 0
    first = simulate(p)
    window.scene.set_result(first)
    actor = window.scene.actors["energy_envelope"]
    old_points = window.scene.envelope_meshes[0][0].points.copy()
    p.waist *= 1.2
    window.scene.set_result(simulate(p))
    assert window.scene.actors["energy_envelope"] is actor
    assert not np.array_equal(old_points, window.scene.envelope_meshes[0][0].points)
    np.testing.assert_allclose(list(window.scene.camera_position), camera)


def test_preview_vector_export_carries_quality_label(window, app, monkeypatch, tmp_path):
    window.auto_preview.setChecked(True)
    window.request_preview()
    wait_until(app, lambda: window.result.provenance.get("quality") == "preview" and not window.job.isRunning())
    target = tmp_path / "preview.svg"
    def choose_while_new_result_arrives(*args, **kwargs):
        p = window.read_project()
        p.grid = 256
        window.job = Job("simulate", p)
        window.job_done(simulate(p))
        return str(target)
    monkeypatch.setattr(window, "choose_path", choose_while_new_result_arrives)
    window.export_target.setCurrentIndex(window.export_target.findData("profile"))
    window.export_plot()
    exported = target.read_text(encoding="utf-8")
    assert "快速预览" in exported and "N=128" in exported
    assert window.result.project.grid == 256


def test_comparison_pins_full_result_and_exports_joint_scale(window, app, monkeypatch, tmp_path):
    from PySide6.QtWidgets import QInputDialog
    def choose(_parent, _title, message, options, *_):
        assert "缺少共同截面" in message
        assert "偏差" in options[0]
        return options[0], True
    monkeypatch.setattr(QInputDialog, "getItem", choose)
    window.pin_baseline()
    a = window.result
    window.table.item(0, 5).setText("0.8")
    assert window.read_project().elements[0].clear_diameter == pytest.approx(.0008)
    p = window.read_project()
    window.job = Job("scan", p, (0, .1, .14, 3))
    window.job_done(scan(p, 0, .1, .14, 3))
    assert window.dirty
    window.compare_results()
    deadline = time.monotonic() + 10
    while not window.run_button.isEnabled() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.01)
    assert window.run_button.isEnabled()
    assert window.baseline is a and window.result is not a
    first, i, second, j, _ = window.comparison
    assert first.z[i] == pytest.approx(second.z[j], abs=1e-12)
    assert second.transmission[j] < first.transmission[i]
    spot_a, spot_b = window.compare_plot.figure.axes[:2]
    assert spot_a.images[0].get_clim() == spot_b.images[0].get_clim()
    window.compare_mode.setCurrentIndex(1)
    window.compare_results()
    assert window.comparison[1:4:2] == (a.focus_index, second.focus_index)
    assert not window.main_views.isVisible()
    window.compare_view.setCurrentIndex(1)
    assert len(window.compare_plot.figure.axes[0].lines) == 2
    window.compare_plot.set_axis_ranges(0, {"x":(-.12,.12)})
    path = tmp_path / "comparison.png"
    monkeypatch.setattr(window, "choose_path", lambda *args: str(path))
    window.export_target.setCurrentIndex(window.export_target.findData("compare"))
    window.export_plot()
    assert path.stat().st_size > 5000
    window.clear_baseline()
    assert window.baseline is None and window.comparison is None


def test_import_precision_and_rejected_range_preserve_inputs(window):
    p = window.read_project()
    p.wavelength, p.waist, p.length = 632.815e-9, .452345e-3, .4000234
    window.fill_project(p)
    loaded = window.read_project()
    assert (loaded.wavelength, loaded.waist, loaded.length) == (p.wavelength, p.waist, p.length)
    invalid = p.clone()
    invalid.wavelength = 99e-9
    with pytest.raises(ValueError, match="波长为 99 nm"):
        window.fill_project(invalid)
    assert window.read_project() == loaded
    window.waist.setValue(.75)
    assert window.read_project().waist == pytest.approx(.75e-3)


def test_longitudinal_uses_computed_slices_and_links_observer(window, monkeypatch, tmp_path):
    from types import SimpleNamespace
    r = window.result
    window.show_longitudinal()
    ax = window.longitudinal_plot.ax
    cross_section = r.intensity[:, r.project.grid // 2, :]
    expected = 10 * np.log10(np.maximum(cross_section / cross_section.max(), 1e-5))
    np.testing.assert_allclose(np.asarray(ax.collections[0].get_array()).reshape(expected.T.shape), expected.T)
    window.locate_longitudinal_plane(SimpleNamespace(inaxes=ax, xdata=r.z[3]*1e3))
    assert window.plane_slider.value() == 3
    window.longitudinal_plot.set_axis_ranges(0, {"x":(0,300), "y":(-1,1)})
    path = tmp_path / "longitudinal.svg"
    monkeypatch.setattr(window, "choose_path", lambda *args: str(path))
    window.export_target.setCurrentIndex(window.export_target.findData("longitudinal"))
    window.export_plot()
    assert path.stat().st_size > 5000



def test_longitudinal_can_export_and_restore_across_compute_only_mode(window, monkeypatch, tmp_path):
    window.display_mode.setCurrentIndex(window.display_mode.findData("2d"))
    result = window.result
    window.show_longitudinal()
    window.longitudinal_plot.set_axis_ranges(0, {"x": (0, 300)})
    target = tmp_path / "longitudinal.svg"
    monkeypatch.setattr(window, "choose_path", lambda *_: str(target))
    window.display_mode.setCurrentIndex(window.display_mode.findData("none"))
    assert not window.longitudinal_plot.figure.axes
    window.export_named("longitudinal")
    assert "<svg" in target.read_text(encoding="utf-8")
    assert window.longitudinal_result is result
    window.display_mode.setCurrentIndex(window.display_mode.findData("2d"))
    assert window.longitudinal_plot.ax.get_xlim() == (0, 300)
    assert window.longitudinal_plot.figure.axes


def test_mode_controls_sampling_roundtrip_and_worker(window, app, tmp_path):
    """从模式控件经真实后台线程到结果和项目文件验证完整链路。"""
    from gaussian_lab.model import Mode
    window.mode_preset.setCurrentIndex(window.mode_preset.findData("TEM01+TEM10"))
    window.apply_mode_preset()
    assert window.read_project().modes == [Mode("HG", 0, 1), Mode("HG", 1, 0)]
    window.mode_table.item(1, 4).setText("90")
    window.compute()
    wait_until(app, lambda: window.job is not None and not window.job.isRunning() and not window.dirty)
    assert window.result.project.modes[1].phase_deg == 90
    assert any("高阶/相干" in w for w in window.result.warnings)
    assert "256×256" in window.sampling_info.text()
    p = window.read_project()
    path = tmp_path / "coherent.json"
    from gaussian_lab.model import save_project
    save_project(p, path)
    window.fill_project(load_project(path))
    assert window.read_project() == p
    window.samples.setValue(641)
    window.grid.setCurrentText("2048")
    assert window.grid.currentText() == "2048"
    window.storage_mode.setCurrentIndex(window.storage_mode.findData("ram"))
    with pytest.raises(ValueError, match="384 MiB"):
        window.read_project()
    window.samples.setValue(17)
    assert window.read_project().grid == 2048
    assert "Δx=" in window.sampling_info.text()



def test_memory_options_prediction_and_saved_project(window, app, tmp_path, monkeypatch):
    """超限配置仍显示预测，调整上限后可保存；元件编辑与系统低内存提示同步。"""
    from gaussian_lab.model import save_project
    import gaussian_lab.gui as gui
    window.grid.setCurrentText("2048")
    window.samples.setValue(65)
    window.storage_mode.setCurrentIndex(window.storage_mode.findData("ram"))
    assert "1.03 GiB" in window.memory_info.text()
    assert "结果超出上限" in window.memory_info.text()
    with pytest.raises(ValueError, match="384 MiB"):
        window.read_project()
    window.memory_limit.setValue(1536)
    p = window.read_project()
    assert p.memory_limit_mib == 1536
    assert "结果超出上限" not in window.memory_info.text()
    assert "CUDA 显存工作区" in window.memory_info.text()
    path = tmp_path / "memory-options.json"
    save_project(p, path)
    window.memory_limit.setValue(384)
    window.fill_project(load_project(path))
    assert window.memory_limit.value() == 1536
    assert window.read_project() == p
    monkeypatch.setattr(gui, "system_memory", lambda: {"total_bytes": 1024**3, "available_bytes": 1, "process_bytes": 1024**2})
    window.update_sampling_info()
    assert "超过当前可用 RAM" in window.memory_info.text()
    assert window.memory_timer.isActive()
    window.grid.setCurrentText("128")
    window.samples.setValue(17)
    window.table.item(0, 1).setText("111")
    assert "结果数据：1.2 MiB" in window.memory_info.text()
    window.compute()
    wait_until(app, lambda: window.job is not None and not window.job.isRunning() and not window.dirty)
    assert window.result.project.memory_limit_mib == 1536
    assert window.result.provenance["memory_estimate"]["result_bytes"] == window.result.intensity.base.nbytes
    assert window.memory_timer.isActive()



def test_display_modes_release_3d_and_keep_calculation(window, app, monkeypatch):
    """显示切换不重新求解；仅计算无新图形，二维无需三维场景。"""
    original = window.result
    revision = window.revision
    window.display_mode.setCurrentIndex(window.display_mode.findData("2d"))
    app.processEvents()
    assert window.scene is None
    assert window.result is original and window.revision == revision
    assert window.schematic_plot.ax is not None
    assert "二维光路" in window.schematic_plot.ax.get_title()
    window.display_mode.setCurrentIndex(window.display_mode.findData("none"))
    assert window.scene is None and not window.tabs.isVisible()
    assert not window.bottom.isVisible()
    window.workspace.setCurrentIndex(1)
    assert not window.bottom.isVisible()
    window.show_longitudinal()
    assert window.longitudinal_result is None
    window.workspace.setCurrentIndex(2)
    assert window.bottom.isVisible() and window.bottom.currentWidget() is window.scan_table
    assert all(not window.bottom.isTabVisible(index) for index in (0, 1, 3, 4))
    window.workspace.setCurrentIndex(0)
    assert all(not p.figure.axes for p in (window.spot_plot, window.beam_plot, window.schematic_plot))
    window.compute()
    wait_until(app, lambda: not window.job.isRunning() and not window.dirty)
    assert window.result.r86.min() > 0
    assert not window.spot_plot.figure.axes
    window.display_mode.setCurrentIndex(window.display_mode.findData("2d"))
    assert window.scene is None and window.spot_plot.ax.images
    window.pin_baseline()
    assert window.baseline is not None
    window.release_memory_cache()
    assert window.baseline is None and not window.result_cache.entries
    window.display_mode.setCurrentIndex(window.display_mode.findData("3d"))
    assert window.scene is not None and window.scene.screen_actor is not None


def test_focal_image_pixel_centers_zoom_and_raw_intensity(window, app):
    """焦点原始像素与物理光轴对齐，显示值不靠插值伪造亚像素结构。"""
    from gaussian_lab.model import Project, Element
    from gaussian_lab.optics import analytic
    p = Project(grid=512, samples=17, window=.003, length=.18, elements=[Element("lens", .1, .04)])
    r = simulate(p)
    k = r.focus_index
    window.spot_plot.spot(r, k, smooth=False)
    plot = window.spot_plot.ax.images[0]
    extent = plot.get_extent()
    dx = p.window / p.grid * 1e3
    midpoint = extent[0] + (p.grid//2 + .5)*dx
    assert midpoint == pytest.approx(0, abs=1e-12)
    np.testing.assert_allclose(plot.get_array(), r.intensity[k]/r.intensity[k].max())
    assert plot.get_interpolation() == "nearest"
    assert window.spot_plot.ax.get_xlim()[1] < .15
    assert any("像素" in t.get_text() for t in window.spot_plot.ax.texts)
    width = analytic(p, [r.z[k]])[0]
    expected = np.exp(-2 * (r.x / width)**2)
    np.testing.assert_allclose(r.intensity[k, p.grid//2]/r.intensity[k].max(), expected, atol=.02)


def test_requested_presets_smoothing_and_automatic_disk_worker(window, app, tmp_path):
    """新预设可应用保存；平滑不改数据/触发求解，超预算可完成真实后台计算。"""
    from gaussian_lab.model import MODE_PRESET_KEYS, mode_preset, save_project
    for key in MODE_PRESET_KEYS:
        window.mode_preset.setCurrentIndex(window.mode_preset.findData(key))
        window.apply_mode_preset()
        assert window.read_project().modes == mode_preset(key)
    window.fill_project(window.result.project)
    assert window.mode_preset.currentData() == "TEM00"
    original, revision = window.result, window.revision
    window.spot_render.setChecked(False)
    window.spot_render.setChecked(True)
    assert window.result is original and window.revision == revision
    assert window.spot_plot.ax.images[0].get_interpolation() == "bilinear"
    k = window.plane_slider.value()
    np.testing.assert_array_equal(window.spot_plot.ax.images[0].get_array(), original.intensity[k]/original.intensity[k].max())
    window.grid.setCurrentText("4096")
    window.samples.setValue(2049)
    assert window.read_project().selected_storage() == "disk"
    assert "磁盘缓存" in window.memory_info.text()
    assert "结果超出上限" not in window.memory_info.text()
    window.grid.setCurrentText("128")
    window.samples.setValue(641)
    window.memory_limit.setValue(32)
    window.display_mode.setCurrentIndex(window.display_mode.findData("2d"))
    window.compute()
    wait_until(app, lambda: not window.job.isRunning() and not window.dirty)
    assert window.result.provenance["memory_estimate"]["storage_mode"] == "disk"
    assert window.result.intensity.shape[1:] == (128,128)
    path = tmp_path/"automatic-disk.json"
    save_project(window.read_project(), path)
    window.fill_project(load_project(path))
    assert window.storage_mode.currentData() == "auto"


def test_every_chart_axis_ranges_redraw_restore_and_editor(window, app):
    """各图独立范围覆盖重绘、双轴、多子图和三维，并验证真实编辑窗口。"""
    r = window.result
    rows = scan(r.project, 0, .1, .14, 3)
    charts = [(window.spot_plot, lambda: window.spot_plot.spot(r, 0)),
              (window.profile_plot, lambda: window.profile_plot.profile(r, 0)),
              (window.surface_plot, lambda: window.surface_plot.intensity_surface(r, 0)),
              (window.energy_plot, lambda: window.energy_plot.energy(r, 0)),
              (window.beam_plot, lambda: window.beam_plot.beam(r, 0)),
              (window.scan_plot, lambda: window.scan_plot.scanning(rows, "lens")),
              (window.compare_plot, lambda: window.compare_plot.compare(r, 0, r, 1, "共用观察面")),
              (window.longitudinal_plot, lambda: window.longitudinal_plot.longitudinal(r)),
              (window.schematic_plot, lambda: window.schematic_plot.schematic(r, 0))]
    for plot, render in charts:
        render()
        axes = plot.data_axes()
        assert all(ax.get_label() != "<colorbar>" for ax in axes)
        defaults = [(ax.get_xlim(), ax.get_ylim()) for ax in axes]
        ranges = {"x": (-.02,.02), "y": (-.01,.01)}
        if axes[0].name == "3d":
            ranges["z"] = (0,.8)
        plot.set_axis_ranges(0, ranges)
        render()
        np.testing.assert_allclose(plot.data_axes()[0].get_xlim(), ranges["x"])
        np.testing.assert_allclose(plot.data_axes()[0].get_ylim(), ranges["y"])
        if axes[0].name == "3d":
            np.testing.assert_allclose(plot.ax.get_zlim(), (0,.8))
        if plot is window.scan_plot:
            np.testing.assert_allclose(plot.data_axes()[1].get_xlim(), ranges["x"])
            assert plot.data_axes()[1].get_ylim() == defaults[1][1]
        if plot is window.compare_plot:
            assert len(plot.data_axes()) == 2
            np.testing.assert_allclose(plot.data_axes()[1].get_xlim(), ranges["x"])
        plot.axis_limits.clear()
        plot.draw_idle()
        for ax, (x,y) in zip(plot.data_axes(), defaults):
            np.testing.assert_allclose(ax.get_xlim(), x)
            np.testing.assert_allclose(ax.get_ylim(), y)
    plot = window.scan_plot
    plot.edit_axes()
    app.processEvents()
    editor = plot.axis_editor
    assert editor.selector.count() == 2
    editor.selector.setCurrentIndex(1)
    auto, low, high, *_ = editor.fields["y"]
    auto.setChecked(False)
    low.setText("nan")
    high.setText("2")
    editor.apply_button.click()
    assert "无法应用" in editor.error.text()
    assert not any(plot.axis_limits.values())
    low.setText("1e-3")
    editor.apply_button.click()
    np.testing.assert_allclose(plot.data_axes()[1].get_ylim(), (.001,2))
    editor.reset_button.click()
    assert not plot.axis_limits
    editor.close()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    plot.edit_axes()
    assert plot.axis_editor is not None
    plot.axis_editor.close()


def test_smoothing_checkbox_and_export_axes_snapshot(window, app, tmp_path, monkeypatch):
    """开关不重算；文件对话期间变化不影响已固定的插值和坐标范围。"""
    from matplotlib.figure import Figure
    r, revision = window.result, window.revision
    window.spot_render.click()
    assert not window.spot_render.isChecked()
    assert window.spot_plot.ax.images[0].get_interpolation() == "nearest"
    window.spot_render.click()
    assert window.result is r and window.revision == revision
    window.spot_plot.set_axis_ranges(0, {"x":(-.1,.1),"y":(-.15,.15)})
    window.export_target.setCurrentIndex(window.export_target.findData("spot"))
    path = tmp_path/"axes.png"
    def choose(*_):
        window.spot_plot.set_axis_ranges(0, {"x":(-.2,.2)})
        window.spot_render.setChecked(False)
        return str(path)
    monkeypatch.setattr(window, "choose_path", choose)
    saved = []
    original = Figure.savefig
    def save(figure, *args, **kwargs):
        saved.append((figure.axes[0].get_xlim(),figure.axes[0].get_ylim(),figure.axes[0].images[0].get_interpolation()))
        return original(figure,*args,**kwargs)
    monkeypatch.setattr(Figure, "savefig", save)
    window.export_plot()
    assert path.stat().st_size > 5000
    assert saved == [((-.1,.1),(-.15,.15),"bilinear")]


def test_all_input_modes_have_matching_true_3d_screens_and_shapes(window, app):
    """逐一核验全部模式的三维原始点值、光轴、模式标识与二维同面映射。"""
    from gaussian_lab.model import MODE_PRESET_KEYS, mode_preset, input_mode_label
    for key in MODE_PRESET_KEYS:
        p = window.result.project.clone()
        p.modes = mode_preset(key)
        if key == "LG03":
            p.storage_mode = "disk"
        window.fill_project(p)
        window.job = Job("simulate",window.read_project())
        window.job_done(simulate(window.job.project))
        r, scene = window.result, window.scene
        assert scene.result is r
        assert scene.mode_volume.n_points <= 54*65*65
        assert scene.mode_surface.n_points > 0
        assert "mode_intensity" in scene.actors
        assert len(scene.envelope_meshes) == 1
        for index in (0,r.focus_index,len(r.z)-1):
            window.plane_slider.setValue(index)
            window.draw_plane()
            indices = scene.screen_indices
            raw = r.intensity[index]/r.intensity[index].max()
            expected = raw[np.ix_(indices,indices)]
            np.testing.assert_array_equal(scene.screen_mesh["Intensity"].reshape(expected.shape,order="F"),expected)
            np.testing.assert_allclose(scene.screen_mesh.points[:,0],r.z[index]*1e3)
            a,b = np.meshgrid(r.x[indices]*1e3*25,r.x[indices]*1e3*25,indexing="xy")
            np.testing.assert_allclose(scene.screen_mesh.points[:,1],a.ravel(order="F"))
            np.testing.assert_allclose(scene.screen_mesh.points[:,2],b.ravel(order="F"))
            np.testing.assert_array_equal(window.spot_plot.ax.images[0].get_array()[np.ix_(indices,indices)],expected)
            assert input_mode_label(r.project) in window.spot_plot.ax.get_title()
            assert input_mode_label(r.project) in scene.actors["mode_label"].GetText(0)
            assert bool(scene.input_actor.GetVisibility()) == (index != 0)
        shape = (len(scene.mode_plane_indices),65,65)
        volume = np.asarray(scene.mode_volume["Intensity"]).reshape(shape,order="F")
        if key.startswith("LG") or "+" in key or any(int(order)%2 for order in key[-2:]):
            assert volume[0,32,32] == pytest.approx(0,abs=1e-12)
    # 相干叠加的第二项相位改变，三维形状也必须随原始场更新。
    old = volume[0].copy()
    p = window.result.project.clone()
    p.modes[1].phase_deg = 90
    window.fill_project(p)
    window.job = Job("simulate",window.read_project())
    window.job_done(simulate(window.job.project))
    scene = window.scene
    new = np.asarray(scene.mode_volume["Intensity"]).reshape((len(scene.mode_plane_indices),65,65),order="F")[0]
    assert not np.allclose(old,new)
    np.testing.assert_allclose(new,new.T,atol=1e-6)
    window.log_scale.setChecked(True)
    window.spot_render.setChecked(False)
    window.draw_plane()
    assert scene.screen_options == (True,False)
    data = window.spot_plot.ax.images[0].get_array()
    indices = scene.screen_indices
    np.testing.assert_array_equal(scene.screen_mesh["Intensity"].reshape((len(indices),len(indices)),order="F"),data[np.ix_(indices,indices)])

    window.plane_slider.setValue(0)
    for locked in (True, False):
        window.lock_scale.setChecked(locked)
        window.draw_plane()
        assert (scene.screen_scale is not None) == locked
        indices = scene.screen_indices
        sampled = scene.screen_mesh["Intensity"].reshape((len(indices), len(indices)), order="F")
        expected = window.spot_plot.ax.images[0].get_array()[np.ix_(indices, indices)]
        np.testing.assert_array_equal(sampled, expected)


def test_job_pins_fft_cache_until_main_thread_release(window, monkeypatch):
    """成功、取消和异常均持有线程缓存；拒绝后台清理，并覆盖主线程释放。"""
    import sys
    import threading
    from types import SimpleNamespace
    from gaussian_lab import jobs
    class Device:
        def __init__(self, device):
            assert device == 0
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
    cleared = []
    cache = SimpleNamespace(clear=lambda: cleared.append(threading.get_ident()))
    fake = SimpleNamespace(cuda=SimpleNamespace(runtime=SimpleNamespace(getDevice=lambda: 0),Device=Device),
                           fft=SimpleNamespace(config=SimpleNamespace(get_plan_cache=lambda: cache)))
    monkeypatch.setitem(sys.modules,"cupy",fake)
    for error in (None,jobs.Cancelled(),MemoryError(),ValueError("测试异常")):
        def compute(*args, **kwargs):
            if error is not None:
                raise error
            return window.result
        monkeypatch.setattr(jobs,"simulate",compute)
        job = Job("simulate",window.result.project,backend="cuda")
        job.run()
        assert job.cuda_fft_cache is cache
        errors = []
        def wrong_thread():
            try:
                job.release_cuda_cache()
            except RuntimeError as exc:
                errors.append(str(exc))
        thread = threading.Thread(target=wrong_thread)
        thread.start()
        thread.join()
        assert errors and job.cuda_fft_cache is cache
        job.release_cuda_cache()
        assert job.cuda_fft_cache is None
    assert cleared == [threading.get_ident()]*4


def test_all_curve_hover_points_dual_axis_and_image_pixels(window, app):
    """发送真实 Matplotlib 鼠标事件，核验各曲线和双纵轴的点值与单位。"""
    from matplotlib.backend_bases import MouseEvent
    p, r = window.result.project, window.result
    rows = scan(p, 0, .1, .14, 3)
    charts = [(window.beam_plot, lambda: window.beam_plot.beam(r, 0)),
              (window.profile_plot, lambda: window.profile_plot.profile(r, 0)),
              (window.energy_plot, lambda: window.energy_plot.energy(r, 0)),
              (window.scan_plot, lambda: window.scan_plot.scanning(rows, "lens")),
              (window.compare_plot, lambda: window.compare_plot.compare(r, 0, r, 1, "对比", view=1)),
              (window.schematic_plot, lambda: window.schematic_plot.schematic(r, 0))]
    for canvas, draw in charts:
        draw()
        canvas.draw()
        seen = 0
        for ax in canvas.figure.axes:
            if ax.name == "3d": continue
            for line in ax.lines:
                if line.get_transform() is not ax.transData: continue
                values = line.get_xydata()
                xy = ax.transData.transform(values)
                candidates = [i for i, (x,y) in enumerate(xy) if np.isfinite([x,y]).all() and ax.bbox.contains(x,y)]
                if not candidates: continue
                i = candidates[len(candidates)//2]
                x,y = xy[i]
                event = MouseEvent("motion_notify_event", canvas, x, y)
                canvas.callbacks.process("motion_notify_event", event)
                assert canvas.hover_data is not None
                assert canvas.hover_data["xlabel"]
                assert abs(canvas.hover_data["x"] - values[i,0]) <= max(abs(values[i,0])*.01, .01)
                seen += 1
        assert seen > 0
        canvas.callbacks.process("figure_leave_event", MouseEvent("figure_leave_event", canvas, -1, -1))
        assert canvas.hover_data is None
    window.spot_plot.spot(r, 0)
    window.spot_plot.draw()
    x,y = window.spot_plot.ax.transData.transform((0,0))
    window.spot_plot.callbacks.process("motion_notify_event", MouseEvent("motion_notify_event", window.spot_plot, x,y))
    assert window.spot_plot.hover_data["label"] == "像素强度"


def test_locating_focus_from_preview_requests_full_calculation(window, app):
    window.result.provenance["quality"] = "preview"
    window.locate_focus()
    wait_until(app, lambda: window.job is not None and not window.job.isRunning() and not window.dirty)
    assert window.result.provenance["quality"] == "full"
    assert window.plane_slider.value() == window.result.focus_index


def test_locating_focus_recomputes_after_lens_edit(window, app):
    window.auto_preview.setChecked(False)
    previous = window.result
    window.table.item(0, 2).setText("180")
    window.locate_focus()
    wait_until(app, lambda: not window.job.isRunning() and window.result is not previous)
    assert window.result.project.elements[0].value == pytest.approx(.18)
    assert window.plane_slider.value() == window.result.focus_index
    assert window.result.z[window.result.focus_index] - previous.z[previous.focus_index] > .03


def test_display_mode_restores_scan_from_snapshot(window, app):
    p = window.read_project()
    options = (0, .1, .14, 3)
    window.job = Job("scan", p, options)
    rows = scan(p, *options)
    window.job_done(rows)
    window.display_mode.setCurrentIndex(window.display_mode.findData("none"))
    assert not window.scan_plot.figure.axes
    assert window.scan_table.rowCount() == 3
    window.display_mode.setCurrentIndex(window.display_mode.findData("2d"))
    window.bottom.setCurrentIndex(1)
    app.processEvents()
    assert window.scan_rows is rows and window.scan_plot.isVisible()
    np.testing.assert_allclose(window.scan_plot.ax.lines[0].get_xdata(), [100, 120, 140])


def test_rename_updates_scan_label_without_resetting_settings(window):
    window.add_element("aperture")
    window.scan_target.setCurrentIndex(1)
    window.scan_low.setValue(.25)
    window.scan_high.setValue(.85)
    window.table.item(1, 3).setText("后级光阑")
    assert window.scan_target.currentData() == 1
    assert "后级光阑" in window.scan_target.currentText()
    assert window.scan_low.value() == .25 and window.scan_high.value() == .85


def test_element_add_and_unrelated_removal_preserve_scan_setup(window):
    window.fill_project(preset("双透镜扩束"))
    window.scan_target.setCurrentIndex(1)
    window.scan_low.setValue(75)
    window.scan_high.setValue(135)
    window.scan_count.setValue(7)
    window.table.item(1, 2).setText("130")
    window.add_element("aperture")
    assert window.scan_target.currentData() == 1 and "L2" in window.scan_target.currentText()
    window.table.selectRow(0)
    window.remove_element()
    assert window.scan_target.currentData() == 0 and "L2" in window.scan_target.currentText()
    assert (window.scan_low.value(), window.scan_high.value(), window.scan_count.value()) == (75, 135, 7)


def test_element_controls_stop_at_project_limit(window):
    while window.table.rowCount() < MAX_ELEMENTS:
        window.add_element("lens")
    window.add_element("aperture")
    assert window.table.rowCount() == window.scan_target.count() == MAX_ELEMENTS
    assert f"最多支持 {MAX_ELEMENTS} 个元件" in window.status.text()
    assert len(window.read_project().elements) == MAX_ELEMENTS

    window.table.selectRow(MAX_ELEMENTS - 1)
    window.remove_element()
    window.add_element("aperture")
    assert window.table.rowCount() == window.scan_target.count() == MAX_ELEMENTS
    assert window.read_project().elements[-1].kind == "aperture"


def test_scan_target_skips_disabled_elements_and_retains_project_index(window, app):
    window.fill_project(preset("双透镜扩束"))
    window.table.item(0, 4).setCheckState(Qt.Unchecked)
    assert window.scan_target.count() == 1
    assert window.scan_target.currentData() == 1
    value_mm = window.read_project().elements[1].value * 1e3
    assert window.scan_default_range == pytest.approx(tuple(sorted((value_mm * .5, value_mm * 1.5))))
    window.scan_count.setValue(3)
    window.start_scan()
    wait_until(app, lambda: len(window.scan_rows) == 3)
    assert window.scan_options[0] == 1
    window.table.item(1, 4).setCheckState(Qt.Unchecked)
    assert window.scan_target.count() == 0 and not window.scan_button.isEnabled()
    window.table.item(0, 4).setCheckState(Qt.Checked)
    assert window.scan_target.currentData() == 0 and window.scan_button.isEnabled()


def test_failed_scan_chart_uses_requested_range_and_marks_failed_points(window):
    from gaussian_lab.model import Element, Mode

    project = window.read_project()
    project.modes = [Mode("LG", 0, 1)]
    project.elements = [Element("aperture", 0, 2e-5, "A1")]
    options = (0, 10e-6, 30e-6, 3)
    rows = scan(project, *options)
    assert all(row["status"] == "error" for row in rows)
    window.job = Job("scan", project, options)
    window.job_done(rows)
    axes = window.scan_plot.ax
    assert axes.get_xlim() == pytest.approx((.009, .031))
    np.testing.assert_allclose(axes.collections[0].get_offsets()[:, 0], [.01, .02, .03])
    assert "全部扫描点失败" in axes.texts[0].get_text()


def test_long_focal_length_default_scan_brackets_selected_lens(window, app):
    window.table.item(0, 2).setText("5000")
    window.scan_count.setValue(3)
    assert (window.scan_low.value(), window.scan_high.value()) == (2500, 7500)
    window.start_scan()
    wait_until(app, lambda: len(window.scan_rows) == 3)
    np.testing.assert_allclose([row["value_m"] for row in window.scan_rows], [2.5, 5, 7.5])
    assert all(row["status"] != "error" for row in window.scan_rows)


def test_energy_plot_keeps_r86_visible_beyond_half_window(window):
    p = window.read_project()
    p.elements = []
    p.window, p.waist = .2e-3, 10e-3
    result = simulate(p)
    window.energy_plot.energy(result, 0)
    marker = result.r86[0] * 1e6
    low, high = window.energy_plot.ax.get_xlim()
    assert marker > p.window * 500
    assert low < marker < high



@pytest.mark.parametrize("mode", ["none", "2d"])
def test_cold_start_without_vtk_for_low_memory_modes(mode):
    """独立进程证明低占用启动没有预先导入 VTK，不只是隐藏已创建的窗口。"""
    import subprocess
    import sys
    from pathlib import Path
    code = "from PySide6.QtWidgets import QApplication; from gaussian_lab.gui import MainWindow; import sys; app=QApplication([]); w=MainWindow(auto_compute=False, display_mode=sys.argv[1]); assert w.scene is None; assert not any(n.startswith('vtkmodules') for n in sys.modules); w.close()"
    result = subprocess.run([sys.executable, "-c", code, mode], cwd=Path(__file__).resolve().parents[1],
                            capture_output=True, timeout=40)
    assert result.returncode == 0, result.stderr.decode(errors="replace")



def test_actual_out_of_memory_has_actionable_chinese_message(app, monkeypatch):
    from gaussian_lab import jobs
    from gaussian_lab.model import Project
    def allocation_failure(*args, **kwargs):
        raise MemoryError("fixture allocation failure")
    monkeypatch.setattr(jobs, "simulate", allocation_failure)
    job = Job("simulate", Project(grid=128, samples=17))
    failures = []
    job.failed.connect(failures.append)
    job.run()
    assert len(failures) == 1
    assert "实际可用内存不足" in failures[0]
    assert "保留上一次" in failures[0]


def test_task_workspaces_and_local_export(window, app, monkeypatch):
    """布局切换保持原结果，不重复计算，并让就地导出对应当前页面。"""
    result = window.result
    assert window.bottom.isHidden() and not window.element_panel.isHidden()
    assert window.performance_panel.isHidden() and window.mode_panel.isHidden()
    window.workspace.setCurrentIndex(2)
    app.processEvents()
    assert not window.scan_panel.isHidden() and window.main_views.isHidden()
    assert window.workspace_views.sizes()[0] == 0 and window.observer_bar.isHidden()
    assert window.bottom.currentIndex() == 1
    captured = []
    monkeypatch.setattr(window, "export_plot", lambda: captured.append(window.export_target.currentData()))
    window.export_bottom()
    assert captured == ["scan"]
    window.workspace.setCurrentIndex(1)
    assert window.scene_frame.isHidden() and not window.main_views.isHidden()
    window.bottom.setCurrentIndex(window.compare_tab)
    app.processEvents()
    assert window.workspace_views.sizes()[0] == 0 and not window.observer_bar.isHidden()
    assert window.result is result
    assert window.scene.renderer.lights


def test_mode_family_text_fits_cell_and_popup_at_both_sidebar_widths(window, app):
    """窄栏和宽栏都完整显示当前横模类型，弹出列表可直接辨认并点选两种模式。"""
    from PySide6.QtWidgets import QStyle, QStyleOptionComboBox

    window.mode_panel.show()
    combo = window.mode_table.cellWidget(0, 0)
    for width, family in ((330, "LG"), (420, "HG")):
        window.parameter_scroll.setFixedWidth(width)
        app.processEvents()
        window.parameter_scroll.ensureWidgetVisible(combo)
        app.processEvents()
        option = QStyleOptionComboBox()
        combo.initStyleOption(option)
        field = combo.style().subControlRect(
            QStyle.CC_ComboBox, option, QStyle.SC_ComboBoxEditField, combo)
        assert field.width() >= combo.fontMetrics().horizontalAdvance("HG") + 4
        assert field.height() >= combo.fontMetrics().height()
        combo.showPopup()
        view = combo.view()
        try:
            assert QTest.qWaitForWindowExposed(view.window(), 3000)
            assert view.viewport().width() >= view.sizeHintForColumn(0) + 2 * view.spacing()
            index = combo.model().index(combo.findText(family), 0)
            QTest.mouseClick(view.viewport(), Qt.LeftButton, pos=view.visualRect(index).center())
            assert combo.currentText() == family
        finally:
            combo.hidePopup()


def test_all_choice_controls_share_style_and_keep_selection(window, app):
    """主界面、表格和坐标轴弹窗的选择框统一，实际键盘和弹出菜单仍可选值。"""
    from gaussian_lab.controls import RefinedComboBox
    from PySide6.QtWidgets import QComboBox
    controls = window.findChildren(QComboBox)
    assert len(controls) >= 10
    assert all(isinstance(control, RefinedComboBox) for control in controls)
    window.raise_()
    window.activateWindow()
    assert QTest.qWaitForWindowActive(window, 3000)
    original = window.presets.currentIndex()
    QTest.keyClick(window.presets, Qt.Key_Down)
    assert window.presets.currentIndex() == original + 1
    window.presets.showPopup()
    assert QTest.qWaitForWindowExposed(window.presets.view().window(), 3000)
    app.processEvents()
    assert window.presets.view().isVisible()
    QTest.keyClick(window.presets.view(), Qt.Key_Down)
    QTest.keyClick(window.presets.view(), Qt.Key_Return)
    app.processEvents()
    assert window.presets.currentIndex() == original + 2
    from gaussian_lab.axis_editor import AxisEditor
    editor = AxisEditor(window.spot_plot)
    try:
        assert isinstance(editor.selector, RefinedComboBox)
    finally:
        editor.close()
        editor.deleteLater()


def test_memory_details_never_clip_when_panel_width_or_text_changes(window, app):
    """展开后的内存说明随宽度和警告换行增高，不截首尾，也不盖住后续按钮。"""
    window.performance_panel.show()
    window.grid.setCurrentText("1024")
    for width in (330, 420, 330):
        window.parameter_scroll.setFixedWidth(width)
        window.storage_mode.setCurrentIndex(window.storage_mode.findData("ram"))
        window.memory_limit.setValue(32)
        window.update_sampling_info()
        for _ in range(3):
            app.processEvents()
        label = window.memory_info
        assert label.height() >= label.heightForWidth(label.width())
        form = window.performance_panel.layout()
        row, _ = form.getWidgetPosition(label)
        following = form.itemAt(row + 1, type(form).ItemRole.SpanningRole).widget()
        assert label.geometry().bottom() < following.geometry().top()
        assert "结果数据" in label.text() and "结果超出上限" in label.text()


@pytest.mark.parametrize("failure", [False, True], ids=["ready", "unavailable"])
def test_restore_3d_before_first_show(tmp_path, monkeypatch, failure):
    """模拟进程初次导入三维依赖，覆盖保存的偏好与无图形环境时的安全回退。"""
    from PySide6.QtCore import QSettings, QThread
    from gaussian_lab import gui, scene_loader

    app = QApplication.instance() or QApplication([])
    settings = QSettings(str(tmp_path / "冷启动.ini"), QSettings.IniFormat)
    settings.setValue("display_mode", "3d")
    monkeypatch.setattr(gui, "QSettings", lambda *args: settings)

    class ColdLoader(scene_loader.SceneLoader):
        def __init__(self, parent):
            super().__init__(parent)
            self.factory = None

    observed = []
    def load():
        observed.append((settings.value("display_mode"), QThread.currentThread() == app.thread()))
        if failure:
            raise RuntimeError("模拟三维组件不可用")
        return scene_loader.import_scene()

    monkeypatch.setattr(gui, "SceneLoader", ColdLoader)
    monkeypatch.setattr(gui, "import_scene", load)
    w = MainWindow()
    expected = "2d" if failure else "3d"
    try:
        assert not w.isVisible()
        assert w.scene_loader.worker is None and not w.scene_loader.requested
        assert observed == [("2d", True)]
        assert w.display_mode.currentData() == expected
        if failure:
            assert w.scene is None and "模拟三维组件不可用" in w.status.text()
            assert w.scene_stack.currentWidget() is w.schematic_plot
        else:
            assert w.scene_stack.currentWidget() is w.scene.interactor
        w.show()
        handle = w.winId()
        wait_until(app, lambda: w.result is not None and w._awaiting_delivery is None)
        assert w.isVisible() and w.winId() == handle
        assert w.display_mode.currentData() == expected
        assert settings.value("display_mode") == "2d"
        if not failure:
            assert w.scene.result is w.result
    finally:
        w.confirm_project_replacement = lambda: True
        w.close()
        w.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        app.processEvents()
    assert settings.value("display_mode") == expected

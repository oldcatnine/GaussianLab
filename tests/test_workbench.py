"""第五代工作台的交互与复场验证。"""
import time
import numpy as np
import pytest
from PySide6.QtWidgets import QApplication
from gaussian_lab.gui import MainWindow, Job
from gaussian_lab.model import Project, Mode
from gaussian_lab.optics import simulate


@pytest.fixture
def workbench():
    app = QApplication.instance() or QApplication([])
    w = MainWindow(False, "2d")
    p = Project(grid=128, samples=17, modes=[Mode("LG", 0, 1)], elements=[])
    w.fill_project(p)
    w.show()
    w.job = Job("simulate", p)
    w.job_done(simulate(p))
    app.processEvents()
    yield w
    w.confirm_project_replacement = lambda: True
    w.close()
    w.deleteLater()
    app.processEvents()


def wait_until(condition):
    deadline = time.monotonic() + 8
    while not condition() and time.monotonic() < deadline:
        QApplication.processEvents()
        time.sleep(.01)
    assert condition()


def test_hidden_charts_are_deferred_and_restore_latest_plane(workbench):
    w = workbench
    w.plane_slider.setValue(5)
    assert not w.beam_plot.figure.axes
    w.workspace.setCurrentIndex(1)
    assert w.beam_plot.figure.axes
    w.workspace.setCurrentIndex(0)
    assert w.schematic_plot.ax is not None


def test_vortex_phase_and_export(workbench, tmp_path, monkeypatch):
    w = workbench
    w.plane_slider.setValue(0)
    w.tabs.setCurrentIndex(4)
    assert w.tabs.currentIndex() == 4
    wait_until(lambda: w.phase_plot.ax is not None and bool(w.phase_plot.ax.images))
    data = w.phase_plot.ax.images[0].get_array()
    assert np.ma.is_masked(data[64, 64])
    assert abs(data[64, 72]) < .001
    assert abs(data[72, 64]) == pytest.approx(np.pi / 2)
    path = tmp_path / "phase.png"
    monkeypatch.setattr(w, "choose_path", lambda *_: str(path))
    w.export_named("phase")
    assert path.stat().st_size > 5000
    w.plane_slider.setValue(4)
    w.plane_slider.setValue(9)
    wait_until(lambda: w.phase_index == 9)
    w.display_mode.setCurrentIndex(w.display_mode.findData("none"))
    assert not w.phase_plot.figure.axes


def test_projection_switch_preserves_input(workbench):
    w = workbench
    original = w.result
    w.longitudinal_axis.setCurrentIndex(2)
    w.show_longitudinal()
    wait_until(lambda: w.longitudinal_result is original)
    projection = np.sum(original.intensity, axis=1)
    expected = 10*np.log10(np.maximum(projection / projection.max(), 1e-5))
    image = w.longitudinal_plot.ax.collections[0].get_array()
    np.testing.assert_allclose(np.asarray(image).reshape(expected.T.shape), expected.T, atol=.001)
    assert w.result is original


def test_click_schematic_and_switch_display_without_recompute(workbench):
    from types import SimpleNamespace
    w = workbench
    r = w.result
    w.pick_observer(SimpleNamespace(inaxes=w.schematic_plot.ax, xdata=r.z[7]*1e3, button=1))
    assert w.plane_slider.value() == 7
    assert w.result is r and not w.dirty
    assert w.quick_display.isVisible()


def test_convergence_table_distinguishes_dark_lines(workbench):
    from gaussian_lab.optics import convergence
    from gaussian_lab.workbench import ConvergenceDialog
    from PySide6.QtWidgets import QTableWidget
    p = Project(grid=128, samples=17, modes=[Mode("HG", 0, 1)])
    dialog = ConvergenceDialog(workbench, convergence(p), "光斑")
    table = dialog.findChild(QTableWidget)
    assert table.columnCount() == 4
    assert "暗纹" in table.item(table.rowCount()-1, 1).text()
    assert "%" in table.item(0, 1).text()
    dialog.close()


def test_phase_refresh_does_not_evict_integral(workbench):
    """主事件循环还没处理首个任务时，相位更新不能挤掉待处理的积分投影。"""
    w = workbench
    w.workspace.setCurrentIndex(1)
    w.bottom.setCurrentIndex(4)
    w.tabs.setCurrentIndex(4)
    w.phase_timer.stop()
    w.request_phase()
    w.longitudinal_axis.setCurrentIndex(2)
    w.show_longitudinal()
    for plane in (1, 4, 7):
        w.plane_slider.setValue(plane)
        w.phase_timer.stop()
        w.request_phase()
    wait_until(lambda: w.phase_index == 7 and w.longitudinal_result is w.result)
    assert w.longitudinal_kind == "integral"
    assert w.longitudinal_plot.ax.collections


def test_compute_only_cancels_busy_projection_label(workbench):
    w = workbench
    w.longitudinal_axis.setCurrentIndex(2)
    w.show_longitudinal()
    w.display_mode.setCurrentIndex(w.display_mode.findData("none"))
    w.display_mode.setCurrentIndex(w.display_mode.findData("2d"))
    QApplication.processEvents()
    assert "正在读取" not in w.longitudinal_note.text()
    assert w.longitudinal_result is None


def test_cache_clear_recovers_visible_phase(workbench):
    w = workbench
    w.tabs.setCurrentIndex(4)
    w.plane_slider.setValue(8)
    w.release_memory_cache()
    wait_until(lambda: w.phase_index == 8)
    assert w.phase_plot.ax.images


def test_preview_waits_for_queued_scan_delivery(workbench):
    """模拟扫描线程已退出，但 GUI 尚未接收报告时预览计时器先到。"""
    w = workbench
    p = Project(grid=128, samples=17)
    w.fill_project(p)
    w.auto_preview.setChecked(True)
    w.scan_count.setValue(3)
    w.start_scan()
    scan_job = w.job
    w.waist.setValue(.75)
    assert scan_job.wait(15000)
    w.preview_timer.stop()
    w.request_preview()
    wait_until(lambda: w.result.project.waist == .00075)
    assert len(w.scan_rows) == 3
    assert w.scan_project.waist == p.waist


def test_display_switch_renders_visible_spot_once(workbench, monkeypatch):
    w = workbench
    w.display_mode.setCurrentIndex(w.display_mode.findData("none"))
    draws = []
    draw = w.spot_plot.spot

    def track(*args, **kwargs):
        draws.append(args[1])
        return draw(*args, **kwargs)

    monkeypatch.setattr(w.spot_plot, "spot", track)
    w.display_mode.setCurrentIndex(w.display_mode.findData("2d"))
    assert draws == [w.plane_slider.value()]


def test_editing_sampling_queries_memory_only_once(workbench, monkeypatch):
    from gaussian_lab import gui
    calls = []
    original = gui.system_memory

    def count_queries():
        calls.append(1)
        return original()

    monkeypatch.setattr(gui, "system_memory", count_queries)
    workbench.samples.setValue(workbench.samples.value() + 2)
    assert len(calls) == 1


def test_preview_debounce_survives_queued_scan(workbench, monkeypatch):
    """扫描结果抵达时补做预览，下一轮输入仍应按原间隔合并。"""
    from PySide6.QtTest import QTest
    w = workbench
    w.fill_project(Project(grid=128,samples=17))
    w.auto_preview.setChecked(True)
    w.scan_count.setValue(3)
    delay = w.preview_timer.interval()
    w.start_scan()
    scan = w.job
    w.waist.setValue(.75)
    assert scan.wait(15000)
    w.preview_timer.stop()
    w.request_preview()
    wait_until(lambda: w.result.project.waist == .00075 and w._awaiting_delivery is None)
    assert w.preview_timer.interval() == delay == 400
    launches = []
    original = w.launch_job

    def track(kind, *args, **kwargs):
        launches.append((kind,w.waist.value()))
        return original(kind,*args,**kwargs)

    monkeypatch.setattr(w, "launch_job", track)
    for value in (.67,.68,.69,.70,.71,.72):
        w.waist.setValue(value)
        QTest.qWait(24)
    assert not launches
    wait_until(lambda: w.result.project.waist == .00072 and w._awaiting_delivery is None)
    assert launches == [("preview", .72)]
    assert len(w.scan_rows) == 3


@pytest.mark.parametrize("outcome",["invalid","observe","cancel"])
def test_queued_full_after_preview_releases_request_and_keeps_observer(workbench,monkeypatch,outcome):
    """预览让位给完整任务时保留指定观察面。取消或校验失败都应允许后续预览。"""
    import threading
    from gaussian_lab import jobs
    w = workbench
    w.fill_project(Project(grid=128,samples=17,focus_refinement=0))
    w.auto_preview.setChecked(True)
    errors = []
    monkeypatch.setattr(w,"show_error",errors.append)
    entered, release = threading.Event(), threading.Event()
    original = jobs.simulate

    def paused(*args,**kwargs):
        entered.set()
        assert release.wait(8)
        return original(*args,**kwargs)

    monkeypatch.setattr(jobs,"simulate",paused)
    w.request_preview()
    try:
        assert entered.wait(6)
        w.compute(observe_at=.35)
        assert w.pending_full
        if outcome=="invalid":
            w.table.item(0,2).setText("")
        elif outcome=="cancel":
            w.cancel_job()
    finally:
        release.set()
    if outcome=="observe":
        wait_until(lambda:w.job.kind=="simulate" and w._awaiting_delivery is None)
        assert not w.pending_full and not errors
        assert w.result.z[w.plane_slider.value()] == pytest.approx(.35)
    else:
        wait_until(lambda:w._awaiting_delivery is None and (errors or outcome=="cancel"))
        assert not w.pending_full
        if outcome=="invalid":
            assert len(errors)==1
            w.table.item(0,2).setText("100")
        else:
            assert not errors
        w.waist.setValue(.79)
        wait_until(lambda:w.result.project.waist==.00079 and w._awaiting_delivery is None)
        assert w.job.kind=="preview" and not w.pending_preview

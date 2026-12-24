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


def test_design_panel_and_schematic_share_ordered_physical_diameters(workbench):
    """二维点选按已计算顺序定位，改参后不可用过期图索引切换元件。"""
    from matplotlib.backend_bases import MouseEvent
    from gaussian_lab.model import Element, element_caption, preset

    w = workbench
    p = preset("有限口径截光")
    assert p.probe_z == .225 and p.elements[0].clear_diameter == .0008
    assert w.workspace.tabText(0) == "光路设计" and "光路设计" in w.scan_probe.toolTip()
    assert element_caption(Element(clear_diameter=.00000032)) == "L1  口径 Ø0.00032 mm"
    p.grid, p.samples = 128, 17
    p.elements.insert(0, Element(label="L2", z=.25, value=-.08))
    p.elements.append(Element(z=.06, enabled=False))
    w.fill_project(p)
    w.job = Job("simulate", p)
    w.job_done(simulate(p))
    w.schematic_plot.draw()
    tags = w.schematic_plot.ax.texts
    assert [t.get_text() for t in tags] == ["L1\n口径 Ø0.80 mm", "L2\n口径不限"]
    assert w.result.z[w.plane_slider.value()] == .225
    revision = w.revision
    def click_tag(tag):
        bounds = tag.get_window_extent(w.schematic_plot.get_renderer())
        event = MouseEvent("button_press_event", w.schematic_plot, *bounds.get_points().mean(axis=0), button=1)
        w.pick_observer(event)
    click_tag(tags[0])
    assert w.table.currentRow() == 1 and w.element_editor.selected_element == 0
    assert w.revision == revision and not w.dirty
    w.table.item(1, 1).setText("280")
    click_tag(tags[1])
    assert w.dirty and w.table.currentRow() == 1
    assert "上次结果" in w.status.text()


def test_design_expansion_restores_plot_and_does_not_recompute(workbench):
    w = workbench
    revision, initial = w.revision, w.result
    w.expand_scene.click()
    assert w.tabs.isHidden() and w.scene_frame.isVisible() and w.observer_bar.isVisible()
    w.plane_slider.setValue(3)
    w.workspace.setCurrentIndex(1)
    assert w.tabs.isVisible() and w.beam_plot.isVisible() and not w.scene_frame.isVisible()
    w.workspace.setCurrentIndex(0)
    assert w.tabs.isHidden()
    w.expand_scene.click()
    assert w.tabs.isVisible() and w.plane_slider.value() == 3
    assert w.revision == revision and w.result is initial


def test_locate_minimum_overrides_preset_screen_only_for_this_request(workbench):
    """单击一次即可在重算后定位最小值，不删除案例的固定观察面。"""
    from gaussian_lab.model import preset

    w = workbench
    p = preset("有限口径截光")
    p.grid, p.samples = 256, 33
    w.fill_project(p)
    w.locate_focus()
    wait_until(lambda: w._awaiting_delivery is None)
    r = w.full_snapshot()
    assert r.z[r.focus_index] != .225 and w.plane_slider.value() == r.focus_index
    assert w.read_project().probe_z == .225
    w.locate_probe()
    assert r.z[w.plane_slider.value()] == .225


def test_lens_example_compares_at_fixed_plane_with_physical_aperture(workbench):
    """共用观察面导出应直接给出两片等口径透镜各自的焦距。"""
    from gaussian_lab.model import preset

    w = workbench
    p = preset("有限口径截光")
    p.grid, p.samples = 128, 17
    w.fill_project(p)
    w.job = Job("simulate", p)
    w.job_done(simulate(p))
    w.pin_baseline()
    w.element_editor.value.setText("80")
    w.element_editor.value.editingFinished.emit()
    b = w.read_project()
    w.job = Job("simulate", b)
    w.job_done(simulate(b))
    w.compare_results()
    a, i, b, j, mode = w.comparison
    assert mode == "共用观察面" and a.z[i] == b.z[j] == .225
    assert a.z[a.focus_index] > b.z[b.focus_index]
    assert w.axis_summary.isHidden() and w.metrics_bar.isHidden()
    for ax, f in zip(w.compare_plot.figure.axes[:2], (120, 80)):
        assert f"f={f} mm · 口径 Ø0.80 mm" in ax.get_title()
    w.bottom.setCurrentIndex(0)
    assert w.axis_summary.isVisible() and w.metrics_bar.isVisible()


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


def test_exit_quality_changes_do_not_report_missing_estimate_as_zero():
    """收敛表必须区分不变、变化以及因欠采样无法对照的出射品质。"""
    from gaussian_lab.workbench import difference_rows
    metrics = dict(half_angle_rad_relative=.1, min_diameter_m_relative=.2)
    change = {"beam_axes": {"x": dict(metrics, output_m2_relative=.0125),
                            "y": dict(metrics, output_m2_relative=None)}}
    rows = dict(difference_rows(change))
    assert rows["x 轴出射 M²"] == "1.250%"
    assert rows["y 轴出射 M²"] == "无法比较"
    change["beam_axes"]["y"]["output_m2_relative"] = 0.
    assert dict(difference_rows(change))["y 轴出射 M²"] == "0.000%"


def test_spherical_case_shows_quality_change_when_only_aberration_changes(workbench):
    """用同一孔径、焦距和入射束复现球差引起的双轴品质变化。"""
    w = workbench
    assert "光束质量分析" in w.windowTitle()
    assert w.presets.findText("球差与 M²") >= 0
    w.presets.setCurrentText("球差与 M²")
    w.confirm_project_replacement = lambda: True
    w.load_preset()
    wait_until(lambda: w._awaiting_delivery is None)
    result = w.full_snapshot()
    assert result.project.name == "球差与 M²"
    assert result.transmission[-1] > .99999
    baseline = result.project.clone()
    baseline.elements[0].spherical_waves = 0.
    ideal = simulate(baseline)
    for axis in "xy":
        assert float(w.axis_values[axis][0].text()) == pytest.approx(1., abs=1e-5)
        assert 1.35 < float(w.axis_values[axis][1].text()) < 1.45
        assert ideal.beam_axes[axis]["output_m2"] == pytest.approx(1., abs=1e-5)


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

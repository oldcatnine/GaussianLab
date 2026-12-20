"""从使用者操作链验证图表、任务与文件的状态一致性。"""
import pytest
import threading
import time
import numpy as np
from shiboken6 import isValid
from PySide6.QtCore import Qt, QCoreApplication, QEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton, QLineEdit, QMessageBox
from gaussian_lab.gui import MainWindow, Job
from gaussian_lab.model import Project
from gaussian_lab.optics import simulate


@pytest.fixture(scope='module')
def user_app():
    return QApplication.instance() or QApplication([])


def test_plane_playback_keeps_artists_and_refreshes_measurements(user_app):
    """连续换面复用图元；光斑、包围圈、剖面与游标必须跟随当前面。"""
    from gaussian_lab.charts import PlotCanvas
    r = simulate(Project(grid=128, samples=17, focus_refinement=0))
    k = r.focus_index
    for kind in ("spot", "schematic", "beam", "profile", "energy"):
        plot = PlotCanvas()
        draw = getattr(plot, kind)
        draw(r, 0)
        ax = plot.ax
        artist = ax.images[0] if kind == "spot" else ax.lines[0]
        plot.set_axis_ranges(0, {"x": (-.2, .2)})
        draw(r, k)
        assert plot.ax is ax
        assert artist is (ax.images[0] if kind == "spot" else ax.lines[0])
        assert ax.get_xlim() == (-.2, .2)
        plot.set_axis_ranges(0, {"x": None})
        if kind == "spot":
            assert ax.get_xlim() == ax.get_ylim()
            assert ax.patches[0].radius == pytest.approx(r.r86[k] * 1e3)
            np.testing.assert_allclose(artist.get_array(), r.intensity[k] / r.intensity[k].max())
            draw(r, 0, log=True, smooth=False)
            assert plot.ax.images[0].get_clim() == (-50, 0)
            assert plot.ax.images[0].get_interpolation() == "nearest"
        if kind == "profile":
            np.testing.assert_allclose(artist.get_ydata(), r.intensity[k, 64] / r.intensity[k].max())
        if kind == "energy":
            radius, energy = artist.get_data()
            assert radius[np.searchsorted(energy, 86)] == pytest.approx(r.r86[k]*1e6)
            assert energy[-1] == pytest.approx(100)
        if kind in ("beam", "schematic"):
            assert any(np.all(np.asarray(line.get_xdata()) == r.z[k]*1e3) for line in ax.lines)
        plot.clear_data()
        assert not plot.figure.axes
        plot.close()


def test_longitudinal_dark_line_and_integrated_projection(user_app):
    """HG01 水平轴为暗纹，垂直剖面和积分投影仍需呈现正确能量变化。"""
    import gaussian_lab.charts as charts
    from gaussian_lab.model import Mode
    from gaussian_lab.optics import Cancelled
    r = simulate(Project(grid=128, samples=17, modes=[Mode(n=0, m=1)]))
    plot = charts.PlotCanvas()
    plot.longitudinal(r)
    assert "暗纹" in plot.ax.get_title()
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(Cancelled):
        charts.longitudinal_data(r, "integral", cancel)
    for axis, raw in (("y", r.intensity[:, :, 64]), ("integral", r.intensity.sum(axis=1, dtype=float))):
        data = charts.longitudinal_data(r, axis)
        plot.longitudinal(r, axis=axis, data=data)
        expected = 10*np.log10(np.maximum(raw / raw.max(), 1e-5))
        mesh = plot.ax.collections[0]
        np.testing.assert_allclose(mesh.get_array(), expected.T, atol=1e-5)
        assert "暗纹" not in plot.ax.get_title()
        assert ("y" if axis == "y" else "x") in plot.ax.get_ylabel()
        assert mesh.get_rasterized()
        assert any(np.all(np.asarray(line.get_xdata()) == r.z[r.focus_index]*1e3) for line in plot.ax.lines)
    plot.close()


def test_plot_button_does_not_cover_title_or_data_on_narrow_canvas(user_app):
    """窄窗口中坐标轴按钮不能挡住模式名称、读数或曲线。"""
    from gaussian_lab.charts import PlotCanvas
    from gaussian_lab.model import Mode
    p = Project(grid=128, samples=17, modes=[Mode(n=1), Mode(m=1, phase_deg=90)])
    r = simulate(p)
    plot = PlotCanvas()
    plot.resize(340, 265)
    plot.show()
    try:
        for kind in ("spot", "schematic", "beam"):
            getattr(plot, kind)(r, r.focus_index)
            user_app.processEvents()
            plot.draw()
            bottom = plot.axes_button.geometry().bottom() + 1
            top = plot.figure.bbox.ymax - bottom * plot.device_pixel_ratio
            assert plot.ax.bbox.ymax <= top
            if plot.ax.get_title():
                assert plot.ax.title.get_window_extent().ymax <= top
                assert plot.ax.title.get_window_extent().xmax < plot.figure.bbox.xmax
    finally:
        plot.close()


def test_projection_hover_reads_nonuniform_plane_coordinate(user_app):
    from matplotlib.backend_bases import MouseEvent
    from gaussian_lab.charts import PlotCanvas
    r = simulate(Project(grid=128, samples=17))
    plot = PlotCanvas()
    plot.longitudinal(r, "integral")
    plot.draw()
    i = r.focus_index
    x, y = plot.ax.transData.transform((r.z[i]*1e3, 0))
    plot.show_nearest_data(MouseEvent("motion_notify_event", plot, x, y))
    assert plot.hover_data["x"] == pytest.approx(r.z[i]*1e3)
    assert plot.hover_data["y"] == pytest.approx(0)
    assert plot.hover_data["value"] == pytest.approx(plot.ax.collections[0].get_array()[64, i])
    plot.close()


def test_phase_hover_distinguishes_units_and_masked_pixels(user_app):
    from matplotlib.backend_bases import MouseEvent
    from gaussian_lab.charts import PlotCanvas
    from gaussian_lab.workbench import plot_phase
    r = simulate(Project(grid=128, samples=17))
    phase = np.full((128, 128), .75)
    phase[64, 64] = np.nan
    plot = PlotCanvas()
    plot_phase(plot, r, 0, phase)
    plot.draw()
    for col in (65, 64):
        point = plot.ax.transData.transform((r.x[col]*1e3, 0))
        plot.show_nearest_data(MouseEvent("motion_notify_event", plot, *point))
        if col == 65:
            assert "相位" in plot.hover_data["label"]
            assert plot.hover_data["value"] == pytest.approx(.75)
        else:
            assert plot.hover_data["value"] is None
    plot.close()


def test_cursor_blit_survives_vector_export_and_view_switch(user_app):
    """矢量后端不能使用 Qt 画布渲染器；返回屏幕后游标仍跟随观察面。"""
    from io import BytesIO
    from gaussian_lab.charts import PlotCanvas
    r = simulate(Project(grid=128, samples=17, focus_refinement=0))
    plot = PlotCanvas()
    plot.resize(640, 360)
    plot.show()
    plot.callbacks.exception_handler = None
    try:
        for kind in ("schematic", "beam"):
            draw = getattr(plot, kind)
            draw(r, 3)
            user_app.processEvents()
            initial = np.asarray(plot.buffer_rgba()).copy()
            for fmt in ("png", "svg", "pdf"):
                stream = BytesIO()
                plot.figure.savefig(stream, format=fmt)
                assert stream.tell() > 1000
            plot.hide()
            plot.show()
            user_app.processEvents()
            draw(r, 11)
            user_app.processEvents()
            current = np.asarray(plot.buffer_rgba())
            for index in (3, 11):
                col = round(plot.ax.transData.transform((r.z[index]*1e3, 0))[0])
                changed = initial[:, col-2:col+3] != current[:, col-2:col+3]
                assert changed.any(axis=(1, 2)).sum() > 20
    finally:
        plot.close()


def test_fresh_window_requests_cpu_for_full_calculation(user_app):
    """首次完整计算直接请求 CPU，同时允许手动选择自动或 CUDA。"""
    window = MainWindow(auto_compute=False, display_mode='none')
    try:
        assert window.backend_choice.currentData() == 'cpu'
        assert window.backend_choice.findData('auto') >= 0
        assert window.backend_choice.findData('cuda') >= 0
        window.fill_project(Project(grid=128, samples=17, focus_refinement=0))
        window.run_button.click()
        assert window.job.wait(10000)
        user_app.processEvents()
        assert window.result is not None, window.status.text()
        backend = window.result.provenance['backend']
        assert backend['requested'] == backend['used'] == 'cpu'
    finally:
        window.confirm_project_replacement = lambda: True
        window.close()
        window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        user_app.processEvents()


@pytest.fixture
def user_window(user_app):
    window = MainWindow(auto_compute=False, display_mode='2d')
    window.backend_choice.setCurrentIndex(window.backend_choice.findData('cpu'))
    project = Project(grid=128, samples=17, focus_refinement=0)
    window.fill_project(project)
    window.job = Job('simulate', project)
    window.job_done(simulate(project))
    window.show()
    user_app.processEvents()
    yield window
    window.confirm_project_replacement = lambda: True
    window.close()
    window.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    user_app.processEvents()


def test_manual_incident_m2_reaches_result_and_restores_automatic_input(user_window):
    """输入实测 x/y M² 后，窗口应把两轴值传给参考传播并区分复场结果。"""
    window = user_window
    window.manual_m2_inputs["x"].setText("2.75")
    window.manual_m2_inputs["y"].setText("1.5")
    project = window.read_project()
    assert (project.input_m2_x, project.input_m2_y) == (2.75, 1.5)
    window.job = Job("simulate", project)
    result = simulate(project)
    window.job_done(result)
    window.workspace.setCurrentIndex(1)
    assert "x M²=2.75" in window.manual_m2_summary.text()
    assert "y M²=1.5" in window.manual_m2_summary.text()
    assert "x · 手动 M² 参考" in [line.get_label() for line in window.beam_plot.ax.lines]
    assert window.axis_values["x"][0].text() == "1"

    window.fill_project(project)
    assert window.manual_m2_inputs["x"].text() == "2.75"
    window.manual_m2_inputs["x"].clear()
    assert window.read_project().input_m2_x is None
    window.manual_m2_inputs["x"].setText("0.9")
    with pytest.raises(ValueError, match="M²"):
        window.read_project()


def test_comparison_survives_display_mode_roundtrip(user_window, tmp_path, monkeypatch):
    window = user_window
    window.pin_baseline()
    window.compare_results()
    comparison = window.comparison
    assert comparison is not None
    window.display_mode.setCurrentIndex(window.display_mode.findData('none'))
    assert not window.compare_plot.figure.axes
    window.display_mode.setCurrentIndex(window.display_mode.findData('2d'))
    assert window.comparison is comparison
    assert window.compare_plot.figure.axes
    target = tmp_path / 'comparison.svg'
    monkeypatch.setattr(window, 'choose_path', lambda *_: str(target))
    window.export_named('compare')
    assert '<svg' in target.read_text(encoding='utf8')


@pytest.mark.parametrize('destination', ['none', 1, 2])
def test_hidden_propagation_view_stops_playback(user_window, user_app, destination):
    """离开可见的传播场景时停止后台动画，回到场景后可显式重新播放。"""
    window = user_window
    window.plane_slider.setValue(0)
    QTest.mouseClick(window.play_button, Qt.LeftButton)
    assert window.play_timer.isActive()

    if destination == 'none':
        window.display_mode.setCurrentIndex(window.display_mode.findData('none'))
    else:
        window.workspace.setCurrentIndex(destination)
    user_app.processEvents()
    assert not window.play_timer.isActive()
    assert not window.play_button.isEnabled()
    assert window.play_button.text() == '播放传播'
    selected_plane = window.plane_slider.value()
    window.toggle_play()
    assert not window.play_timer.isActive()
    QTest.qWait(window.play_timer.interval() + 30)
    assert window.plane_slider.value() == selected_plane

    if destination == 'none':
        window.display_mode.setCurrentIndex(window.display_mode.findData('2d'))
    else:
        window.workspace.setCurrentIndex(0)
    user_app.processEvents()
    assert window.play_button.isVisible() and window.play_button.isEnabled()
    assert not window.play_timer.isActive()
    QTest.mouseClick(window.play_button, Qt.LeftButton)
    assert window.play_timer.isActive()


def test_observer_change_closes_outdated_axis_editor(user_window, user_app):
    window = user_window
    window.spot_plot.edit_axes()
    editor = window.spot_plot.axis_editor
    assert editor.isVisible()
    window.plane_slider.setValue(0)
    user_app.processEvents()
    assert not isValid(editor) or not editor.isVisible()


def test_3d_plane_browsing_reuses_render_objects_and_updates_visible_data(user_window, user_app):
    """切换观察面和显示选项时沿用场景对象，绘制新的坐标和强度。"""
    window = user_window
    window.display_mode.setCurrentIndex(window.display_mode.findData("3d"))
    deadline = time.monotonic()+20
    while window.scene is None and time.monotonic() < deadline:
        user_app.processEvents()
        time.sleep(.005)
    scene = window.scene
    screen = scene.screen_actor
    label = scene.actors["mode_label"]
    entrance = scene.input_actor
    result = window.result
    for index, log, smooth in ((0, False, True), (result.focus_index, True, False),
                               (len(result.z) - 1, False, True)):
        window.log_scale.setChecked(log)
        window.spot_render.setChecked(smooth)
        window.plane_slider.setValue(index)
        assert scene.actors["observation_screen"] is screen
        assert scene.actors["mode_label"] is label
        assert scene.actors["input_screen"] is entrance
        assert bool(entrance.GetVisibility()) == (index != 0)
        assert f"当前屏 z={result.z[index]*1e3:.4f} mm" in label.GetText(0)
        for actor, plane, indices in ((screen, index, scene.screen_indices),
                                      (entrance, 0, scene.input_indices)):
            mapper = actor.mapper
            raw = result.intensity[plane]
            expected = raw[np.ix_(indices, indices)] / raw.max()
            if log:
                expected = 10 * np.log10(np.maximum(expected, 1e-6))
            np.testing.assert_array_equal(mapper.dataset["Intensity"], expected.ravel(order="F"))
            np.testing.assert_allclose(mapper.dataset.points[:, 0], result.z[plane] * 1e3)
            assert mapper.scalar_range == ((-50, 0) if log else (0, 1))
            assert mapper.interpolate_before_map == smooth


def test_cache_clear_removes_longitudinal_canvas_and_editor(user_window, user_app):
    window = user_window
    window.show_longitudinal()
    window.longitudinal_plot.edit_axes()
    editor = window.longitudinal_plot.axis_editor
    window.release_memory_cache()
    user_app.processEvents()
    assert not isValid(editor) or not editor.isVisible()
    assert window.longitudinal_plot.ax is None
    assert window.longitudinal_result is None
    assert not window.longitudinal_plot.figure.axes


def _check_comparison_heading(window, comparison):
    """切换模式和取消选择后核对当前两个面，排除沿用上一次图题。"""
    a, i, b, j, mode = comparison
    title = " ".join(window.compare_plot.figure._suptitle.get_text().split())
    assert title.startswith(f"{mode} B − A ")
    assert f"r86 {(b.r86[j]-a.r86[i])*1e6:+.4g} μm" in title
    assert f"z {(b.z[j]-a.z[i])*1e3:+.4g} mm" in title
    assert "个百分点" in title


def test_comparison_mode_selection_updates_existing_comparison(user_window):
    window = user_window
    window.pin_baseline()
    project = window.read_project()
    project.elements[0].value = .08
    window.fill_project(project)
    window.job = Job('simulate', project)
    window.job_done(simulate(project))
    window.compare_results()
    assert window.comparison[-1] == '共用观察面'
    window.compare_mode.setCurrentIndex(1)
    a, i, b, j, mode = window.comparison
    assert mode == '各自最小光斑面'
    assert (i, j) == (a.focus_index, b.focus_index)
    _check_comparison_heading(window, window.comparison)


def test_restoring_original_inputs_allows_reusing_longitudinal_result(user_window):
    window = user_window
    project = window.read_project()
    window.waist.setValue(.6)
    assert window.dirty
    window.waist.setValue(.45)
    assert window.read_project() == project
    window.show_longitudinal()
    assert window.longitudinal_result is window.result
    assert not window.dirty


@pytest.mark.parametrize('field', ['wavelength', 'waist', 'length'])
def test_save_after_edit_keeps_current_source_values(user_window, monkeypatch, tmp_path, field):
    from gaussian_lab.model import load_project
    from PySide6.QtWidgets import QPushButton
    window = user_window
    widget = next(widget for widget, name, *_ in window.source_fields if name == field)
    widget.setFocus()
    QTest.keyClick(widget, Qt.Key_A, Qt.ControlModifier)
    QTest.keyClicks(widget, {'wavelength': '700', 'waist': '0.6', 'length': '450'}[field])
    target = tmp_path / 'input.json'
    monkeypatch.setattr(window, 'choose_path', lambda *_: str(target))
    save = next(button for button in window.findChildren(QPushButton) if button.text() == '保存项目')
    QTest.mouseClick(save, Qt.LeftButton)
    assert getattr(load_project(target), field) == {'wavelength': 700e-9, 'waist': .0006, 'length': .45}[field]


def test_preview_input_restore_compares_full_request_instead_of_reduced_grid(user_window):
    from gaussian_lab.backend import preview_project
    window = user_window
    request = window.read_project()
    request.grid = 512
    window.fill_project(request)
    actual = preview_project(request)
    result = simulate(actual)
    result.provenance['quality'] = 'preview'
    window.job = Job('preview', actual)
    window.job.request_project = request
    window.job_done(result)
    window.waist.setValue(.6)
    assert window.dirty
    window.waist.setValue(.45)
    assert not window.dirty
    assert window.result.project.grid == 256
    window.show_longitudinal()
    assert window.longitudinal_result is result
    assert '快速预览' in window.result_state.text()


def test_restoring_input_does_not_validate_result_from_another_requested_backend(user_window):
    window = user_window
    window.backend_choice.setCurrentIndex(window.backend_choice.findData('cuda'))
    assert window.dirty
    window.waist.setValue(.6)
    window.waist.setValue(.45)
    assert window.dirty
    window.backend_choice.setCurrentIndex(window.backend_choice.findData('cpu'))
    assert not window.dirty


@pytest.mark.parametrize('kind', ['preview', 'simulate'])
def test_load_case_during_active_task_has_effect_or_clear_feedback(user_window, user_app, monkeypatch, kind):
    from gaussian_lab import jobs
    window = user_window
    original = jobs.simulate
    entered, release = threading.Event(), threading.Event()
    first = [True]

    def paused(*args, **kwargs):
        if first[0]:
            first[0] = False
            entered.set()
            assert release.wait(10)
        return original(*args, **kwargs)

    monkeypatch.setattr(jobs, 'simulate', paused)
    window.presets.setCurrentIndex(1)
    window.launch_job(kind, automatic=kind == 'preview')
    task = window.job
    assert entered.wait(3)
    load = next(button for button in window.findChildren(QPushButton) if button.text() == '加载案例')
    try:
        QTest.mouseClick(load, Qt.LeftButton)
        if kind == 'preview':
            assert window.read_project().name == '双透镜扩束'
            assert task.cancel.is_set()
        else:
            assert '等待' in window.status.text() or '取消后' in window.status.text()
    finally:
        release.set()
    if kind == 'preview':
        deadline = time.monotonic() + 30
        while (window.result.project.name != '双透镜扩束' or window.cancel_button.isEnabled()) and time.monotonic() < deadline:
            user_app.processEvents()
            time.sleep(.01)
        assert window.result.project.name == '双透镜扩束'
        assert not window.cancel_button.isEnabled()


@pytest.mark.parametrize('action', ['定位最小光斑', '计算 B 并比较'])
def test_view_action_does_not_cancel_active_scan(user_window, user_app, monkeypatch, action):
    """需要重新计算的视图操作提示等待，保留已启动的参数扫描。"""
    from gaussian_lab import jobs

    window = user_window
    window.pin_baseline()
    window.add_element('lens')
    window.workspace.setCurrentIndex(2)
    window.scan_count.setValue(3)
    user_app.processEvents()
    entered, release = threading.Event(), threading.Event()
    original_scan = jobs.scan

    def paused_scan(*args, **kwargs):
        entered.set()
        assert release.wait(10)
        return original_scan(*args, **kwargs)

    monkeypatch.setattr(jobs, 'scan', paused_scan)
    QTest.mouseClick(window.scan_button, Qt.LeftButton)
    job = window.job
    try:
        assert entered.wait(5)
        if action == '定位最小光斑':
            window.workspace.setCurrentIndex(0)
        else:
            window.workspace.setCurrentIndex(1)
            window.bottom.setCurrentIndex(window.compare_tab)
        user_app.processEvents()
        control = next(button for button in window.findChildren(QPushButton) if button.text() == action)
        assert control.isVisible() and control.isEnabled()
        QTest.mouseClick(control, Qt.LeftButton)
        assert not job.cancel.is_set()
        assert not window.pending_full and window.compare_revision is None
        assert '等待' in window.status.text() or '取消后' in window.status.text()
    finally:
        release.set()
        assert job.wait(15000)
    user_app.processEvents()
    assert window.job is job
    assert len(window.scan_rows) == 3


def test_comparison_mode_changed_in_compute_only_is_applied_when_graphics_return(user_window):
    window = user_window
    window.pin_baseline()
    window.compare_results()
    window.display_mode.setCurrentIndex(window.display_mode.findData('none'))
    window.compare_mode.setCurrentIndex(1)
    window.display_mode.setCurrentIndex(window.display_mode.findData('2d'))
    a, i, b, j, mode = window.comparison
    assert mode == window.compare_mode.currentText() == '各自最小光斑面'
    assert (i, j) == (a.focus_index, b.focus_index)
    _check_comparison_heading(window, window.comparison)


def test_cancel_comparison_plane_choice_restores_previous_mode(user_window,monkeypatch):
    from PySide6.QtWidgets import QInputDialog
    window=user_window
    window.pin_baseline()
    project=window.read_project()
    project.length=.45
    project.elements[0].value=.08
    window.fill_project(project)
    window.job=Job('simulate',project)
    window.job_done(simulate(project))
    window.compare_mode.setCurrentIndex(1)
    window.compare_results()
    previous=window.comparison
    window.plane_slider.setValue(1)
    monkeypatch.setattr(QInputDialog,'getItem',lambda *_: ('',False))
    window.compare_mode.setCurrentIndex(0)
    assert window.comparison is previous
    assert window.compare_mode.currentText()==previous[-1]
    _check_comparison_heading(window, previous)


def test_comparison_rebuild_does_not_leave_outdated_axis_values(user_window,user_app):
    window=user_window
    window.pin_baseline()
    window.plane_slider.setValue(0)
    window.compare_results()
    window.compare_plot.edit_axes()
    editor=window.compare_plot.axis_editor
    old=float(editor.fields['x'][1].text())
    window.compare_mode.setCurrentIndex(1)
    user_app.processEvents()
    current=window.compare_plot.data_axes()[0].get_xlim()[0]
    assert current != pytest.approx(old)
    if isValid(editor) and editor.isVisible():
        assert float(editor.fields['x'][1].text()) == pytest.approx(current)


@pytest.mark.parametrize('quality', ['full', 'preview'])
def test_longitudinal_export_retains_visible_quality_and_grid_title(user_window,monkeypatch,tmp_path,quality):
    window=user_window
    window.result.provenance['quality']=quality
    window.show_longitudinal()
    title=window.longitudinal_plot.figure._suptitle.get_text()
    assert title == ('快速预览' if quality == 'preview' else '完整计算') + ' · N=128'
    destination=tmp_path/'longitudinal.svg'
    monkeypatch.setattr(window,'choose_path',lambda *_:str(destination))
    window.export_named('longitudinal')
    assert destination.is_file()
    assert title in destination.read_text(encoding='utf8')


@pytest.mark.parametrize('key,tab', [('spot',0),('profile',1),('surface',2),('energy',3)])
def test_cancel_export_preserves_unapplied_axis_editor_draft(user_window,user_app,monkeypatch,key,tab):
    window=user_window
    window.tabs.setCurrentIndex(tab)
    plot={'spot':window.spot_plot,'profile':window.profile_plot,'surface':window.surface_plot,'energy':window.energy_plot}[key]
    plot.edit_axes()
    editor=plot.axis_editor
    auto,low,high,*_=editor.fields['x']
    auto.setChecked(False)
    low.setText('-0.123')
    high.setText('0.456')
    window.export_target.setCurrentIndex(window.export_target.findData(key))
    monkeypatch.setattr(window,'choose_path',lambda *_:'')
    export=next(button for button in window.findChildren(QPushButton) if button.text()=='导出图片')
    QTest.mouseClick(export,Qt.LeftButton)
    user_app.processEvents()
    assert isValid(editor)
    assert editor.isVisible()
    assert not auto.isChecked()
    assert (low.text(),high.text())==('-0.123','0.456')


def test_cancel_project_save_preserves_unsaved_inputs(user_window,monkeypatch):
    window=user_window
    saved=window.saved_project
    window.waist.setValue(.6)
    before=window.read_project()
    monkeypatch.setattr(window,'choose_path',lambda *_:'')
    assert not window.save_file()
    assert window.saved_project is saved
    assert window.read_project()==before and window.dirty


def test_invalid_project_open_preserves_inputs_and_current_result(user_window,monkeypatch,tmp_path):
    window=user_window
    window.waist.setValue(.6)
    before=window.read_project()
    result=window.result
    broken=tmp_path/'broken.json'
    broken.write_text('{invalid',encoding='utf8')
    errors=[]
    monkeypatch.setattr(window,'choose_path',lambda *_:str(broken))
    monkeypatch.setattr(window,'ask_question',lambda *_:QMessageBox.Discard)
    monkeypatch.setattr(window,'show_error',errors.append)
    window.open_file()
    assert errors
    assert window.read_project()==before and window.result is result
    assert window.dirty
    assert broken.read_text(encoding='utf8')=='{invalid'


def test_table_edit_save_roundtrip_preserves_long_focal_precision(user_window,user_app,monkeypatch,tmp_path):
    from gaussian_lab.model import load_project
    window=user_window
    item=window.table.item(0,2)
    window.table.setCurrentCell(0,2)
    window.table.editItem(item)
    user_app.processEvents()
    editor=window.table.findChild(QLineEdit)
    assert editor is not None
    editor.setFocus()
    user_app.processEvents()
    QTest.keyClick(editor,Qt.Key_A,Qt.ControlModifier)
    QTest.keyClicks(editor,'120.123456789')
    QTest.keyClick(editor,Qt.Key_Return)
    user_app.processEvents()
    assert item.text() == '120.123456789'
    target=tmp_path/'precision.json'
    monkeypatch.setattr(window,'choose_path',lambda *_:str(target))
    assert window.save_file()
    assert load_project(target).elements[0].value == pytest.approx(.120123456789,abs=1e-15)


def test_invalid_axis_input_is_atomic_and_restore_recovers_auto_range(user_window):
    window=user_window
    plot=window.spot_plot
    original=plot.ax.get_xlim()
    plot.edit_axes()
    editor=plot.axis_editor
    auto,low,high,*_=editor.fields['x']
    auto.setChecked(False)
    low.setText('nan')
    high.setText('1')
    QTest.mouseClick(editor.apply_button,Qt.LeftButton)
    assert plot.ax.get_xlim()==original
    assert '无法应用' in editor.error.text()
    low.setText('-1')
    QTest.mouseClick(editor.apply_button,Qt.LeftButton)
    assert plot.ax.get_xlim()==(-1,1)
    QTest.mouseClick(editor.reset_button,Qt.LeftButton)
    assert plot.ax.get_xlim()==original


def test_cancel_plot_exports_keeps_source_and_export_selection(user_window,monkeypatch):
    window=user_window
    window.pin_baseline()
    window.compare_results()
    window.show_longitudinal()
    result,comparison=window.result,window.comparison
    selected=window.export_target.currentIndex()
    monkeypatch.setattr(window,'choose_path',lambda *_:'')
    for key in ('spot','profile','surface','energy','beam','compare','longitudinal'):
        window.export_named(key)
        assert window.export_target.currentIndex()==selected
        assert window.result is result and window.comparison is comparison
        assert window.longitudinal_result is result


def test_restore_axis_ranges_clears_previous_validation_error(user_window):
    plot=user_window.spot_plot
    plot.edit_axes()
    editor=plot.axis_editor
    auto,low,high,*_=editor.fields['x']
    auto.setChecked(False)
    low.setText('nan')
    high.setText('1')
    QTest.mouseClick(editor.apply_button,Qt.LeftButton)
    assert '无法应用' in editor.error.text()
    QTest.mouseClick(editor.reset_button,Qt.LeftButton)
    assert '无法应用' not in editor.error.text()
    assert '已恢复' in editor.error.text()
    assert auto.isChecked()



@pytest.mark.parametrize('kind',['lens','aperture'])
def test_new_element_default_label_does_not_duplicate_remaining_element(user_window,kind):
    window=user_window
    label='＋透镜' if kind=='lens' else '＋光阑'
    add=next(button for button in window.findChildren(QPushButton) if button.text()==label)
    remove=next(button for button in window.findChildren(QPushButton) if button.text()=='移除选中')
    QTest.mouseClick(add,Qt.LeftButton)
    kept=window.table.item(1,3).text()
    window.table.selectRow(0)
    QTest.mouseClick(remove,Qt.LeftButton)
    assert window.table.item(0,3).text()==kept
    QTest.mouseClick(add,Qt.LeftButton)
    labels=[window.table.item(row,3).text() for row in range(window.table.rowCount())]
    assert labels[0]==kept
    assert len(labels)==len(set(labels))

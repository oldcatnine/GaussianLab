"""验证首次预览、清晰档缓存和三维按需加载过程中的操作。"""
import sys
import threading
import time

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QThread
from PySide6.QtWidgets import QApplication

from gaussian_lab.backend import preview_project
from gaussian_lab.gui import MainWindow
from gaussian_lab.model import Project


def wait(predicate):
    end = time.monotonic()+18
    while not predicate() and time.monotonic()<end:
        QApplication.processEvents()
        time.sleep(.005)
    assert predicate()


@pytest.fixture
def window():
    app = QApplication.instance() or QApplication([])
    w = MainWindow(True,"2d")
    w.show()
    wait(lambda: w.result is not None and w._awaiting_delivery is None)
    yield w
    w.confirm_project_replacement = lambda: True
    w.close()
    w.deleteLater()
    QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
    app.processEvents()


@pytest.mark.parametrize("failure", [False, True], ids=["ready", "unavailable"])
def test_restore_3d_before_first_show(tmp_path, monkeypatch, failure):
    """模拟进程初次导入三维依赖，覆盖保存的偏好与无图形环境时的安全回退。"""
    from PySide6.QtCore import QSettings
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
        wait(lambda: w.result is not None and w._awaiting_delivery is None)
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


def test_detailed_preview_preserves_limits_and_uses_room_when_available():
    p = Project()
    fast = preview_project(p)
    detailed = preview_project(p,detailed=True)
    assert (fast.grid, fast.samples, fast.focus_refinement) == (256,33,0)
    assert (detailed.grid,detailed.samples,detailed.focus_refinement) == (512,33,1)
    assert p == Project()
    p.memory_limit_mib = 32
    p.storage_mode = "ram"
    assert preview_project(p,detailed=True) == preview_project(p)
    p.grid, p.samples,p.focus_refinement = 128,17,0
    assert preview_project(p,detailed=True) == p


def test_initial_field_has_more_detail_and_switches_cache(window):
    w = window
    initial = w.result
    assert initial.project.grid == 512
    assert initial.provenance["quality"] == "preview"
    assert abs(initial.z[initial.focus_index]-.219715)<.002
    assert "面积" in w.quality_line.text() and "离散" in w.spot_plot.ax.texts[0].get_text()
    w.detail_preview.setChecked(False)
    wait(lambda: w.result.project.grid==256 and w._awaiting_delivery is None)
    assert w.result.project.focus_refinement == 0
    assert not w.dirty and not w.job.cache_hit
    w.detail_preview.setChecked(True)
    wait(lambda: w.result.project.grid==512 and w._awaiting_delivery is None)
    assert w.result is initial and w.job.cache_hit and not w.dirty


def test_preference_does_not_replace_full_result(window):
    w=window
    w.auto_preview.setChecked(False)
    w.grid.setCurrentText("128")
    w.samples.setValue(17)
    w.compute()
    wait(lambda:w._awaiting_delivery is None)
    result = w.result
    w.auto_preview.setChecked(True)
    w.detail_preview.setChecked(False)
    assert not w.preview_timer.isActive() and w.result is result and not w.dirty
    assert result.provenance["quality"]=="full"


def test_while_loading_can_browse_and_cancel_without_starting_vtk(window,monkeypatch):
    from gaussian_lab import scene_loader
    w=window
    start, leave = threading.Event(), threading.Event()
    def load():
        start.set()
        leave.wait(3)
        return lambda *a: pytest.fail("取消后不应创建三维窗口")
    monkeypatch.setattr(scene_loader,"import_scene",load)
    w.scene_loader.factory = None
    w.quick_display.click()
    try:
        wait(start.is_set)
        assert w.scene_loader.requested
        assert w.scene is None and w.display_mode.currentData()=="2d"
        w.plane_slider.setValue(2)
        assert w.plane_slider.value()==2 and w.spot_plot.ax.images
        w.quick_display.click()
    finally:
        leave.set()
    wait(lambda: w.scene_loader.worker is None)
    assert w.scene is None and not w.scene_loader.requested


@pytest.mark.parametrize("failure",["import","context"])
def test_scene_error_retains_data_and_return_to_2d(window,monkeypatch,failure):
    from gaussian_lab import scene_loader
    w=window
    result=w.result
    def fail(*args):
        raise RuntimeError("本机图形测试失败")
    monkeypatch.setattr(scene_loader,"import_scene", fail if failure=="import" else lambda:fail)
    w.scene_loader.factory = None
    w.quick_display.click()
    wait(lambda: "本机图形测试失败" in w.status.text())
    assert w.scene is None and w.display_mode.currentData() == "2d"
    assert w.result is result and not w.dirty
    assert w.scene_stack.currentWidget() is w.schematic_plot


def test_scene_import_off_thread_and_window_creation_on_gui(window,monkeypatch):
    from gaussian_lab import scene_loader
    observations = []
    def create(*args):
        observations.append(QThread.currentThread()==window.thread())
        raise RuntimeError("确认创建线程")
    def load():
        observations.append(QThread.currentThread()==window.thread())
        return create
    window.scene_loader.factory = None
    monkeypatch.setattr(scene_loader,"import_scene",load)
    window.quick_display.click()
    wait(lambda:len(observations)>1)
    assert observations == [False,True]


def test_closing_during_loading_waits_and_never_creates_scene(window,monkeypatch):
    from gaussian_lab import scene_loader
    def load():
        time.sleep(.075)
        return lambda *args: pytest.fail("窗口关闭后不再创建三维场景")
    monkeypatch.setattr(scene_loader,"import_scene",load)
    window.scene_loader.factory = None
    window.quick_display.click()
    window.close()
    QApplication.processEvents()
    assert window.closing and window.scene_loader.worker is None


def test_initial_size_uses_available_desktop():
    from gaussian_lab.gui import startup_size
    assert startup_size(2048,1104)==(1520,980)
    assert 1060<=startup_size(1366,730)[0]<=1366
    assert startup_size(1366,730)[1]<=700
    assert startup_size(1280,665)[1]<=625


@pytest.mark.parametrize("clear, expected", [(True, "焦区细化上限 1 级"), (False, "未做焦区细化")])
def test_diagnostic_explains_preview_sampling(window, clear, expected):
    from PySide6.QtWidgets import QPlainTextEdit
    from gaussian_lab.diagnostics import DiagnosticDialog
    window.detail_preview.setChecked(clear)
    wait(lambda: window.result.project.grid == (512 if clear else 256))
    dialog = DiagnosticDialog(window, window.result)
    try:
        texts = [label.toPlainText() for label in dialog.findChildren(QPlainTextEdit)]
        assert any(expected in label for label in texts)
        if clear:
            assert not any("未做焦区细化" in label for label in texts)
    finally:
        dialog.close()
        dialog.deleteLater()


def _test_scene_factory(window, on_open, fail_on):
    """只替代可能抛出驱动错误的控件，仍使用真实 Qt 堆叠布局和事件。"""
    from PySide6.QtWidgets import QWidget

    class Scene(QWidget):
        def __init__(self, parent):
            super().__init__(parent)
            self.interactor = self
            self.result = None
            on_open()

        def set_result(self, result, **kwargs):
            if fail_on[0] == "result":
                raise RuntimeError("三维更新失败")
            self.result = result

        def set_plane(self, *args, **kwargs):
            if fail_on[0] == "plane":
                raise RuntimeError("三维切面失败")

        def clear(self):
            if fail_on[0] == "plane":
                raise RuntimeError("图形上下文已释放")

        def close(self):
            if fail_on[0] == "close":
                raise RuntimeError("窗口已失效")
            return super().close()

    window.scene_loader.factory = Scene


def test_three_d_persisted_only_after_orderly_close(window, tmp_path):
    from PySide6.QtCore import QSettings
    ini = str(tmp_path / "窗口设置.ini")
    window.settings = QSettings(ini, QSettings.IniFormat)
    window.settings.setValue("display_mode", "3d")
    observed = []

    def next_boot():
        return QSettings(ini, QSettings.IniFormat).value("display_mode")

    _test_scene_factory(window, lambda: observed.append(next_boot()), [None])
    window.quick_display.click()
    assert window.scene is not None and window.display_mode.currentData() == "3d"
    assert observed == ["2d"] and next_boot() == "2d"
    window.confirm_project_replacement = lambda: False
    assert not window.close()
    assert next_boot() == "2d"
    window.confirm_project_replacement = lambda: True
    assert window.close()
    assert next_boot() == "3d"


@pytest.mark.parametrize("fault", ["result", "plane"])
def test_live_3d_error_keeps_selected_result_and_working_2d(window, fault):
    from dataclasses import replace
    control = [None]
    _test_scene_factory(window, lambda: None, control)
    window.quick_display.click()
    assert window.scene is not None
    control[0] = fault
    result = window.result
    if fault == "result":
        result = replace(result)
        window._present_field(result)
    else:
        window.draw_plane()
    assert window.scene is None and window.display_mode.currentData() == "2d"
    assert window.result is result and window.spot_plot.ax.images
    assert "二维" in window.status.text() and "失败" in window.status.text()
    window.plane_slider.setValue(1)
    window.draw_plane()
    assert window.plane_slider.value() == 1 and window.scene_stack.currentWidget() is window.schematic_plot


def test_error_during_native_close_keeps_2d_preference(window, tmp_path):
    from PySide6.QtCore import QSettings
    window.settings = QSettings(str(tmp_path / "关闭失败.ini"), QSettings.IniFormat)
    _test_scene_factory(window, lambda: None, ["close"])
    window.quick_display.click()
    assert window.scene is not None
    window.confirm_project_replacement = lambda: True
    window.close()
    assert window.settings.value("display_mode") == "2d"


@pytest.mark.skipif(sys.platform != "win32", reason="检查 Windows 嵌入式绘图后端")
def test_windows_3d_keeps_fxaa_without_second_native_window(monkeypatch):
    from pyvista.plotting import renderer as pv_renderer
    from gaussian_lab.scene import OpticalScene

    app = QApplication.instance() or QApplication([])
    probes = []

    def observe_probe():
        probes.append("额外的原生探测")
        return False

    monkeypatch.setattr(pv_renderer, "uses_egl", observe_probe)
    scene = OpticalScene()
    try:
        assert scene.render_window.GetMultiSamples() == 0
        assert scene.renderer.GetUseFXAA()
        assert probes == [], scene.render_window.GetClassName()
    finally:
        scene.close()
        scene.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        app.processEvents()

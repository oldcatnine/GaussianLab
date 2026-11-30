"""从使用者操作链验证图表、任务与文件的状态一致性。"""
import pytest
from shiboken6 import isValid
from PySide6.QtCore import Qt, QCoreApplication, QEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from gaussian_lab.gui import MainWindow, Job
from gaussian_lab.model import Project
from gaussian_lab.optics import simulate


@pytest.fixture(scope='module')
def user_app():
    return QApplication.instance() or QApplication([])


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


def test_observer_change_closes_outdated_axis_editor(user_window, user_app):
    window = user_window
    window.spot_plot.edit_axes()
    editor = window.spot_plot.axis_editor
    assert editor.isVisible()
    window.plane_slider.setValue(0)
    user_app.processEvents()
    assert not isValid(editor) or not editor.isVisible()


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
    assert window.compare_plot.figure._suptitle.get_text() == mode

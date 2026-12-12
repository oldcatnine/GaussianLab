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

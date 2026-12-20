"""大网格包围能量的后台计算、界面可见性、取消与关闭。"""
import threading
import time

import numpy as np
import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QSettings
from PySide6.QtWidgets import QApplication

from gaussian_lab import analysis, gui
from gaussian_lab.gui import Job, MainWindow
from gaussian_lab.model import Project
from gaussian_lab.optics import grid_radial_energy, simulate
from gaussian_lab.plot_export import capture_plot


def _wait(done):
    deadline = time.monotonic()+10
    while time.monotonic()<deadline and not done():
        QApplication.processEvents()
        time.sleep(.005)
    assert done()


@pytest.fixture
def window(monkeypatch,tmp_path):
    app=QApplication.instance() or QApplication([])
    prefs=QSettings(str(tmp_path/"界面.ini"),QSettings.IniFormat)
    monkeypatch.setattr(gui,"QSettings",lambda *a:prefs)
    desk=MainWindow(False,"2d")
    desk.auto_preview.setChecked(False)
    desk.confirm_project_replacement=lambda:True
    p=Project(grid=128,samples=17,elements=[],focus_refinement=0)
    desk.fill_project(p)
    desk.show()
    desk.job=Job("simulate",p)
    desk.job_done(simulate(p))
    desk.plane_slider.setValue(0)
    desk.workspace.setCurrentIndex(1)
    desk.bottom.setCurrentIndex(0)
    app.processEvents()
    # 复用观察面元数据，将只读强度替换成广播的测试面，不分配整个 1024² 体积。
    r=simulate(p)
    n=1024
    r.x=(np.arange(n)-n//2)*p.window/n
    v=np.exp(-2*(r.x/p.waist)**2).astype(np.float32)
    r.intensity=np.broadcast_to(v[:,None]*v,(len(r.z),n,n))
    r.project=r.project.clone()
    r.project.grid=n
    desk.result=r
    yield desk
    desk.close()
    desk.deleteLater()
    QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
    app.processEvents()


@pytest.fixture
def stalled(monkeypatch):
    """故意拖住第一次计算，还原取消与新请求到达时的时序。"""
    started=threading.Event()
    release=threading.Event()
    calls=[]

    def compute(field,x,*,cancel=None):
        calls.append((threading.current_thread(),cancel))
        if not started.is_set():
            started.set()
            if threading.current_thread() is not threading.main_thread() and not release.wait(6):
                raise ValueError("测试未及时释放工作线程")
        return grid_radial_energy(field,x,cancel=cancel)

    from gaussian_lab import charts
    monkeypatch.setattr(charts,"grid_radial_energy",compute)
    monkeypatch.setattr(analysis,"grid_radial_energy",compute,raising=False)
    yield started,release,calls
    release.set()


def test_latest_large_plane_wins_and_same_frame_reuses_curve(window,stalled):
    start,release,calls=stalled
    window.tabs.setCurrentIndex(3)
    _wait(start.is_set)
    assert calls[0][0] is not threading.main_thread()
    assert not window.energy_plot.figure.axes
    assert "包围能量" in window.energy_plot.figure.texts[0].get_text()
    assert capture_plot(window,"energy").args==(window.result,0)
    window.plane_slider.setValue(1)
    window.plane_slider.setValue(3)
    window.draw_plane()
    assert calls[0][1].is_set()
    assert window.energy_request.pending
    release.set()
    _wait(lambda:window.analysis._running is None)
    assert len(calls)==2 and not window.energy_request.pending
    ax=window.energy_plot.ax
    assert ax is not None and f"{window.result.z[3]*1e3:.2f}" in ax.get_title()
    window.energy_plot.set_axis_ranges(0,{"x":(10,50)})
    window.draw_plane()
    assert window.energy_plot.ax is ax and window.analysis._running is None
    window.plane_slider.setValue(4)
    _wait(lambda:window.analysis._running is None)
    assert len(calls)==3 and window.energy_plot.ax.get_xlim()==(10,50)
    window.tabs.setCurrentIndex(0)
    assert not window.energy_plot._energy_curves


def test_skipping_hidden_planes_and_resuming_after_compute_only(window,stalled):
    start,release,calls=stalled
    window.tabs.setCurrentIndex(3)
    _wait(start.is_set)
    window.display_mode.setCurrentIndex(window.display_mode.findData("none"))
    assert calls[0][1].is_set()
    release.set()
    _wait(lambda:window.analysis._running is None)
    assert not window.energy_request.pending and not window.energy_plot.figure.axes
    window.display_mode.setCurrentIndex(window.display_mode.findData("2d"))
    _wait(lambda:window.energy_plot.ax is not None)
    assert len(calls)==2
    window.workspace.setCurrentIndex(2)
    assert not window.energy_plot._energy_curves


def test_playback_waits_for_slow_energy_without_blocking_manual_changes(window,stalled):
    start,release,calls=stalled
    window.workspace.setCurrentIndex(0)
    window.tabs.setCurrentIndex(3)
    _wait(start.is_set)
    window.toggle_play()
    window.advance_plane()
    assert window.plane_slider.value()==0 and not calls[0][1].is_set()
    window.toggle_play()
    window.plane_slider.setValue(2)
    assert calls[0][1].is_set()
    release.set()
    _wait(lambda:window.energy_plot.ax is not None)
    window.advance_plane()
    assert window.plane_slider.value()==3


def _show_pair(window, same_plane=False):
    r=window.result
    window.comparison=(r,0,r,0 if same_plane else 1,window.compare_mode.currentText())
    window.bottom.setCurrentIndex(window.compare_tab)
    window.compare_view.setCurrentIndex(2)


def test_pair_survives_export_snapshot_switch_and_reentry(window,stalled):
    start,release,calls=stalled
    _show_pair(window)
    _wait(start.is_set)
    assert calls[0][0] is not threading.main_thread() and not window.compare_plot.figure.axes
    snapshot=capture_plot(window,"compare")
    assert snapshot.args==(*window.comparison,2)
    window.bottom.setCurrentIndex(0)
    assert calls[0][1].is_set()
    release.set()
    _wait(lambda:window.analysis._running is None)
    assert not window.compare_plot.figure.axes
    window.bottom.setCurrentIndex(window.compare_tab)
    _wait(lambda:len(window.compare_plot._energy_curves)==2)
    assert len(calls)==3
    window.draw_comparison()
    assert window.analysis._running is None
    window.compare_plot.edit_axes()
    editor=window.compare_plot.axis_editor
    window.compare_view.setCurrentIndex(1)
    assert not editor.isVisible() and not window.compare_plot._energy_curves
    assert "剖面" in window.compare_plot.figure.axes[0].get_ylabel()
    assert snapshot.args[-1]==2
    window.compare_view.setCurrentIndex(2)
    window.clear_comparison()
    _wait(lambda:window.analysis._running is None)
    assert not window.compare_plot.figure.axes


def test_pair_identical_sources_compute_once_and_close_waits_for_cancel(window,stalled):
    start,release,calls=stalled
    _show_pair(window,True)
    _wait(start.is_set)
    release.set()
    _wait(lambda:window.analysis._running is None)
    assert len(calls)==1 and len(window.compare_plot.figure.axes[0].lines)==2
    window.clear_comparison()
    start.clear()
    release.clear()
    window.compare_view.setCurrentIndex(1)
    _show_pair(window)
    _wait(start.is_set)
    unblock=threading.Timer(.1,release.set)
    unblock.start()
    window.close()
    unblock.join()
    assert calls[-1][1].is_set()
    assert window.analysis._running is None and not window.analysis._pending
    assert not window.compare_request.pending


def test_large_plot_failure_never_overwrites_longitudinal_message(window,monkeypatch):
    note=window.longitudinal_note.text()

    def fail(*a,**k):
        raise ValueError("模拟能量分组失败")

    monkeypatch.setattr(analysis,"grid_radial_energy",fail,raising=False)
    window.tabs.setCurrentIndex(3)
    _wait(lambda:window.analysis._running is None)
    assert "模拟能量分组失败" in window.status.text()
    assert "失败" in window.energy_plot.figure.texts[0].get_text()
    assert window.longitudinal_note.text()==note and not window.energy_request.pending
    monkeypatch.setattr(analysis,"grid_radial_energy",grid_radial_energy)
    window.draw_plane()
    _wait(lambda:window.energy_plot.ax is not None)


@pytest.mark.parametrize("size",[(0,410),(520,0),(0,0)])
def test_transient_empty_resize_preserves_invertible_axes(window,size):
    """分隔条在布局期间暂时给隐藏画布分配零宽或零高。"""
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QResizeEvent
    from gaussian_lab.charts import PlotCanvas
    chart=PlotCanvas()
    previous=chart.get_width_height()
    chart.resizeEvent(QResizeEvent(QSize(*size),chart.size()))
    assert chart.get_width_height()==previous
    chart.schematic(window.result,1)
    assert chart._cursor is not None
    chart.resizeEvent(QResizeEvent(QSize(493,308),QSize(*size)))
    assert min(chart.get_width_height())>0
    chart.schematic(window.result,2)
    assert chart._cursor.get_xdata()[0]==window.result.z[2]*1e3
    chart.close()


def test_return_to_2d_after_new_result_restores_live_observer(window):
    """在结果分析页完成下一次求解，返回光路后必须能移动橙色观察线。"""
    p=Project(grid=128,samples=17,waist=.00038,elements=[],focus_refinement=0)
    window.fill_project(p)
    window.job=Job("simulate",p)
    window.job_done(simulate(p))
    QApplication.processEvents()
    window.workspace.setCurrentIndex(0)
    window.plane_slider.setValue(4)
    QApplication.processEvents()
    plot=window.schematic_plot
    assert min(plot.get_width_height())>0 and plot._cursor is not None
    assert plot._cursor.get_xdata()[0]==pytest.approx(window.result.z[4]*1e3)


def test_pending_explicit_pair_is_independent_of_other_full_result(window,stalled):
    """A/B 已固定两个快照，单独刷新当前结果不应清空这组对比图。"""
    start,release,calls=stalled
    _show_pair(window)
    _wait(start.is_set)
    comparison=window.comparison
    p=window.read_project()
    window.job=Job("simulate",p)
    window.job_done(simulate(p))
    release.set()
    _wait(lambda:window.analysis._running is None)
    assert window.comparison is comparison
    assert len(window.compare_plot.figure.axes)==1
    assert len(window.compare_plot.figure.axes[0].lines)==2
    assert not calls[0][1].is_set()


@pytest.mark.parametrize("view",[1,2])
def test_overlapping_pair_uses_distinguishable_lines(window,view):
    plot=window.compare_plot
    r=window.result
    plot.compare(r,0,r,0,"共用观察面",view=view)
    a,b=plot.figure.axes[0].lines
    assert a.get_linestyle()!=b.get_linestyle()
    np.testing.assert_array_equal(a.get_ydata(),b.get_ydata())

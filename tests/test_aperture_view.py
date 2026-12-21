"""圆孔试算的界面交互、快照和队列行程。"""
import json
import threading
import time
from types import SimpleNamespace

import numpy as np
import pytest
from PySide6.QtCore import QCoreApplication,QEvent
from PySide6.QtWidgets import QApplication, QMessageBox

from gaussian_lab.diagnostics import DiagnosticDialog
from gaussian_lab.gui import MainWindow
from gaussian_lab.model import Element,Project,load_project
from gaussian_lab.optics import simulate


def _wait(predicate):
    until=time.monotonic()+20
    while not predicate() and time.monotonic()<until:
        QApplication.processEvents()
        time.sleep(.01)
    assert predicate()


@pytest.fixture
def lab():
    app=QApplication.instance() or QApplication([])
    desk=MainWindow(False,"2d")
    desk.auto_preview.setChecked(False)
    desk.confirm_project_replacement=lambda:True
    errors=[]
    desk.show_error=errors.append
    result=simulate(Project(grid=256,samples=17,focus_refinement=0,
                            elements=[Element(z=.1,clear_diameter=.0006)]))
    d=DiagnosticDialog(desk,result,current_index=0)
    d.show()
    app.processEvents()
    yield desk,d,result
    d.close()
    d.deleteLater()
    desk.close()
    desk.deleteLater()
    QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
    app.processEvents()
    assert not errors


def _open(d):
    assert d.aperture_view is None
    assert d.tabs.tabText(d.tabs.indexOf(d._aperture_tab))=="圆孔试算"
    d.tabs.setCurrentWidget(d._aperture_tab)
    v=d.aperture_view
    _wait(lambda:v.report is not None)
    assert v.position.currentData()==0
    return v


def test_select_diameter_goal_and_position_uses_same_plane_until_changed(lab):
    desk,d,r=lab
    before=r.project.clone()
    v=_open(d)
    report=v.report
    v.diameter.setValue(.9)
    assert v.measurement.fraction==pytest.approx(1-np.exp(-2),abs=.005)
    assert "本面" in v.reading.text() and "入口" in v.reading.text()
    assert v.use_button.isEnabled()
    expected=v.measurement.recommended_m
    v.use_button.click()
    assert v.diameter.value()==round(expected*1e3,6)
    assert v.measurement.met and not v.use_button.isEnabled()
    v.goal.setValue(80.)
    assert v.report is report and v.queue._running is None
    assert v.use_button.isEnabled()
    v.pick_diameter(SimpleNamespace(inaxes=v.chart.ax,xdata=.750404,button=1))
    assert v.diameter.value()==.750404 and v.measurement.diameter_m==.000750404
    v.pick_diameter(SimpleNamespace(inaxes=v.chart.ax,xdata=-3,button=1))
    assert v.diameter.value()==.750404
    v.chart.set_axis_ranges(0,{"x":(.35,1.02)})
    v.goal.setValue(86.)
    assert v.chart.ax.get_xlim()==pytest.approx((.35,1.02))
    k=int(np.searchsorted(r.z,.1))
    v.position.setCurrentIndex(v.position.findData(k))
    assert v.report is None and not v.use_button.isEnabled()
    _wait(lambda:v.report is not None)
    assert v.report.z_m==.1 and "元件之后" in v.note.text()
    v.basis.setCurrentIndex(v.basis.findData("input"))
    assert v.measurement.recommended_m is None and "透过" in v.advice.text()
    assert not v.use_button.isEnabled()
    assert v.diameter.value()==.750404 and "入口" in v.chart.ax.get_ylabel()
    assert r.project==before
    d.tabs.setCurrentWidget(d._coupling_tab)
    d.tabs.setCurrentWidget(d._aperture_tab)
    assert d.aperture_view is v and v.report is not None


def test_preview_and_two_kinds_of_aperture_export_keep_original_values(lab,tmp_path):
    desk,d,r=lab
    r.provenance["quality"]="preview"
    v=_open(d)
    v.diameter.setValue(.833333)
    snap=v.capture_plot()
    assert snap.preview and snap.key=="aperture" and "快速预览" in snap.title
    assert snap.args[-1][0]==pytest.approx(.833333)
    assert len(snap.args)==3
    desk.choose_path=lambda *a,**k:str(tmp_path/"试算.csv")
    v.csv_button.click()
    assert desk.export_task is not None and "取消" in v.csv_button.text()
    v.goal.setValue(50.)
    v.diameter.setValue(1.2)
    assert snap.args[-1][0]==pytest.approx(.833333)
    _wait(lambda:desk.export_task is None)
    info=json.loads((tmp_path/"试算.csv.meta.json").read_text(encoding="utf8"))
    assert info["reading"]["diameter_m"]==.000833333
    assert info["reading"]["target"]==.95
    assert info["provenance"]["quality"]=="preview"
    assert load_project(tmp_path/"试算.project.json")==r.project
    assert v.image_button.isEnabled() and "取消" not in v.csv_button.text()
    desk.choose_path=lambda *a,**k:str(tmp_path/"试算.png")
    v.image_button.click()
    assert desk.export_task is not None
    v.position.setCurrentIndex(v.position.findData(len(r.z)-1))
    _wait(lambda:desk.export_task is None and v.report is not None)
    assert (tmp_path/"试算.png").stat().st_size>5000


def test_delayed_old_aperture_is_ignored_and_closed_view_releases_data(lab,monkeypatch):
    from gaussian_lab import jobs
    desk,d,r=lab
    real=jobs.aperture_curve
    started=threading.Event()
    release=threading.Event()
    def stall(result,index,cancel):
        if index==0:
            started.set()
            release.wait(4)
        return real(result,index,cancel)
    monkeypatch.setattr(jobs,"aperture_curve",stall)
    d.tabs.setCurrentWidget(d._aperture_tab)
    v=d.aperture_view
    try:
        _wait(started.is_set)
        for i in [1,5,9]:
            v.position.setCurrentIndex(v.position.findData(i))
            assert not v.csv_button.isEnabled() and not v.image_button.isEnabled()
    finally:
        release.set()
    _wait(lambda:v.report is not None)
    assert v.report.z_m==r.z[9]
    d.close()
    assert v.result is None and v.report is None and v.queue._running is None
    assert not v.chart._energy_curves


def test_aperture_worker_cancel_preserves_existing_files(lab,tmp_path,monkeypatch):
    from gaussian_lab import export_worker as worker
    desk,d,r=lab
    view=_open(d)
    started=threading.Event()
    closed=threading.Event()
    def stalled(curve,path,reading,*,cancel=None,**kwargs):
        started.set()
        cancel.wait(6)
        closed.set()
        raise worker.Cancelled()
    monkeypatch.setattr(worker,"export_aperture",stalled)
    f=tmp_path/"原有.csv"
    f.write_bytes(b"kept")
    desk.choose_path=lambda *a,**k:str(f)
    desk.ask_question=lambda *a,**k:QMessageBox.Yes
    view.csv_button.click()
    _wait(started.is_set)
    assert "取消" in view.csv_button.text()
    view.csv_button.click()
    _wait(lambda:desk.export_task is None)
    assert closed.is_set() and f.read_bytes()==b"kept"
    assert "取消" in view.feedback.text()


def test_small_chart_legend_never_covers_low_transmission_trial(lab):
    _,d,r=lab
    v=_open(d)
    d.resize(640,540)
    k=int(np.searchsorted(r.z,.1))
    v.position.setCurrentIndex(v.position.findData(k))
    v.diameter.setValue(1.385)
    v.basis.setCurrentIndex(v.basis.findData("input"))
    _wait(lambda:v.report is not None)
    for _ in range(3):
        QApplication.processEvents()
    c=v.chart
    c.draw()
    ax=c.ax
    legend=ax.get_legend().get_window_extent(c.get_renderer())
    assert not legend.overlaps(ax.get_window_extent())
    assert legend.x0>=0 and legend.x1<=c.figure.bbox.width
    assert not legend.contains(*ax.transData.transform((v.diameter.value(),v.measurement.value*100)))
    assert "达标直径" not in [item.get_text() for item in ax.get_legend().get_texts()]
    v.goal.setValue(10.)
    assert "达标直径" in [item.get_text() for item in ax.get_legend().get_texts()]
    v.diameter.setValue(.01)
    assert "像素" in v.capture_plot().title

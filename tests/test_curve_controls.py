"""曲线显示设置需要与画布、图例、原始读数和独立导出保持一致。"""
from types import SimpleNamespace

import numpy as np
import pytest
from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from gaussian_lab.charts import PlotCanvas
from gaussian_lab.export_worker import ExportTask, _pack, _unpack
from gaussian_lab.model import Project
from gaussian_lab.optics import simulate
from gaussian_lab.plot_export import capture_plot


@pytest.fixture(scope="module")
def field():
    return simulate(Project(grid=128,samples=17,input_m2_x=1.2,input_m2_y=1.6))


@pytest.fixture
def chart():
    app = QApplication.instance() or QApplication([])
    plot = PlotCanvas()
    plot.resize(640,420)
    plot.show()
    app.processEvents()
    yield plot
    plot.close()
    plot.deleteLater()
    QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
    app.processEvents()


def legend(ax):
    return [t.get_text() for t in ax.legend_.get_texts()] if ax.legend_ else []


def test_profile_popup_filter_hover_and_redraw(chart,field):
    chart.profile(field,0)
    chart.draw()
    curves = chart.curves
    assert curves.button.isVisible()
    assert not curves.button.geometry().intersects(chart.axes_button.geometry())
    ax = chart.ax
    x,y = ax.lines
    data = np.copy(x.get_ydata())
    p,q = ax.transData.transform((0.,float(data.max())))
    evt = SimpleNamespace(inaxes=ax,x=p,y=q,xdata=0.,ydata=1.)
    chart.show_nearest_data(evt)
    assert chart.hover_data["label"] == "x 剖面"
    curves.button.click()
    pop = curves.popup
    assert pop.isVisible() and set(pop.checks)=={"x","y"}
    pop.checks["x"].click()
    assert not x.get_visible() and legend(ax)==["y 剖面"] and chart.hover_data is None
    chart.show_nearest_data(evt)
    assert chart.hover_data["label"]=="y 剖面"
    pop.checks["y"].click()
    assert not legend(ax) and "0/2" in curves.button.text()
    assert pop.isVisible()
    pop.show_all.click()
    assert len(legend(ax))==2 and not curves.hidden
    pop.solo["x"].click()
    assert legend(ax)==["x 剖面"]
    QTest.keyClick(pop,Qt.Key_Escape)
    assert not pop.isVisible()
    np.testing.assert_array_equal(x.get_ydata(),data)
    chart.profile(field,4)
    assert chart.ax is ax and not y.get_visible()
    chart.profile(field,3,(1.,field.volume_peak))
    assert legend(chart.ax)==["x 剖面"]
    chart.clear_data()
    assert not curves.button.isVisible() and not curves.entries
    chart.profile(field,1)
    assert legend(chart.ax)==["x 剖面"]


def test_beam_manual_axes_cursor_and_cached_background(chart,field):
    chart.beam(field,2)
    chart.draw()
    curves = chart.curves
    assert len(legend(chart.ax))==6
    curves.set_visible("manual-y",False)
    curves.set_visible("r86",False)
    curves.set_visible("cursor",False)
    assert chart._background is None
    chart.draw()
    saved = chart._background
    chart.beam(field,7)
    assert saved is not None and chart._background is saved
    assert not chart._cursor.get_visible()
    assert len(legend(chart.ax))==4 and "衍射 r86" not in legend(chart.ax)
    assert "y · 手动 M² 参考" not in legend(chart.ax)
    chart.beam(simulate(Project(grid=128,samples=17)),0)
    assert "manual-y" not in curves.entries and len(legend(chart.ax))==3
    chart.beam(field,0)
    assert len(legend(chart.ax))==4
    curves.reset()
    assert len(legend(chart.ax))==6


def test_compare_scopes_ignore_radius_text_and_images(chart,field):
    pair=(field,0,field,3,"同面")
    chart.compare(*pair,view=2)
    chart.curves.set_visible("b",False)
    chart.compare(field,7,field,5,"各自最小值",view=2)
    ax=chart.data_axes()[0]
    assert len(legend(ax))==1 and legend(ax)[0].startswith("A")
    chart.compare(*pair,view=1)
    assert legend(chart.data_axes()[0])==["A","B"]
    chart.curves.set_visible("a",False)
    chart.compare(*pair,view=0)
    assert not chart.curves.button.isVisible()
    chart.compare(*pair,view=1)
    assert legend(chart.data_axes()[0])==["B"]
    chart.curves.reset()
    chart.compare(*pair,view=2)
    assert len(legend(chart.data_axes()[0]))==1


def test_scan_secondary_axis_marker_and_warnings(chart):
    rows=[dict(value_m=v,min_r86_m=1e-4,probe_z_m=.07,probe_r86_m=8e-5,transmission=.8,status=s)
          for v,s in [(.1,"ok"),(.2,"error"),(.3,"ok")]]
    chart.scanning(rows,"lens")
    chart.curves.set_visible("transmission",False)
    chart.curves.set_visible("probe",False)
    assert legend(chart.ax)==["焦面最小 r86","失败点"]
    assert not chart.data_axes()[1].lines[0].get_visible()
    chart.mark_scan_point(1)
    assert chart._scan_marker.get_visible()
    chart.curves.set_visible("selection",False)
    chart.mark_scan_point(2)
    assert not chart._scan_marker.get_visible()
    chart.mark_scan_point(None)
    chart.curves.reset()
    assert not chart._scan_marker.get_visible()
    chart.mark_scan_point(0)
    assert chart._scan_marker.get_visible()


def test_independent_residual_and_marker_visibility(chart):
    x=np.linspace(0.,1.,20)
    chart.radial(x,x,x,x,x,x)
    residual=chart.data_axes()[1]
    chart.curves.set_visible("delta",False)
    assert not residual.lines[0].get_visible() and not residual.collections[0].get_visible()
    assert not residual.lines[-1].get_visible()
    assert residual.lines[1].get_visible() and chart.ax.lines[0].get_visible()
    chart.curves.set_visible("wide",False)
    assert legend(chart.ax)==["独立参考","二维 FFT"]
    chart.radial(x,x,x,x)
    assert not chart.data_axes()[1].lines[0].get_visible()


def test_power_and_alignment_guides_recover_without_affecting_other_views(chart,field):
    x=np.linspace(.0,.003,20)
    marks=[.7,77,95,1.3,False,3.,1.,100.]
    chart.aperture(x,np.linspace(0,1,20),marks)
    chart.curves.set_visible("minimum",False)
    chart.curves.set_visible("sample",False)
    assert legend(chart.ax)==["圆内功率","目标比例"]
    assert not chart._aperture_artists[2].get_visible()
    chart.mark_aperture([*marks[:3],np.nan,*marks[4:]])
    chart.curves.reset()
    assert "达标直径" not in legend(chart.ax)
    chart.mark_aperture(marks)
    assert "达标直径" in legend(chart.ax)
    chart.coupling(x,x,x)
    chart.curves.set_visible("y",False)
    assert "沿 y 移动" not in legend(chart.ax)
    chart.energy(field,0)
    chart.curves.set_visible("radius",False)
    chart.energy(field,3)
    assert not chart.ax.lines[2].get_visible() and chart.ax.lines[0].get_visible()
    chart.schematic(field,0)
    chart.curves.set_visible("upper",False)
    assert not chart.ax.lines[0].get_visible() and chart.ax.lines[1].get_visible()
    chart.spot(field,0)
    assert not chart.curves.button.isVisible()


def test_child_svg_freezes_curve_selection_at_click(chart,field,tmp_path):
    chart.profile(field,3)
    chart.curves.set_visible("x",False)
    w=SimpleNamespace(result=field,profile_plot=chart,plane_slider=SimpleNamespace(value=lambda:3),
                      lock_scale=SimpleNamespace(isChecked=lambda:False))
    snapshot=capture_plot(w,"profile")
    chart.curves.reset()
    _pack(snapshot,tmp_path)
    same=_unpack(tmp_path)
    assert same.hidden==snapshot.hidden and snapshot.hidden
    same._draw(chart)
    assert legend(chart.ax)==["y 剖面"]
    target=tmp_path/"仅纵剖面.svg"
    task=ExportTask(snapshot,target)
    task.start()
    task.join(60)
    assert not task.is_alive() and not task.error,task.error
    svg=target.read_text(encoding="utf8")
    assert "y 剖面" in svg and "x 剖面" not in svg
    assert 'id="curve-profile-y"' in svg and 'id="curve-profile-x"' not in svg


def test_narrow_profile_and_guide_visibility_after_resize(chart):
    from gaussian_lab.model import Mode
    r=simulate(Project(grid=128,samples=17,modes=[Mode("HG",0,1)]))
    chart.profile(r,9)
    chart.resize(277,199)
    QApplication.processEvents()
    chart.draw()
    title = chart.ax.title.get_window_extent()
    assert 0 <= title.xmin < title.xmax < chart.figure.bbox.width
    assert title.ymax < chart.figure.bbox.height - 27*chart.devicePixelRatioF()
    assert not chart.curves.button.geometry().intersects(chart.axes_button.geometry())
    chart.curves.button.click()
    chart.clear_data()
    assert chart.curves.popup is None
    chart.energy(r,3)
    chart.curves.set_visible("radius",False)
    assert "虚线" not in chart.ax.get_title()

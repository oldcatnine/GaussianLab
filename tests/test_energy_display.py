"""大网格包围能量图的显示、原始采样点查找及全量导出。"""
from types import SimpleNamespace
import weakref
import gc

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication, QToolTip

from gaussian_lab.charts import PlotCanvas
from gaussian_lab.optics import grid_radial_energy
from gaussian_lab.plot_export import PlotSnapshot


class _Plane(SimpleNamespace):
    """只提供显示一张合成面所需的数据，并支持弱引用。"""


@pytest.fixture
def canvas(monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(QToolTip,"showText",lambda *a:None)
    monkeypatch.setattr(QToolTip,"hideText",lambda *a:None)
    chart = PlotCanvas()
    chart.resize(920,480)
    yield chart
    chart.clear_data()
    chart.close()
    chart.deleteLater()
    app.processEvents()


def _signals(n=1024):
    x = (np.arange(n)-n//2)*.006/n
    axis = x/.00058
    spot = np.exp(-axis**2*2)
    image = spot[:,None]*spot
    annulus = np.hypot(axis[:,None],axis)
    ring = np.exp(-((annulus-1.4)/.023)**2)
    pair = [image,ring]
    radii = [grid_radial_energy(img,x) for img in pair]
    r86 = [r[np.searchsorted(f,.86)] for r,f in radii]
    return _Plane(project=SimpleNamespace(grid=n,window=.006),x=x,intensity=pair,r86=r86,
                  z=(0,.01),transmission=(1.,.8)), radii


def _move(chart, x, y):
    ax = chart.ax
    sx,sy = ax.transData.transform((x,y))
    chart.show_nearest_data(SimpleNamespace(x=sx,y=sy,xdata=x,ydata=y,inaxes=ax))
    return chart.hover_data


def test_bounded_energy_display_preserves_measurements_and_zoom(canvas):
    r, data = _signals()
    canvas.energy(r,0)
    canvas.draw()
    line = canvas.ax.lines[0]
    x,y = data[0][0]*1e6, data[0][1]*100
    xs,ys = line.get_data()
    assert 500 < len(xs) < 9000 < len(x)
    # 乘 10⁶ 后两个相邻双精度半径可能相同，按横纵坐标对核查来源。
    raw = np.rec.fromarrays((x,y),names="radius,percent")
    shown = np.rec.fromarrays((xs,ys),names="radius,percent")
    np.testing.assert_array_equal(raw[np.searchsorted(raw,shown)],shown)
    for f in (50,86,95,100):
        assert xs[np.searchsorted(ys,f)]==x[np.searchsorted(y,f)]
    assert (xs[0],xs[-1])==(x[0],x[-1])
    # 窄范围重新从全体采样点截取，不能放大稀疏折线的插值。
    lo,hi = x[13000],x[13200]
    canvas.set_axis_ranges(0,{"x":(lo,hi)})
    canvas.draw()
    xs = line.get_xdata()
    assert np.isin(x[13000:13201],xs).all()
    canvas.set_axis_ranges(0,{"x":None})
    canvas.draw()
    assert canvas.ax.get_xlim()[0]==0
    canvas.energy(r,1)
    canvas.draw()
    assert line is canvas.ax.lines[0]
    xs,ys = line.get_data()
    assert xs[np.searchsorted(ys,86)]==pytest.approx(r.r86[1]*1e6)
    assert len(xs)<9000 and ys[-1]==100
    assert np.max(np.diff(ys)) >= np.max(np.diff(data[1][1]*100))*.99


def test_energy_hover_uses_undrawn_samples_without_transforming_entire_curve(canvas,monkeypatch):
    r,data = _signals()
    x,y = data[0][0]*1e6,data[0][1]*100
    canvas.energy(r,0)
    canvas.draw()
    visible = canvas.ax.lines[0].get_xdata()
    inside = x<canvas.ax.get_xlim()[1]
    hidden = np.flatnonzero(inside & ~np.isin(x,visible))
    assert len(hidden)>1500
    direct = canvas.ax.transData.transform
    counts = []

    def inspect(points):
        counts.append(len(points))
        return direct(points)

    monkeypatch.setattr(canvas.ax.transData,"transform",inspect)
    for i in hidden[::max(1,len(hidden)//9)]:
        found = _move(canvas,x[i],y[i])
        assert found is not None and (found["x"],found["y"])==(x[i],y[i])
    assert max(counts)<len(x)//6
    assert _move(canvas,80,92) is None
    canvas.clear_data()
    assert not canvas._energy_curves and canvas.hover_data is None


@pytest.mark.parametrize("view",["energy","compare"])
def test_nearest_matches_all_points_for_zoomed_steep_and_flat_regions(canvas,view):
    r,data = _signals()
    if view=="energy":
        canvas.energy(r,1)
        pairs=[(data[1][0]*1e6,data[1][1]*100,"包围能量")]
        ax=canvas.ax
    else:
        canvas.compare(r,0,r,1,"当前面",view=2)
        ax=canvas.figure.axes[0]
        pairs=[(x*1e3,y*100,ax.lines[i].get_label()) for i,(x,y) in enumerate(data)]
    for limits in ({},{"y":(15,85)},{"x":tuple(v*(1 if view=="energy" else .001) for v in (790,840)),"y":(0.,100.)}):
        if limits:
            canvas.set_axis_ranges(0,limits)
        canvas.draw()
        assert all(len(line.get_xdata())<9000 for line in ax.lines if line.get_transform() is ax.transData)
        display=[ax.transData.transform(np.column_stack((x,y))) for x,y,_ in pairs]
        for curve in display:
            on_screen=np.flatnonzero((curve[:,0]>ax.bbox.x0+5)&(curve[:,0]<ax.bbox.x1-5)&
                                     (curve[:,1]>ax.bbox.y0+5)&(curve[:,1]<ax.bbox.y1-5))
            for k in on_screen[::max(1,len(on_screen)//6)]:
                px,py = curve[k]+(2.35,-1.3)
                candidates=[]
                for pts,(x,y,label) in zip(display,pairs):
                    d = np.hypot(pts[:,0]-px,pts[:,1]-py)
                    i = int(np.argmin(d))
                    candidates.append((d[i],(x[i],y[i],label)))
                expected=min(candidates,key=lambda item:item[0])[1]
                canvas.show_nearest_data(SimpleNamespace(x=px,y=py,inaxes=ax))
                got=canvas.hover_data
                assert (got["x"],got["y"],got["label"])==expected


def test_background_snapshot_keeps_full_energy_data_and_releases_old_plot(canvas):
    r,data = _signals()
    canvas.energy(r,0)
    saved = next(iter(canvas._energy_curves.values()))
    pointer = weakref.ref(saved.x)
    del saved
    canvas.profile(r,0)
    gc.collect()
    assert pointer() is None and not canvas._energy_curves
    snap=PlotSnapshot("energy",(r,1),(),False,"测试")
    snap._draw(canvas)
    np.testing.assert_array_equal(canvas.ax.lines[0].get_xdata(),data[1][0]*1e6)
    np.testing.assert_array_equal(canvas.ax.lines[0].get_ydata(),data[1][1]*100)


def test_display_bound_preserves_steps_plateaus_and_thresholds():
    from gaussian_lab.rendering import EnergyCurve
    x = np.linspace(0,1,125000)
    fraction = np.floor(x*200)/800
    fraction[41000:] += .45
    fraction[57211:] += .30
    curve=EnergyCurve(x,fraction,1.)
    for xlim,ylim in [((0,1),(0,100)),((.1,.92),(5,90)),((.29,.38),(18,38)),
                      ((.05,.09),(94,96)),((1.2,2.),(11,21))]:
        xx,yy = curve.visible(xlim,ylim)
        k = x.searchsorted(xx)
        assert len(xx)<=4*(curve.BINS+1)+6
        assert (k[0],k[-1])==(0,len(x)-1) and (np.diff(k)>0).all()
        np.testing.assert_array_equal(curve.y[k],yy)
        assert np.isin(curve.y.searchsorted([50.,86.,95.,100.]),k).all()
        # 若非相邻原始点，视野内未绘制区段在两个方向上都不能跨过一个分格。
        inside=(xx>=xlim[0]) & (xx<=xlim[1]) & (yy>=ylim[0]) & (yy<=ylim[1])
        check=inside[1:] & inside[:-1] & (np.diff(k)>1)
        assert (np.diff(xx)[check]<=(xlim[1]-xlim[0])/curve.BINS+1e-12).all()
        assert (np.diff(yy)[check]<=(ylim[1]-ylim[0])/curve.BINS+1e-12).all()
        if xlim==(.29,.38):
            assert 40999 in k and 41000 in k


def test_compressed_view_limits_candidate_blocks_and_keeps_first_tie(canvas,monkeypatch):
    r,data=_signals()
    canvas.energy(r,0)
    canvas.set_axis_ranges(0,{"x":(0.,1e9),"y":(0.,1e7)})
    canvas.draw()
    counts=[]
    transform=canvas.ax.transData.transform
    def inspect(points):
        counts.append(len(points))
        return transform(points)
    monkeypatch.setattr(canvas.ax.transData,"transform",inspect)
    i=87654
    x,y=data[0][0][i]*1e6,data[0][1][i]*100
    got=_move(canvas,x,y)
    assert (got["x"],got["y"])==(x,y)
    assert 1<len(counts) and max(counts)<=8192


def test_comparison_export_uses_two_full_energy_curves(canvas):
    r,data = _signals()
    snap=PlotSnapshot("compare",(r,0,r,1,"指定面",2),(),False,"双曲线")
    snap._draw(canvas)
    for line,(x,fraction) in zip(canvas.figure.axes[0].lines,data,strict=True):
        np.testing.assert_array_equal(line.get_xdata(),x*1e3)
        np.testing.assert_array_equal(line.get_ydata(),fraction*100)

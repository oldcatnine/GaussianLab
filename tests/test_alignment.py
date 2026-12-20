"""二维对准扫描的解析基准、非对称光场、采样范围、取消和导出。"""
import csv
import json
import threading

import numpy as np
import pytest

from gaussian_lab import coupling
from gaussian_lab.model import Element, Mode, Project, load_project
from gaussian_lab.optics import Cancelled, simulate
from gaussian_lab.storage import paired_export_paths


def _solve(**kwargs):
    return simulate(Project(grid=256,samples=17,focus_refinement=0,**kwargs))


@pytest.fixture(scope="module")
def entrance():
    return _solve(elements=[])


@pytest.mark.parametrize("span",[3.,.5,.1])
def test_displaced_map_preserves_absolute_position_and_current_cut(entrance,span):
    """偏心入口高斯的解析投影检查 x/y 次序、原点、复合效率及采样间隔。"""
    b = 300e-6
    report = coupling.CouplingStudy(entrance).evaluate_map((0,2*b,120e-6,-60e-6,span))
    grid = report.alignment
    assert grid.total.shape == (61,61)
    assert grid.shift_m[0] == pytest.approx(-b*span)
    assert grid.shift_m[30] == 0.
    assert grid.total[30,30] == report.total
    x = grid.shift_m[None,:]+report.offsets_m[0]
    y = grid.shift_m[:,None]+report.offsets_m[1]
    a = entrance.project.waist
    expected = (2*a*b/(a*a+b*b))**2*np.exp(-2*(x*x+y*y)/(a*a+b*b))
    np.testing.assert_allclose(grid.total,expected,rtol=1e-10,atol=1e-12)
    if span == 3:
        np.testing.assert_allclose(grid.total[30],report.x_total[::2],atol=1e-13)
        np.testing.assert_allclose(grid.total[:,30],report.y_total[::2],atol=1e-13)
        assert grid.best_rc == (32,26) and not grid.boundary
        np.testing.assert_allclose(report.best_offsets_m,(0,0),atol=1e-16)
    if span == .1:
        assert grid.boundary and grid.best_rc == (60,0)


def test_hg11_has_four_peaks_despite_two_dark_center_lines(monkeypatch):
    """等宽 HG11 与基模的效率为 u²v² exp(−u²−v²)，峰值为 exp(−2)。"""
    result = _solve(elements=[],modes=[Mode("HG",1,1)])
    study = coupling.CouplingStudy(result)
    simple = study.evaluate((0,.0009,0,0))
    assert simple.alignment is None and max(simple.x_total.max(),simple.y_total.max())<1e-22
    monkeypatch.setattr(coupling,"reconstruct_plane",lambda *a:pytest.fail("同面有缓存时不应重建"))
    report = study.evaluate_map((0,.0009,0,0,3.))
    grid = report.alignment
    u = grid.shift_m/450e-6
    one = u**2*np.exp(-u**2)
    np.testing.assert_allclose(grid.total,np.outer(one,one),atol=2e-13)
    assert grid.best_rc == (20,20)
    assert grid.total[grid.best_rc] == pytest.approx(np.exp(-2))
    assert not grid.boundary
    np.testing.assert_allclose(report.best_offsets_m,[-450e-6,-450e-6])


def test_off_axis_complex_field_matches_independent_direct_sum():
    result = _solve(elements=[Element(clear_diameter=.001,spherical_waves=.08)],
                    modes=[Mode("HG",1,0),Mode("HG",0,1,phase_deg=71)])
    i = len(result.z)-1
    b = .00028
    report = coupling.CouplingStudy(result).evaluate_map((i,2*b,93e-6,-110e-6,3))
    field,_,_ = coupling.reconstruct_plane(result.project,result.z[i],result.x)
    xx,yy = np.meshgrid(result.x,result.x)
    grid = report.alignment
    for row,col in [(1,58),(17,33),(30,30),(41,18),grid.best_rc]:
        x = report.offsets_m[0]+grid.shift_m[col]
        y = report.offsets_m[1]+grid.shift_m[row]
        g = np.exp(-((xx-x)**2+(yy-y)**2)/b**2)
        eta = abs(np.sum(g*field))**2 / (np.sum(g*g)*np.sum(abs(field)**2))
        assert grid.total[row,col] == pytest.approx(eta*report.transmission,abs=1e-13)


def test_map_export_preserves_invalid_regions_and_exact_peak(entrance,tmp_path):
    report = coupling.CouplingStudy(entrance).evaluate_map((0,.0016,0.,.00021,3.))
    data = report.alignment
    assert np.isnan(data.total[0,0]) and np.isfinite(data.total[30,30])
    path = tmp_path/"接收位置.csv"
    coupling.export_coupling_map(report,path)
    _,project,meta = paired_export_paths(path)
    assert load_project(project)==report.project
    with path.open(encoding="utf-8-sig",newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows)==61**2
    assert rows[0]["total"]=="" and rows[0]["valid"]=="0"
    assert float(rows[30*61+30]["total"])==report.total
    i,j = data.best_rc
    row = rows[i*61+j]
    assert float(row["dx_m"])==data.shift_m[j] and float(row["dy_m"])==data.shift_m[i]
    assert (float(row["x_m"]),float(row["y_m"]))==report.best_offsets_m
    info = json.loads(meta.read_text(encoding="utf8"))
    assert info["best_total"]==data.total[i,j]
    assert info["valid_points"]==np.isfinite(data.total).sum()
    assert info["step_m"]==pytest.approx(.00008)
    assert "采样" in info["definitions"]


def test_alignment_invalid_span_and_cancellation(entrance):
    study = coupling.CouplingStudy(entrance)
    for span in [0.,float("nan"),-1.,100.,.2]:
        with pytest.raises(ValueError):
            study.evaluate_map((0,.0009,0,0,span))
    stop = threading.Event()
    stop.set()
    with pytest.raises(Cancelled):
        study.evaluate_map((0,.0009,0,0,3.),stop)


def test_rounded_target_uses_same_window_check_as_receiver(entrance):
    """按钮将偏移取到 0.001 μm，数值舍入后仍要检查接收模的窗口覆盖。"""
    study = coupling.CouplingStudy(entrance)
    assert study.receiver_covered(.0009,0,0)
    assert not study.receiver_covered(.0009,entrance.x[-1],0)
    lo,hi = 0.,float(entrance.x[-1])
    for _ in range(36):
        mid = (lo+hi)/2
        if study.receiver_covered(.0009,mid,0):
            lo = mid
        else:
            hi = mid
    study.evaluate((0,.0009,lo,0))
    with pytest.raises(ValueError,match="99.9%"):
        study.evaluate((0,.0009,hi,0))


def test_local_map_skips_1db_refinement_and_full_width_warnings(entrance,monkeypatch):
    study = coupling.CouplingStudy(entrance)
    params = (0,.0016,.0005,0.)
    baseline = study.evaluate(params)
    assert any("越窗" in w for w in baseline.warnings)

    def unused(*args):
        pytest.fail("二维图不需要对单轴交点细分")

    monkeypatch.setattr(coupling._AxisProjection,"margin",unused)
    local = study.evaluate_map((*params,.1))
    assert np.isfinite(local.alignment.total).all()
    assert local.total == baseline.total
    assert not any("越窗" in w for w in local.warnings)
    assert not any(local.margins_m) and local.detail is None

"""用解析基模和对称性独立核对复振幅投影、容差与导出。"""
import csv
import json
import threading

import numpy as np
import pytest

from gaussian_lab import coupling
from gaussian_lab.model import Project, Mode, Element
from gaussian_lab.optics import simulate, Cancelled
from gaussian_lab.storage import paired_export_paths


def solve(**kwargs):
    return simulate(Project(grid=256, samples=17, focus_refinement=0, **kwargs))


@pytest.fixture(scope="module")
def field():
    return solve(elements=[])


@pytest.mark.parametrize("b,x,y", [(.45, 0, 0), (.3, .21, -.12), (.7, -.3, 0)])
def test_match_and_displacement(field, b, x, y):
    a = .45
    r = coupling.CouplingStudy(field).evaluate((0, 2*b*1e-3, x*1e-3, y*1e-3))
    def expected(dx, dy):
        return (2*a*b/(a*a+b*b))**2*np.exp(-2*(dx**2+dy**2)/(a*a+b*b))
    assert r.overlap == pytest.approx(expected(x, y), abs=1e-8)
    assert r.total == pytest.approx(r.overlap)
    d = r.shift_m*1e3
    for curve, ref in [(r.x_total, expected(x+d, y)), (r.y_total, expected(x, y+d))]:
        valid = np.isfinite(curve)
        np.testing.assert_allclose(curve[valid], ref[valid], atol=1e-5)
    if b==a:
        np.testing.assert_allclose(r.margins_m, a*1e-3*np.sqrt(np.log(10)/10), rtol=.002)


def test_defocus_requires_phase(field):
    p = field.project
    z = field.z[-1]
    zr = np.pi*p.waist**2/p.wavelength
    r = coupling.CouplingStudy(field).evaluate((len(field.z)-1, 2*p.waist, 0., 0.))
    assert r.overlap == pytest.approx(1/(1+(z/(2*zr))**2), abs=1e-9)


def test_aperture_and_odd_mode():
    f = solve(elements=[Element("aperture", 0., .0008, "A")])
    r = coupling.CouplingStudy(f).evaluate((0, .0009, 0., 0.))
    assert .6 < r.transmission < .9
    assert r.overlap == pytest.approx(r.transmission, abs=1e-10)
    assert r.total == pytest.approx(r.transmission**2)
    odd = solve(elements=[], modes=[Mode("HG", 1, 0)])
    h = coupling.CouplingStudy(odd).evaluate((0, .0009, 0., 0.))
    assert h.total < 1e-20 and h.margins_m == (None,)*4
    assert np.max(h.x_total) > .3 and np.max(h.y_total) < 1e-20


@pytest.mark.parametrize("args", [(0, 1e-6,0,0), (0,.0009,.00299,0), (0,0,0,0),
                                  (-1,.0009,0,0),(0,np.nan,0,0), (0,.0009,np.inf,0)])
def test_invalid_selection(field, args):
    with pytest.raises(ValueError):
        coupling.CouplingStudy(field).evaluate(args)


def test_cancel_cache_and_export(field, tmp_path, monkeypatch):
    study = coupling.CouplingStudy(field)
    stop = threading.Event()
    stop.set()
    with pytest.raises(Cancelled):
        study.evaluate((0,.0009,0,0), stop)
    r = study.evaluate((0,.0009,0,0))
    monkeypatch.setattr(coupling, "reconstruct_plane", lambda *args: pytest.fail("同一面不能重复传播"))
    assert study.evaluate((0,.0009,.0001,0)).total < r.total
    path = tmp_path/"耦合.csv"
    coupling.export_coupling(r,path)
    _, project, meta = paired_export_paths(path)
    assert project.is_file()
    record = json.loads(meta.read_text(encoding="utf8"))
    assert record["total"] == pytest.approx(1)
    with path.open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    assert len(rows)==121 and float(rows[60]["shift_m"])==0
    assert float(rows[60]["x_total"]) == pytest.approx(r.total)


def test_complex_field_and_off_axis_scan_match_direct_sum():
    f = solve(elements=[Element(clear_diameter=.001, spherical_waves=.075)],
              modes=[Mode("HG",1,0),Mode("HG",0,1,phase_deg=90)])
    i = len(f.z)-1
    b = .00032
    result = coupling.CouplingStudy(f).evaluate((i, 2*b, .00016, -.00009))
    field, _, _ = coupling.reconstruct_plane(f.project, f.z[i], f.x)
    xx, yy = np.meshgrid(f.x,f.x)
    for j in [12,43,60,99]:
        d = result.shift_m[j]
        for x,y,v in [(d,0,result.x_total[j]), (0,d,result.y_total[j])]:
            g = np.exp(-((xx-.00016-x)**2+(yy+.00009-y)**2)/b**2)
            value = abs(np.sum(g*field))**2/(np.sum(g*g)*np.sum(abs(field)**2))
            assert v == pytest.approx(value*f.transmission[i],abs=1e-13)


def test_edge_curve_and_preview_caution():
    f = solve(elements=[Element()])
    result = coupling.CouplingStudy(f).evaluate((f.focus_index,.0015,0,0))
    assert np.isnan(result.x_total[0]) and np.isfinite(result.x_total[60])
    assert any("入射光斑" in w for w in result.warnings)


@pytest.mark.parametrize("nx,ny,offset,expected", [
    (1, 0, 10., 1.08794339), (1, 0, -20., 2.1786074),
    (0, 1, 10., 1.08794339), (0, 1, -20., 2.1786074),
])
def test_first_db_crossing_before_odd_mode_dark_node(nx, ny, offset, expected):
    """奇模到等宽基模的效率为 u² exp(−u²)，u 是相对腰半径的位移。"""
    r = solve(elements=[], modes=[Mode("HG", nx, ny)])
    study = coupling.CouplingStudy(r)
    data = study.evaluate((0, 900e-6, offset*nx*1e-6, offset*ny*1e-6))
    toward_node = 2*ny + int(offset < 0)
    margin = data.margins_m[toward_node]
    assert margin is not None and 0 < margin < abs(offset)*1e-6
    assert margin*1e6 == pytest.approx(expected, abs=1e-5)
    u = (abs(offset)*1e-6-margin)/450e-6
    assert u*u*np.exp(-u*u) == pytest.approx(data.total*10**(-.1), rel=2e-7)
    assert len(data.x_total) == len(data.y_total) == 121


def test_coupling_distinguishes_field_truncation_from_receiver_coverage(tmp_path):
    """接收模完全落入窗口时，仍要标明入射场严重截断。"""
    r = solve(window=.0006, elements=[])
    report = coupling.CouplingStudy(r).evaluate((0, 200e-6, 0., 0.))
    assert any("边界" in w for w in report.warnings)
    image = r.intensity[0]
    expected = 1 - image[8:-8, 8:-8].sum(dtype=float)/image.sum(dtype=float)
    assert report.edge_fraction == pytest.approx(expected, rel=1e-6)
    path = tmp_path / "有限窗口.csv"
    coupling.export_coupling(report, path)
    info = json.loads(paired_export_paths(path)[2].read_text(encoding="utf8"))
    assert info["edge_fraction"] == pytest.approx(expected, rel=1e-6)
    assert info["warnings"] == list(report.warnings)
    assert "有限窗口" in info["definitions"]


def test_dark_mode_detail_shows_first_crossing_and_exports_it(tmp_path):
    """把中心附近暗点放大到可读范围，CSV 的原始步长保持不变。"""
    r = solve(elements=[], modes=[Mode("HG", 1, 0)])
    report = coupling.CouplingStudy(r).evaluate((0, 900e-6, 10e-6, 0.))
    shifts, x, y = report.plot_data(detail=True)
    assert len(shifts) >= 41 and 1.08 < shifts[-1] < 3
    assert shifts[0] == -shifts[-1] and shifts[len(x)//2] == 0
    u = (10 + shifts) / 450
    np.testing.assert_allclose(x, 100*u**2*np.exp(-u**2), atol=1e-11)
    assert y[len(y)//2] == pytest.approx(report.total*100)
    assert np.min(abs(x-report.total*100*10**(-.1))) < 1e-9
    path = tmp_path / "暗点.csv"
    coupling.export_coupling(report, path)
    detail = json.loads(paired_export_paths(path)[2].read_text(encoding="utf8"))["detail"]
    np.testing.assert_allclose(detail["shift_m"],shifts*1e-6)
    np.testing.assert_allclose(detail["x_total"],x/100)
    assert len(report.plot_data()[0]) == 121


def test_odd_dark_center_has_no_detail():
    r = solve(elements=[], modes=[Mode("HG", 1, 0)])
    report = coupling.CouplingStudy(r).evaluate((0, 900e-6, 0., 0.))
    assert report.detail is None

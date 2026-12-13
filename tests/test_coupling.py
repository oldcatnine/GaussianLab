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

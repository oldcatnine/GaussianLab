"""观察面圆孔试算的独立像素积分、解析解、反求和成组输出。"""
from dataclasses import replace
from types import SimpleNamespace
import csv
import json
import threading

import numpy as np
import pytest

from gaussian_lab.aperture import aperture_curve, export_aperture
from gaussian_lab.model import Project, Element, Mode, load_project
from gaussian_lab.optics import Cancelled, grid_radial_energy, simulate
from gaussian_lab.storage import paired_export_paths


@pytest.fixture(scope="module")
def field():
    return simulate(Project(grid=256,samples=17,elements=[Element(z=.1,clear_diameter=.00055)],
                            modes=[Mode("HG",0,1),Mode("HG",1,0,phase_deg=62)],focus_refinement=0))


def _direct(result,k,diameter):
    q=np.add.outer(result.x**2,result.x**2)
    plane=np.asarray(result.intensity[k],dtype=float)
    return float(plane[q <= (diameter/2)**2].sum()/plane.sum())


@pytest.mark.parametrize("location",["before","at","after"])
def test_thresholds_match_independent_mask_on_complex_input(field,location):
    k={"before":0,"at":int(np.searchsorted(field.z,.1)),"after":-1}[location]%len(field.z)
    c=aperture_curve(field,k)
    assert c.z_m==field.z[k] and c.transmission==field.transmission[k]
    dx=field.project.window/field.project.grid
    for d in (dx,16*dx,np.nextafter(16*dx,0.),np.nextafter(16*dx,np.inf),
              2*np.hypot(8*dx,6*dx),.00055,.0008,.0011,field.project.window):
        p=c.evaluate(d)
        actual=_direct(field,k,d)
        assert p.fraction==pytest.approx(actual,abs=3e-14)
        assert p.collected==pytest.approx(actual*field.transmission[k],abs=3e-14)
        assert p.collected+p.rejected==pytest.approx(c.transmission,abs=3e-14)
    if location=="at":
        assert c.evaluate(.00055).fraction==pytest.approx(1.)
        assert c.transmission<.6
        assert any("元件之后" in text for text in c.warnings)


def test_ideal_gaussian_radius_and_entrance_pupil_agree():
    p=Project(grid=512,samples=17,elements=[],focus_refinement=0)
    field=simulate(p)
    c=aperture_curve(field,0)
    r=c.evaluate(2*p.waist,.95)
    assert r.fraction==pytest.approx(1-np.exp(-2),abs=.0015)
    assert r.recommended_m==pytest.approx(p.waist*np.sqrt(-2*np.log(.05)),rel=.002)
    limited=simulate(replace(p,elements=[Element(kind="aperture",z=0.,value=r.diameter_m)]))
    assert r.collected==pytest.approx(limited.transmission[0],abs=2e-8)
    assert not r.met and not r.reason
    assert c.evaluate(r.recommended_m,.95).met


@pytest.mark.parametrize("basis",["plane","input"])
def test_minimum_diameter_rounds_up_and_previous_nanometre_fails(field,basis):
    c=aperture_curve(field,len(field.z)-1)
    assert .98<_direct(field,-1,field.project.window)<.99
    ceiling=.99*(c.transmission if basis=="input" else 1.)
    assert "窗口" in c.evaluate(.0005,ceiling,basis).reason
    for goal in (.1,.5,.86,.95,.98):
        target=goal*(c.transmission if basis=="input" else 1.)
        measurement=c.evaluate(.0005,target,basis)
        d=measurement.recommended_m
        assert d is not None
        ticks=round(d*1e9)
        assert d==ticks/1_000_000_000
        assert c.evaluate(d,target,basis).met
        assert not c.evaluate((ticks-1)/1_000_000_000,target,basis).met
        actual=_direct(field,-1,d)*(c.transmission if basis=="input" else 1.)
        assert actual>=target-3e-14


def test_unreachable_target_window_coverage_tiny_diameter_and_errors(field):
    c=aperture_curve(field,len(field.z)-1)
    over=c.evaluate(.0005,.99,"input")
    assert over.recommended_m is None and not over.met and "透过" in over.reason
    assert any("像素" in w for w in c.evaluate(1e-9).warnings)
    for d,goal,ref in [(0,.1,"plane"),(np.nan,.1,"plane"),(np.inf,.1,"input"),(.001,0.,"plane"),
                        (.001,1.1,"plane"),(.001,np.nan,"plane"),(.001,.5,"unknown")]:
        with pytest.raises(ValueError):
            c.evaluate(d,goal,ref)
    for index in [-1,len(field.z)]:
        with pytest.raises(ValueError,match="观察面"):
            aperture_curve(field,index)
    fake=SimpleNamespace(project=field.project,x=field.x,z=[0.],transmission=[1.],provenance={},
                         intensity=[np.ones((256,256))],elements=[],warnings=[])
    uniform=aperture_curve(fake,0)
    q=uniform.evaluate(.001,.99)
    assert q.recommended_m is None and "窗口" in q.reason
    assert uniform.edge_fraction==pytest.approx(1-(240/256)**2)
    assert any("边界" in w for w in uniform.warnings)
    assert any("窗口" in w for w in uniform.evaluate(.007).warnings)
    fake.intensity=[np.zeros((256,256))]
    with pytest.raises(ValueError,match="能量"):
        aperture_curve(fake,0)
    stop=threading.Event()
    stop.set()
    with pytest.raises(Cancelled):
        aperture_curve(field,0,stop)


def test_squared_profile_keeps_distinct_radii_even_when_sqrt_rounds_to_same_value():
    x=(np.arange(256)-128)*(.006/256)
    image=np.random.default_rng(47).random((256,256))
    q,f=grid_radial_energy(image,x,squared=True)
    unique,inv=np.unique(np.add.outer(x*x,x*x).ravel(),return_inverse=True)
    weights=np.bincount(inv,weights=image.ravel())
    np.testing.assert_array_equal(q,unique)
    np.testing.assert_allclose(f,np.cumsum(weights)/weights.sum(),rtol=3e-14)
    assert np.any(np.diff(np.sqrt(q))==0)
    for odd_axis in [np.linspace(-.5,.5,13),np.linspace(.01,.5,14)]:
        n=len(odd_axis)
        sq,_=grid_radial_energy(np.ones((n,n)),odd_axis,squared=True)
        np.testing.assert_array_equal(sq,np.unique(np.add.outer(odd_axis**2,odd_axis**2)))


def test_export_reopens_project_and_keeps_numerical_thresholds(field,tmp_path):
    c=aperture_curve(field,0)
    r=c.evaluate(.00055,.93,"input")
    path=tmp_path/"圆孔.csv"
    export_aperture(c,path,r)
    _,project,meta=paired_export_paths(path)
    assert load_project(project)==field.project
    info=json.loads(meta.read_text(encoding="utf8"))
    assert info["reading"]["recommended_m"]==r.recommended_m
    assert info["reading"]["collected"]==r.collected
    assert info["z_m"]==c.z_m and info["reading"]["basis"]=="input"
    assert info["nm_step"]==1 and "像素" in info["definitions"]
    with path.open(encoding="utf-8-sig",newline="") as stream:
        rows=list(csv.DictReader(stream))
    assert len(rows)==len(c.fraction)
    for i in (0,7,64,400,len(rows)-1):
        row=rows[i]
        assert float(row["radius_squared_m2"])==c.radius2_m2[i]
        assert float(row["plane_fraction"])==c.fraction[i]
        assert float(row["incident_fraction"])==c.fraction[i]*c.transmission
        d=float(row["diameter_m"])
        assert (d/2)**2>=c.radius2_m2[i]
    prior={p:p.read_bytes() for p in paired_export_paths(path)}
    stop=threading.Event()
    def cancel_after_first(*_):
        stop.set()
    with pytest.raises(Cancelled):
        export_aperture(c,path,r,cancel=stop,progress=cancel_after_first)
    assert all(p.read_bytes()==v for p,v in prior.items())


def test_fft_roundoff_and_axis_only_are_not_physical_power_gain(field):
    image=np.zeros((256,256),dtype=np.float32)
    image[128,128]=1.
    r=SimpleNamespace(project=field.project,x=field.x,z=[0.],provenance={},intensity=[image],
                      elements=[],warnings=[])
    for power in (1.+4*np.finfo(float).eps,1.-4*np.finfo(float).eps):
        r.transmission=[power]
        c=aperture_curve(r,0)
        assert c.transmission==1.
        p=c.evaluate(.0005,1.,"input")
        assert p.recommended_m==1e-9 and p.collected==1.
        assert any("中心像素" in w for w in p.warnings)
    for invalid in (1.02,-.001,np.nan):
        r.transmission=[invalid]
        with pytest.raises(ValueError,match="透过率"):
            aperture_curve(r,0)
    r.transmission=[0.]
    assert aperture_curve(r,0).evaluate(.001,.3,"input").recommended_m is None


def test_every_exported_diameter_includes_boundary_and_identifies_last_row(tmp_path):
    """部分平方半径开方后重合。标量回读应包含该组最后一行。"""
    n=512
    p=Project(grid=n,window=.007136,samples=17,elements=[])
    x=(np.arange(n)-n//2)*(p.window/n)
    view=SimpleNamespace(project=p,x=x,z=[0.],transmission=[.71],provenance={},
                         intensity=[np.ones((n,n),dtype=np.float32)],elements=[],warnings=[])
    c=aperture_curve(view,0)
    path=tmp_path/"圆环.csv"
    export_aperture(c,path,c.evaluate(.0005))
    with path.open(encoding="utf-8-sig",newline="") as stream:
        rows=list(csv.DictReader(stream))
    repeated=0
    for i,row in enumerate(rows):
        d=float(row["diameter_m"])
        assert (d/2)**2>=c.radius2_m2[i]
    for i,row in enumerate(rows):
        d=float(row["diameter_m"])
        last=i+1==len(rows) or (d/2)**2<c.radius2_m2[i+1]
        assert int(row["last_at_diameter"])==last
        if last:
            assert c._inside(d)==float(row["plane_fraction"])
        else:
            repeated+=1
    assert repeated>0

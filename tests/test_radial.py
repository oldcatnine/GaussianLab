"""解析高斯、圆瞳直接积分、精确成像及核验适用范围。"""
from math import pi

import numpy as np
import pytest
from scipy.special import j1

from gaussian_lab.model import Element, Mode, Project
from gaussian_lab.radial import beam_reference, ReferenceUnavailable


@pytest.mark.parametrize("family", ["HG", "LG"])
def test_free_space_uses_entry_axis_even_with_shifted_waist(family):
    p = Project(elements=[], waist_z=.34, modes=[Mode(family, amplitude=.38, phase_deg=73)])
    x = np.linspace(0, .001, 25)
    rayleigh = pi*p.waist**2/p.wavelength
    entry = 1+(.34/rayleigh)**2
    for z in (.0, .16, .34, .39):
        value = beam_reference(p, z, x)
        relative = 1+((z-p.waist_z)/rayleigh)**2
        expected = entry/relative * np.exp(-2*x**2/(p.waist**2*relative))
        np.testing.assert_allclose(value.intensity, expected, rtol=1e-13)
        assert value.throughput == 1. and value.method == "gaussian"
        assert value.order is None and value.change is None


@pytest.mark.parametrize("z", [.2, .27])
@pytest.mark.parametrize("f", [.2,-.2])
def test_truncated_gaussian_axis_has_closed_form(f, z):
    p = Project(elements=[Element("lens",0,f,clear_diameter=.001)])
    ref = beam_reference(p,z,[0])
    a = .0005
    exponent = 1/p.waist**2-1j*pi/p.wavelength*(1/z-1/f)
    expected = pi/(p.wavelength*z) * (-np.expm1(-exponent*a*a))/exponent
    assert ref.intensity[0] == pytest.approx(abs(expected)**2, rel=2e-11)
    assert ref.throughput == pytest.approx(-np.expm1(-2*(a/p.waist)**2))
    assert ref.method == "collins" and ref.order >= 64 and ref.change < 2e-8


def test_flat_pupil_airy_minimum():
    p = Project(waist=80, elements=[Element(z=0,value=.2,clear_diameter=.001)])
    argument = np.array([0.,1.,2.,3.8317059702075125,5.,7.])
    ref = beam_reference(p,.2,argument*p.wavelength*.2/(pi*.001))
    expected = (2*j1(argument[1:])/argument[1:])**2
    np.testing.assert_allclose(ref.intensity[1:]/ref.intensity[0], expected, atol=2e-10)


@pytest.mark.parametrize("coefficient", [-.075,0.,.075])
def test_original_reference_remains_independent(coefficient):
    from scripts.validate_radial_reference import Case, reference
    case = Case(spherical_waves=coefficient,z_m=.217)
    p = Project(elements=[Element(z=0, value=case.focal_m, clear_diameter=case.diameter_m,
                                  spherical_waves=coefficient)])
    x = np.arange(36)*1e-5
    expected, power = reference(case,x)
    result = beam_reference(p,case.z_m,x)
    np.testing.assert_allclose(result.intensity, expected, rtol=1e-9, atol=1e-12)
    assert result.throughput == pytest.approx(power)


def test_stop_and_inverted_double_magnification_image():
    # 物距 0.15 m、像距 0.30 m、焦距 0.10 m，对应放大率 −2。
    p = Project(elements=[Element("aperture",0,.0008),Element(z=.15,value=.10)],length=.45)
    x = np.array([0.,.0002,.00038,.00041,.001])
    stop = beam_reference(p,0,x)
    image = beam_reference(p,.45,2*x)
    expected = np.exp(-2*(x/p.waist)**2)*(x<=.0004)
    np.testing.assert_allclose(stop.intensity, expected)
    np.testing.assert_allclose(image.intensity, expected/4)
    assert image.method == stop.method == "image"
    assert image.change is None and image.order is None
    assert image.throughput == stop.throughput


def test_negative_b_reverses_axis_but_preserves_radial_intensity():
    # 两片透镜组成 −I 中继，后接正向自由传播，B 变号。
    a = Element("aperture",0,.0009)
    p = Project(elements=[a])
    x = np.linspace(0,.001,64)
    forward = beam_reference(p,.13,x)
    p.elements.extend([Element(z=.05,value=.05), Element(z=.15,value=.05)])
    relayed = beam_reference(p,.33,x)
    assert relayed.b_m == pytest.approx(-.13)
    np.testing.assert_allclose(relayed.intensity, forward.intensity, atol=1e-11)


def test_large_pupil_coincides_with_ideal_multiple_lens_path():
    p = Project(waist_z=-.04, elements=[Element(z=.02,value=-.31), Element(z=.15,value=.17)])
    x = np.linspace(0,.0003,48)
    ideal = beam_reference(p,.34,x)
    p.elements[1].clear_diameter = .22
    actual = beam_reference(p,.34,x)
    np.testing.assert_allclose(actual.intensity, ideal.intensity, rtol=3e-9, atol=1e-11)
    assert actual.throughput == 1.


def test_only_upstream_enabled_pupils_count():
    p = Project(elements=[Element("aperture",.18,.0012), Element(z=.1,clear_diameter=.001)])
    assert beam_reference(p,.05,[0]).method == "gaussian"
    assert beam_reference(p,.16,[0]).method == "collins"
    with pytest.raises(ReferenceUnavailable,match="圆瞳"):
        beam_reference(p,.18,[0])
    p.elements[0].enabled = False
    assert beam_reference(p,.28,[0]).method == "collins"
    p.modes = [Mode("LG",0,3)]
    with pytest.raises(ReferenceUnavailable,match="基模"):
        beam_reference(p,.28,[0])


def test_refuses_near_image_oscillations_and_unstable_quadrature(monkeypatch):
    p = Project(elements=[Element(clear_diameter=.001)])
    with pytest.raises(ReferenceUnavailable,match="振荡"):
        beam_reference(p,.100000001,[0,.002])
    import gaussian_lab.radial as radial
    monkeypatch.setattr(radial, "_integrate", lambda *args, **kw: np.array([float(args[0])]))
    with pytest.raises(ReferenceUnavailable,match="收敛"):
        beam_reference(p,.22,[0])


@pytest.mark.parametrize("z,x", [(-1,[0]),(.4001,[0]),(np.nan,[0]),(.2,[]),(.2,[np.inf]),(.2,[-1])])
def test_invalid_coordinates(z,x):
    with pytest.raises(ValueError):
        beam_reference(Project(),z,x)


def test_cancel_during_quadrature():
    ran = []
    def stop():
        ran.append(1)
        if len(ran) > 3:
            raise RuntimeError("终止测试")
    with pytest.raises(RuntimeError, match="终止测试"):
        beam_reference(Project(elements=[Element(clear_diameter=.001)]),.22,np.linspace(0,.001,512),
                       checkpoint=stop)

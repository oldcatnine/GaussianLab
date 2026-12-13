"""用逐段追迹和自适应积分交叉核验光线矩阵及分级求积的单圆瞳参考。"""
from math import cos, exp, expm1, hypot, pi, sin, sqrt
import cmath

import numpy as np
import pytest

from scipy.integrate import quad
from scipy.special import j0

from gaussian_lab.model import Element, Project
from gaussian_lab.radial import beam_reference


def trace(y, slope, start, lenses, stop):
    """在空气中逐段追迹，每个薄透镜使近轴斜率减去高度除焦距。"""
    for lens in lenses:
        assert lens.kind == "lens" and start <= lens.z <= stop
        y += (lens.z - start) * slope
        slope -= y / lens.value
        start = lens.z
    return y + (stop - start) * slope, slope


def evaluate(p):
    p.validate()
    z = p.length
    elements = sorted((e for e in p.elements if e.enabled), key=lambda e: e.z)
    i, = [k for k, e in enumerate(elements) if e.kind == "aperture" or e.clear_diameter]
    pupil = elements[i]
    a = (pupil.clear_diameter or pupil.value) / 2
    # 有限透镜的二次相位计入出瞳曲率，四次像差单独积分。
    before = elements[:i + int(pupil.kind == "lens")]
    after = elements[i + 1:]
    theta = p.wavelength / (pi * p.waist)
    w_in = hypot(p.waist, p.waist_z * theta)
    y1, s1 = trace(p.waist, 0., 0., before, pupil.z)
    y2, s2 = trace(-p.waist_z * theta, theta, 0., before, pupil.z)
    w = hypot(y1, y2)
    curvature = (y1 * s1 + y2 * s2) / w**2
    assert abs((y1 * s2 - y2 * s1) * pi / p.wavelength - 1) < 1e-12
    A, C = trace(1., 0., pupil.z, after, z)
    B, D = trace(0., 1., pupil.z, after, z)
    assert abs(A * D - B * C - 1) < 1e-12 and abs(B) > 1e-6
    # Collins 径向积分中 t 为归一化瞳半径。仅忽略模为 1 的公共及输出相位。
    alpha = (a / w)**2
    defocus = pi * a**2 * (curvature + A / B) / p.wavelength
    scale = 2 * pi * a**2 * w_in / (p.wavelength * B * w)
    radii = [n * 1e-6 for n in (0, 13, 36, 65, 97, 146, 207, 320, 480, 690)]
    intensities = []
    errors = []
    for r in radii:
        def integrand(t, trig):
            waves = sqrt(5) * pupil.spherical_waves * (6 * t**4 - 6 * t**2 + 1)
            phase = defocus * t**2 + 2 * pi * waves
            return t * exp(-alpha * t**2) * trig(phase) * j0(2 * pi * r * a * t / (p.wavelength * B))

        parts = []
        for trig in (cos, sin):
            val, err = quad(integrand, 0., 1., args=(trig,), epsabs=2e-14, epsrel=2e-13, limit=300)
            parts.append(scale * val)
            errors.append(abs(scale) * err)
        intensities.append(sum(v**2 for v in parts))
    if not pupil.spherical_waves:
        h = complex(alpha, -defocus)
        axis = abs(scale * (1 - cmath.exp(-h)) / (2 * h))**2
        assert abs(axis - intensities[0]) < 2e-12 * max(1., axis)
    return radii, np.array(intensities), -expm1(-2*alpha), max(errors)


def lens(z, f, d=None, c=0.):
    return Element("lens", z, f, "透镜", clear_diameter=d, spherical_waves=c)


def stop(z, d):
    return Element("aperture", z, d, "圆孔")


def case(name, wavelength_nm, waist_mm, waist_z, z, *elements):
    return Project(name=name, wavelength=wavelength_nm * 1e-9, waist=waist_mm * 1e-3,
                   waist_z=waist_z, length=z, elements=list(elements), samples=17, grid=512)


def cases():
    yield case("入口有限负透镜", 532, .33, .21, .165, lens(0., -.19, .00071))
    yield case("上游正透镜后圆孔", 1064, .41, -.22, .311, lens(.033, .28), stop(.145, .00053))
    yield case("单孔后负 B", 632.8, .36, .127, .68, stop(.06, .00082), lens(.35, .115))
    yield case("出瞳后傅里叶面", 780, .29, -.165, .405,
               lens(.044, -.33), lens(.14, .26, .00076), lens(.225, .18))
    for c in (.095, -.095):
        yield case(f"中间透镜球差 {c:+} λ", 589, .38, .123, .431,
                   lens(.021, -.26), lens(.129, .195, .00104, c), lens(.254, -.35))
    yield case("多透镜负 B 与负球差", 488, .28, -.08, .83,
               lens(.03, .3), lens(.13, -.15), lens(.18, -.21, .0006, -.067),
               lens(.45, .108), lens(.69, -.28))


@pytest.mark.filterwarnings("error::scipy.integrate.IntegrationWarning")
@pytest.mark.parametrize("project",list(cases()),ids=lambda p:p.name)
def test_single_pupil_with_independent_rays_and_adaptive_quadrature(project):
    x, expected, power, estimated = evaluate(project)
    ref = beam_reference(project, project.length, x)
    assert ref.method == "collins"
    assert estimated < 1e-10
    assert np.max(np.abs(expected-ref.intensity))/expected.max() < 1e-10
    assert ref.throughput == pytest.approx(power,abs=1e-12)

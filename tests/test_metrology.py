"""验证像素几何、解析光束和离散半径的兼容性。"""
import json
import math

import numpy as np
import pytest

from gaussian_lab.metrology import measure_spot
from gaussian_lab.optics import encircled_radius


def test_single_pixel_and_tangent_circle():
    x = np.arange(-3, 4) * 2e-6
    image = np.zeros((7, 7))
    image[3, 3] = 1
    for fraction in (.01, .25, math.pi / 4):
        result = measure_spot(image, x, fraction)
        assert result["center_radius_m"] == 0
        assert result["area_radius_m"] == pytest.approx(2e-6 * math.sqrt(fraction / math.pi), rel=1e-9)
        assert result["undersampled"] and result["lower_m"] == 0
        assert result["upper_m"] == pytest.approx(2e-6 / math.sqrt(2))
        json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("n", [30, 31, 256])
def test_uniform_square_has_exact_inscribed_energy(n):
    x = np.arange(n) - n // 2
    energy = np.ones((n, n))
    for radius in (1.5, 5, n / 3):
        result = measure_spot(energy, x, np.pi * (radius / n)**2)
        assert result["area_radius_m"] == pytest.approx(radius, abs=1e-8)
        assert result["diameter_px"] == pytest.approx(2 * radius)


def test_gaussian_accuracy_and_rotated_hermite_modes():
    x = np.arange(-128, 128) * 1e-6
    r2 = np.add.outer(x*x, x*x)
    for waist in (12e-6, 20e-6, 45e-6):
        image = np.exp(-2 * r2 / waist**2)
        exact = waist * math.sqrt(-math.log(.14) / 2)
        observed = measure_spot(image, x)
        assert observed["area_radius_m"] == pytest.approx(exact, rel=.002)
        assert not observed["undersampled"]
        for beam in (image, image * x**2, image * (4 * x**2 / waist**2 - 1)**2):
            result = measure_spot(beam, x)
            assert result["center_radius_m"] == pytest.approx(encircled_radius(beam, np.sqrt(r2)))
            assert result["lower_m"] <= result["area_radius_m"] <= result["upper_m"]
            assert measure_spot(beam.T, x)["area_radius_m"] == pytest.approx(result["area_radius_m"])


def test_hard_stop_asymmetric_boundary_and_scale_invariance():
    x = np.arange(-64, 64)
    image = (np.add.outer(x*x, x*x) <= 31**2).astype(float)
    image[0, 0] = 4000
    image.setflags(write=False)
    a = measure_spot(image, x)
    assert a["center_radius_m"] == pytest.approx(64 * math.sqrt(2))
    assert a["center_radius_m"] < a["area_radius_m"] < a["upper_m"]
    for scale in (1e-250, 1e303):
        assert measure_spot(image * scale, x)["area_radius_m"] == pytest.approx(a["area_radius_m"])


def test_same_discrete_radius_does_not_prove_convergence():
    """单透镜固定 z=220 mm，两个网格的中心分位值相同，分数面积法能显示差异。"""
    from gaussian_lab.model import Project
    from gaussian_lab.optics import analytic, coordinates, field_at

    measured = []
    z = .220
    for n in (256, 512):
        p = Project(grid=n)
        x, r2 = coordinates(p)
        measured.append(measure_spot(abs(field_at(p, z, r2, None))**2, x))
    coarse, fine = measured
    exact = analytic(p, np.array([z]))[0] * math.sqrt(-math.log(.14) / 2)
    assert coarse["center_radius_m"] == fine["center_radius_m"]
    assert coarse["undersampled"] and not fine["undersampled"]
    assert abs(fine["area_radius_m"] - exact) < abs(coarse["area_radius_m"] - exact)
    assert abs(fine["area_radius_m"] - exact) < abs(fine["center_radius_m"] - exact)


@pytest.mark.parametrize("bad", [0, -1, np.nan, np.inf, 1j])
def test_invalid_energy_and_coordinates(bad):
    x = np.arange(-4, 4)
    image = np.ones((8, 8))
    with pytest.raises(ValueError):
        measure_spot(image * bad, x)
    with pytest.raises(ValueError):
        measure_spot(image, x, bad)
    for axis in (x + 1, x[::-1], x**2, x[:-1]):
        with pytest.raises(ValueError):
            measure_spot(image, axis)

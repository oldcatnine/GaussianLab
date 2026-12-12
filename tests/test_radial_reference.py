"""轴对称菲涅耳参考的解析极限和项目交叉检验。"""
from dataclasses import replace
import json
import sys

import numpy as np
import pytest
from scipy.special import j1

from scripts.validate_radial_reference import Case, compare, main, reference


def test_truncated_gaussian_on_axis_and_power():
    case = Case()
    profile, transmission = reference(case, np.array([0.]))
    u = (case.diameter_m / (2 * case.waist_m))**2
    expected = np.pi * case.waist_m**2 * (1 - np.exp(-u)) / (case.wavelength_m * case.focal_m)
    assert profile[0] == pytest.approx(expected**2, rel=2e-12)
    assert transmission == pytest.approx(1 - np.exp(-2 * u), rel=2e-14)


def test_broad_beam_matches_airy_pattern():
    # 接近平面波的圆瞳焦面应服从艾里公式，包含第一暗环。
    case = Case(waist_m=1e3)
    t = np.array([1., 3.8317059702075125, 5., 10.])
    radii = t * case.wavelength_m * case.focal_m / (np.pi * case.diameter_m)
    profile, _ = reference(case, np.r_[0., radii])
    np.testing.assert_allclose(profile[1:] / profile[0], (2 * j1(t) / t)**2, atol=2e-12)


def test_signed_aberration_requires_defocus():
    case = Case(spherical_waves=.12)
    radii = np.linspace(0., .4e-3, 31)
    other = replace(case, spherical_waves=-case.spherical_waves)
    np.testing.assert_allclose(reference(case, radii)[0], reference(other, radii)[0], atol=1e-12)
    pos = reference(replace(case, z_m=.17), radii)[0]
    neg = reference(replace(other, z_m=.17), radii)[0]
    assert np.max(abs(pos - neg)) > .1 * pos.max()


@pytest.mark.parametrize("waves, z", [(0., .2), (.12, .17), (-.12, .17)])
def test_project_matches_direct_quadrature(waves, z):
    result = compare(Case(z_m=z, spherical_waves=waves))
    assert result["radius_m"][0] == 0.
    assert len(result["radius_m"]) >= 20
    assert result["quadrature_change_over_peak"] < 1e-10
    assert result["transmission_absolute_error"] < .0005
    assert result["max_error_over_reference_peak"] < .003


def test_report_for_multiple_grids(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["validate_radial_reference.py", "--grid", "256", "512"])
    main()
    rows = json.loads(capsys.readouterr().out)["results"]
    assert [row["grid"] for row in rows] == [256] * 3 + [512] * 3
    for row in rows:
        actual = np.array(row["project_intensity"])
        expected = np.array(row["reference_intensity"])
        assert actual.size == expected.size == len(row["radius_m"])
        assert np.max(abs(actual - expected)) / expected.max() == pytest.approx(
            row["max_error_over_reference_peak"])


@pytest.mark.parametrize("field", ["diameter_m", "waist_m", "focal_m", "wavelength_m", "z_m"])
def test_invalid_geometry(field):
    with pytest.raises(ValueError):
        reference(replace(Case(), **{field: 0.}), np.array([0.]))

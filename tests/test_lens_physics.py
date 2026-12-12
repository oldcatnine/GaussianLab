"""有限圆孔、初级球差、能量记账和旧项目兼容性。"""
import json
import math

import numpy as np
import pytest

from gaussian_lab.model import Project, Element, load_project, save_project
from gaussian_lab.optics import Propagation, coordinates, simulate, result_metadata


def test_spherical_is_pure_phase_on_the_clear_pupil():
    p = Project(grid=256, samples=17, window=.004, elements=[
        Element(z=0, value=.2, clear_diameter=.002, spherical_waves=.08)])
    x, r2 = coordinates(p)
    a = Propagation(p, r2).at(0)
    p.elements[0].spherical_waves = 0
    b = Propagation(p, r2).at(0)
    np.testing.assert_allclose(abs(a), abs(b), atol=2e-15)
    assert not np.any(a[r2 > .001**2])
    for offset in (0, 32, 64):
        rho = offset / 64
        expected = .08 * math.sqrt(5) * (6*rho**4 - 6*rho**2 + 1)
        idx = (128, 128 + offset)
        assert a[idx] / b[idx] == pytest.approx(np.exp(2j * math.pi * expected))


def test_power_audit_distinguishes_coplanar_elements_and_preserves_row_numbers():
    p = Project(grid=256, samples=17, elements=[
        Element("lens", .2, .12, "L", clear_diameter=.0003, spherical_waves=.03),
        Element("aperture", .1, .001, "孔"),
        Element("aperture", .1, .0004, "孔"),
        Element(enabled=False)])
    r = simulate(p)
    audit = result_metadata(r)["metrics"]["elements"]
    assert [a["row"] for a in audit] == [1, 2, 0]
    assert [a["label"] for a in audit] == ["孔", "孔", "L"]
    assert all(0 < a["throughput"] < 1 for a in audit)
    assert math.prod(a["throughput"] for a in audit) == pytest.approx(r.transmission[-1], rel=1e-10)
    assert sum(a["lost_fraction"] for a in audit) + r.transmission[-1] == pytest.approx(1)
    assert any("球差" in warning for warning in r.warnings)
    assert audit[0]["diameter_px"] == pytest.approx(.001 / p.window * p.grid)
    assert audit[-1]["spherical_waves"] == .03


def test_pupil_matches_gaussian_truncation_and_aberration_changes_focus():
    p = Project(grid=512, samples=17, elements=[Element(z=.1, clear_diameter=.001)])
    r = simulate(p)
    w = r.gaussian_w[np.flatnonzero(r.z == .1)[0]]
    assert r.elements[0]["throughput"] == pytest.approx(1 - math.exp(-2*(.0005/w)**2), abs=.003)
    p.elements[0].spherical_waves = .08
    actual = simulate(p)
    assert actual.transmission[-1] == pytest.approx(r.transmission[-1], rel=1e-12)
    assert not np.allclose(actual.intensity[-1], r.intensity[-1])
    # 像差会移动数值焦面，因此仅在共同 z 位置核对无像差参考值。
    _, i, j = np.intersect1d(actual.z, r.z, return_indices=True)
    assert len(i) >= p.samples
    np.testing.assert_array_equal(actual.gaussian_w[i], r.gaussian_w[j])
    assert actual.reference == r.reference
    assert r.elements[0]["spherical_waves"] == 0


@pytest.mark.parametrize("v", [None, True, float("inf"), float("nan"), "1"])
def test_invalid_aberration_rejected(v):
    p = Project(elements=[Element(clear_diameter=.001, spherical_waves=v)])
    with pytest.raises(ValueError, match="球差"):
        p.validate()


def test_spherical_requires_finite_lens_and_roundtrips(tmp_path):
    p = Project()
    path = tmp_path / "原项目.json"
    save_project(p, path)
    assert "spherical_waves" not in path.read_text(encoding="utf8")
    lens = p.elements[0]
    lens.spherical_waves = -.035
    with pytest.raises(ValueError, match="口径"):
        p.validate()
    lens.clear_diameter = .001
    save_project(p, path)
    assert load_project(path) == p
    assert json.loads(path.read_text(encoding='utf8'))["project"]["elements"][0]["spherical_waves"] == -.035
    lens.kind = "aperture"
    lens.clear_diameter = None
    with pytest.raises(ValueError, match="球差"):
        p.validate()

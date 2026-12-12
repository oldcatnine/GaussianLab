"""在有偏移、镜像边界与相干暗纹的光斑上复核快速半径计算。"""
import numpy as np
import pytest

from gaussian_lab.model import Project, Mode
from gaussian_lab.optics import coordinates, encircled_radius, simulate


@pytest.mark.parametrize("n", [128, 256, 512])
def test_folded_shells_match_independent_sort(n):
    from gaussian_lab.optics import _RadialOrder
    rng = np.random.default_rng(502)
    x, r2 = coordinates(Project(grid=n))
    rr = np.sqrt(r2)
    measure = _RadialOrder(rr)
    for image in [rng.random((n, n)), np.eye(n), np.outer(x, x)**2,
                  np.ones((n, n)), np.exp(-((x[:, None] - .0003)**2 + (x[None, :] + .0002)**2)/1e-8)]:
        assert measure(image) == pytest.approx(encircled_radius(image, rr), abs=1e-15)
    for ij in [(0, 0), (0, n//2), (n//2, n//2), (n-1, n-1), (n//2, n-1)]:
        a = np.zeros_like(rr)
        a[ij] = 1
        assert measure(a) == rr[ij]
    with pytest.raises(ValueError, match="能量"):
        measure(np.zeros_like(rr))


def test_interference_asymmetry_and_reference_are_unchanged():
    p = Project(grid=256, samples=17, modes=[Mode(), Mode("HG", 1, 1, .5, 23), Mode("LG", 0, 1, .7, 15)])
    result = simulate(p)
    rr = np.sqrt(coordinates(p)[1])
    for i, image in enumerate(result.intensity):
        assert result.r86[i] == pytest.approx(encircled_radius(image.astype(float), rr), abs=1e-15)

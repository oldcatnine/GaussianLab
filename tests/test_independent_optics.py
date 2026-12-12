"""使用可选的固定版本外部传播库验证代表性案例，不将其作为产品运行依赖。"""
import pytest
from gaussian_lab.model import Project, Element
from scripts.validate_numerics import compare_lightpipes


@pytest.mark.parametrize("elements", [[], [Element("lens", .1, .12)],
                                     [Element("aperture", .03, .0009, "A1"), Element("lens", .1, .12)]])
def test_lightpipes_convolution_agrees_on_bounded_cases(elements):
    pytest.importorskip("LightPipes")
    p = Project(grid=512, samples=17, window=.004, length=.22, elements=elements)
    report = compare_lightpipes(p)
    assert report["normalized_intensity_l1"] < .08
    assert report["r86_relative_difference"] < .05
    assert report["transmission_absolute_difference"] < .04



def test_focal_plane_shape_against_analytic_and_lightpipes():
    """独立核对真实焦面二维强度，外部卷积有限网格差异不能当成显示修正量。"""
    lp = pytest.importorskip("LightPipes")
    import numpy as np
    from gaussian_lab.optics import simulate, coordinates, initial_field, analytic
    p = Project(grid=1024, samples=17, window=.003, length=.18, elements=[Element("lens", .1, .04)])
    r = simulate(p)
    k = r.focus_index
    x, r2 = coordinates(p)
    actual = r.intensity[k]/r.intensity[k].max()
    w = analytic(p, [r.z[k]])[0]
    expected = np.exp(-2*r2/w**2)
    np.testing.assert_allclose(actual, expected, atol=1e-4)
    field = lp.Begin(p.window, p.wavelength, p.grid)
    field.field = initial_field(p, r2)
    field = lp.Fresnel(field, .1)
    field = lp.Lens(field, .04)
    field = lp.Fresnel(field, float(r.z[k] - .1))
    external = abs(field.field)**2
    external /= external.max()
    roi = r2 < (3*w)**2
    assert np.sqrt(np.mean((actual[roi] - external[roi])**2)) < .03


def test_convergence_sampling_and_rotated_hg_spots():
    """扩大窗口保持原间距。交换横模方向时，二维焦斑应互为转置。"""
    import numpy as np
    from gaussian_lab.model import Mode
    from gaussian_lab.optics import convergence, simulate

    project = Project(grid=128, samples=17, modes=[Mode(n=0, m=1)])
    variants = convergence(project, backend="cpu")["variants"]
    dx = project.window / project.grid
    for name, factor, width in (("base", 1, 1), ("grid", .5, 1), ("window", 1, 2)):
        params = variants[name]["project"]
        assert params["window"] == pytest.approx(project.window * width)
        assert params["window"] / params["grid"] == pytest.approx(dx * factor)

    rotated = project.clone()
    rotated.modes = [Mode(n=1, m=0)]
    a, b = (simulate(p, backend="cpu") for p in (project, rotated))
    assert a.z[a.focus_index] == pytest.approx(b.z[b.focus_index])
    image = a.intensity[a.focus_index]
    np.testing.assert_allclose(image.T, b.intensity[b.focus_index], atol=image.max() * 1e-6)
    assert image[project.grid // 2].max() < image.max() * 1e-10

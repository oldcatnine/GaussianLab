"""固定薄透镜位置的反求、边界条件与传播复核。"""
import math

import numpy as np
import pytest

from gaussian_lab.design import solve_lens
from gaussian_lab.model import Element, Mode, Project
from gaussian_lab.optics import analytic, output_gaussian, simulate


def test_both_focal_lengths_and_waists_match_forward_propagation():
    p = Project(waist_z=.045, modes=[Mode("LG", 0, 0, amplitude=.7, phase_deg=80)])
    p.elements.insert(0, Element("aperture", .05, .001, enabled=False))
    original = p.clone()
    design = solve_lens(p, target_z=.22, target_radius=.0001)
    assert p == original
    assert design.lens_index == 1
    assert len(design.solutions) == 2
    assert "无截光" in design.note
    assert design.solutions[0].focal_length < design.optimal.focal_length < design.solutions[1].focal_length
    for candidate in (*design.solutions, design.optimal):
        p.elements[1].value = candidate.focal_length
        target = analytic(p, [.22])[0]
        waist = output_gaussian(p)
        assert candidate.waist_z == pytest.approx(waist["waist_z"])
        assert candidate.waist_radius == pytest.approx(waist["waist"])
        assert candidate.radius == pytest.approx(target)
        assert candidate.error == pytest.approx(target - .0001, abs=1e-15)
    assert design.optimal.radius == pytest.approx(design.minimum_radius)
    assert all(sol.radius == pytest.approx(.0001) for sol in design.solutions)


def test_limit_unreachable_and_tangent():
    p = Project(waist_z=.1)
    minimum = p.wavelength * .12 / (math.pi * p.waist)
    impossible = solve_lens(p, .22, .99 * minimum)
    assert impossible.solutions == ()
    assert impossible.minimum_radius == pytest.approx(minimum)
    assert impossible.optimal.focal_length == pytest.approx(.12)
    assert impossible.optimal.error > 0
    tangent = solve_lens(p, .22, minimum)
    assert tangent.solutions == (tangent.optimal,)
    assert len(solve_lens(p, .22, minimum * (1 + 1e-10)).solutions) == 2


def test_straight_through_and_nearby_negative_power():
    p = Project()
    p.elements[0].enabled = False
    free = analytic(p, [.22])[0]
    p.elements[0].enabled = True
    result = solve_lens(p, .22, free)
    assert len(result.solutions) == 2
    assert result.solutions[1].focal_length is None
    assert "直通" in result.solutions[1].note
    for factor in (1 + 1e-10, 1.15):
        enlarged = solve_lens(p, .22, free * factor)
        lens = enlarged.solutions[1]
        assert lens.focal_length < 0
        assert "负焦距" in lens.note
        assert lens.waist_z < p.elements[0].z
        p.elements[0].value = lens.focal_length
        assert analytic(p, [.22])[0] == pytest.approx(free * factor, rel=1e-13)


def test_zero_power_can_also_be_the_optimum():
    p = Project(waist_z=.2, wavelength=math.pi * 1e-8 / .1, waist=.0001)
    result = solve_lens(p, .3, .0002)
    assert result.optimal.focal_length is None
    assert result.optimal.waist_z == pytest.approx(.2)
    assert result.solutions[0].focal_length > 0 > result.solutions[1].focal_length


@pytest.mark.parametrize("z,w", [(.1, 1e-4), (0, 1e-4), (.401, 1e-4), (math.nan, 1e-4),
                                  (.2, -1), (.2, 0), (.2, True), (.2, math.inf), (.2, None)])
def test_invalid_target_rejected(z, w):
    with pytest.raises(ValueError):
        solve_lens(Project(), z, w)


@pytest.mark.parametrize("p", [
    Project(elements=[]), Project(elements=[Element(), Element()]),
    Project(elements=[Element("aperture")]), Project(elements=[Element(clear_diameter=.01)]),
    Project(modes=[Mode("LG", 0, 1)]), Project(modes=[Mode("HG", 1, 0)]),
    Project(modes=[Mode(), Mode()]), Project(input_m2_x=1.1), Project(input_m2_y=2),
])
def test_unsupported_models_do_not_silently_fall_back_to_ideal(p):
    with pytest.raises(ValueError):
        solve_lens(p, .22, .0001)


def test_both_solutions_reproduce_target_in_numerical_field():
    p = Project(grid=512, samples=17, length=.22, focus_refinement=0)
    for sol in solve_lens(p, .22, .0001).solutions:
        p.elements[0].value = sol.focal_length
        field = simulate(p)
        profile = field.intensity[-1].sum(axis=0, dtype=float)
        width = 2 * math.sqrt(np.average(field.x ** 2, weights=profile))
        assert width == pytest.approx(.0001, rel=.002)

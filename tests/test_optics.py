"""验证计算内核和模型，覆盖解析基准、衍射、扫描、取消与导出。"""
import csv
import threading
import json
from pathlib import Path
import numpy as np
import pytest
from gaussian_lab.model import Project, Element, Mode, preset, save_project, load_project
from gaussian_lab.optics import (Propagation, analytic, output_gaussian, simulate, scan, convergence,
                                 fresnel, coordinates, initial_field, encircled_radius, field_at, result_metadata, export_result, radial_energy, Cancelled, export_csv)


def small(**kwargs):
    args = dict(grid=256, samples=17, elements=[])
    args.update(kwargs)
    return Project(**args)


def test_manual_m2_roundtrip_and_legacy_auto(tmp_path):
    path = tmp_path / "光束.json"
    path.write_text(json.dumps({"schema_version": 1, "units": "SI", "project": {"grid": 128, "samples": 17}}),
                    encoding="utf-8")
    project = load_project(path)
    assert project.input_m2_x is None and project.input_m2_y is None
    assert simulate(project).reference["manual_m2_axes"] == {}
    project.input_m2_y = 1.75
    save_project(project, path)
    assert "input_m2_x" not in json.loads(path.read_text(encoding="utf-8"))["project"]
    assert load_project(path).input_m2_y == 1.75
    assert load_project(path).clone() == project


@pytest.mark.parametrize("value", [0.99, np.inf, np.nan, True, "2"])
def test_manual_m2_rejects_invalid_values(value):
    project = small()
    project.input_m2_y = value
    with pytest.raises(ValueError, match="M²"):
        project.validate()


def test_manual_m2_free_reference_uses_input_waist_without_changing_coherent_field():
    project = small(grid=128, waist_z=.15, focus_refinement=0, modes=[Mode("HG", 1, 0)])
    baseline = simulate(project)
    project.input_m2_x, project.input_m2_y = 1., 3.
    result = simulate(project)
    np.testing.assert_array_equal(result.intensity, baseline.intensity)
    np.testing.assert_array_equal(result.gaussian_w, baseline.gaussian_w)
    for axis, factor in (("x", 1.), ("y", 3.)):
        actual = result.beam_axes[axis]
        assert actual["input_m2"] == pytest.approx(3 if axis == "x" else 1)
        np.testing.assert_array_equal(actual["diameter_m"], baseline.beam_axes[axis]["diameter_m"])
        reference = result.reference["manual_m2_axes"][axis]
        angle = factor * project.wavelength / (np.pi * project.waist)
        assert reference["input_m2"] == factor
        assert reference["half_angle_rad"] == pytest.approx(angle)
        assert reference["waist_z_m"] == pytest.approx(project.waist_z)
        assert reference["waist_diameter_m"] == pytest.approx(2 * project.waist)
        expected = 2 * np.hypot(project.waist, angle * (result.z - project.waist_z))
        np.testing.assert_allclose(reference["diameter_m"], expected, rtol=1e-12)


def test_manual_m2_lens_reference_exports_and_ignores_clipping(tmp_path):
    lens = Element("lens", 0, .2)
    project = small(grid=128, elements=[lens])
    project.input_m2_x = 2.
    result = simulate(project)
    assert len(result.z) > project.samples
    axes = result.reference["manual_m2_axes"]
    assert set(axes) == {"x"}
    reference = axes["x"]
    # 腰面贴近透镜时，由入射位置与发散角的独立方差相加得到各面宽度。
    divergence = 2 * project.wavelength / (np.pi * project.waist)
    outgoing = np.hypot(project.waist / lens.value, divergence)
    expected = 2 * np.hypot(project.waist * (1 - result.z / lens.value), divergence * result.z)
    np.testing.assert_allclose(reference["diameter_m"], expected, rtol=1e-12)
    assert reference["half_angle_rad"] == pytest.approx(outgoing)
    assert reference["waist_z_m"] == pytest.approx(project.waist**2 / (lens.value * outgoing**2))
    assert reference["waist_diameter_m"] == pytest.approx(2 * project.waist * divergence / outgoing)
    lens.clear_diameter = .0006
    clipped = simulate(project)
    assert clipped.transmission[-1] < .9
    assert clipped.reference["manual_m2_axes"]["x"]["waist_diameter_m"] == reference["waist_diameter_m"]
    assert any("手动 M²" in warning and "截光" in warning for warning in clipped.warnings)

    path = tmp_path / "manual.csv"
    export_result(result, path)
    metadata = json.loads((tmp_path / "manual.csv.meta.json").read_text(encoding="utf-8"))
    assert metadata["reference"]["manual_m2_axes"] == axes
    assert load_project(tmp_path / "manual.project.json").input_m2_x == 2.
    with path.open(encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    assert all(float(row["manual_input_m2_x"]) == 2 for row in rows)
    assert [float(row["manual_d4sigma_x_m"]) for row in rows] == reference["diameter_m"]
    scan_rows = scan(project, 0, 0, .4, count=3)
    export_csv(scan_rows, tmp_path / "manual-scan.csv")
    assert scan_rows[0]["manual_waist_z_x_m"] is None
    assert scan_rows[1]["manual_waist_z_x_m"] == reference["waist_z_m"]
    assert scan_rows[1]["manual_input_m2_x"] == 2.
    assert scan_rows[1]["input_m2_x"] == pytest.approx(1.)


@pytest.mark.parametrize(("modes", "factors"), [
    ([Mode()], (1, 1)),
    ([Mode("HG", 1, 0)], (3, 1)),
    ([Mode("HG", 0, 1)], (1, 3)),
    ([Mode("LG", 1, -1)], (4, 4)),
    ([Mode("HG", 1, 0), Mode("HG", 0, 1)], (2, 2)),
])
def test_projected_beam_axes_match_free_modes_away_from_waist(modes, factors):
    p = small(grid=128, waist_z=.15, modes=modes, focus_refinement=0)
    result = simulate(p)
    for axis, factor in zip("xy", factors):
        values = result.beam_axes[axis]
        assert values["input_m2"] == pytest.approx(factor, rel=1e-9)
        assert values["output_m2"] == values["input_m2"]
        assert values["half_angle_rad"] == pytest.approx(np.sqrt(factor) * p.wavelength / (np.pi * p.waist))
        np.testing.assert_allclose(values["diameter_m"], 2 * np.sqrt(factor) * result.gaussian_w, rtol=1e-9)
        assert values["min_diameter_m"] == pytest.approx(2 * np.sqrt(factor) * p.waist)
        assert values["min_z_m"] == pytest.approx(.15)
        assert values["boundary_minimum"] is False


@pytest.mark.parametrize(("phase", "width_factor", "angle_factor"), [(0, 1, 2), (90, 2, 1)])
def test_coherent_beam_centers_position_and_angle_separately(phase, width_factor, angle_factor):
    p = small(grid=128, modes=[Mode(), Mode("HG", 1, 0, phase_deg=phase)])
    axis = simulate(p).beam_axes["x"]
    assert axis["input_m2"] == pytest.approx(np.sqrt(2))
    assert axis["diameter_m"][0] == pytest.approx(2 * p.waist * np.sqrt(width_factor))
    assert axis["half_angle_rad"] == pytest.approx(p.wavelength * np.sqrt(angle_factor) / (np.pi * p.waist))


def test_beam_axes_find_separate_sampled_minima_after_last_enabled_element():
    p = small(grid=128, length=.8, modes=[Mode(), Mode("HG", 2, 0, phase_deg=-90)],
              elements=[Element("aperture", .1, .005), Element("lens", .7, .15, enabled=False)])
    result = simulate(p)
    assert result.beam_axes["x"]["min_z_m"] > .1
    assert result.beam_axes["y"]["min_z_m"] == .1
    assert result.beam_axes["x"]["boundary_minimum"] is False
    assert result.beam_axes["y"]["boundary_minimum"] is True
    for axis, projection in zip("xy", (1, 2)):
        marginal = result.intensity.sum(axis=projection, dtype=np.float64)
        center = (marginal @ result.x) / marginal.sum(axis=1)
        diameter = 4 * np.sqrt(np.average((result.x - center[:, None])**2, axis=1, weights=marginal))
        values = result.beam_axes[axis]
        np.testing.assert_allclose(values["diameter_m"], diameter, rtol=1e-7)
        assert values["min_diameter_m"] == pytest.approx(diameter[result.z >= .1].min())


def test_input_quality_precedes_entrance_lens_and_output_angle_includes_it():
    p = small(grid=256, elements=[Element("lens", 0, .2)])
    result = simulate(p)
    for axis in result.beam_axes.values():
        assert axis["input_m2"] == pytest.approx(1)
        assert axis["half_angle_rad"] == pytest.approx(result.reference["divergence"])
        assert axis["output_m2"] == pytest.approx(1., abs=1e-9)
        assert len(axis["diameter_m"]) == len(result.z)
    assert len(result.z) > p.samples


def test_output_m2_of_clipped_waist_uses_exit_field_not_manual_input():
    # 腰面实振幅关于两轴对称，位置与角度的协方差为零，可从直径和远场半角独立核对。
    p = small(grid=128, input_m2_x=8., elements=[Element("aperture", 0, .001),
                                                Element("lens", .1, .05, enabled=False)])
    result = simulate(p)
    for axis in result.beam_axes.values():
        expected = np.pi * axis["diameter_m"][0] * axis["half_angle_rad"] / (2 * p.wavelength)
        assert expected > 1.5
        assert axis["output_m2"] == pytest.approx(expected, rel=1e-10)
        assert axis["input_m2"] == pytest.approx(1.)
    assert any("出射 M²" in w and "硬边" in w for w in result.warnings)


def test_output_m2_accounts_for_spherical_aberration_after_the_last_lens():
    # 入射高斯的坐标方差 σ²=w₀²/4。去掉线性倾角后，球差梯度仅余 x(r²−4σ²) 项，
    # 其二阶矩为 8σ⁶。大口径使边缘强度不到峰值的 3e-10。
    lens = Element("lens", 0, 1., clear_diameter=.003, spherical_waves=.5)
    p = small(grid=512, elements=[lens], focus_refinement=0)
    expected = np.hypot(1., 96 * np.pi * np.sqrt(40) * .5 * (p.waist / .003)**4)
    result = simulate(p)
    assert expected > 1.1
    for axis in result.beam_axes.values():
        assert axis["output_m2"] == pytest.approx(expected, rel=1e-5)


@pytest.mark.parametrize("element", [Element("aperture", 0, .0004), Element("lens", 0, .035)])
def test_output_m2_rejects_unresolved_optics_without_losing_entrance(element):
    result = simulate(small(grid=128, elements=[element]))
    assert any("出射 M²" in w and "无法" in w for w in result.warnings)
    for axis in result.beam_axes.values():
        assert axis["input_m2"] == pytest.approx(1.)
        assert axis["output_m2"] is None


def test_output_m2_unavailable_at_grid_baseline_does_not_break_convergence():
    report = convergence(small(grid=128, elements=[Element("aperture", 0, .0004)]))
    for axis in "xy":
        assert report["variants"]["base"]["beam_axes"][axis]["output_m2"] is None
        assert report["variants"]["grid"]["beam_axes"][axis]["output_m2"] > 1
        values = report["changes"]["grid"]["beam_axes"][axis]
        assert values["output_m2_relative"] is None
        assert values["output_m2_absolute"] is None


def test_unresolved_input_quality_is_json_null_and_blocked_beam_still_fails():
    result = simulate(small(grid=128, waist=1e-7, focus_refinement=0))
    metadata = json.loads(json.dumps(result_metadata(result), allow_nan=False))
    assert metadata["metrics"]["beam_axes"]["x"]["input_m2"] is None
    assert metadata["metrics"]["beam_axes"]["x"]["output_m2"] is None
    assert any("M²" in warning for warning in result.warnings)
    blocked = small(grid=128, modes=[Mode("HG", 1, 0)], elements=[Element("aperture", 0, 1e-7)])
    with pytest.raises(ValueError, match="光场能量"):
        simulate(blocked)


def test_beam_axis_exports_include_curves_and_failed_scan_columns(tmp_path):
    p = small(grid=128, elements=[Element()], modes=[Mode("HG", 1, 0)])
    result = simulate(p)
    path = tmp_path / "beam.csv"
    export_result(result, path)
    metadata = json.loads((tmp_path / "beam.csv.meta.json").read_text(encoding="utf-8"))
    with path.open(encoding="utf-8-sig") as stream:
        planes = list(csv.DictReader(stream))
    for axis in "xy":
        summary = metadata["metrics"]["beam_axes"][axis]
        assert summary["input_m2"] == pytest.approx(3 if axis == "x" else 1)
        assert [float(row[f"d4sigma_{axis}_m"]) for row in planes] == summary["diameter_m"]
    rows = scan(p, 0, 0, .24, count=3)
    export_csv(rows, tmp_path / "scan.csv")
    assert rows[0]["status"] == "error"
    assert rows[0]["input_m2_x"] is None
    assert rows[1]["min_d4sigma_y_m"] == result.beam_axes["y"]["min_diameter_m"]
    assert rows[1]["min_d4sigma_x_z_m"] == result.beam_axes["x"]["min_z_m"]
    assert rows[1]["half_angle_y_rad"] == result.beam_axes["y"]["half_angle_rad"]


def test_output_m2_export_and_scan_preserve_values_and_empty_cells(tmp_path):
    p = small(grid=128, elements=[Element("lens", 0, .3)])
    export_result(simulate(p), tmp_path / "beam.csv")
    metadata = json.loads((tmp_path / "beam.csv.meta.json").read_text(encoding="utf-8"))
    assert "output_m2" in metadata["definitions"]
    export_csv(scan(p, 0, 0, .6, count=3), tmp_path / "scan.csv")
    with (tmp_path / "scan.csv").open(encoding="utf-8-sig") as stream:
        failed, valid, _ = list(csv.DictReader(stream))
    for axis in "xy":
        assert metadata["metrics"]["beam_axes"][axis]["output_m2"] == pytest.approx(1.)
        assert failed[f"output_m2_{axis}"] == ""
        assert float(valid[f"output_m2_{axis}"]) == pytest.approx(1.)


def test_propagation_csv_keeps_exit_metrics_distinct_from_manual_and_waist(tmp_path):
    """主表任意一行都能区分自动入口、出射与手动参考，缺值不得补零。"""
    for diameter in (.001, .0004):
        p = small(grid=128, input_m2_x=8., elements=[Element("aperture", 0, diameter)])
        result = simulate(p)
        path = tmp_path / f"beam-{diameter}.csv"
        export_result(result, path)
        with path.open(encoding="utf-8-sig") as stream:
            rows = list(csv.DictReader(stream))
        assert len(rows) == len(result.z)
        for row in rows:
            assert float(row["manual_input_m2_x"]) == 8.
            for axis in "xy":
                assert float(row[f"input_m2_{axis}"]) == pytest.approx(1.)
                assert float(row[f"half_angle_{axis}_rad"]) == result.beam_axes[axis]["half_angle_rad"]
                if diameter == .001:
                    assert float(row[f"output_m2_{axis}"]) > 1.5
                else:
                    assert row[f"output_m2_{axis}"] == ""


def test_propagation_uses_only_one_axis_of_phase_exponentials_per_plane(monkeypatch):
    p = small(grid=128)
    _, r2 = coordinates(p)
    rng = np.random.default_rng(7)
    entrance = rng.normal(size=r2.shape) + 1j * rng.normal(size=r2.shape)
    propagation = Propagation(p, r2, entrance=entrance)
    distances = (.13, .03, .13)
    expected = [fresnel(entrance, p.wavelength, p.window / p.grid, z) for z in distances]
    exponential_sizes = []
    real_exp = np.exp

    def measured_exp(value):
        exponential_sizes.append(value.size)
        return real_exp(value)

    with monkeypatch.context() as patch:
        patch.setattr(np, "exp", measured_exp)
        for z, reference in zip(distances, expected):
            exponential_sizes.clear()
            actual = propagation.at(z)
            np.testing.assert_allclose(actual, reference, rtol=1e-12, atol=1e-12)
            assert sum(exponential_sizes) <= p.grid


@pytest.mark.parametrize("amplitude", [1e-30, 1e-200])
def test_weak_beam_preserves_relative_intensity_for_export(amplitude, tmp_path):
    import json
    from gaussian_lab.model import Mode

    project = small(grid=128, modes=[Mode("HG", 0, 0, 1, 0), Mode("HG", 1, 0, .5, 90)])
    reference = simulate(project)
    for mode in project.modes:
        mode.amplitude *= amplitude
    weak = simulate(project)
    np.testing.assert_array_equal(weak.intensity, reference.intensity)
    np.testing.assert_allclose(weak.transmission, reference.transmission)
    np.testing.assert_array_equal(weak.r86, reference.r86)
    assert weak.intensity.max() > 0 and weak.theta86 == reference.theta86
    output = tmp_path / "弱场.csv"
    export_result(weak, output)
    metadata = json.loads((tmp_path / "弱场.csv.meta.json").read_text(encoding="utf8"))
    assert metadata["provenance"]["input_amplitude_scale"] == amplitude
    assert metadata["provenance"]["input_power_integral"] > 0
    assert metadata["project"]["modes"][0]["amplitude"] == amplitude
    assert (tmp_path / "弱场.energy.csv").is_file()


def test_element_replaces_nearly_identical_uniform_plane():
    project = small(grid=128, length=.24, focus_refinement=0,
                    elements=[Element("aperture", .165, .0004, "A1")])
    result = simulate(project)
    assert len(result.z) == 17 and result.z[11] == .165
    assert result.transmission[10] == pytest.approx(1)
    assert result.transmission[11] == pytest.approx(.3365733239)


@pytest.mark.parametrize("second", [9.995e-13, 9.9999999999e-13])
def test_near_cancellation_retains_exportable_intensity(second, tmp_path):
    project = small(grid=128, modes=[Mode(amplitude=1e-12), Mode(amplitude=second, phase_deg=180)])
    result = simulate(project)
    assert result.intensity.max() > 0
    assert result.transmission[-1] == pytest.approx(1)
    export_result(result, tmp_path / "weak.csv")
    metadata = json.loads((tmp_path / "weak.csv.meta.json").read_text(encoding="utf-8"))
    assert max(metadata["metrics"]["focus_profile"]) == pytest.approx(1)


def test_gaussian_at_waist_and_rayleigh_range():
    p = small()
    zr = np.pi * p.waist**2 / p.wavelength
    np.testing.assert_allclose(analytic(p, [0, zr, -zr]), [p.waist, p.waist*2**.5, p.waist*2**.5])


def test_waist_offset_and_lens_reference():
    p = small(waist_z=-.1, elements=[Element("lens", .1, .12)])
    zr = np.pi*p.waist**2/p.wavelength
    q = 1/(1/(.2+1j*zr)-1/.12)
    r = output_gaussian(p)
    assert r["waist_z"] == pytest.approx(.1-q.real)
    assert r["waist"] == pytest.approx(np.sqrt(p.wavelength*q.imag/np.pi))


def test_multiple_lens_order_against_matrix():
    p = preset("双透镜扩束")
    zr = np.pi*p.waist**2/p.wavelength
    matrix = np.eye(2)
    z = 0
    for e in p.ordered():
        space = np.array([[1, e.z-z], [0, 1]])
        lens = np.array([[1, 0], [-1/e.value, 1]])
        matrix = lens @ space @ matrix
        z = e.z
    q = (matrix[0, 0]*1j*zr+matrix[0, 1])/(matrix[1, 0]*1j*zr+matrix[1, 1])
    assert output_gaussian(p)["waist_z"] == pytest.approx(z-q.real)


@pytest.mark.parametrize("waist_z", [0, -.3, .3])
def test_fresnel_gaussian_matches_analytic_width(waist_z):
    p = small(waist_z=waist_z, length=.25)
    r = simulate(p)
    factor = np.sqrt(-np.log(.14)/2)
    np.testing.assert_allclose(r.r86, r.gaussian_w*factor, rtol=.045)
    np.testing.assert_allclose(r.transmission, 1, atol=1e-12)


def test_lens_focusing_numeric_vs_analytic():
    p = Project(grid=512, samples=65)
    r = simulate(p)
    k = r.focus_index
    assert abs(r.z[k]-r.reference["waist_z"]) < p.length/(p.samples-1)
    assert r.r86[k] == pytest.approx(r.reference["waist"]*np.sqrt(-np.log(.14)/2), rel=.15)
    assert r.r86[k] < r.r86[0] / 5


def test_aperture_transmission_matches_gaussian_integral():
    p = small(grid=512, elements=[Element("aperture", 0, .0007)])
    r = simulate(p)
    expected = 1-np.exp(-2*(.00035/p.waist)**2)
    assert r.transmission[-1] == pytest.approx(expected, rel=.015)
    assert r.transmission[-1] < 1


def test_small_aperture_broadens_far_field():
    p = small(window=.012, grid=512)
    full = simulate(p)
    p.elements = [Element("aperture", 0, .0005)]
    clipped = simulate(p)
    assert clipped.theta86 > full.theta86 * 1.5
    assert clipped.transmission[-1] < full.transmission[-1]


def test_far_field_gaussian_definition():
    p = small(window=.012, grid=512)
    r = simulate(p)
    expected = p.wavelength/(np.pi*p.waist)*np.sqrt(-np.log(.14)/2)
    assert r.theta86 == pytest.approx(expected, rel=.1)


def test_project_round_trip_and_units(tmp_path):
    p = preset("光阑衍射")
    path = tmp_path/"project.json"
    save_project(p, path)
    assert load_project(path) == p
    path.write_text('{"schema_version": 2, "units": "SI"}', encoding="utf-8")
    with pytest.raises(ValueError):
        load_project(path)


def test_load_project_accepts_utf8_with_a_windows_bom(tmp_path):
    project = preset("双透镜扩束")
    path = tmp_path / "带编码标记的项目.json"
    save_project(project, path)
    path.write_text(path.read_text(encoding="utf-8"), encoding="utf-8-sig")

    assert load_project(path) == project


@pytest.mark.parametrize("field, value", [
    ("wavelength", True), ("waist", True), ("waist_z", False),
    ("length", True), ("window", True),
    ("modes", [{"amplitude": True}]), ("modes", [{"phase_deg": False}]),
])
def test_load_project_rejects_booleans_in_physical_fields(tmp_path, field, value):
    path = tmp_path / "布尔参数.json"
    path.write_text(json.dumps({"schema_version": 1, "units": "SI", "project": {field: value}}),
                    encoding="utf-8")

    with pytest.raises(ValueError, match="光源与距离|模式振幅须"):
        load_project(path)


@pytest.mark.parametrize("document, message", [
    ([], "根节点"),
    ({"schema_version": True, "units": "SI", "project": {}}, "版本或单位"),
    ({"schema_version": 1.0, "units": "SI", "project": {}}, "版本或单位"),
    ({"schema_version": 1, "units": "SI"}, "项目参数"),
    ({"schema_version": 1, "units": "SI", "project": []}, "项目参数"),
])
def test_load_project_rejects_invalid_document_shape(tmp_path, document, message):
    path = tmp_path / "错误项目.json"
    path.write_text(json.dumps(document), encoding="utf-8")

    with pytest.raises(ValueError, match=message):
        load_project(path)


def test_failed_project_overwrite_preserves_previous_file(tmp_path, monkeypatch):
    previous = preset("光阑衍射")
    replacement = preset("双透镜扩束")
    path = tmp_path / "project.json"
    save_project(previous, path)
    original_bytes = path.read_bytes()
    write_text = Path.write_text

    def fail_after_partial_write(target, data, *args, **kwargs):
        write_text(target, data[:89], *args, **kwargs)
        raise OSError("模拟磁盘空间不足")

    with monkeypatch.context() as patch:
        patch.setattr(Path, "write_text", fail_after_partial_write)
        with pytest.raises(OSError, match="磁盘空间不足"):
            save_project(replacement, path)
    assert path.read_bytes() == original_bytes
    assert load_project(path) == previous
    assert list(tmp_path.iterdir()) == [path]
    save_project(replacement, path)
    assert load_project(path) == replacement


@pytest.mark.parametrize(("field", "value", "message"), [
    ("enabled", "false", "元件启用状态须为布尔值"),
    ("enabled", 0, "元件启用状态须为布尔值"),
    ("label", 123, "元件名称须为文本"),
])
def test_load_project_rejects_invalid_element_field(tmp_path, field, value, message):
    project = preset("光阑衍射")
    project.elements[0].enabled = False
    path = tmp_path / "project.json"
    save_project(project, path)
    assert load_project(path).elements[0].enabled is False

    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["project"]["elements"][0][field] = value
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        load_project(path)


@pytest.mark.parametrize("change", [dict(waist=-1), dict(wavelength=float("nan")), dict(grid=127),
                                   dict(elements=[Element("lens", .1, 0)]),
                                   dict(elements=[Element("aperture", .1, -1)]),
                                   dict(elements=[Element("lens", 2, .1)])])
def test_invalid_inputs(change):
    with pytest.raises(ValueError):
        small(**change).validate()


def test_scan_matches_individual_calculations():
    p = small(elements=[Element("lens", .1, .12)])
    rows = scan(p, 0, .10, .14, 3)
    for row in rows:
        q = p.clone()
        q.elements[0].value = row["value_m"]
        r = simulate(q)
        assert row["min_r86_m"] == r.r86[r.focus_index]
    assert p.elements[0].value == .12


@pytest.mark.parametrize(("low", "high", "count", "middle"), [
    (-.1, .1, 3, 1), (-.007, .007, 7, 3), (-.003, .006, 4, 1),
])
def test_zero_focal_length_is_failed_scan_point(low, high, count, middle):
    rows = scan(small(grid=128, elements=[Element()]), 0, low, high, count)
    assert rows[middle]["value_m"] == 0
    assert rows[middle]["status"] == "error"
    assert rows[middle]["backend"] == "not_run"
    assert np.isnan(rows[middle]["min_r86_m"])
    assert all(row["status"] != "error" for i, row in enumerate(rows) if i != middle)


def test_scanning_preserves_nonzero_near_zero_focal_length():
    rows = scan(small(grid=128, elements=[Element()]), 0, -.007, .007000000000000001, 3)
    assert rows[1]["value_m"] == 5e-19
    assert rows[1]["status"] != "error"


def test_cancellation():
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(Cancelled):
        simulate(small(), cancel)


def test_fresnel_identity_and_power():
    p = small()
    _, r2 = coordinates(p)
    f = initial_field(p, r2)
    assert not np.shares_memory(fresnel(f, p.wavelength, p.window/p.grid, 0), f)
    out = fresnel(f, p.wavelength, p.window/p.grid, .1)
    assert np.sum(abs(f)**2) == pytest.approx(np.sum(abs(out)**2), rel=1e-12)


def test_convergence_auto_uses_baseline_backend_for_all_variants(monkeypatch):
    from gaussian_lab import optics

    project = small(grid=256, focus_refinement=0)
    requests = []

    def simulate_with_auto_backend(configuration, cancel, *, backend, progress=None):
        requests.append(backend)
        result = simulate(configuration, cancel)
        result.provenance["backend"].update(requested=backend,
                                            used="cuda" if backend == "auto" and configuration.grid >= 512 else "cpu")
        return result

    monkeypatch.setattr(optics, "_survey", simulate_with_auto_backend)
    report = convergence(project, backend="auto")

    assert requests == ["auto", "cpu", "cpu", "cpu"]
    assert report["backend_requested"] == "auto"
    assert {entry["provenance"]["backend"]["used"] for entry in report["variants"].values()} == {"cpu"}


def test_convergence_restarts_on_cpu_after_intermediate_cuda_fallback(monkeypatch):
    from gaussian_lab import optics

    project = small(grid=128, focus_refinement=0)
    requests = []

    def simulate_with_device_failure(configuration, cancel, *, backend, progress=None):
        requests.append((configuration.grid, configuration.window, configuration.samples, backend))
        result = simulate(configuration, cancel)
        if backend == "cuda":
            fallback = configuration.window > project.window
            result.provenance["backend"].update(requested=backend, used="cpu" if fallback else "cuda",
                                                reason="模拟 CUDA 执行失败" if fallback else "CUDA 光场与 FFT")
        return result

    monkeypatch.setattr(optics, "_survey", simulate_with_device_failure)
    report = convergence(project, backend="cuda")

    assert [entry[-1] for entry in requests] == ["cuda"] * 3 + ["cpu"] * 4
    assert requests[0][:-1] == requests[3][:-1]
    assert report["backend_requested"] == "cuda"
    assert report["backend_fallback_reason"] == "模拟 CUDA 执行失败"
    assert {entry["provenance"]["backend"]["used"] for entry in report["variants"].values()} == {"cpu"}


def test_convergence_and_csv(tmp_path):
    p = small(grid=128)
    check = convergence(p)
    assert check["grid_change"] < .06
    assert check["window_change"] < .06
    path = tmp_path/"scan.csv"
    export_csv([check], path)
    assert "grid_change" in path.read_text(encoding="utf-8-sig")


def test_convergence_dark_profile_uses_rotationally_equivalent_plane_and_projections():
    """水平中心线可能全暗，交换横模方向不应改变二维比较。"""
    def changes(n, m):
        p = Project(grid=128, samples=17, modes=[Mode(n=n, m=m)])
        return convergence(p)["changes"]["grid"]

    vertical, horizontal = changes(0, 1), changes(1, 0)
    assert vertical["dark_profile"] is True
    assert horizontal["dark_profile"] is False
    assert vertical["focus_profile_rms"] < 1e-12
    assert vertical["focus_image_l2"] > .01
    for metric in ("focus_image_l2", "endpoint_image_l2"):
        assert vertical[metric] == pytest.approx(horizontal[metric])
    for x, y in ("xy", "yx"):
        assert vertical[f"projection_{x}_l2"] == pytest.approx(horizontal[f"projection_{y}_l2"])
    diagonal = changes(1, 1)
    assert diagonal["dark_profile"] is True
    assert diagonal["focus_image_l2"] > 0


def test_convergence_image_and_projections_match_common_physical_samples():
    """独立对照变体加密、扩窗及轴向采样，末面 z 对齐，焦点分别选择。"""
    p = Project(grid=128, samples=17, modes=[Mode(n=1, m=1)], storage_mode="disk")
    report = convergence(p)
    base = simulate(p)
    for name, sample in (("grid", slice(None, None, 2)), ("window", slice(64, 192)), ("axial", slice(None))):
        other_p = p.clone()
        for attr in ("grid", "window", "samples", "focus_refinement"):
            setattr(other_p, attr, report["variants"][name]["project"][attr])
        other = simulate(other_p)
        np.testing.assert_array_equal(base.x, other.x[sample])
        change = report["changes"][name]
        for metric, k, j in (("focus_image_l2", base.focus_index, other.focus_index), ("endpoint_image_l2", -1, -1)):
            a = base.intensity[k].astype(float)
            b = other.intensity[j].astype(float)
            a, b = a / a.max(), b[sample, sample] / b.max()
            expected = np.linalg.norm(a - b) / np.linalg.norm(a)
            assert change[metric] == pytest.approx(expected, abs=1e-12)
            if metric == "focus_image_l2":
                for axis, label in enumerate("xy"):
                    u, v = a.sum(axis=axis) / a.sum(), b.sum(axis=axis) / b.sum()
                    assert change[f"projection_{label}_l2"] == pytest.approx(np.linalg.norm(u - v) / np.linalg.norm(u))
    assert report["changes"]["axial"]["endpoint_image_l2"] == 0
    json.dumps(report, allow_nan=False)


def test_convergence_reports_hard_aperture_second_moment_sensitivity():
    p = small(grid=128, elements=[Element("aperture", 0, .001)])
    report = convergence(p)
    change = report["changes"]["grid"]
    assert change["theta86_rad_relative"] == pytest.approx(0)
    for axis in "xy":
        values = change["beam_axes"][axis]
        assert values["half_angle_rad_relative"] > .3
        assert values["output_m2_relative"] > .25
        for metric, absolute in (("output_m2", "output_m2_absolute"),
                                 ("half_angle_rad", "half_angle_absolute_rad"),
                                 ("min_diameter_m", "min_diameter_absolute_m")):
            a, b = (report["variants"][name]["beam_axes"][axis][metric] for name in ("base", "grid"))
            assert values[absolute] == pytest.approx(abs(a - b))
            assert values[metric + "_relative"] == pytest.approx(abs(a - b) / a)


@pytest.mark.parametrize(("waist", "variant", "metric", "absolute_key", "expected"), [
    (30e-6, "grid", "focus_r86_m", "focus_r86_absolute_m", np.sqrt(2) * .006 / 256),
    (.003, "window", "theta86_rad", "theta86_absolute_rad", np.sqrt(2) * 632.8e-9 / .012),
])
def test_convergence_zero_baseline_keeps_absolute_change(waist, variant, metric, absolute_key, expected):
    project = small(grid=128, window=.006, length=.01, waist=waist, focus_refinement=0)
    report = convergence(project)

    assert report["variants"]["base"][metric] == 0
    assert report["variants"][variant][metric] == pytest.approx(expected)
    change = json.loads(json.dumps(report, allow_nan=False))["changes"][variant]
    assert change[metric + "_relative"] is None
    assert change[absolute_key] == pytest.approx(expected)


def test_result_snapshot_survives_input_edits():
    p = small()
    r = simulate(p)
    p.waist *= 2
    assert r.project.waist != p.waist


@pytest.mark.parametrize("fraction", [.5, .86, .95])
def test_encircled_radius_against_gaussian_energy_integral(fraction):
    """用独立的圆对称高斯能量积分验证半径定义，避免将 w 直接等同于 r86。"""
    p = small(grid=512)
    _, r2 = coordinates(p)
    intensity = np.exp(-2 * r2 / p.waist**2)
    expected = p.waist * np.sqrt(-np.log(1 - fraction) / 2)
    measured = encircled_radius(intensity, np.sqrt(r2), fraction)
    assert abs(measured - expected) <= p.window / p.grid


def test_short_focus_refinement_matches_independent_gaussian_reference():
    """在横向采样足够的短焦距案例中，验证局部细化改善粗轴向漏采。"""
    p = small(grid=1024, window=.003, length=.18, elements=[Element("lens", .1, .04)])
    r = simulate(p)
    expected = r.reference["waist"] * np.sqrt(-np.log(.14) / 2)
    assert abs(r.focus["r86_m"] - expected) < expected * .05
    assert abs(r.focus["z_m"] - r.reference["waist_z"]) < .001
    assert r.focus["r86_m"] < r.focus["coarse_r86_m"] * .6
    assert r.focus["evaluations"] > 0
    assert np.all(np.diff(r.z) > 0)
    assert r.intensity.shape == (len(r.z), p.grid, p.grid)
    assert r.intensity.dtype == np.float32
    assert r.r86[r.focus_index] == r.focus["r86_m"]


def test_refined_plane_respects_apertures_after_last_lens():
    p = small(grid=128, elements=[Element("lens", .1, .12), Element("aperture", .2, .0002)])
    r = simulate(p)
    _, r2 = coordinates(p)
    image = abs(field_at(p, r.z[r.focus_index], r2))**2
    np.testing.assert_allclose(r.intensity[r.focus_index], image, atol=1e-7, rtol=1e-5)
    assert r.transmission[-1] < 1


def test_convergence_separates_axes_and_exports_matching_snapshot(tmp_path):
    p = small(grid=128, samples=17, focus_refinement=0)
    report = convergence(p)
    base = report["variants"]["base"]["project"]
    assert report["variants"]["grid"]["project"]["window"] == base["window"]
    assert report["variants"]["window"]["project"]["grid"] == base["grid"] * 2
    assert report["variants"]["window"]["project"]["window"] == base["window"] * 2
    assert report["variants"]["axial"]["project"]["grid"] == base["grid"]
    assert report["variants"]["axial"]["project"]["samples"] == 33
    assert report["variants"]["axial"]["project"]["focus_refinement"] == 1
    for changes in report["changes"].values():
        assert "focus_z_absolute_m" in changes and "theta86_rad_relative" in changes
        assert "transmission_relative" in changes and "focus_profile_rms" in changes
    r = simulate(p)
    assert result_metadata(r, report)["convergence"] is report
    from copy import deepcopy
    stale = deepcopy(report)
    stale["variants"]["base"]["provenance"]["source_sha256"] = "旧源码摘要"
    assert result_metadata(r, stale)["convergence"] is None
    assert len(r.provenance["source_sha256"]) == 64
    other = p.clone()
    other.waist *= 1.1
    assert result_metadata(simulate(other), report)["convergence"] is None
    target = tmp_path / "propagation.csv"
    export_result(r, target, report)
    import json
    metadata = json.loads((tmp_path / "propagation.csv.meta.json").read_text(encoding="utf-8"))
    assert metadata["metrics"]["focus_z_m"] == r.focus["z_m"]
    assert metadata["convergence"]["variants"]["base"]["project"] == base
    assert (tmp_path / "propagation.energy.csv").is_file()


def test_radial_energy_combines_shells_and_normalizes():
    radii, fraction = radial_energy(np.ones((2, 2)), np.array([[0., 1.], [1., 2.]]))
    np.testing.assert_allclose(radii, [0, 1, 2])
    np.testing.assert_allclose(fraction, [.25, .75, 1])


@pytest.mark.parametrize("size", [8, 9, 128, 512])
def test_grid_energy_matches_full_asymmetric_image(size):
    """以不对称光斑检查坐标轴、四角与每个离散半径，奇数网格走通用路径。"""
    from gaussian_lab.optics import grid_radial_energy

    image = np.random.default_rng(7).random((size, size), dtype=np.float32)
    image.setflags(write=False)
    x = (np.arange(size) - size // 2) * (.006 / size)
    radii, fraction = radial_energy(image, np.sqrt(np.add.outer(x**2, x**2)))
    measured_radii, measured_fraction = grid_radial_energy(image, x)
    np.testing.assert_array_equal(measured_radii, radii)
    np.testing.assert_allclose(measured_fraction, fraction, rtol=1e-12)


def test_focus_boundary_is_flagged_and_disabled_refinement_preserves_coarse_grid():
    p = small(grid=128, focus_refinement=0)
    r = simulate(p)
    assert len(r.z) == p.samples
    assert r.focus["boundary_minimum"]
    assert any("边界" in warning for warning in r.warnings)


def test_refinement_checks_cancellation_between_planes(monkeypatch):
    import gaussian_lab.optics as optics
    p = small(grid=128)
    cancel = threading.Event()
    original = optics.field_at
    def stop_after_first(*args, **kwargs):
        value = original(*args, **kwargs)
        cancel.set()
        return value
    monkeypatch.setattr(optics, "field_at", stop_after_first)
    with pytest.raises(Cancelled):
        simulate(p, cancel)


@pytest.mark.parametrize("levels", [-1, 5, 1.5, True])
def test_invalid_refinement_levels_are_rejected(levels):
    with pytest.raises(ValueError, match="焦区细化"):
        small(focus_refinement=levels).validate()


def test_warned_scan_points_are_not_silently_marked_ok():
    rows = scan(small(grid=128, elements=[Element("lens", .1, .04)]), 0, .03, .05, 3)
    assert all(row["status"] == "warning" and row["note"] for row in rows)
    assert all("focus_bracket_m" in row for row in rows)



def test_source_fingerprint_handles_frozen_environment_without_source(monkeypatch):
    import gaussian_lab.optics as optics
    from pathlib import Path
    def unavailable(*args, **kwargs):
        raise FileNotFoundError("冻结程序中没有独立 Python 源文件")
    monkeypatch.setattr(Path, "read_bytes", unavailable)
    assert optics.source_fingerprint() is None
    assert optics.calculation_provenance()["algorithm_version"] == optics.ALGORITHM_VERSION


def test_lens_clear_diameter_matches_explicit_aperture(tmp_path):
    p = small(grid=128, elements=[Element("lens", .1, .12, clear_diameter=.0008)])
    equivalent = p.clone()
    equivalent.elements[0].clear_diameter = None
    equivalent.elements.insert(0, Element("aperture", .1, .0008))
    a, b = simulate(p), simulate(equivalent)
    np.testing.assert_allclose(a.z, b.z)
    np.testing.assert_allclose(a.intensity, b.intensity)
    np.testing.assert_allclose(a.r86, b.r86)
    np.testing.assert_allclose(a.transmission, b.transmission)
    assert 0 < a.transmission[-1] < 1
    path = tmp_path / "lens.json"
    save_project(p, path)
    assert load_project(path) == p
    p.elements[0].clear_diameter = None
    save_project(p, path)
    assert "clear_diameter" not in path.read_text(encoding="utf-8")
    assert load_project(path) == p
    for diameter in (0, -.001, float("nan"), float("inf")):
        p.elements[0].clear_diameter = diameter
        with pytest.raises(ValueError, match="有效通光直径"):
            p.validate()


@pytest.mark.parametrize("mode", [("HG", 0, 0), ("HG", 3, 2), ("LG", 2, -3)])
def test_modes_equal_power_and_free_space_conservation(mode):
    """用解析归一化与无损传播检查高阶模式，而非只核对形状截图。"""
    from gaussian_lab.model import Mode
    p = small(grid=256, window=.006, modes=[Mode(*mode)])
    _, r2 = coordinates(p)
    value = initial_field(p, r2)
    power = np.sum(abs(value)**2) * (p.window / p.grid)**2
    assert power == pytest.approx(np.pi*p.waist**2/2, rel=1e-7)
    r = simulate(p)
    np.testing.assert_allclose(r.transmission, 1, atol=1e-12)
    assert r.provenance["sampling"]["coherent_input"] is True


def test_hg_nodes_lg_vortex_and_phase_interference():
    """解析节点、涡旋符号与相位反转验证复振幅输入的物理含义。"""
    from gaussian_lab.model import Mode
    p = small(modes=[Mode("HG", 1, 0)])
    _, r2 = coordinates(p)
    hg = initial_field(p, r2)
    mid = p.grid//2
    np.testing.assert_allclose(hg[:, mid], 0, atol=1e-15)
    assert hg[mid, mid+5] == pytest.approx(-hg[mid, mid-5])
    p.modes = [Mode("LG", 0, 1)]
    lg = initial_field(p, r2)
    assert lg[mid, mid] == 0
    assert lg[mid+5, mid] / lg[mid, mid+5] == pytest.approx(1j)
    p.modes = [Mode("LG", 0, -1)]
    np.testing.assert_allclose(initial_field(p, r2), lg.conj(), atol=1e-14)
    p.modes = [Mode(), Mode("HG", 1, 0)]
    a = initial_field(p, r2)
    p.modes[1].phase_deg = 180
    b = initial_field(p, r2)
    assert abs(a[mid, mid+5])**2 == pytest.approx(abs(b[mid, mid-5])**2)
    assert abs(a[mid, mid+5])**2 > abs(b[mid, mid+5])**2
    p.modes = [Mode(), Mode(phase_deg=180)]
    with pytest.raises(ValueError, match="相消"):
        simulate(p)


@pytest.mark.parametrize("turns", [1, 1_000_000, -1_000_001])
def test_coherent_phase_is_periodic(turns):
    from gaussian_lab.model import Mode
    p = small(modes=[Mode(), Mode("HG", 1, 0, .7, 55)])
    _, r2 = coordinates(p)
    expected = initial_field(p, r2)
    p.modes[1].phase_deg += 360 * turns
    np.testing.assert_array_equal(initial_field(p, r2), expected)

    p.modes = [Mode(), Mode(phase_deg=180 + 360 * turns)]
    with pytest.raises(ValueError, match="相消"):
        initial_field(p, r2)


def test_coherent_propagation_is_linear_with_waist_offset():
    from gaussian_lab.model import Mode
    p = small(grid=128, waist_z=.1, modes=[Mode(), Mode("LG", 1, 2, .7, 55)])
    _, r2 = coordinates(p)
    combined = field_at(p, .2, r2)
    parts = []
    for mode in p.modes:
        q = p.clone()
        q.modes = [mode]
        parts.append(field_at(q, .2, r2))
    np.testing.assert_allclose(combined, sum(parts), atol=1e-13)


def test_mode_project_roundtrip_legacy_and_validation(tmp_path):
    from gaussian_lab.model import Mode, from_dict
    p = small(modes=[Mode(), Mode("LG", 2, -3, .4, 90)])
    path = tmp_path / "modes.json"
    save_project(p, path)
    assert load_project(path) == p
    assert from_dict({"grid": 128, "samples": 17}).modes == [Mode()]
    q = p.clone()
    q.modes[0].phase_deg = 45
    assert p.modes[0].phase_deg == 0
    for modes in ([], [Mode("bad")], [Mode("HG", -1)], [Mode("HG", 0, -1)],
                  [Mode("LG", 9)], [Mode(amplitude=float("nan"))], [Mode(amplitude=0)],
                  [Mode(phase_deg=float("inf"))], [Mode()]*9):
        p.modes = modes
        with pytest.raises(ValueError):
            p.validate()


def test_finer_sampling_limits_and_actual_axial_planes():
    assert Project().grid == 1024
    small(grid=2048, samples=17).validate()
    with pytest.raises(ValueError, match="384 MiB"):
        small(grid=2048, samples=65, storage_mode="ram").validate()
    p = small(grid=128, samples=641, focus_refinement=0)
    r = simulate(p)
    assert len(r.z) == 641
    assert r.provenance["sampling"]["axial_step_m"] == pytest.approx(p.length/640)
    assert r.intensity.shape == (641, 128, 128)


def test_higher_modes_match_independent_lightpipes_source():
    """对照已有验证依赖，比较 HG/LG 源场；只允许相同归一化常数。"""
    lp = pytest.importorskip("LightPipes")
    from gaussian_lab.model import Mode
    for mode in [Mode("HG", 2, 1), Mode("LG", 1, 2)]:
        p = small(modes=[mode])
        _, r2 = coordinates(p)
        actual = initial_field(p, r2)
        reference = lp.Begin(p.window, p.wavelength, p.grid)
        if mode.family == "HG":
            reference = lp.GaussHermite(reference, p.waist, n=mode.m, m=mode.n)
        else:
            # 本项目采用 exp(+i lφ)，上游采用 exp(-i lφ)，比较时翻转方位阶数。
            reference = lp.GaussLaguerre(reference, p.waist, p=mode.n, l=-mode.m, ecs=0)
        expected = reference.field
        scale = np.vdot(expected, actual) / np.vdot(expected, expected)
        np.testing.assert_allclose(actual, expected * scale, atol=1e-12)



@pytest.mark.parametrize("budget", [0, 31, 65537, 384.0, True, float("nan")])
def test_memory_limit_rejects_invalid_budget(budget):
    with pytest.raises(ValueError, match="结果数据上限"):
        small(memory_limit_mib=budget).validate()


def test_custom_memory_limit_legacy_and_roundtrip(tmp_path):
    from gaussian_lab.model import from_dict
    p = small(grid=2048, samples=65, memory_limit_mib=1536, storage_mode="ram")
    p.validate()
    assert p.result_storage_bytes() == 1056 * 1024**2
    path = tmp_path / "memory.json"
    save_project(p, path)
    assert load_project(path).memory_limit_mib == 1536
    assert from_dict({"grid": 128, "samples": 17}).memory_limit_mib == 384
    p.memory_limit_mib = 384
    with pytest.raises(ValueError, match="提高结果数据上限"):
        p.validate()


def test_memory_prediction_matches_allocated_volume_with_duplicate_disabled_planes():
    from gaussian_lab.memory import estimate_memory
    p = small(grid=128, samples=17, focus_refinement=0,
              elements=[Element("lens", .1, .2), Element("lens", .1, -.2),
                        Element("lens", .111, .3, enabled=False)])
    predicted = estimate_memory(p)
    assert len(p.sampling_positions()) == 17
    assert predicted["allocated_planes"] == 18
    r = simulate(p)
    assert r.intensity.base.nbytes == predicted["result_bytes"]
    assert r.provenance["memory_estimate"] == predicted
    p.elements[-1].enabled = True
    updated = estimate_memory(p)
    assert updated["allocated_planes"] == 19
    assert updated["result_bytes"] > predicted["result_bytes"]
    assert updated["cuda_device_high_bytes"] > predicted["cuda_device_high_bytes"]


def test_memory_prediction_scales_and_does_not_probe_cuda(monkeypatch):
    from gaussian_lab.memory import estimate_memory, system_memory, format_memory
    from gaussian_lab import backend
    def forbidden():
        raise AssertionError("预测内存不应初始化 CUDA")
    monkeypatch.setattr(backend, "cuda_probe", forbidden)
    p = small(grid=128)
    a = estimate_memory(p)
    p.grid = 256
    b = estimate_memory(p)
    for key in a:
        if key.endswith("bytes"):
            assert b[key] == 4*a[key]
    info = system_memory()
    if info["total_bytes"] is not None:
        assert 0 <= info["available_bytes"] <= info["total_bytes"]
    assert format_memory(None) == "未知"
    assert format_memory(1024**3) == "1.00 GiB"

"""用户选择的观察面、对照强度的绝对尺度、撤销和三文件导出。"""
import csv
import json
import threading

import numpy as np
import pytest

from gaussian_lab.model import Element, Mode, Project, load_project
from gaussian_lab.optics import Cancelled, simulate
from gaussian_lab.reference import compare_reference, export_reference
from gaussian_lab.storage import paired_export_paths, export_destination_state


@pytest.mark.parametrize("amplitude", [1., .125, 1e-18])
def test_report_compares_unnormalized_profiles_without_changing_result(amplitude):
    p = Project(grid=256, samples=17, waist_z=.082, elements=[], modes=[Mode(amplitude=amplitude, phase_deg=31)])
    result = simulate(p)
    k = len(result.z)-1
    before = result.intensity[k].copy()
    data = compare_reference(result, (k,"full"))
    assert data.ref.method == "gaussian" and data.z_m == p.length
    assert data.max_difference < 2e-6
    assert len(data.radius_m) == 128 and data.radius_m[0] == 0.
    np.testing.assert_array_equal(before, result.intensity[k])
    assert not np.shares_memory(data.calculated, result.intensity)
    # 整面偏暗必须能检测出来，若两条线各自归一化，该偏差会消失。
    result.intensity[k] *= .7
    weaker = compare_reference(result,(k,"core"))
    assert weaker.max_difference == pytest.approx(.3, abs=1e-5)
    assert weaker.difference[weaker.worst_index] < 0
    assert weaker.worst_index == 0


@pytest.mark.parametrize("storage", ["ram","disk"])
def test_finite_pupil_at_probe_matches_script_and_same_plane_transmission(storage):
    from scripts.validate_radial_reference import Case, compare
    case = Case(spherical_waves=-.075, z_m=.21)
    p = Project(grid=512, samples=17, storage_mode=storage, probe_z=case.z_m, elements=[
        Element(z=0.,value=.2,clear_diameter=case.diameter_m,spherical_waves=case.spherical_waves),
        Element("aperture",.33,.0002)])
    r = simulate(p)
    k = int(np.searchsorted(r.z, p.probe_z))
    data = compare_reference(r,(k,"fixed"))
    baseline = compare(case,grid=512)
    assert data.transmission == pytest.approx(baseline["project_transmission"])
    assert data.transmission > r.transmission[-1]
    np.testing.assert_allclose(data.radius_m, baseline["radius_m"])
    np.testing.assert_allclose(data.ref.intensity, baseline["reference_intensity"],atol=1e-10)
    assert data.max_difference == pytest.approx(baseline["max_error_over_reference_peak"],abs=1e-7)
    assert data.ref.change < 2e-8


def test_invalid_position_and_cancellation():
    result = simulate(Project(grid=128,samples=17))
    for key in [(-1,"core"),(len(result.z),"full"),(0,"unknown")]:
        with pytest.raises(ValueError):
            compare_reference(result,key)
    cancelled = threading.Event()
    cancelled.set()
    with pytest.raises(Cancelled):
        compare_reference(result,(0,"full"),cancelled)
    with pytest.raises(Cancelled):
        compare_reference(None,(0,"full"),cancelled)


def test_csv_project_metadata_round_trip(tmp_path):
    p = Project(grid=256,samples=17,elements=[Element(clear_diameter=.001,spherical_waves=.05)])
    result = simulate(p)
    result.provenance["quality"] = "preview"
    data = compare_reference(result,(result.focus_index,"core"))
    table, project, meta = paired_export_paths(tmp_path/"计算.csv")
    export_reference(data,table)
    assert load_project(project) == p
    with table.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    k = data.worst_index
    assert len(rows) == len(data.radius_m)
    assert float(rows[k]["x_m"]) == data.radius_m[k]
    assert float(rows[k]["I_fft_over_I0"]) == data.calculated[k]
    assert float(rows[k]["I_ref_over_I0"]) == data.ref.intensity[k]
    assert float(rows[k]["delta_over_ref_peak"]) == data.difference[k]
    info = json.loads(meta.read_text(encoding="utf-8"))
    assert info["z_m"] == result.z[result.focus_index]
    assert info["provenance"]["quality"] == "preview"
    assert info["provenance"]["backend"]["used"] == "cpu"
    assert info["method"] == "collins" and info["order"] == data.ref.order
    assert info["absolute_transmission_difference"] == abs(data.ref.throughput - data.transmission)
    assert info["max_difference"] == data.max_difference and info["worst_x_m"] == data.radius_m[k]
    assert info["warnings"] == result.warnings


def test_export_file_changed_after_selection(tmp_path):
    result = simulate(Project(grid=128,samples=17))
    data = compare_reference(result,(0,"core"))
    targets = paired_export_paths(tmp_path/"核验.csv")
    expected = export_destination_state(targets)
    targets[2].write_text("随后创建",encoding="utf-8")
    with pytest.raises(FileExistsError):
        export_reference(data,targets[0],expected=expected)
    assert targets[2].read_text(encoding="utf-8") == "随后创建"
    assert not targets[0].exists() and not targets[1].exists()


def test_expand_one_plane_same_points_no_volume(monkeypatch, tmp_path):
    from gaussian_lab.reference import expand_reference
    from gaussian_lab import optics
    p = Project(grid=512, samples=17, elements=[Element(clear_diameter=.001,spherical_waves=.075)])
    r = simulate(p)
    base = compare_reference(r,(len(r.z)-1,"fixed"))
    monkeypatch.setattr(optics,"allocate_intensity",lambda *a: pytest.fail("不应创建强度体积"))
    expanded = expand_reference(base)
    assert base.expanded is None and r.project == p
    assert expanded.ref is base.ref
    assert len(expanded.expanded.calculated) == len(base.radius_m)
    assert expanded.expanded.grid == 1024
    assert expanded.expanded.window_m == .012
    assert expanded.max_difference == pytest.approx(.0461931, abs=5e-7)
    assert expanded.expanded.max_difference == pytest.approx(.0021608,abs=5e-7)
    assert expanded.expanded.max_difference < expanded.max_difference/15
    path = tmp_path/"扩窗.csv"
    export_reference(expanded, path)
    info = json.loads((tmp_path/"扩窗.csv.meta.json").read_text(encoding="utf8"))
    assert info["expanded"]["grid"] == 1024 and info["expanded"]["backend"] == "cpu"
    assert info["expanded"]["max_difference"] == expanded.expanded.max_difference
    with path.open(encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    assert float(rows[0]["I_wide_over_I0"]) == expanded.expanded.calculated[0]
    assert float(rows[0]["delta_wide_over_ref_peak"]) == expanded.expanded.difference[0]


def test_expand_uses_selected_plane_before_later_pupil_and_weak_input():
    from gaussian_lab.reference import expand_reference
    from dataclasses import replace
    p = Project(grid=128,samples=17,probe_z=.1865432,waist_z=.04,
                modes=[Mode(amplitude=1e-18)], elements=[Element(clear_diameter=.001),
                Element("aperture",.27,.0002)])
    r = simulate(p)
    base = compare_reference(r,(int(np.searchsorted(r.z,p.probe_z)),"full"))
    check = expand_reference(base)
    full = simulate(replace(p,grid=2*p.grid,window=2*p.window))
    k = int(np.searchsorted(full.z, p.probe_z))
    np.testing.assert_allclose(check.expanded.calculated,full.intensity[k,128,128:192],rtol=2e-6)
    assert check.expanded.max_difference == np.max(abs(check.expanded.difference))


def test_expand_limits_and_cancel(monkeypatch):
    from gaussian_lab import reference
    r = simulate(Project(grid=128,samples=17))
    data = compare_reference(r,(0,"core"))
    stop = threading.Event()
    stop.set()
    with pytest.raises(Cancelled):
        reference.expand_reference(data,cancel=stop)
    monkeypatch.setattr(reference, "system_memory", lambda: {"available_bytes":1024})
    with pytest.raises(ValueError,match="内存"):
        reference.expand_reference(data)
    data.project.grid = 4096
    with pytest.raises(ValueError,match="4096"):
        reference.expand_reference(data)

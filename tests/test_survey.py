"""扫描和收敛只保存必要的光场，保留完整计算的指标定义。"""
import numpy as np
import pytest

from gaussian_lab import optics
from gaussian_lab.model import Element, Mode, Project


def _no_volume(*args, **kwargs):
    pytest.fail("数值比较不应申请全轴向强度体积")


@pytest.mark.parametrize("storage", ["disk", "auto", "ram"])
def test_comparison_does_not_allocate_volume(storage, monkeypatch):
    project = Project(grid=128, samples=17, storage_mode=storage, probe_z=.2123)
    monkeypatch.setattr(optics, "allocate_intensity", _no_volume)
    monkeypatch.setattr(optics, "checkpoint_intensity", _no_volume)
    result = optics.convergence(project)
    for summary in result["variants"].values():
        sampling = summary["provenance"]["sampling"]
        memory = summary["provenance"]["memory_estimate"]
        assert sampling["stored_planes"] <= 2
        assert sampling["evaluated_planes"] >= project.samples
        assert memory["storage_mode"] == "summary"
        assert memory["disk_bytes"] == 0
        assert memory["allocated_planes"] <= 2
        assert memory["result_bytes"] <= 2 * 4 * summary["project"]["grid"]**2
        assert summary["probe"]["z_m"] == project.probe_z


@pytest.mark.parametrize("refinement", [0, 2])
@pytest.mark.parametrize("case", ["default", "aberration", "end_focus", "asymmetric"])
def test_summary_preserves_physical_measurements(case, refinement):
    p = Project(grid=128, samples=17, focus_refinement=refinement, probe_z=.220015)
    if case == "aberration":
        p.elements[0].clear_diameter = .001
        p.elements[0].spherical_waves = -.035
    elif case == "end_focus":
        p.waist_z = p.length
        p.elements.clear()
    elif case == "asymmetric":
        p.modes.append(Mode("HG", 0, 1, .45, 30))
        p.elements.append(Element("aperture", .19, .00082))
    full = optics.simulate(p)
    compact = optics._survey(p, None, backend="cpu")
    np.testing.assert_array_equal(compact.focus_image, full.intensity[full.focus_index])
    np.testing.assert_array_equal(compact.end_image, full.intensity[-1])
    assert compact.focus_image.dtype == compact.end_image.dtype == np.float32
    if full.focus_index == len(full.z)-1:
        assert compact.focus_image is compact.end_image
    left, right = map(optics.result_summary, (full, compact))
    for data in (left, right):
        data.pop("provenance")
    assert left == right


def test_finer_variants_do_not_need_full_array_budget():
    p = Project(grid=256, samples=65, focus_refinement=0,
                memory_limit_mib=32, storage_mode="ram")
    p.validate()
    report = optics.convergence(p)
    assert report["variants"]["grid"]["project"]["storage_mode"] == "ram"
    assert p.storage_mode == "ram" and p.memory_limit_mib == 32
    p.grid *= 2
    with pytest.raises(ValueError, match="超过"):
        optics.simulate(p)

@pytest.mark.parametrize("operation", ["convergence", "scan"])
def test_comparison_progress_advances_inside_each_point_and_preserves_cancellation(operation):
    from threading import Event
    p = Project(grid=128, samples=17, focus_refinement=0)
    seen = []
    cancel = Event()

    def calculate(callback):
        if operation == "convergence":
            return optics.convergence(p, cancel=cancel, progress=callback)
        return optics.scan(p, 0, .1, .2, 3, cancel=cancel, progress=callback)

    calculate(seen.append)
    assert len(seen) > 10 and sorted(set(seen)) == seen and seen[-1] == 100
    assert min(seen) < 10

    def stop(percent):
        if 1 <= percent <= 10:
            cancel.set()

    with pytest.raises(optics.Cancelled):
        calculate(stop)


def test_focus_refinement_uses_existing_radius_grid(monkeypatch):
    calls = []
    original = optics.refine_focus

    def record(*args, **kwargs):
        radii = kwargs["radii"]
        assert radii.shape == (128, 128)
        calls.append(radii.shape)
        return original(*args, **kwargs)

    monkeypatch.setattr(optics, "refine_focus", record)
    optics.simulate(Project(grid=128, samples=17))
    assert len(calls) == 1

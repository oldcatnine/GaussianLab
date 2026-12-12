"""检查无需图形环境的光场分析、单面传播和任务取消。"""
from pathlib import Path
import subprocess
import sys
import threading

import numpy as np
import pytest

from gaussian_lab.model import Element, Mode, Project
from gaussian_lab.optics import Cancelled, Propagation, coordinates, simulate


def test_analysis_runs_without_loading_gui_libraries():
    """在独立进程实际计算两类读数，避免测试套件已加载的界面依赖干扰判断。"""
    code = """
import sys
from gaussian_lab.analysis import longitudinal_data, phase_data
from gaussian_lab.model import Project
from gaussian_lab.optics import simulate
r = simulate(Project(grid=128, samples=17))
assert phase_data(r, 0).shape == (128, 128)
assert longitudinal_data(r)[0].shape == (len(r.z), 128)
assert not {'PySide6', 'matplotlib', 'pyvista', 'vtk'} & sys.modules.keys()
"""
    process = subprocess.run([sys.executable, "-X", "utf8", "-c", code], capture_output=True,
                             cwd=Path(__file__).resolve().parents[1], encoding="utf8", timeout=30)
    assert process.returncode == 0, process.stderr


def test_weak_vortex_phase_matches_unit_amplitude_and_does_not_change_result():
    from gaussian_lab.analysis import phase_data
    p = Project(grid=128, samples=17, modes=[Mode("LG", 0, 1)])
    reference = simulate(p)
    p.modes[0].amplitude = 1e-200
    weak = simulate(p)
    entrance = phase_data(weak, 0)
    assert np.isnan(entrance[64, 64])
    assert entrance[64, 70] == pytest.approx(0, abs=1e-7)
    assert entrance[70, 64] == pytest.approx(np.pi / 2)
    np.testing.assert_equal(phase_data(weak, weak.focus_index), phase_data(reference, reference.focus_index))
    assert weak.project == p


def test_single_plane_preserves_coplanar_elements_and_rejects_earlier_positions():
    from gaussian_lab.analysis import phase_data
    p = Project(grid=128, samples=17, elements=[
        Element("lens", .05, .18), Element("lens", .12, -.14),
        Element("aperture", .12, .0007), Element("lens", .20, .15)])
    result = simulate(p)
    _, r2 = coordinates(p)
    reference = Propagation(p, r2)
    compact = Propagation(p, r2, only_last=True)
    for z in (.20, .36):
        np.testing.assert_allclose(compact.at(z), reference.at(z), rtol=1e-12, atol=1e-12)
    with pytest.raises(ValueError, match="末个元件"):
        compact.at(.12)
    i = int(np.where(result.z == .12)[0][0])
    field = reference.at(.12)
    expected = np.angle(field).astype(np.float32)
    expected[np.abs(field) <= np.abs(field).max() * .001] = np.nan
    np.testing.assert_allclose(phase_data(result, i), expected, atol=1e-6)
    assert result.project == p


def test_longitudinal_does_not_overwrite_mapped_results():
    from gaussian_lab.analysis import longitudinal_data
    r = simulate(Project(grid=128, samples=17, storage_mode="disk", modes=[Mode("HG", 0, 1)]))
    before = r.intensity.copy()
    for axis, values in (("x", before[:, 64]), ("y", before[:, :, 64]),
                         ("integral", before.sum(axis=1, dtype=float))):
        data, dark = longitudinal_data(r, axis)
        assert dark == (axis == "x")
        assert not np.shares_memory(data, r.intensity)
        expected = 10 * np.log10(np.maximum(values / (values.max() or 1), 1e-5))
        np.testing.assert_allclose(data, expected, atol=1e-5)
    np.testing.assert_equal(before, r.intensity)


def test_cancelled_analysis_stops_before_accessing_result():
    from gaussian_lab.analysis import longitudinal_data, phase_data
    event = threading.Event()
    event.set()
    with pytest.raises(Cancelled):
        phase_data(None, 0, event)
    with pytest.raises(Cancelled):
        longitudinal_data(None, cancel=event)

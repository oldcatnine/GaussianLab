"""验证完整强度磁盘缓存、文件生命周期及新增模式的物理含义。"""
from copy import deepcopy
import gc
import threading
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import numpy as np
import pytest
from gaussian_lab.model import Project, Mode, MODE_PRESET_KEYS, mode_preset, from_dict, save_project, load_project
from gaussian_lab.optics import (
    simulate, coordinates, initial_field, Cancelled, export_result, convergence, result_metadata,
)
from gaussian_lab.memory import estimate_memory
from gaussian_lab import storage


def test_scan_never_creates_disk_volume(monkeypatch):
    from gaussian_lab import optics

    def no_volume(*args, **kwargs):
        pytest.fail("参数扫描不应分配完整体数据或写入磁盘缓存")

    monkeypatch.setattr(optics, "allocate_intensity", no_volume)
    monkeypatch.setattr(optics, "checkpoint_intensity", no_volume)
    project = Project(grid=128, samples=17, focus_refinement=0, storage_mode="disk")
    rows = optics.scan(project, 0, .10, .14, 3)
    assert len(rows) == 3 and all(row["min_r86_m"] > 0 for row in rows)


def test_export_stops_when_confirmed_target_changes_during_staging(tmp_path):
    csv, sidecar = (tmp_path / name for name in ("data.csv", "data.project.json"))
    sidecar.write_bytes(b"approved old")
    expected = storage.export_destination_state((csv, sidecar))

    def stage(new_csv, new_sidecar):
        new_csv.write_bytes(b"our rows")
        new_sidecar.write_bytes(b"our model")
        sidecar.write_bytes(b"updated by another program")

    with pytest.raises(FileExistsError, match="确认后发生变化"):
        storage.write_export_bundle((csv, sidecar), stage, expected=expected)
    assert not csv.exists()
    assert sidecar.read_bytes() == b"updated by another program"


def test_propagation_export_uses_only_one_staging_directory_for_project(tmp_path, monkeypatch):
    project = Project(grid=128, samples=17, focus_refinement=0)
    result = simulate(project)
    target = tmp_path / "propagation.csv"
    # 以目标目录的相对长度模拟 Windows 常规路径预算，兼容已启用长路径的机器。
    limit = len(str(tmp_path)) + 65
    write_text = Path.write_text

    def write_with_path_limit(path, *args, **kwargs):
        if len(str(path)) > limit:
            raise FileNotFoundError("模拟 Windows 路径超过处理上限")
        return write_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", write_with_path_limit)
    export_result(result, target)
    assert all(path.is_file() for path in storage.csv_export_paths(target))
    assert load_project(target.with_suffix(".project.json")) == project


def test_export_only_links_convergence_from_same_actual_backend():
    project = Project(grid=128, samples=17, focus_refinement=0)
    result = simulate(project)
    report = convergence(project)
    backend = report["variants"]["base"]["provenance"]["backend"]
    backend["requested"] = "auto"
    backend["reason"] = "小网格优先 CPU"
    assert result_metadata(result, report)["convergence"] is report

    for key, value in (("used", "cuda"), ("device", "另一设备"), ("precision", "complex64 / float32")):
        unrelated = deepcopy(report)
        unrelated["variants"]["base"]["provenance"]["backend"][key] = value
        assert result_metadata(result, unrelated)["convergence"] is None


def test_parallel_export_rejects_second_process_in_same_directory(tmp_path, monkeypatch):
    import subprocess
    import sys

    csv, project = (tmp_path / name for name in ("data.csv", "data.project.json"))
    csv.write_bytes(b"old csv")
    project.write_bytes(b"old project")
    code = """
from pathlib import Path
import sys
from gaussian_lab.storage import write_export_bundle
p = Path(sys.argv[1])
try:
    write_export_bundle((p, p.with_suffix('.project.json')), lambda *files: files[0].write_bytes(b'wrong'))
except BlockingIOError:
    sys.exit(42)
sys.exit(1)
"""

    replace = Path.replace
    competing_runs = []

    def replace_with_competing_export(source, target):
        result = replace(source, target)
        if source.parent.name == "new" and Path(target) == csv:
            second = subprocess.run([sys.executable, "-c", code, str(csv)], timeout=20, capture_output=True)
            competing_runs.append(second.returncode)
            assert second.returncode == 42, second.stderr.decode(errors="replace")
        return result

    def writer(new_csv, new_project):
        new_csv.write_bytes(b"new csv")
        new_project.write_bytes(b"new project")

    monkeypatch.setattr(Path, "replace", replace_with_competing_export)
    storage.write_export_bundle((csv, project), writer)
    assert competing_runs == [42]
    assert (csv.read_bytes(), project.read_bytes()) == (b"new csv", b"new project")
    assert sorted(path.name for path in tmp_path.iterdir()) == ["data.csv", "data.project.json"]


@pytest.mark.parametrize("phase", ["生成文件", "备份已有文件", "提交新文件"])
def test_export_bundle_preserves_original_group_after_write_error(tmp_path, monkeypatch, phase):
    first, second, new = (tmp_path / name for name in ("传播.csv", "项目.json", "能量.csv"))
    first.write_bytes(b"old data")
    second.write_bytes(b"old project")
    replace = Path.replace

    def write_files(staged_first, staged_second, staged_new):
        staged_first.write_bytes(b"new data")
        staged_second.write_bytes(b"new project")
        if phase == "生成文件":
            raise PermissionError("模拟生成失败")
        staged_new.write_bytes(b"new energy")

    def fail_during_replace(path, destination):
        if (phase == "备份已有文件" and path == second) or (
            phase == "提交新文件" and path.parent.name == "new" and Path(destination) == new
        ):
            raise PermissionError("模拟替换失败")
        return replace(path, destination)

    monkeypatch.setattr(Path, "replace", fail_during_replace)
    with pytest.raises(PermissionError):
        storage.write_export_bundle((first, second, new), write_files)
    assert first.read_bytes() == b"old data" and second.read_bytes() == b"old project"
    assert not new.exists()
    assert not list(tmp_path.glob(".gaussianlab-export-*"))


@pytest.mark.parametrize("key", MODE_PRESET_KEYS)
def test_requested_modes_and_power(key):
    modes = mode_preset(key)
    if key.startswith("LG"):
        assert modes == [Mode("LG", 0, int(key[-1]))]
    elif "+" not in key:
        assert modes == [Mode("HG", int(key[-2]), int(key[-1]))]
    else:
        assert modes == [Mode("HG", 0, 1), Mode("HG", 1, 0)]
    p = Project(grid=256, elements=[], modes=modes)
    _, r2 = coordinates(p)
    field = initial_field(p, r2)
    power = np.sum(abs(field)**2) * (p.window/p.grid)**2
    expected = np.pi*p.waist**2/2 * (2 if "+" in key else 1)
    assert power == pytest.approx(expected, rel=1e-9)
    if key.startswith("TEM") and "+" not in key:
        # 沿非节点的偏轴截线计数符号变化，独立验证两个方向的阶数和轴向对应。
        mid = p.grid//2
        for line, order in ((field[mid+5,:].real,modes[0].n),(field[:,mid+5].real,modes[0].m)):
            values = line[abs(line)>abs(line).max()*1e-10]
            assert np.count_nonzero(np.diff(np.signbit(values))) == order
    if key.startswith("LG"):
        mid = p.grid//2
        assert field[mid, mid] == 0
        assert field[mid+4, mid]/field[mid, mid+4] == pytest.approx(1j**int(key[-1]))


def test_tem_axes_and_coherent_phase():
    p = Project(grid=128, elements=[], modes=mode_preset("TEM03"))
    _, r2 = coordinates(p)
    a = initial_field(p, r2)
    p.modes = mode_preset("TEM30")
    np.testing.assert_allclose(initial_field(p, r2), a.T, atol=1e-14)
    p.modes = mode_preset("TEM01+TEM10")
    same = abs(initial_field(p, r2))**2
    assert same[68, 60] == pytest.approx(0, abs=1e-25)
    p.modes[1].phase_deg = 90
    quadrature = abs(initial_field(p, r2))**2
    assert quadrature[68, 60] > 0
    np.testing.assert_allclose(quadrature, quadrature.T, atol=1e-14)


def test_all_requested_tem_combinations_are_available():
    requested = {"TEM00","TEM01","TEM02","TEM10","TEM20","TEM21","TEM12","TEM30"}
    complete = {f"TEM{n}{m}" for n in range(4) for m in range(4)}
    assert requested <= set(MODE_PRESET_KEYS)
    assert complete <= set(MODE_PRESET_KEYS)
    assert len(MODE_PRESET_KEYS) == len(set(MODE_PRESET_KEYS)) == 22


def test_storage_choices_extended_sampling_and_roundtrip(tmp_path):
    p = Project(grid=4096, samples=2049)
    p.validate()
    assert p.selected_storage() == "disk"
    assert estimate_memory(p)["disk_bytes"] == p.result_storage_bytes()
    assert p.resident_result_bytes() == 64*1024**2
    path = tmp_path/"disk.json"
    save_project(p, path)
    assert load_project(path) == p
    p.storage_mode = "ram"
    with pytest.raises(ValueError, match="384 MiB"):
        p.validate()
    p.storage_mode = "bad"
    with pytest.raises(ValueError, match="存储"):
        p.validate()
    assert from_dict({"grid":128, "samples":17}).storage_mode == "ram"


def test_disk_ram_identical_refined_focus_and_view_lifetime(monkeypatch):
    p = Project(grid=128, samples=17, focus_refinement=2)
    expected = simulate(p)
    p.storage_mode = "disk"
    # 每张平面都重映射，覆盖焦面插入时的倒序移动与文件切片所有权。
    monkeypatch.setattr(Project, "resident_result_bytes", lambda self: self.grid**2*4)
    actual = simulate(p)
    assert actual.focus["z_m"] not in p.sampling_positions()
    np.testing.assert_array_equal(expected.intensity, actual.intensity)
    np.testing.assert_array_equal(expected.z, actual.z)
    np.testing.assert_array_equal(expected.r86, actual.r86)
    view = actual.intensity[actual.focus_index]
    path = view._owner.path
    peak = float(view.max())
    del actual
    gc.collect()
    assert path.exists() and float(view.max()) == peak
    del view
    gc.collect()
    assert not path.exists() and not path.parent.exists()


def test_disk_checkpoints_reuse_sampling_plan_across_remaps(monkeypatch):
    project = Project(grid=128, samples=641, elements=[], memory_limit_mib=32)
    sampling_positions = Mock(wraps=project.sampling_positions)
    monkeypatch.setattr(project, "sampling_positions", sampling_positions)
    images = storage.allocate_intensity(project)
    images[0, 0, 0] = 37
    first_mapping = images._mmap
    images = storage.checkpoint_intensity(images, project, completed=1)
    initial_count = sampling_positions.call_count
    images = storage.checkpoint_intensity(images, project, completed=511)
    assert images._mmap is first_mapping
    # 32 MiB 可容纳 512 张该网格的平面，越过边界后写入值仍能读回。
    images = storage.checkpoint_intensity(images, project, completed=512)
    assert first_mapping.closed and images[0, 0, 0] == 37
    second_mapping = images._mmap
    images[512, 0, 0] = 41
    images = storage.checkpoint_intensity(images, project, completed=513, force=True)
    assert second_mapping.closed and images[512, 0, 0] == 41
    assert sampling_positions.call_count == initial_count


def test_auto_exceeds_ram_budget_without_reducing_sampling():
    p = Project(grid=128, samples=641, memory_limit_mib=32, focus_refinement=0, elements=[])
    r = simulate(p)
    assert isinstance(r.intensity, storage.DiskIntensity)
    assert r.intensity.shape == (641,128,128)
    assert r.provenance["memory_estimate"]["storage_mode"] == "disk"
    path = r.intensity._owner.path
    del r
    gc.collect()
    assert not path.exists()


def test_cancel_and_disk_full_cleanup(monkeypatch, tmp_path):
    def make_dir(**kwargs):
        directory = tmp_path / "private-result"
        directory.mkdir()
        return str(directory)
    monkeypatch.setattr(storage.tempfile, "mkdtemp", make_dir)
    p = Project(grid=128, samples=17, storage_mode="disk")
    cancel = threading.Event()
    with pytest.raises(Cancelled):
        simulate(p, progress=lambda value: cancel.set(), cancel=cancel)
    gc.collect()
    assert list(tmp_path.iterdir()) == []
    monkeypatch.setattr(storage.shutil, "disk_usage", lambda _: SimpleNamespace(free=1))
    with pytest.raises(ValueError, match="磁盘空间不足"):
        storage.allocate_intensity(p)
    assert list(tmp_path.iterdir()) == []


def test_scene_reuses_mounts_for_sampling_and_focal_edits():
    """镜架只随外观和位置变更，焦距同号与采样变化无需重建。"""
    from gaussian_lab.scene import _geometry_signature, _lens_glass

    p = Project()
    original = _geometry_signature(p)
    p.samples *= 2
    p.elements[0].value *= 2
    assert _geometry_signature(p) == original
    p.elements[0].value *= -1
    negative = _geometry_signature(p)
    assert negative != original
    p.elements[0].clear_diameter = .001
    assert _geometry_signature(p) != negative
    for positive in (True, False):
        glass = _lens_glass(100., 12.5, positive)
        z, x, y = glass.points.T
        radii = np.hypot(x, y)
        assert radii.max() == pytest.approx(12.5)
        assert (z.min() + z.max()) / 2 == pytest.approx(100.)
        assert bool(np.ptp(z[radii == 0]) > np.ptp(z[np.isclose(radii, 12.5)])) == positive


def test_scene_screen_cache_is_bounded_and_does_not_retain_disk_mapping():
    """回访已看过的截面时避免反复读取整面求峰值，缓存仅保留小块抽样。"""
    from gaussian_lab.scene import OpticalScene

    result = simulate(Project(grid=128, samples=17, storage_mode="disk"))
    scene = SimpleNamespace(result=result, _screen_cache={}, screen_scale=None)
    for index in range(17):
        indices, image = OpticalScene.plane_samples(scene, index, maximum=11)
        assert result.project.grid // 2 in indices
        raw = result.intensity[index]
        np.testing.assert_array_equal(image, raw[np.ix_(indices, indices)] / raw.max())
    assert len(scene._screen_cache) <= 8
    assert OpticalScene.plane_samples(scene, 16, maximum=11)[1] is image
    assert OpticalScene.plane_samples(scene, 16, maximum=5)[0].size <= 6
    from gaussian_lab.rendering import common_scale
    scene.screen_scale = common_scale(result)
    indices, locked = OpticalScene.plane_samples(scene, 16, maximum=11)
    assert locked is not image and len(scene._screen_cache) <= 8
    np.testing.assert_array_equal(locked, raw[np.ix_(indices, indices)] / result.volume_peak)
    scene.screen_scale = None
    assert OpticalScene.plane_samples(scene, 16, maximum=11)[1] is image
    path = result.intensity._owner.path
    del raw, result, scene.result
    gc.collect()
    assert not path.exists()

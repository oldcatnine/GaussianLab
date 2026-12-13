"""后台绘图必须保持快照、响应取消且不能覆盖确认后变动的目标。"""
import sys
import time

import numpy as np
import pytest

from gaussian_lab import export_worker as worker
from gaussian_lab.model import Project
from gaussian_lab.optics import simulate
from gaussian_lab.plot_export import PlotSnapshot


@pytest.fixture(scope="module")
def field():
    return simulate(Project(grid=128, samples=17))


def snapshot(field):
    return PlotSnapshot("spot", (field, 2, False, True), (), False, "")


def test_only_one_plane_transferred(field, tmp_path):
    worker._pack(snapshot(field), tmp_path)
    with np.load(tmp_path / "arrays.npz", allow_pickle=False) as arrays:
        assert sum(arrays[k].nbytes for k in arrays.files) < 2 * field.intensity[0].nbytes
        np.testing.assert_equal(arrays["plane0"], field.intensity[2])


@pytest.mark.parametrize("key", ["spot", "compare", "longitudinal"])
def test_real_child_exports(field, key, tmp_path):
    args = {"spot": (field, 1, False, True), "compare": (field, 0, field, 1, "双方案", 0),
            "longitudinal": (field, "y", None)}[key]
    target = tmp_path / ("测试.svg" if key == "compare" else "测试")
    task = worker.ExportTask(PlotSnapshot(key, args, ((0, "x", (-1, 1)),), False, ""), target)
    task.start()
    task.join(60)
    assert not task.is_alive() and not task.error and not task.cancelled, task.error
    assert task.saved == (target if target.suffix else target.with_suffix(".png"))
    assert task.saved.stat().st_size > 5000
    assert task.saved.read_bytes().startswith(b"<?xml" if key == "compare" else b"\x89PNG")


def test_changed_destination_is_preserved(field, monkeypatch, tmp_path):
    target = tmp_path / "original.png"
    target.write_bytes(b"old")

    def render(self, folder):
        target.write_bytes(b"other app")
        (folder / "image.png").write_bytes(b"own image")

    monkeypatch.setattr(worker.ExportTask, "_render", render)
    task = worker.ExportTask(snapshot(field), target)
    task.start()
    task.join(5)
    assert "发生变化" in task.error
    assert task.saved is None and target.read_bytes() == b"other app"


@pytest.mark.parametrize("result", ["timeout", "cancel", "crash"])
def test_abort_retains_original_and_cleans_up(field, tmp_path, monkeypatch, result):
    monkeypatch.setattr(worker.tempfile, "tempdir", str(tmp_path))
    code = "raise SystemExit(2)" if result == "crash" else "import time; time.sleep(10)"
    monkeypatch.setattr(worker, "_command", lambda: [sys.executable, "-c", code])
    path = tmp_path / "保留.png"
    path.write_bytes(b"original")
    task = worker.ExportTask(snapshot(field), path, timeout=.2 if result == "timeout" else 5)
    task.start()
    if result == "cancel":
        time.sleep(.12)
        task.cancel()
    task.join(5)
    assert not task.is_alive() and task.saved is None
    if result == "cancel":
        assert task.cancelled and not task.error
    else:
        assert ("超时" if result == "timeout" else "退出") in task.error
    assert path.read_bytes() == b"original" and list(tmp_path.iterdir()) == [path]


def test_invalid_invocation_or_extension(field, tmp_path, monkeypatch):
    monkeypatch.delenv("GAUSSIANLAB_RENDER_JOB", raising=False)
    assert worker.render_main() != 0
    with pytest.raises(ValueError):
        worker.ExportTask(snapshot(field), tmp_path / "bad.npy")


@pytest.mark.parametrize("suffix", [".png", ".pdf", ".svg"])
def test_child_uses_parent_selected_temp_even_if_environment_differs(field, monkeypatch, tmp_path, suffix):
    """模拟父进程已缓存可写目录、子进程另行探测到不同路径。"""
    import os
    selected = tmp_path / "父进程 临时目录"
    selected.mkdir()
    other = tmp_path / "另一个目录"
    if suffix == ".pdf":
        other.write_bytes(b"unavailable")
    else:
        other.mkdir()
    monkeypatch.setattr(worker.tempfile, "tempdir", str(selected))
    for key in ("TMPDIR", "TMP", "TEMP"):
        monkeypatch.setenv(key, str(other))
    target = tmp_path / ("结果" + suffix)
    task = worker.ExportTask(snapshot(field), target)
    task.start()
    task.join(45)
    assert not task.is_alive() and not task.error, task.error
    assert task.saved == target and target.stat().st_size > 5000
    assert not list(selected.iterdir())
    assert all(os.environ[key] == str(other) for key in ("TMPDIR", "TMP", "TEMP"))


@pytest.mark.parametrize("mode", ["outside", "existing", "error", "prefix", "wrong_format"])
def test_render_main_rejects_untrusted_directory_and_prior_files(monkeypatch, tmp_path, mode):
    root = tmp_path / "允许"
    root.mkdir()
    name = ("其他" if mode == "prefix" else worker._PREFIX) + "case"
    job = (tmp_path if mode == "outside" else root) / name
    job.mkdir()
    if mode in ("existing", "error"):
        existing = job / ("image.png" if mode == "existing" else "error.txt")
        existing.write_bytes(b"original")
    monkeypatch.setattr(worker.tempfile, "tempdir", str(root))
    monkeypatch.setenv("GAUSSIANLAB_RENDER_JOB", str(job))
    monkeypatch.setenv("GAUSSIANLAB_RENDER_FORMAT", ".exe" if mode == "wrong_format" else ".png")
    monkeypatch.setattr(sys, "argv", ["GaussianLab", "--render-plot"])
    assert worker.render_main() == 2
    if mode in ("existing", "error"):
        assert existing.read_bytes() == b"original"
    else:
        assert not list(job.iterdir())


def test_missing_scratch_space_preserves_image_and_reports_action(field, tmp_path, monkeypatch):
    def blocked(*args, **kwargs):
        raise PermissionError("blocked scratch")

    path = tmp_path / "已有.png"
    path.write_bytes(b"original")
    monkeypatch.setattr(worker.tempfile, "TemporaryDirectory", blocked)
    task = worker.ExportTask(snapshot(field), path)
    task.run()
    assert task.saved is None and path.read_bytes() == b"original"
    assert "临时目录" in task.error and "可写" in task.error

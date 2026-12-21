"""复核便携版的缓存位置、离线文件优先级和无写入权限的处理。"""
from pathlib import Path
import hashlib
import json
import os
import sys
import tempfile
import zipfile

import pytest

from gaussian_lab import backend


def _prepare(tmp_path, monkeypatch):
    primary = tmp_path / "temp"
    primary.mkdir()
    local = tmp_path / "local"
    local.mkdir()
    source = tmp_path / "随包组件"
    source.mkdir()
    (source / "RUNTIME-MANIFEST.json").write_text('{"files":[]}', encoding="utf8")
    monkeypatch.setattr(tempfile, "tempdir", str(primary))
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    monkeypatch.delenv("GAUSSIANLAB_CUDA_CACHE", raising=False)
    return primary, local, source


def test_automatic_cache_skips_unwritable_temp(tmp_path, monkeypatch):
    primary, local, source = _prepare(tmp_path, monkeypatch)
    first = primary / "GaussianLab" / "runtimes"
    first.mkdir(parents=True)
    original = os.mkdir
    def denied(path, *args, **kwargs):
        if Path(path).parent == first:
            raise PermissionError("拒绝创建子目录")
        return original(path, *args, **kwargs)
    monkeypatch.setattr(os, "mkdir", denied)
    target = backend.bundled_runtime(source)
    assert target.parent.samefile(local / "GaussianLab" / "runtimes")
    assert (target / ".ready").is_file() and list(first.iterdir()) == []


def test_automatic_cache_skips_chinese_temp_without_alias(tmp_path, monkeypatch):
    _, local, source = _prepare(tmp_path, monkeypatch)
    chinese = tmp_path / "临时目录"
    chinese.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(chinese))
    if sys.platform == "win32":
        import ctypes
        monkeypatch.setattr(ctypes.windll.kernel32, "GetShortPathNameW", lambda *args: 0)
    assert backend.bundled_runtime(source).parent.samefile(local / "GaussianLab" / "runtimes")


def test_explicit_cache_denial_is_actionable_and_not_silently_redirected(tmp_path, monkeypatch):
    primary, local, source = _prepare(tmp_path, monkeypatch)
    explicit = tmp_path / "explicit"
    explicit.mkdir()
    monkeypatch.setenv("GAUSSIANLAB_CUDA_CACHE", str(explicit))
    def deny(*args, **kwargs):
        raise PermissionError("权限不足")
    monkeypatch.setattr(os, "mkdir", deny)
    with pytest.raises(PermissionError, match="GAUSSIANLAB_CUDA_CACHE"):
        backend.bundled_runtime(source)
    assert not list(primary.iterdir()) and not list(local.iterdir())


def test_readonly_runtime_falls_back_without_loop(tmp_path, monkeypatch):
    primary, local, source = _prepare(tmp_path, monkeypatch)
    attempts = []
    def denied(path, *args, **kwargs):
        attempts.append(Path(path))
        raise PermissionError("拒绝新建")
    for root in [primary, local]:
        (root / "GaussianLab" / "runtimes").mkdir(parents=True)
    monkeypatch.setattr(os, "mkdir", denied)
    with pytest.raises(PermissionError, match="可写"):
        backend.bundled_runtime(source)
    assert len(attempts) == 2


def test_verifier_uses_fresh_child_of_user_cache(tmp_path, monkeypatch):
    from scripts import verify_release
    primary, _, _ = _prepare(tmp_path, monkeypatch)
    root = tmp_path / "explicit"
    root.mkdir()
    monkeypatch.setenv("GAUSSIANLAB_CUDA_CACHE", str(root))
    checks = []
    def observe(cmd, **kwargs):
        checks.append(Path(kwargs["env"]["GAUSSIANLAB_CUDA_CACHE"]))
        raise InterruptedError("已记录独立缓存")
    monkeypatch.setattr(verify_release.subprocess, "run", observe)
    for i in (1, 2):
        with pytest.raises(InterruptedError):
            verify_release.run_frozen_smoke(tmp_path, tmp_path / str(i), "cuda")
    assert checks[0] != checks[1]
    assert all(p.parent.samefile(root) and p.is_dir() and not list(p.iterdir()) for p in checks)
    assert not list(primary.iterdir())


def test_cupy_can_use_memory_if_disk_cache_denied(tmp_path, monkeypatch):
    monkeypatch.delenv("CUPY_CACHE_DIR", raising=False)
    monkeypatch.delenv("CUPY_CACHE_IN_MEMORY", raising=False)
    def blocked(*args, **kwargs):
        raise PermissionError("缓存不可写")
    monkeypatch.setattr(Path, "mkdir", blocked)
    backend.configure_cuda_cache(tmp_path)
    assert os.environ.get("CUPY_CACHE_IN_MEMORY") == "1"
    assert "CUPY_CACHE_DIR" not in os.environ


@pytest.mark.parametrize("mode", ["sibling", "explicit", "tampered", "source", "wrong-name", "cwd"])
def test_offline_headers_trust_only_pinned_wheel_at_application(mode, tmp_path, monkeypatch):
    import requests
    folder = tmp_path / "应用 目录"
    folder.mkdir()
    monkeypatch.setattr(sys, "frozen", mode != "source", raising=False)
    monkeypatch.setattr(sys, "executable", str(folder / "GaussianLab.exe"))
    monkeypatch.delenv("GAUSSIANLAB_CUDA_HEADERS_WHEEL", raising=False)
    monkeypatch.chdir(tmp_path)
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    wheel = folder / "pinned.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("nvidia/cuda_runtime/include/cuda_runtime.h", b"header")
        archive.writestr("unrelated.py", b"excluded")
    raw = wheel.read_bytes()
    checksum = hashlib.sha256(raw).hexdigest()
    record = {"url": "https://files.pythonhosted.org/pinned.whl", "filename": "pinned.whl",
              "bytes": len(raw), "sha256": checksum}
    (runtime / "CUDA-HEADERS.json").write_text(json.dumps(record), encoding="utf8")
    class DownloadRequested(Exception):
        pass
    def blocked(*args, **kwargs):
        raise DownloadRequested()
    monkeypatch.setattr(requests, "get", blocked)
    if mode in ("source", "wrong-name", "cwd"):
        if mode == "wrong-name":
            wheel.rename(folder / "different.whl")
        if mode == "cwd":
            wheel.rename(tmp_path / wheel.name)
        with pytest.raises(DownloadRequested):
            backend.ensure_cuda_headers(runtime)
        assert not (runtime / ".headers-ready").exists()
        return
    if mode in ("tampered", "explicit"):
        wheel.write_bytes(bytes(len(raw)))
    if mode == "tampered":
        with pytest.raises(RuntimeError, match="摘要"):
            backend.ensure_cuda_headers(runtime)
        assert not (runtime / ".headers-ready").exists()
        assert not (runtime / "nvidia").exists() and not list(runtime.glob("*.whl"))
        return
    if mode == "explicit":
        explicit = tmp_path / "chosen.whl"
        explicit.write_bytes(raw)
        monkeypatch.setenv("GAUSSIANLAB_CUDA_HEADERS_WHEEL", str(explicit))
    backend.ensure_cuda_headers(runtime)
    assert (runtime / ".headers-ready").read_text(encoding="ascii") == checksum
    source = "local-wheel" if mode == "explicit" else "adjacent-wheel"
    assert (runtime / ".headers-source").read_text(encoding="ascii") == source
    assert (runtime / "nvidia/cuda_runtime/include/cuda_runtime.h").read_bytes() == b"header"
    assert not (runtime / "unrelated.py").exists() and wheel.is_file()

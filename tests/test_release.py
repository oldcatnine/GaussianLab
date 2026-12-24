"""验证发行入口、发布保护及证据记录，单元测试不修改网络状态。"""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def test_release_entry_defers_gui_until_run():
    spec = importlib.util.spec_from_file_location("release_entry", ROOT / "app_entry.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert callable(module.main)


def test_render_entry_rejects_missing_export_context(monkeypatch):
    import app_entry
    monkeypatch.delenv("GAUSSIANLAB_RENDER_JOB", raising=False)
    monkeypatch.delenv("GAUSSIANLAB_RENDER_FORMAT", raising=False)
    monkeypatch.setattr(sys, "argv", ["GaussianLab", "--render-plot"])
    assert app_entry.main() == 2


def test_frozen_comparison_assertions_run_on_cpu():
    from gaussian_lab.release_smoke import check_comparison
    record = check_comparison("cpu")
    assert record["probe_z_m"] == .22 and record["selected_mm"] == 1.5
    assert len(record["retained"]) == 4 and max(record["retained"]) <= 2
    assert record["disk_bytes"] == 0


def test_distribution_includes_guide_and_source_notice():
    for file in ("USER_GUIDE-v0.1.0.md", "release-notes-v0.1.0.md", "THIRD-PARTY-NOTICES.md"):
        assert (ROOT / "docs" / file).is_file()
    text = (ROOT / "docs/THIRD-PARTY-NOTICES.md").read_text(encoding="utf-8")
    assert "LGPL" in text and "Corresponding-Source.zip" in text
    assert "_internal" in text
    spec = (ROOT / "GaussianLab.spec").read_text(encoding="utf-8")
    assert "'qpdf.dll'" in spec and "'qtvirtualkeyboardplugin.dll'" in spec
    assert "runtime_names" in spec and "pyside_path / name" in spec
    assert "'icuuc.dll'" in spec


def test_portable_guide_links_resolve_from_bundle_root():
    import re
    from scripts.prepare_release import TAG, portable_document, portable_info
    info = portable_info()
    assert "球差与 M²" in info and "出射 M²" in info
    for label in (TAG[1:], "GaussianLab.exe", "_internal", "F1", "CPU", "CUDA", "NVIDIA", "口径", "mm",
                  "头文件", "离线", "docs/acceleration.md", "LGPLv3"):
        assert label in info
    for name in (f"USER_GUIDE-{TAG}.md", f"release-notes-{TAG}.md"):
        links = re.findall(r"\]\(([^)#\n]+)(?:#[^)]*)?\)", portable_document(name))
        official = json.loads((ROOT / "packaging/cuda-headers-wheel.json").read_text(encoding="utf8"))
        assert any(link.startswith("docs/") for link in links)
        for link in links:
            if link == official["url"]:
                continue
            assert link.startswith("docs/") and (ROOT / link).is_file(), link


def test_portable_diagnostic_start_keeps_error_code_and_explains_overlay(tmp_path):
    """便携版启动器在路径含空格、崩溃和未解压完整时都留下可读的提示。"""
    if sys.platform != "win32":
        return
    import shutil
    folder = tmp_path / "测试 便携版"
    folder.mkdir()
    script = folder / "启动检查.cmd"
    shutil.copyfile(ROOT / "packaging" / script.name, script)

    def launch(data=b" "):
        return subprocess.run([os.environ["COMSPEC"], "/d", "/c", script.name], cwd=folder,
                              input=data, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=10)

    missing = launch()
    assert missing.returncode != 0 and "完整解压" in missing.stdout.decode("utf-8", "replace")
    # 让测试目录中的控制台程序返回给定状态，启动脚本保持原样。
    shutil.copyfile(os.environ["COMSPEC"], folder / "GaussianLab.exe")
    (folder / "_internal").mkdir()
    for status in (-1073741819, 0):
        run = launch(f"exit {status}\r\n ".encode("ascii"))
        message = run.stdout.decode("utf-8", "replace")
        assert run.returncode == status & 0xffffffff
        assert ("0xC0000005" in message and "游戏加加" in message) == (status != 0)


def test_publisher_requires_explicit_action_and_has_no_hardcoded_token():
    command = subprocess.run([sys.executable, str(ROOT / "scripts/publish_github.py"), "--help"],
                             capture_output=True, text=True, encoding="utf-8", env={**os.environ,"PYTHONIOENCODING":"utf-8"})
    assert command.returncode == 0
    assert "--visibility" in command.stdout
    text = (ROOT / "scripts/publish_github.py").read_text(encoding="utf-8")
    assert "GIT_TERMINAL_PROMPT" in text
    assert "'ghp_" not in text and '"ghp_' not in text


def test_upload_reader_and_bulk_proxy_configuration(tmp_path):
    spec = importlib.util.spec_from_file_location("publisher", ROOT / "scripts/publish_github.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    path = tmp_path / 'sample.bin'
    path.write_bytes(b'abc' * 100)
    stream = module.UploadReader(path)
    try:
        assert len(stream) == 300
        assert stream.read(7) == b'abcabca'
        assert stream.tell() == 7
    finally:
        stream.close()
    adapter = module.BulkUploadAdapter()
    assert adapter.poolmanager.connection_pool_kw['blocksize'] == 1024**2
    proxy = adapter.proxy_manager_for('http://localhost:12345')
    assert proxy.connection_pool_kw['blocksize'] == 1024**2


def test_published_private_release_has_verified_frozen_evidence():
    release = json.loads((ROOT / 'docs/github-release-v0.1.0.json').read_text(encoding='utf-8'))
    smoke = json.loads((ROOT / 'docs/github-release-smoke-v0.1.0.json').read_text(encoding='utf-8'))
    assert release['private'] is True and release['draft'] is False
    assert release['tag'] == 'v0.1.0'
    assert len(release['assets']) == 2  # 两个压缩包；校验清单由下载集成验证脚本检查。
    for asset in release['assets']:
        assert asset['github_digest'] == 'sha256:' + asset['sha256']
        assert asset['bytes'] > 0
    assert smoke['frozen'] is True and smoke['status'] == 'passed'
    assert len(smoke['cases']) == 3 and smoke['scan_points'] == 3



def test_current_versions_and_export_backends_are_consistent():
    from gaussian_lab import __version__
    assert __version__ == "5.1.1"
    text = (ROOT / "packaging/windows-version-info.txt").read_text(encoding="utf-8")
    windows_version = tuple(map(int, __version__.split("."))) + (0,)
    for field in ("filevers", "prodvers"):
        assert f"{field}={windows_version}" in text
    for field in ("FileVersion", "ProductVersion"):
        assert f"StringStruct('{field}', '{__version__}')" in text
    spec = (ROOT / "GaussianLab.spec").read_text(encoding="utf-8")
    assert "packaging/windows-version-info.txt" in spec
    assert "matplotlib.backends.backend_svg" in spec and "matplotlib.backends.backend_pdf" in spec
    for name in (f"USER_GUIDE-v{__version__}.md", f"release-notes-v{__version__}.md"):
        content = (ROOT / "docs" / name).read_text(encoding="utf8")
        assert f"V{__version__}" in content and "口径" in content
    for name in (f"USER_GUIDE-v{__version__}.md", "项目学习手册.html"):
        guide = (ROOT / "docs" / name).read_text(encoding="utf8")
        assert rf"%LOCALAPPDATA%\Programs\GaussianLab\v{__version__}" in guide
        assert "从网络下载的便携包" in guide and "不要关闭系统防护" in guide


def test_portable_readme_links_and_qt_companion():
    """随包首页的本地链接只指向交付内容，许可说明与同版 Qt 附件对应。"""
    import re
    from urllib.parse import unquote
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    paths = re.findall(r"\]\(([^):#\n]+)(?:#[^)]*)?\)", readme)
    missing = []
    for target in paths:
        path = Path(unquote(target))
        if (path.as_posix() not in {"LICENSE", "README.md", "THIRD-PARTY-NOTICES.md"}
                and (path.parts[:1] != ("docs",) or ".." in path.parts or not (ROOT / path).is_file())):
            missing.append(target)
    assert not missing
    notice = (ROOT / "docs/THIRD-PARTY-NOTICES.md").read_text(encoding="utf-8")
    assert "GaussianLab-<版本标签>-Qt-Corresponding-Source.zip" in notice


def test_qt_sources_have_fixed_names_urls_and_hashes():
    rows = json.loads((ROOT / "packaging/qt-source-manifest.json").read_text(encoding="utf-8"))
    assert len(rows) == 4
    for row in rows:
        assert row["name"] == row["url"].rsplit("/", 1)[-1]
        assert row["url"].startswith("https://download.qt.io/")
        assert len(row["sha256"]) == 64 and set(row["sha256"]) <= set("0123456789abcdef")


def test_v31_portable_evidence_matches_extracted_dual_backend():
    artifacts = json.loads((ROOT / "docs/release-artifacts-v3.1.0.json").read_text(encoding="utf-8"))
    smoke = json.loads((ROOT / "docs/release-smoke-v3.1.0.json").read_text(encoding="utf-8"))
    assert artifacts["version"] == "3.1.0"
    assert len(artifacts["assets"]) == 3
    assert all(row["zip_crc"] == "passed" for row in artifacts["assets"])
    for backend in ("cpu", "cuda"):
        report = smoke[backend]
        assert report["version"] == artifacts["version"] and report["frozen"]
        assert report["status"] == artifacts["frozen_smoke"][backend] == "passed"
        assert report["exit_code"] == 0
        assert report["executable_sha256"] == artifacts["executable_sha256"]
        assert len(report["cases"]) == 3
        assert all(case["backend"]["used"] == backend for case in report["cases"])
        assert report["preview"]["backend"]["used"] == backend
    assert smoke["cuda"]["headers_download_verified"]


def test_release_verification_rejects_tampered_archive(tmp_path):
    from scripts.verify_release import TAG, verify_archives
    import hashlib
    import pytest
    names = [f"GaussianLab-{TAG}-{suffix}.zip" for suffix in
             ("Windows-x64", "Qt-Corresponding-Source", "Application-Source")]
    original = b"original bytes"
    for name in names:
        (tmp_path / name).write_bytes(original)
    (tmp_path / "SHA256SUMS.txt").write_text("\n".join(hashlib.sha256(original).hexdigest() + "  " + name for name in names), encoding="utf-8")
    (tmp_path / names[0]).write_bytes(b"changed bytes")
    with pytest.raises(RuntimeError, match="摘要不匹配"):
        verify_archives(tmp_path, tmp_path / "extract")
    assert not (tmp_path / "extract").exists()


def test_windows_archive_needs_current_guide_even_with_valid_digest(tmp_path):
    """摘要正确也须拒绝只附上版指南的便携包。"""
    import pytest
    import zipfile
    from scripts.verify_release import TAG, digest, verify_archives

    checksums = []
    for suffix in ("Windows-x64", "Qt-Corresponding-Source", "Application-Source"):
        path = tmp_path / f"GaussianLab-{TAG}-{suffix}.zip"
        with zipfile.ZipFile(path, "w") as archive:
            if suffix == "Windows-x64":
                for name in ("GaussianLab.exe", "_internal/python310.dll", "使用说明.md", "README.md",
                             "版本信息.txt", "版本说明.md", "docs/项目学习手册.html", "docs/USER_GUIDE.md",
                             "docs/USER_GUIDE-v5.0.21.md"):
                    archive.writestr(f"{path.stem}/{name}", b"")
        checksums.append(f"{digest(path)}  {path.name}")
    (tmp_path / "SHA256SUMS.txt").write_text("\n".join(checksums), encoding="utf8")
    with pytest.raises(RuntimeError, match=f"USER_GUIDE-{TAG}"):
        verify_archives(tmp_path, tmp_path / "extract")
    assert not (tmp_path / "extract").exists()


def test_authenticode_preflight_rejects_incomplete_or_insecure_requests(tmp_path):
    """在没有解释器的临时副本中运行参数检查，绝不启动构建或调用真实签名。"""
    import shutil
    import pytest

    shell = shutil.which("pwsh") or shutil.which("powershell")
    if not shell:
        pytest.skip("验证 Windows 发行脚本需要 PowerShell")
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    build = (ROOT / "scripts/build_release.ps1").read_text(encoding="utf8")
    (scripts / "build_release.ps1").write_text(build, encoding="utf-8-sig")
    test = tmp_path / "preflight.ps1"
    test.write_text(r"""
$ErrorActionPreference = 'Stop'
function Test-ReleaseRejection([hashtable]$Options, [string]$Expected) {
    try { & "$PSScriptRoot/scripts/build_release.ps1" @Options }
    catch {
        if ($_.Exception.Message -notmatch $Expected) { throw }
        return
    }
    throw "构建没有拒绝无效请求 $Expected"
}
$pin = '0' * 40
$url = 'https://timestamp.invalid/'
Test-ReleaseRejection @{} '构建解释器不存在'
Test-ReleaseRejection @{TimestampUrl=$url} 'SigningThumbprint'
Test-ReleaseRejection @{SigningThumbprint=''; TimestampUrl=$url} 'SigningThumbprint'
Test-ReleaseRejection @{SigningThumbprint='*'; TimestampUrl=$url} 'SigningThumbprint'
Test-ReleaseRejection @{SigningThumbprint=$pin} 'TimestampUrl'
foreach ($unsafe in ('http://timestamp.invalid', 'https://user@timestamp.invalid', 'relative')) {
    Test-ReleaseRejection @{SigningThumbprint=$pin; TimestampUrl=$unsafe} 'TimestampUrl'
}
""", encoding="utf-8-sig")
    subprocess.run([shell, "-NoProfile", "-NonInteractive", "-File", str(test)], cwd=tmp_path,
                   check=True, timeout=30)


def test_requested_signing_verifies_signer_and_timestamp_before_packaging():
    """签名必须在冻结之后、计算压缩附件摘要之前完成，警告和错误均阻止发行。"""
    script = (ROOT / "scripts/build_release.ps1").read_text(encoding="utf8")
    start = script.index("-m PyInstaller")
    end = script.index("scripts/prepare_release.py")
    signing = script[start:end]
    assert "sign /s My /sha1 $SigningThumbprint /fd SHA256 /tr $TimestampUrl /td SHA256" in signing
    assert signing.index("sign /s") < signing.index("verify /pa /all /tw") < signing.index("Get-AuthenticodeSignature")
    for command in ("sign", "verify"):
        after = signing.split(f"& $signTool {command} ", 1)[1].splitlines()[1]
        assert "if ($LASTEXITCODE -ne 0) { throw" in after
    for check in ("Status -ne 'Valid'", "SignerCertificate.Thumbprint -ne $SigningThumbprint",
                  "SignatureType -ne 'Authenticode'", "-not $signature.TimeStamperCertificate", "未签名"):
        assert check in signing


def test_application_source_can_be_repacked_without_git_metadata(tmp_path):
    from scripts.prepare_release import application_source_names
    docs = tmp_path / "docs"
    docs.mkdir()
    names = ["gaussian_lab/__init__.py", "GaussianLab.spec", "requirements-build.txt"]
    (docs / "file-inventory.json").write_text(json.dumps([{"path": name} for name in names]), encoding="utf-8")
    assert application_source_names(tmp_path) == sorted(names)


def test_windows_long_cache_uses_only_an_alias_of_the_same_directory(tmp_path, monkeypatch):
    """即使短路径不可用或指向其他目录，也不能改变缓存位置。"""
    import ctypes
    import pytest
    from gaussian_lab import backend

    if sys.platform != "win32":
        pytest.skip("仅 Windows 提供短文件名接口")
    cache = tmp_path / ("long-cache-name-" * 2)
    cache.mkdir()
    selected = backend._short_cache_root(cache)
    assert selected.samefile(cache)
    assert len(str(selected)) <= len(str(cache))

    def wrong_directory(name, buf, length):
        buf.value = str(tmp_path)
        return len(buf.value)

    monkeypatch.setattr(ctypes.windll.kernel32, "GetShortPathNameW", wrong_directory)
    assert backend._short_cache_root(cache) == cache
    monkeypatch.setattr(ctypes.windll.kernel32, "GetShortPathNameW", lambda *args: 0)
    assert backend._short_cache_root(cache) == cache


def test_frozen_cupy_preserves_short_cache_path(tmp_path, monkeypatch):
    """复制后导入 CuPy 时不能再次展开缓存目录，否则编译器打不开深层头文件。"""
    from gaussian_lab import backend

    package = tmp_path / "cuda_runtime"
    package.mkdir()
    short = tmp_path / "SHORT"
    short.mkdir()
    original = Path.resolve
    def expand(path, *args, **kwargs):
        return tmp_path / "long-directory" if path == short else original(path, *args, **kwargs)

    observed = []
    def inspect_import(name):
        assert name == "cupy"
        observed.append((sys.path[-1], backend.site.PREFIXES[-1]))
        raise ImportError("已记录搜索路径")

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    monkeypatch.setattr(sys, "path", sys.path.copy())
    monkeypatch.setattr(backend.site, "PREFIXES", backend.site.PREFIXES.copy())
    monkeypatch.setattr(backend, "configure_cuda_cache", lambda temp: None)
    monkeypatch.setattr(backend, "bundled_runtime", lambda *args: short)
    monkeypatch.setattr(backend, "ensure_cuda_headers", lambda path: None)
    monkeypatch.setattr(Path, "resolve", expand)
    monkeypatch.setattr(backend.importlib, "import_module", inspect_import)
    backend.cuda_probe.__wrapped__()
    assert observed == [(str(short), str(short))]


def test_packaged_runtime_cache_validates_files_and_is_reusable(tmp_path):
    from gaussian_lab.backend import bundled_runtime
    import hashlib
    import pytest
    source = tmp_path / "中文运行库"
    source.mkdir()
    payload = source / "library.txt"
    payload.write_bytes(b"known-runtime")
    manifest = {"files": [{"path": "library.txt", "sha256": hashlib.sha256(payload.read_bytes()).hexdigest()}]}
    (source / "RUNTIME-MANIFEST.json").write_text(json.dumps(manifest), encoding="utf-8")
    cache = tmp_path / "cache"
    target = bundled_runtime(source, cache)
    assert (target / "library.txt").read_bytes() == b"known-runtime"
    assert bundled_runtime(source, cache) == target
    payload.write_bytes(b"corrupt")
    (source / "RUNTIME-MANIFEST.json").write_text(json.dumps(manifest) + " ", encoding="utf-8")
    with pytest.raises(RuntimeError, match="校验失败"):
        bundled_runtime(source, cache)


def test_packaged_runtime_discards_failed_staging_and_can_retry(tmp_path):
    import hashlib
    import pytest
    from gaussian_lab.backend import bundled_runtime

    source = tmp_path / "runtime"
    source.mkdir()
    expected = b"known-runtime"
    payload = source / "library.txt"
    payload.write_bytes(b"incomplete data")
    manifest = {"files": [{"path": payload.name, "sha256": hashlib.sha256(expected).hexdigest()}]}
    (source / "RUNTIME-MANIFEST.json").write_text(json.dumps(manifest), encoding="utf-8")
    cache = tmp_path / "cache"

    with pytest.raises(RuntimeError, match="校验失败"):
        bundled_runtime(source, cache)
    assert list(cache.iterdir()) == []

    payload.write_bytes(expected)
    target = bundled_runtime(source, cache)
    assert list(cache.iterdir()) == [target]
    assert (target / payload.name).read_bytes() == expected


def test_packaged_runtime_repairs_missing_file_without_touching_other_files(tmp_path, monkeypatch):
    import hashlib
    import threading
    from concurrent.futures import ThreadPoolExecutor
    import pytest
    from gaussian_lab.backend import bundled_runtime

    source = tmp_path / "runtime"
    source.mkdir()
    missing, intact = source / "bin/library.dll", source / "runtime.txt"
    missing.parent.mkdir()
    missing.write_bytes(b"known library")
    intact.write_bytes(b"known runtime")
    rows = [{"path": path.relative_to(source).as_posix(), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
            for path in (missing, intact)]
    (source / "RUNTIME-MANIFEST.json").write_text(json.dumps({"files": rows}), encoding="utf-8")
    cache = tmp_path / "cache"
    target = bundled_runtime(source, cache)
    missing_in_cache = target / "bin/library.dll"
    missing_in_cache.unlink()
    missing_in_cache.parent.rmdir()
    # 来源里的另一文件无需复制；已验证且完好的缓存保持可用。
    intact.unlink()
    missing.write_bytes(b"corrupt library")
    with pytest.raises(RuntimeError, match="校验失败"):
        bundled_runtime(source, cache)
    assert not missing_in_cache.exists()
    assert list(cache.iterdir()) == [target]

    missing.write_bytes(b"known library")
    ready = threading.Barrier(2)
    replace = Path.replace

    def publish_once_loaded(staged, destination):
        if destination == missing_in_cache:
            ready.wait(timeout=5)
            if destination.is_file():
                raise PermissionError("模拟 Windows 不允许替换已载入的 DLL")
        return replace(staged, destination)

    monkeypatch.setattr(Path, "replace", publish_once_loaded)
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(bundled_runtime, source, cache) for _ in range(2)]
        assert [future.result(timeout=10) for future in futures] == [target, target]

    assert bundled_runtime(source, cache) == target
    assert missing_in_cache.read_bytes() == b"known library"
    assert (target / "runtime.txt").read_bytes() == b"known runtime"
    assert list(cache.iterdir()) == [target]


def test_cuda_headers_hash_failure_never_extracts(tmp_path, monkeypatch):
    from gaussian_lab.backend import ensure_cuda_headers
    import requests
    import pytest
    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def raise_for_status(self):
            pass
        def iter_content(self, size):
            yield b"bad"
    monkeypatch.delenv("GAUSSIANLAB_CUDA_HEADERS_WHEEL", raising=False)
    monkeypatch.setattr(requests, "get", lambda *args, **kwargs: Response())
    record = {"url": "https://files.pythonhosted.org/example.whl", "bytes": 3, "sha256": "0"*64}
    (tmp_path / "CUDA-HEADERS.json").write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(RuntimeError, match="摘要不匹配"):
        ensure_cuda_headers(tmp_path)
    assert not (tmp_path / ".headers-ready").exists()
    assert not list(tmp_path.glob("*.whl"))


def test_remote_build_keeps_draft_until_downloaded_binary_is_verified():
    text = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    assert "--draft=false" not in text
    assert "gh release upload" in text
    assert "requirements-cuda.txt" in text
    assert "PYTHONUTF8: '1'" in text
    verifier = (ROOT / "scripts/verify_published_release.py").read_text(encoding="utf-8")
    assert "--allow-draft" in verifier and "--smoke" in verifier


def test_download_reuse_requires_matching_size_and_server_digest(tmp_path, monkeypatch):
    import hashlib
    import pytest
    monkeypatch.syspath_prepend(str(ROOT / 'scripts'))
    import verify_published_release as verifier
    path = tmp_path / 'asset.zip'
    path.write_bytes(b'good')
    calls = []
    class Client:
        def get(self, *args, **kwargs):
            calls.append(args)
            raise RuntimeError('需要重新下载')
    asset = {'size': 4, 'digest': 'sha256:' + hashlib.sha256(b'good').hexdigest(), 'url': 'https://example.invalid/asset'}
    verifier.download(Client(), asset, path)
    assert not calls
    path.write_bytes(b'bad!')
    with pytest.raises(RuntimeError, match='重新下载'):
        verifier.download(Client(), asset, path)
    assert len(calls) == 1


def test_v3_published_assets_have_real_cpu_and_cuda_download_evidence():
    release = json.loads((ROOT / 'docs/github-release-v3.0.0.json').read_text(encoding='utf-8'))
    smoke = json.loads((ROOT / 'docs/github-release-smoke-v3.0.0.json').read_text(encoding='utf-8'))
    assert release['private'] and not release['draft'] and release['tag'] == 'v3.0.0'
    assert release['build_run']['conclusion'] == 'success'
    assert len(release['assets']) == 3
    for asset in release['assets']:
        assert asset['github_digest'] == 'sha256:' + asset['sha256']
    assert set(smoke) == {'cpu', 'cuda'}
    for kind, report in smoke.items():
        assert report['version'] == '3.0.0' and report['frozen'] and report['status'] == 'passed'
        assert report['exit_code'] == 0 and len(report['cases']) == 3
        assert all(case['backend']['used'] == kind for case in report['cases'])
        assert report['preview']['quality'] == 'preview' and report['preview']['backend']['used'] == kind
    assert smoke['cuda']['headers_download_verified'] is True
    assert smoke['cuda']['executable_sha256'] == smoke['cpu']['executable_sha256']



def test_cuda_stage_accepts_nvidia_namespace_without_init(tmp_path):
    """新安装的官方轮子使用命名空间包时，仍须完整整理可用运行组件。"""
    from scripts.stage_cuda_runtime import stage, PACKAGES
    source, target = tmp_path / "input", tmp_path / "staged"
    for name in ("cupy", "cupyx", "cupy_backends", "cuda") + PACKAGES:
        folder = source / name
        folder.mkdir(parents=True)
        (folder / "LICENSE.txt").write_text("fixture license", encoding="utf-8")
    for component in ("cuda_runtime", "cuda_nvrtc", "cufft", "nvjitlink"):
        folder = source / "nvidia" / component / "bin"
        folder.mkdir(parents=True)
        (folder / (component + ".dll")).write_bytes(b"fixture")
    stage(source, target)
    report = json.loads((target / "RUNTIME-MANIFEST.json").read_text(encoding="utf-8"))
    assert len([row for row in report["files"] if row["path"].endswith(".dll")]) == 4
    assert not (target / "nvidia/__init__.py").exists()
    assert (target / "CUDA-HEADERS.json").is_file()



def test_v311_portable_covers_cuda_and_coherent_input():
    """冻结证据须来自同一个可执行文件，并实际覆盖高阶与相干输入光。"""
    artifacts = json.loads((ROOT / "docs/release-artifacts-v3.1.1.json").read_text(encoding="utf-8"))
    smoke = json.loads((ROOT / "docs/release-smoke-v3.1.1.json").read_text(encoding="utf-8"))
    assert artifacts["version"] == "3.1.1"
    assert len(artifacts["assets"]) == 3
    assert all(row["zip_crc"] == "passed" for row in artifacts["assets"])
    for backend in ("cpu", "cuda"):
        report = smoke[backend]
        assert report["version"] == "3.1.1" and report["frozen"]
        assert report["status"] == "passed" and report["exit_code"] == 0
        assert report["executable_sha256"] == artifacts["executable_sha256"]
        assert report["coherent_input"]["backend"]["used"] == backend
        assert report["coherent_input"]["modes"] == 2
        assert report["higher_modes"] == ["HG12", "LG12"]
        assert all(case["backend"]["used"] == backend for case in report["cases"])
    assert smoke["cuda"]["headers_verified"]
    assert smoke["cuda"]["headers_source"] in (["local-wheel"], ["official-download"])



def test_cuda_headers_retry_tls_then_verify_before_extract(tmp_path, monkeypatch):
    """首次网络握手中断应自动恢复，仍必须对完整官方轮子做摘要验证。"""
    import hashlib
    import io
    import zipfile
    import requests
    import time
    from gaussian_lab.backend import ensure_cuda_headers
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("nvidia/cuda_runtime/include/cuda_runtime.h", b"verified fixture header")
    payload = buffer.getvalue()
    record = {"url": "https://files.pythonhosted.org/fixture.whl", "bytes": len(payload),
              "sha256": hashlib.sha256(payload).hexdigest()}
    (tmp_path / "CUDA-HEADERS.json").write_text(json.dumps(record), encoding="utf-8")
    calls = []
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def raise_for_status(self): pass
        def iter_content(self, size): yield payload
    def get(*args, **kwargs):
        calls.append(1)
        if len(calls) < 3:
            raise requests.exceptions.SSLError("temporary TLS EOF")
        return Response()
    monkeypatch.delenv("GAUSSIANLAB_CUDA_HEADERS_WHEEL", raising=False)
    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(time, "sleep", lambda _: None)
    ensure_cuda_headers(tmp_path)
    assert len(calls) == 3
    assert (tmp_path / ".headers-ready").read_text(encoding="ascii") == record["sha256"]
    assert (tmp_path / "nvidia/cuda_runtime/include/cuda_runtime.h").read_bytes() == b"verified fixture header"
    assert not list(tmp_path.glob("headers-*.whl"))



def test_cuda_headers_local_official_wheel_needs_no_network(tmp_path, monkeypatch):
    """离线使用者提供官方轮子后，按相同摘要检查并完成私有头文件初始化。"""
    import hashlib
    import zipfile
    import requests
    from gaussian_lab.backend import ensure_cuda_headers
    local = tmp_path / "official.whl"
    with zipfile.ZipFile(local, "w") as archive:
        archive.writestr("nvidia/cuda_runtime/include/cuda_runtime.h", b"offline header fixture")
    record = {"url": "https://files.pythonhosted.org/fixture.whl", "bytes": local.stat().st_size,
              "sha256": hashlib.sha256(local.read_bytes()).hexdigest()}
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    (runtime / "CUDA-HEADERS.json").write_text(json.dumps(record), encoding="utf-8")
    monkeypatch.setenv("GAUSSIANLAB_CUDA_HEADERS_WHEEL", str(local))
    def forbidden(*args, **kwargs):
        raise AssertionError("本地轮子初始化不应访问网络")
    monkeypatch.setattr(requests, "get", forbidden)
    ensure_cuda_headers(runtime)
    assert (runtime / ".headers-source").read_text(encoding="ascii") == "local-wheel"
    assert (runtime / ".headers-ready").read_text(encoding="ascii") == record["sha256"]
    assert (runtime / "nvidia/cuda_runtime/include/cuda_runtime.h").is_file()
    assert local.is_file()


def test_patch_version_policy_and_explicit_release_tag():
    """小更新规则持久化，发布命令不得隐式使用旧标签，第四代延续 CUDA 验证。"""
    policy = (ROOT / "agents.md").read_text(encoding="utf-8")
    assert "0.0.1" in policy and "4.0.0 → 4.0.1 → 4.0.2" in policy
    workflow = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    from gaussian_lab import __version__
    assert f"default: v{__version__}" in {line.strip() for line in workflow.splitlines()}
    publisher = (ROOT / "scripts/publish_github.py").read_text(encoding="utf-8")
    assert 'parser.add_argument("--tag", required=True' in publisher
    for name in ("prepare_release.py", "verify_release.py"):
        assert 'int(__version__.split(".")[0]) >= 3' in (ROOT / "scripts" / name).read_text(encoding="utf-8")


def test_release_verification_preserves_repository_visibility():
    """附件核验适用于现有公开或私有仓库，不强制修改访问权限。"""
    text = (ROOT / "scripts/verify_published_release.py").read_text(encoding="utf-8")
    assert "assert repo['private']" not in text
    assert "assert args.allow_draft or not release['draft']" in text
    assert "'private':repo['private']" in text


def test_v4_published_artifacts_and_frozen_backends_are_verified():
    """第四代真实附件与 CPU/CUDA 冻结证据必须对应同一可执行文件。"""
    release = json.loads((ROOT / "docs/github-release-v4.0.0.json").read_text(encoding="utf-8"))
    smoke = json.loads((ROOT / "docs/github-release-smoke-v4.0.0.json").read_text(encoding="utf-8"))
    assert release["tag"] == "v4.0.0" and release["draft"] is False
    assert release["workflow"]["conclusion"] == "success"
    assert release["windows_version"]["FileVersion"] == "4.0.0"
    assert release["windows_version"]["ProductVersion"] == "4.0.0"
    assert len(release["assets"]) == 3
    for asset in release["assets"]:
        assert asset["bytes"] > 0 and asset["github_digest"] == "sha256:" + asset["sha256"]
    assert set(smoke) == {"cpu", "cuda"}
    for backend, data in smoke.items():
        assert data["version"] == "4.0.0" and data["frozen"]
        assert data["exit_code"] == 0 and data["status"] == "passed"
        assert len(data["cases"]) == 3
        assert all(case["backend"]["used"] == backend for case in data["cases"])
    assert smoke["cpu"]["executable_sha256"] == smoke["cuda"]["executable_sha256"]
    assert smoke["cuda"]["headers_verified"]


def test_v404_portable_release_has_verified_binary_and_backends():
    """本次上传的便携版必须具有同版本资源和实际 CPU/CUDA 下载运行证据。"""
    r = json.loads((ROOT / "docs/github-release-v4.0.4.json").read_text(encoding="utf-8"))
    smoke = json.loads((ROOT / "docs/github-release-smoke-v4.0.4.json").read_text(encoding="utf-8"))
    assert r["tag"] == "v4.0.4" and not r["draft"]
    assert r["workflow"]["conclusion"] == "success"
    assert r["windows_version"]["FileVersion"] == r["windows_version"]["ProductVersion"] == "4.0.4"
    assert {a["name"] for a in r["assets"]} == {"GaussianLab-v4.0.4-" + suffix + ".zip" for suffix in ("Windows-x64", "Qt-Corresponding-Source", "Application-Source")}
    for asset in r["assets"]:
        assert asset["bytes"] > 0 and asset["github_digest"] == "sha256:" + asset["sha256"]
    assert set(smoke) == {"cpu", "cuda"}
    for backend, v in smoke.items():
        assert v["version"] == "4.0.4" and v["frozen"] and v["exit_code"] == 0 and v["status"] == "passed"
        assert "V4.0.4" in v["window_title"]
        assert len(v["cases"]) == 3 and all(case["backend"]["used"] == backend for case in v["cases"])
        assert v["coherent_input"]["phase_deg"] == 90
        assert set(v["formats"]) == {"png", "svg", "pdf"}
    assert smoke["cpu"]["executable_sha256"] == smoke["cuda"]["executable_sha256"]
    assert smoke["cuda"]["headers_verified"]


def test_smoke_error_without_writable_user_logs_exits_without_secondary_error(tmp_path):
    blocked = tmp_path / "不可用路径"
    blocked.write_text("保留", encoding="utf8")
    result = subprocess.run([sys.executable, str(ROOT / "app_entry.py"), "--smoke-test", str(blocked)],
                            cwd=tmp_path, env=dict(os.environ, LOCALAPPDATA=str(blocked)),
                            capture_output=True, timeout=35)
    assert result.returncode == 1
    assert b"During handling" not in result.stderr
    assert blocked.read_text(encoding="utf8") == "保留"


def test_smoke_window_init_records_failure_and_stack_without_gui_dialog(tmp_path, monkeypatch):
    import app_entry
    from gaussian_lab import release_smoke
    import pytest

    def broken(*args, **kwargs):
        raise RuntimeError("模拟窗口初始化失败")

    monkeypatch.setattr(sys, "argv", ["GaussianLab", "--smoke-test", str(tmp_path)])
    monkeypatch.setattr(release_smoke, "MainWindow", broken)
    with pytest.raises(RuntimeError, match="模拟窗口初始化失败"):
        app_entry.main()
    result = json.loads((tmp_path / "smoke-result.json").read_text(encoding="utf8"))
    trace = (tmp_path / "smoke-trace.log").read_text(encoding="utf8")
    assert result["status"] == "failed" and "窗口初始化失败" in result["error"]
    assert "创建主窗口" in trace and "RuntimeError" in trace


def test_smoke_traces_cleanup_error_even_after_checks(tmp_path, monkeypatch):
    import app_entry
    import pytest
    from gaussian_lab import release_smoke
    calls = []

    class FakeWindow:
        def __init__(self, **kwargs):
            pass

        def show(self):
            raise RuntimeError("模拟首次显示异常")

        def close(self):
            calls.append("关闭")
            raise RuntimeError("模拟资源清理异常")

    monkeypatch.setattr(sys, "argv", ["GaussianLab", "--smoke-test", str(tmp_path)])
    monkeypatch.setattr(release_smoke, "MainWindow", FakeWindow)
    with pytest.raises(RuntimeError):
        app_entry.main()
    trace = (tmp_path / "smoke-trace.log").read_text(encoding="utf8")
    assert "模拟首次显示异常" in trace and "模拟资源清理异常" in trace and calls == ["关闭"]
    result = json.loads((tmp_path / "smoke-result.json").read_text(encoding="utf8"))
    assert result["status"] == "failed"


def test_timeout_keeps_partial_logs_and_last_known_stage(tmp_path, monkeypatch):
    import pytest
    from scripts import verify_release

    def timeout(cmd, **options):
        (Path(options["cwd"]) / "smoke-trace.log").write_text("进入三维场景", encoding="utf8")
        if options.get("stdout") is not None:
            options["stdout"].write(b"out before timeout")
            options["stderr"].write(b"err before timeout")
        raise subprocess.TimeoutExpired(cmd, 240)

    monkeypatch.setattr(verify_release.subprocess, "run", timeout)
    out = tmp_path / "运行记录"
    with pytest.raises(RuntimeError, match="超时.*进入三维场景"):
        verify_release.run_frozen_smoke(tmp_path, out)
    assert (out / "stdout.log").read_bytes() == b"out before timeout"
    assert (out / "stderr.log").read_bytes() == b"err before timeout"


def test_process_status_preserves_windows_code_and_last_stage(tmp_path, monkeypatch):
    import pytest
    from scripts import verify_release

    def invalid_handle(cmd, **options):
        (Path(options["cwd"]) / "smoke-trace.log").write_text("开始验收\n创建主窗口", encoding="utf8")
        return subprocess.CompletedProcess(cmd, 3221225480, b"", b"")

    monkeypatch.setattr(verify_release.subprocess, "run", invalid_handle)
    with pytest.raises(RuntimeError, match=r"3221225480.*0xC0000008.*创建主窗口"):
        verify_release.run_frozen_smoke(tmp_path, tmp_path / "日志")

def test_cuda_hidden_imports_do_not_treat_typing_classes_as_modules():
    modules = json.loads((ROOT / "packaging/cuda-hiddenimports.json").read_text(encoding="utf8"))
    assert "typing" in modules and not {"typing.io", "typing.re"}.intersection(modules)


def test_offline_acceleration_instructions_match_verified_wheel():
    from scripts.prepare_release import portable_info
    record = json.loads((ROOT / "packaging/cuda-headers-wheel.json").read_text(encoding="utf8"))
    instructions = (ROOT / "docs/USER_GUIDE-v5.0.21.md").read_text(encoding="utf8")
    for key in ("url", "filename", "sha256"):
        assert record[key] in instructions
    assert "离线加速" in instructions and "GAUSSIANLAB_CUDA_CACHE" in instructions
    assert ".whl" in portable_info() and "EXE" in portable_info()

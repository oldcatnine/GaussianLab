"""核验当前发行附件，解压独立副本并用隔离环境执行冻结程序冒烟测试。"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import zipfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gaussian_lab import __version__
from gaussian_lab.runtime_cache import isolated_cache
TAG = "v" + __version__


def digest(path):
    """分块计算大型发行文件摘要，避免一次性读入整个压缩包。"""
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def verify_archives(release, destination):
    """核对固定附件集合、摘要、CRC 和关键运行文件后解压测试副本。"""
    release, destination = Path(release), Path(destination)
    if destination.exists():
        raise RuntimeError("独立测试目录已经存在，请指定新的测试位置")
    expected_names = {f"GaussianLab-{TAG}-Windows-x64.zip", f"GaussianLab-{TAG}-Qt-Corresponding-Source.zip",
                      f"GaussianLab-{TAG}-Application-Source.zip"}
    entries = [line.split("  ", 1) for line in (release / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines() if line]
    if len(entries) != 3 or {row[1] for row in entries} != expected_names:
        raise RuntimeError("发行附件集合或版本与当前应用不匹配")
    checked = []
    for expected, name in entries:
        path = release / name
        actual = digest(path)
        if actual != expected:
            raise RuntimeError("发行文件摘要不匹配：" + name)
        with zipfile.ZipFile(path) as archive:
            if archive.testzip() is not None:
                raise RuntimeError("压缩包完整性检查失败：" + name)
            names = archive.namelist()
            if "Windows-x64" in name:
                prefix = f"GaussianLab-{TAG}-Windows-x64/"
                for required in ("GaussianLab.exe", "_internal/python310.dll", "使用说明.md", "README.md",
                                 "版本说明.md", "版本信息.txt", "docs/项目学习手册.html", "docs/USER_GUIDE.md",
                                 f"docs/USER_GUIDE-{TAG}.md", f"docs/release-notes-{TAG}.md",
                                 "examples/finite-aperture.json", "examples/spherical-m2.json", "启动检查.cmd",
                                 "THIRD_PARTY_LICENSES/CPython/LICENSE.txt"):
                    if prefix + required not in names:
                        raise RuntimeError("便携包缺少：" + required)
                if int(__version__.split(".")[0]) >= 3 and prefix + "_internal/cuda_runtime/RUNTIME-MANIFEST.json" not in names:
                    raise RuntimeError("运行附件缺少随包 CUDA 组件")
                if not any(item.endswith("/LGPL-3.0-only.txt") for item in names):
                    raise RuntimeError("便携包缺少原始 LGPL 许可")
                forbidden = {"icuuc.dll", "qtvirtualkeyboardplugin.dll", "qpdf.dll", "Qt6DataVisualization.dll"}
                if any(item.rsplit("/", 1)[-1] in forbidden for item in names):
                    raise RuntimeError("便携包混入已排除的动态库")
                destination.mkdir(parents=True)
                archive.extractall(destination)
        checked.append({"name": name, "bytes": path.stat().st_size, "sha256": actual, "zip_crc": "passed"})
    return checked, destination / f"GaussianLab-{TAG}-Windows-x64"


def run_frozen_smoke(bundle, output, backend="cpu"):
    """移除开发环境路径，在独立工作目录运行随包 EXE。"""
    bundle, output = Path(bundle).resolve(), Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    environment = dict(os.environ)
    system = Path(environment.get("SystemRoot", "C:/Windows"))
    environment["PATH"] = str(system / "System32") + os.pathsep + str(system)
    for name in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV", "QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH", "QML2_IMPORT_PATH", "GAUSSIANLAB_CUDA_PATH"):
        environment.pop(name, None)
    environment["GAUSSIANLAB_SMOKE_BACKEND"] = backend
    if backend == "cpu":
        environment["GAUSSIANLAB_DISABLE_CUDA"] = "1"
    else:
        environment.pop("GAUSSIANLAB_DISABLE_CUDA", None)
        environment["GAUSSIANLAB_CUDA_CACHE"] = str(isolated_cache())
    environment["PYTHONNOUSERSITE"] = "1"
    def failure(reason):
        trace = output / "smoke-trace.log"
        step = "未记录启动阶段"
        if trace.is_file():
            lines = trace.read_text(encoding="utf-8", errors="replace").splitlines()
            if lines:
                step = lines[-1][:180]
        return RuntimeError(f"冻结程序冒烟测试{reason}。最后记录为 {step}。详情见 {output}")

    # 让系统把输出直接写入文件。异常或超时时保留日志，并隔离父进程的输入句柄。
    with (output / "stdout.log").open("wb") as out, (output / "stderr.log").open("wb") as err:
        try:
            result = subprocess.run([str(bundle / "GaussianLab.exe"), "--smoke-test", str(output)],
                                    cwd=output, env=environment, stdin=subprocess.DEVNULL,
                                    stdout=out, stderr=err, timeout=240)
        except subprocess.TimeoutExpired as exc:
            raise failure("超时") from exc
    if result.returncode != 0:
        raise failure(f"退出码为 {result.returncode} (0x{result.returncode & 0xffffffff:08X})")
    report = json.loads((output / "smoke-result.json").read_text(encoding="utf-8"))
    if report["version"] != __version__ or not report["frozen"] or report["status"] != "passed":
        raise RuntimeError("冻结程序版本或冒烟报告无效")
    report["exit_code"] = result.returncode
    report["environment"] = "PATH 仅保留 Windows 系统目录，移除开发用 Python/Qt 环境变量"
    report["executable_sha256"] = digest(bundle / "GaussianLab.exe")
    if backend == "cuda":
        report["isolated_cuda_cache"] = environment["GAUSSIANLAB_CUDA_CACHE"]
        markers = list(Path(environment["GAUSSIANLAB_CUDA_CACHE"]).rglob(".headers-ready"))
        report["headers_verified"] = bool(markers)
        sources = [marker.with_name(".headers-source").read_text(encoding="ascii")
                   for marker in markers if marker.with_name(".headers-source").is_file()]
        report["headers_source"] = sources
        report["headers_download_verified"] = "official-download" in sources
        if not report["headers_verified"]:
            raise RuntimeError("CUDA 冻结验证没有完成独立缓存的官方头文件摘要校验")
    return report


def main():
    parser = argparse.ArgumentParser(description="检查当前便携发行包，可执行解压版冻结验证")
    parser.add_argument("--release-dir", type=Path, default=ROOT / "releases" / TAG)
    parser.add_argument("--extract-to", type=Path)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--backend", choices=["cpu", "cuda", "both"], default="both")
    args = parser.parse_args()
    # CuPy 头文件目录较深，使用短临时路径避免项目嵌套导致 Windows MAX_PATH 错误。
    destination = args.extract_to or Path(tempfile.gettempdir()) / f"GL-verify-{TAG}-{time.time_ns()}"
    assets, bundle = verify_archives(args.release_dir, destination)
    report = {"version": __version__, "assets": assets, "bundle_name": bundle.name,
              "executable_sha256": digest(bundle / "GaussianLab.exe")}
    if args.smoke:
        backends = ("cpu", "cuda") if args.backend == "both" else (args.backend,)
        smoke = {kind: run_frozen_smoke(bundle, destination / (kind + "-smoke"), kind) for kind in backends}
        (ROOT / f"docs/release-smoke-{TAG}.json").write_text(json.dumps(smoke, ensure_ascii=False, indent=2), encoding="utf-8")
        report["frozen_smoke"] = {kind: "passed" for kind in backends}
    (ROOT / f"docs/release-artifacts-{TAG}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"version": __version__, "bundle": str(bundle), "assets": assets,
                      "smoke": report.get("frozen_smoke", "未执行")}, ensure_ascii=True))


if __name__ == "__main__":
    main()

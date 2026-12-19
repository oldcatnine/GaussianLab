"""可选 CUDA 后端；CPU 不导入显卡依赖，设备故障可回退且保留原因。"""
from dataclasses import dataclass, replace
from functools import lru_cache
import importlib
import os
from pathlib import Path
import sys
import site
import tempfile
import json
import hashlib
import shutil
import uuid
import zipfile
import numpy as np
from scipy import fft

_cuda_failure = ""


def _verify_runtime_file(path, row):
    if hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
        raise RuntimeError("随包 CUDA 运行组件校验失败：" + row["path"])


def _restore_missing_runtime_files(source, target, rows):
    missing = [row for row in rows if not (target / row["path"]).is_file()]
    if not missing:
        return
    with tempfile.TemporaryDirectory(prefix=target.name + ".", dir=target.parent) as directory:
        staged = Path(directory) / "runtime-file"
        for row in missing:
            destination = target / row["path"]
            if destination.is_file():
                continue
            shutil.copyfile(source / row["path"], staged)
            _verify_runtime_file(staged, row)
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.is_file():
                continue
            try:
                staged.replace(destination)
            except PermissionError:
                # 并行进程已恢复并载入该文件时，Windows 可能禁止替换。
                if not destination.is_file():
                    raise


def _short_cache_root(root):
    """仅采用已存在且指向同一目录的 Windows 短路径，卷未提供别名时保留原路径。"""
    import ctypes

    try:
        buffer = ctypes.create_unicode_buffer(32768)
        size = ctypes.windll.kernel32.GetShortPathNameW(str(root.absolute()), buffer, len(buffer))
        if 0 < size < len(buffer) and size < len(str(root)) and buffer.value.isascii():
            candidate = Path(buffer.value)
            if candidate.samefile(root):
                return candidate
    except OSError:
        pass
    return root


def bundled_runtime(source, cache_root=None):
    """中文发行路径下将随包运行库复制到独立缓存；按内容摘要隔离且不修改第三方库。"""
    source = Path(source).resolve()
    manifest = (source / "RUNTIME-MANIFEST.json").read_bytes()
    key = hashlib.sha256(manifest).hexdigest()[:16]
    root = Path(cache_root or os.environ.get("GAUSSIANLAB_CUDA_CACHE", str(Path(tempfile.gettempdir()) / "GaussianLab" / "runtimes")))
    if not str(root.resolve()).isascii():
        raise RuntimeError("CUDA 运行库需要英文路径，请解压至英文目录或设置 GAUSSIANLAB_CUDA_CACHE")
    rows = json.loads(manifest)["files"]
    root.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        # 预留两级分隔符、缓存键、暂存目录的点和八位随机后缀。
        longest = max((len(row["path"]) for row in rows), default=0)
        if len(str(root.absolute())) + len(key) + 11 + longest >= 260:
            root = _short_cache_root(root)
    target = root / key
    marker = target / ".ready"
    if marker.is_file():
        _restore_missing_runtime_files(source, target, rows)
        return target
    with tempfile.TemporaryDirectory(prefix=key + ".", dir=root) as directory:
        temporary = Path(directory)
        shutil.copytree(source, temporary, dirs_exist_ok=True)
        for row in rows:
            _verify_runtime_file(temporary / row["path"], row)
        (temporary / ".ready").write_text(key, encoding="ascii")
        try:
            temporary.rename(target)
        except FileExistsError:
            # 并行进程先完成时沿用其缓存，本次暂存由上下文清理。
            if not marker.is_file():
                raise
            _restore_missing_runtime_files(source, target, rows)
    return target


def ensure_cuda_headers(runtime):
    """从固定官方轮子补齐本机编译头文件；摘要验证后仅提取应用私有目录。"""
    runtime = Path(runtime)
    marker = runtime / ".headers-ready"
    if marker.is_file() and (runtime / "nvidia/cuda_runtime/include/cuda_runtime.h").is_file():
        return
    record = json.loads((runtime / "CUDA-HEADERS.json").read_text(encoding="utf-8"))
    if not record["url"].startswith("https://files.pythonhosted.org/") or record["bytes"] > 16 * 1024**2:
        raise RuntimeError("CUDA 头文件官方来源配置无效")
    import requests
    import time
    wheel = runtime / ("headers-" + uuid.uuid4().hex[:8] + ".whl")
    local_wheel = os.environ.get("GAUSSIANLAB_CUDA_HEADERS_WHEEL", "")
    try:
        if local_wheel:
            source = Path(local_wheel)
            if source.stat().st_size != record["bytes"]:
                raise RuntimeError("本地 CUDA 官方轮子的大小与固定清单不符")
            shutil.copyfile(source, wheel)
        for attempt in range(0 if local_wheel else 3):
            try:
                with requests.get(record["url"], stream=True, timeout=(10, 30)) as response:
                    response.raise_for_status()
                    size = 0
                    with wheel.open("wb") as stream:
                        for block in response.iter_content(1024**2):
                            size += len(block)
                            if size > record["bytes"]:
                                raise RuntimeError("CUDA 头文件下载大小超出固定清单")
                            stream.write(block)
                break
            except requests.RequestException:
                if attempt == 2:
                    raise
                # TLS 中断和临时网络故障有限重试，每次覆盖不完整下载；始终校验 HTTPS 与摘要。
                time.sleep(.5 * 2**attempt)
        if wheel.stat().st_size != record["bytes"] or hashlib.sha256(wheel.read_bytes()).hexdigest() != record["sha256"]:
            raise RuntimeError("CUDA 头文件下载摘要不匹配")
        with zipfile.ZipFile(wheel) as archive:
            for entry in archive.infolist():
                if entry.is_dir() or not entry.filename.startswith("nvidia/cuda_runtime/include/"):
                    continue
                dest = (runtime / entry.filename).resolve()
                if not dest.is_relative_to(runtime.resolve()):
                    raise RuntimeError("CUDA 轮子包含目录越界路径")
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(archive.read(entry))
        marker.write_text(record["sha256"], encoding="ascii")
        (runtime / ".headers-source").write_text("local-wheel" if local_wheel else "official-download", encoding="ascii")
    finally:
        wheel.unlink(missing_ok=True)


@dataclass
class Backend:
    xp: object = np
    fft: object = fft
    name: str = "cpu"
    device: str = "CPU"
    requested: str = "cpu"
    reason: str = "兼容 CPU 计算"

    def host(self, array):
        return np.asarray(array) if self.name == "cpu" else self.xp.asnumpy(array)

    def information(self):
        return {"requested": self.requested, "used": self.name, "device": self.device,
                "reason": self.reason, "precision": "complex128 / float64"}


def array_module(value):
    return importlib.import_module("cupy") if type(value).__module__.split(".")[0] == "cupy" else np


def configure_cuda_cache(temp):
    """避免 NVRTC 解码非 ASCII 临时源文件名失败，保留外部已指定的缓存策略。"""
    temp = Path(temp)
    if not str(temp).isascii():
        os.environ.setdefault("CUPY_CACHE_IN_MEMORY", "1")
    # CuPy 还可能在磁盘缓存辅助数据，避免尝试在不可写的用户根目录下新建目录。
    if "CUPY_CACHE_DIR" not in os.environ:
        cache = temp / "GaussianLab" / "cupy-cache"
        cache.mkdir(parents=True, exist_ok=True)
        os.environ["CUPY_CACHE_DIR"] = str(cache)


@lru_cache(maxsize=1)
def cuda_probe():
    """在工作线程中首次检测设备及 FFT；缓存失败，避免每次改参反复初始化。"""
    try:
        temp = Path(tempfile.gettempdir())
        configure_cuda_cache(temp)
        default = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "GaussianLab" / "cuda-v2-dev"
        runtime = os.environ.get("GAUSSIANLAB_CUDA_PATH", str(default) if default.is_dir() else "")
        if getattr(sys, "frozen", False):
            packaged = Path(sys._MEIPASS) / "cuda_runtime"
            # 优先保持历史缓存位置。临时目录含中文时，尝试用户本地应用数据目录。
            root = None
            if not str(temp).isascii() and not os.environ.get("GAUSSIANLAB_CUDA_CACHE"):
                local = default.parent / "runtimes"
                if str(local.resolve()).isascii():
                    root = local
            runtime = str(bundled_runtime(packaged, root)) if packaged.is_dir() else ""
            if runtime:
                ensure_cuda_headers(runtime)
        if runtime:
            # 冻结程序可能通过短路径访问同一缓存。resolve 会展开别名，
            # 使 NVRTC 在实际编译时找不到 CuPy 的深层头文件。
            path = str(Path(runtime).absolute() if getattr(sys, "frozen", False) else Path(runtime).resolve())
            if path not in sys.path:
                sys.path.append(path)
            # 注册独立安装目录，使 NVIDIA 官方路径查找器能发现随包头文件和动态库。
            if path not in site.PREFIXES:
                site.PREFIXES.append(path)
        cp = importlib.import_module("cupy")
        if cp.cuda.runtime.getDeviceCount() < 1:
            raise RuntimeError("没有 NVIDIA CUDA 设备")
        value = cp.arange(64, dtype=cp.float64).reshape(8, 8).astype(cp.complex128)
        restored = cp.fft.ifft2(cp.fft.fft2(value))
        if float(cp.max(cp.abs(restored - value))) > 1e-10:
            raise RuntimeError("CUDA FFT 自检失败")
        cp.cuda.get_current_stream().synchronize()
        name = cp.cuda.runtime.getDeviceProperties(0)["name"]
        return cp, name.decode() if isinstance(name, bytes) else str(name), ""
    except Exception as exc:
        return None, "CPU", f"{type(exc).__name__}: {exc}"


def select_backend(requested="cpu", grid=512):
    if requested not in ("cpu", "auto", "cuda"):
        raise ValueError("后端须为 cpu、auto 或 cuda")
    if requested == "cpu":
        return Backend(requested=requested)
    if os.environ.get("GAUSSIANLAB_DISABLE_CUDA") == "1":
        return Backend(requested=requested, reason="CUDA 已禁用，使用 CPU")
    if _cuda_failure:
        return Backend(requested=requested, reason="本会话 CUDA 执行失败，使用 CPU；" + _cuda_failure)
    if requested == "auto" and grid < 512:
        return Backend(requested=requested, reason="小网格优先 CPU，避免传输及初始化开销")
    cp, device, error = cuda_probe()
    if cp is None:
        return Backend(requested=requested, reason="CUDA 不可用，回退 CPU；" + error)
    return Backend(cp, cp.fft, "cuda", device, requested, "CUDA 光场与 FFT")


def invalidate_cuda(error):
    """本进程设备执行失败后缓存故障，避免后续自动任务重复碰撞。"""
    global _cuda_failure
    _cuda_failure = f"{type(error).__name__}: {error}"


def preview_project(project, *, detailed=False):
    """清晰预览最多 512² 并细化一级。体积超预算时保留轻量档，不改变用户项目。"""
    samples = min(project.samples, 33)
    if detailed:
        candidate = replace(project, grid=min(project.grid, 512), samples=samples,
                            focus_refinement=min(project.focus_refinement, 1))
        candidate.validate(volume=False)
        if candidate.result_storage_bytes() <= project.memory_limit_mib*1024**2:
            return candidate.clone()
    return replace(project, grid=min(project.grid, 256), samples=samples, focus_refinement=0).clone()

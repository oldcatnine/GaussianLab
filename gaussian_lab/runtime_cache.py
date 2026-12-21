"""便携程序与验收工具共用 CUDA 缓存路径规则，不加载数值库或显卡驱动。"""
import os
from pathlib import Path
import sys
import tempfile

from .temporary import reserve_directory


def short_cache_root(root):
    """仅使用指向原目录的 Windows 短名，避免展开后传递深层头文件的长路径。"""
    import ctypes

    try:
        buffer = ctypes.create_unicode_buffer(32768)
        size = ctypes.windll.kernel32.GetShortPathNameW(str(root.absolute()), buffer, len(buffer))
        if 0 < size < len(buffer) and buffer.value.isascii():
            candidate = Path(buffer.value)
            if (size < len(str(root)) or not str(root).isascii()) and candidate.samefile(root):
                return candidate
    except OSError:
        pass
    return root


def _compiler_path(root):
    """保留可直接传给 NVRTC 的路径。尚未创建的末级目录沿用已核对的父目录别名。"""
    root = root.absolute()
    if str(root).isascii() or sys.platform != "win32":
        return root
    parent = root
    while parent != parent.parent and not parent.exists():
        parent = parent.parent
    return short_cache_root(parent) / root.relative_to(parent)


def _roots(override):
    explicit = override or os.environ.get("GAUSSIANLAB_CUDA_CACHE")
    if explicit:
        return (Path(explicit),)
    first = Path(tempfile.gettempdir()) / "GaussianLab" / "runtimes"
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        return (first,)
    backup = Path(local) / "GaussianLab" / "runtimes"
    return (first,) if first == backup else (first, backup)


def use_cache(operation, override=None):
    """优先使用显式位置。自动选择时仅对缓存路径故障换位置，摘要等错误直接上报。"""
    failure = None
    for candidate in _roots(override):
        try:
            root = _compiler_path(candidate)
            if not str(root).isascii():
                continue
            root.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            failure = error
            continue
        try:
            return operation(root)
        except PermissionError as error:
            failure = error
    hint = "请将 GAUSSIANLAB_CUDA_CACHE 设为可写的短英文目录，重启后再试"
    if failure is not None:
        if isinstance(failure, PermissionError):
            raise PermissionError("CUDA 缓存目录权限不足。" + hint) from failure
        raise OSError(f"无法建立 CUDA 缓存目录。{hint}。{failure}") from failure
    raise RuntimeError("CUDA 编译器无法识别当前缓存路径。" + hint)


def isolated_cache():
    """每次便携包验收使用空目录，显式配置仅用于指定父目录。"""
    return use_cache(lambda root: reserve_directory(prefix="GL-", dir=root))

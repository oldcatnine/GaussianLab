"""完整强度体积的内存与磁盘存储，以及配套导出文件的写入。"""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import shutil
import weakref
import numpy as np

from .temporary import ScratchDirectory, reserve_directory


@contextmanager
def stage_image(path):
    """在目标目录暂存完整图片，成功后再替换旧文件。"""
    target = Path(path).resolve()
    with ScratchDirectory(prefix=".gaussianlab-image-", dir=target.parent) as directory:
        staged = Path(directory) / target.name
        yield staged
        staged.replace(target)


@contextmanager
def _lock_export_directory(directory):
    """同机进程共用目录锁，避免主文件和配套路径部分重叠时互相覆盖。"""
    busy = "该目录正在写入另一组导出文件，请稍后重试或选择其他目录。"
    directory = directory.resolve()
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
        kernel.CreateMutexW.restype = wintypes.HANDLE
        kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        kernel.WaitForSingleObject.restype = wintypes.DWORD
        kernel.ReleaseMutex.argtypes = (wintypes.HANDLE,)
        kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
        key = hashlib.sha256(os.path.normcase(str(directory)).encode("utf-8")).hexdigest()
        handle = kernel.CreateMutexW(None, False, "Global\\GaussianLab-export-" + key)
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            wait = kernel.WaitForSingleObject(handle, 0)
            if wait == 258:
                raise BlockingIOError(busy)
            # 前一进程异常退出后，系统会把互斥对象交给当前调用者。
            if wait not in (0, 128):
                raise ctypes.WinError(ctypes.get_last_error())
            try:
                yield
            finally:
                kernel.ReleaseMutex(handle)
        finally:
            kernel.CloseHandle(handle)
    else:
        import fcntl

        fd = os.open(directory, os.O_RDONLY)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                raise BlockingIOError(busy) from error
            yield
        finally:
            os.close(fd)


def paired_export_paths(path):
    """数据表、可重开的项目及相应元数据使用同一组名称。"""
    path = Path(path)
    return path, path.with_suffix(".project.json"), Path(str(path) + ".meta.json")


def csv_export_paths(path, *, scan=False):
    """返回主 CSV 和相应的配套路径，顺序与写入函数一致。"""
    common = paired_export_paths(path)
    return common if scan else (*common, common[0].with_suffix(".energy.csv"))


def export_destination_state(targets):
    """记录确认时的文件身份和修改状态，包含失效的符号链接。"""
    state = []
    for path in targets:
        try:
            info = path.lstat()
        except FileNotFoundError:
            state.append(None)
        else:
            state.append((info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns, info.st_ctime_ns))
    return tuple(state)


def write_export_bundle(targets, write_files, *, expected=None, before_commit=None):
    """先在同目录写齐，再替换目标；提交失败时恢复已有文件。"""
    targets = tuple(map(Path, targets))
    if any(path.parent.resolve() != targets[0].parent.resolve() for path in targets):
        raise ValueError("同一组导出文件必须位于同一目录")
    with _lock_export_directory(targets[0].parent):
        _write_locked_bundle(targets, write_files, expected, before_commit)


def _write_locked_bundle(targets, write_files, expected, before_commit):
    def verify_destinations():
        if expected is not None and export_destination_state(targets) != expected:
            raise FileExistsError("导出目标在确认后发生变化，未覆盖任何文件。请重新导出并确认。")

    verify_destinations()
    stage = reserve_directory(prefix=".gaussianlab-export-", dir=targets[0].parent)
    fresh = stage / "new"
    backup = stage / "old"
    installed = []
    retained = False
    try:
        fresh.mkdir()
        backup.mkdir()
        write_files(*(fresh / path.name for path in targets))
        verify_destinations()
        # 只在替换前响应取消。一旦开始移动旧文件，整组完成或整组回滚。
        if before_commit is not None:
            before_commit()
        for path in targets:
            if path.is_dir():
                raise IsADirectoryError(f"导出路径与目录重名：{path.name}")
            if path.exists() or path.is_symlink():
                path.replace(backup / path.name)
        for path in targets:
            (fresh / path.name).replace(path)
            installed.append(path)
    except BaseException as error:
        failed = []
        for path in reversed(targets):
            previous = backup / path.name
            try:
                if previous.exists() or previous.is_symlink():
                    previous.replace(path)
                elif path in installed:
                    path.unlink(missing_ok=True)
            except OSError:
                failed.append(path.name)
        if failed:
            retained = True
            raise OSError(f"导出失败，无法恢复：{'、'.join(failed)}。备份位置：{backup}。原因：{error}") from error
        raise
    finally:
        if not retained:
            shutil.rmtree(stage, ignore_errors=True)


def _cleanup(path, mappings):
    """最后一个结果/切片引用释放后关闭映射并清理本任务私有文件。"""
    for mapping in mappings:
        if not mapping.closed:
            mapping.close()
    try:
        path.unlink(missing_ok=True)
        path.parent.rmdir()
    except OSError:
        pass


class _Owner:
    def __init__(self, path):
        self.path = path
        self.mappings = []
        self.checkpoint_planes = None
        self.finalizer = weakref.finalize(self, _cleanup, path, self.mappings)


class DiskIntensity(np.memmap):
    """切片保留文件所有者；普通算术副本不延长原始磁盘文件的生命周期。"""

    def __array_finalize__(self, obj):
        super().__array_finalize__(obj)
        self._owner = getattr(obj, "_owner", None) if self._mmap is not None else None


def allocate_intensity(project):
    """验证空间后创建私有映射；保留完整网格与轴向面，兼容原数组接口。"""
    shape = (len(project.sampling_positions()) + 1, project.grid, project.grid)
    if project.selected_storage() == "ram":
        return np.empty(shape, dtype=np.float32)
    directory = reserve_directory(prefix="GaussianLab-field-")
    path = directory / "intensity.bin"
    try:
        required = project.result_storage_bytes()
        free = shutil.disk_usage(directory).free
        if required + 256 * 1024**2 > free:
            raise ValueError(f"磁盘空间不足：结果需要 {required/1024**3:.2f} GiB，当前可用 {free/1024**3:.2f} GiB；请减少采样")
        owner = _Owner(path)
        result = DiskIntensity(path, dtype=np.float32, mode="w+", shape=shape)
        result._owner = owner
        owner.mappings.append(result._mmap)
        return result
    except Exception:
        if path.exists():
            path.unlink(missing_ok=True)
        directory.rmdir()
        raise


def checkpoint_intensity(images, project, completed, force=False):
    """仅在尚未发布的求解数组上写回并重映射，不在结果发布后关闭其活动视图。"""
    if not isinstance(images, DiskIntensity):
        return images
    owner = images._owner
    # 同一次计算的网格和内存预算固定，后续映射沿用首次写入的批次大小。
    if owner.checkpoint_planes is None:
        owner.checkpoint_planes = max(1, project.resident_result_bytes() // (project.grid**2 * 4))
    if not force and completed % owner.checkpoint_planes:
        return images
    shape = images.shape
    images.flush()
    images._mmap.close()
    result = DiskIntensity(owner.path, dtype=np.float32, mode="r+", shape=shape)
    result._owner = owner
    owner.mappings.append(result._mmap)
    return result

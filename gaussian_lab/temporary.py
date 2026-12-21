"""应用私有临时目录。创建失败时保留原始错误，只在随机名称冲突时重试。"""
import os
from pathlib import Path
import secrets
import shutil
import tempfile


def reserve_directory(*, prefix, dir=None):
    """原子占用一个目录。磁盘映射和可回滚导出自行管理生命周期。"""
    parent = Path(tempfile.gettempdir() if dir is None else dir).absolute()
    if Path(prefix).name != prefix or not prefix:
        raise ValueError("临时目录前缀不能包含路径")
    for _ in range(8):
        path = parent / (prefix + secrets.token_urlsafe(6))
        try:
            os.mkdir(path, mode=0o700)
        except FileExistsError:
            continue
        return path
    raise FileExistsError("临时目录连续重名，请稍后重试")


class ScratchDirectory:
    """只清理当前操作实际创建的目录，允许缓存提交时整体改名。"""

    def __init__(self, *, prefix, dir=None):
        self.path = reserve_directory(prefix=prefix, dir=dir)
        self._identity = self.path.lstat()

    def __enter__(self):
        return self.path

    def __exit__(self, *args):
        try:
            current = self.path.lstat()
        except FileNotFoundError:
            return
        if os.path.samestat(current, self._identity):
            shutil.rmtree(self.path)

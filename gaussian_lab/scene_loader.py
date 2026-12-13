"""按需加载三维依赖。工作线程只导入类，对象构造、渲染和清理均由 Qt 主线程执行。"""
import sys

from PySide6.QtCore import QObject, QThread, Qt, Signal, Slot


def import_scene():
    """加载可选的 VTK 和绘图模块，不在此处创建控件或 OpenGL 上下文。"""
    from .scene import OpticalScene
    return OpticalScene


class _SceneImport(QThread):
    def run(self):
        self.factory = self.error = None
        try:
            self.factory = import_scene()
        except Exception as exc:
            self.error = str(exc) or type(exc).__name__


class SceneLoader(QObject):
    """同时只允许一次导入。取消仅撤回显示请求，避免中断正在加载的本机库。"""

    ready = Signal()
    failed = Signal(str)

    def __init__(self, parent):
        super().__init__(parent)
        self.factory = getattr(sys.modules.get(__package__ + ".scene"), "OpticalScene", None)
        self.requested = False
        self.worker = None

    def request(self):
        self.requested = True
        if self.worker is not None:
            return
        self.worker = _SceneImport(self)
        self.worker.finished.connect(self._finish, Qt.QueuedConnection)
        self.worker.start()

    def cancel(self):
        self.requested = False

    @Slot()
    def _finish(self):
        task = self.sender()
        if task is None or task is not self.worker:
            return
        task.wait()
        self.factory = task.factory
        self.worker = None
        task.deleteLater()
        if self.requested:
            self.requested = False
            if task.error:
                self.failed.emit(task.error)
            else:
                self.ready.emit()

    def close(self):
        self.cancel()
        if self.worker is not None:
            self.worker.wait()
            self.worker.deleteLater()
            self.worker = None

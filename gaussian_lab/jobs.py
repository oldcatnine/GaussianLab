"""Qt 后台任务。求解与视图分析分开调度，计算线程不读取窗口控件。"""
from dataclasses import asdict
import sys
import threading

from PySide6.QtCore import QObject, Qt, QThread, Signal, Slot

from .aperture import aperture_curve
from .analysis import comparison_energy, energy_data, longitudinal_data, phase_data
from .scanning import ScanPlan
from .reference import compare_reference, expand_reference
from .coupling import CouplingStudy
from .radial import ReferenceUnavailable
from .optics import Cancelled, check_cancel, convergence, scan, simulate


class Job(QThread):
    completed = Signal(object)
    failed = Signal(str)
    progress = Signal(int)

    def __init__(self, kind, project, options=None, backend="cpu", revision=None, cache=None):
        super().__init__()
        self.kind, self.project, self.options = kind, project, options
        self.backend, self.revision, self.cache = backend, revision, cache
        self.request_project = project.clone()
        self.cache_hit = False
        self.cancel = threading.Event()
        self.cuda_fft_cache = None
        self.cuda_device = None

    def run(self):
        try:
            if self.kind == "scan":
                plan = ScanPlan(*self.options)
                result = scan(self.project, plan.index, plan.low, plan.high, plan.count, parameter=plan.parameter,
                              cancel=self.cancel, progress=self.progress.emit, backend=self.backend)
            elif self.kind == "convergence":
                result = convergence(self.project, self.cancel, backend=self.backend, progress=self.progress.emit)
            else:
                # 相同项目可能生成不同的预览，完整结果和各档预览分别索引。
                quality = (self.project.grid, self.project.samples, self.project.focus_refinement) if self.kind == "preview" else False
                key = self.cache.key(self.request_project, self.backend, quality) if self.cache else None
                result = self.cache.get(key) if self.cache else None
                self.cache_hit = result is not None
                if result is None:
                    result = simulate(self.project, self.cancel, self.progress.emit, backend=self.backend)
                    if self.kind == "preview":
                        result.provenance["quality"] = "preview"
                        result.provenance["requested_project"] = asdict(self.request_project)
                    else:
                        result.provenance["quality"] = "full"
                    if self.cache and not self.cancel.is_set():
                        self.cache.put(key, result)
            if self.cancel.is_set():
                raise Cancelled()
            self.completed.emit(result)
        except Cancelled:
            self.failed.emit("计算已取消；保留上一次完成的结果")
        except MemoryError:
            self.failed.emit("实际可用内存不足：请降低网格或轴向采样、切换 2D/仅计算，或清空缓存与方案 A；保留上一次完成的结果")
        except Exception as exc:
            self.failed.emit(f"{type(exc).__name__}: {exc}")
        finally:
            # CuPy 的线程缓存析构会显式触发全局 GC；先持有引用，避免在工作线程回收 VTK 对象。
            cp = sys.modules.get("cupy")
            if cp is not None and self.backend != "cpu":
                try:
                    self.cuda_device = cp.cuda.runtime.getDevice()
                    self.cuda_fft_cache = cp.fft.config.get_plan_cache()
                except Exception:
                    pass

    def release_cuda_cache(self):
        """线程及其 TLS 完全退出后，在主界面线程释放 FFT 缓存和触发的循环回收。"""
        if self.cuda_fft_cache is None:
            return
        if threading.current_thread() is not threading.main_thread():
            raise RuntimeError("CUDA 任务缓存必须在界面主线程释放")
        self.wait()
        cp = sys.modules.get("cupy")
        if cp is not None:
            with cp.cuda.Device(self.cuda_device):
                self.cuda_fft_cache.clear()
                self.cuda_fft_cache = None


class AnalysisTask(QThread):
    """仅持有请求时的结果和参数，退出后由队列在主线程投递一次。"""

    def __init__(self, result, kind, index):
        super().__init__()
        self.result, self.kind, self.index = result, kind, index
        self.cancel = threading.Event()
        self.data = None
        self.error = None

    def run(self):
        try:
            check_cancel(self.cancel)
            if self.kind == "expand":
                self.data = expand_reference(self.result, self.cancel)
                return
            compute = {"phase": phase_data, "longitudinal": longitudinal_data,
                       "energy": energy_data, "compare_energy": comparison_energy,
                       "aperture": aperture_curve,
                       "reference": compare_reference, "coupling": CouplingStudy.evaluate,
                       "coupling_map": CouplingStudy.evaluate_map}[self.kind]
            self.data = compute(self.result, self.index, self.cancel)
        except Cancelled:
            self.cancel.set()
        except ReferenceUnavailable as exc:
            self.error = str(exc)
        except Exception as exc:
            self.error = f"分析视图计算失败：{exc}"


class AnalysisQueue(QObject):
    """只运行一个任务，每个类型至多等待一个请求，同类更新保留原排队顺序。"""

    ready = Signal(object)
    failed = Signal(object)

    def __init__(self, parent):
        super().__init__(parent)
        self._running = None
        self._pending = {}
        self._closed = False

    def submit(self, result, kind, index):
        if self._closed:
            return
        if kind not in ("phase", "longitudinal", "reference", "expand", "coupling", "coupling_map",
                         "energy", "compare_energy", "aperture"):
            raise ValueError("未知分析类型")
        task = self._running
        if task is not None and task.kind == kind and not task.cancel.is_set():
            if task.result is result and task.index == index:
                return
            task.cancel.set()
        self._pending[kind] = (result, index)
        self._dispatch()

    def _dispatch(self):
        if self._closed or self._running is not None or not self._pending:
            return
        kind = next(iter(self._pending))
        result, index = self._pending.pop(kind)
        self._running = AnalysisTask(result, kind, index)
        self._running.finished.connect(self._finished, Qt.QueuedConnection)
        self._running.start()

    @Slot()
    def _finished(self):
        task = self.sender()
        if task is None or task is not self._running:
            return
        task.wait()
        try:
            if not self._closed and not task.cancel.is_set():
                signal = self.failed if task.error is not None else self.ready
                signal.emit(task)
        finally:
            self._running = None
            task.deleteLater()
            self._dispatch()

    def cancel(self, kind=None):
        if kind is None:
            self._pending.clear()
        else:
            self._pending.pop(kind, None)
        if self._running is not None and kind in (None, self._running.kind):
            self._running.cancel.set()

    def close(self):
        """关闭后不再投递已排队结果，并等待运行中的计算离开工作线程。"""
        self._closed = True
        self.cancel()
        if self._running is not None:
            self._running.wait()
            self._running.deleteLater()
            self._running = None

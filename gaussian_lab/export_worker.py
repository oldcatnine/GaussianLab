"""以独立短进程导出图表。父进程的工作线程仅处理数据和文件。"""
from dataclasses import asdict
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from types import SimpleNamespace

import numpy as np

from .temporary import ScratchDirectory
from .analysis import longitudinal_data
from .aperture import export_aperture
from .model import from_dict
from .rendering import comparison_line, profile_lines
from .optics import Cancelled, export_result
from .storage import csv_export_paths, export_destination_state, paired_export_paths, write_export_bundle


_FORMATS = {".png", ".svg", ".pdf"}
_CURVE_COUNTS = {"radial":(4,6),"coupling":(3,),"coupling_map":(4,),"aperture":(3,)}
_PREFIX = "GaussianLab-render-"


class _View(SimpleNamespace):
    """支持画布弱引用的轻量只读视图。"""


def _pack(snapshot, directory, cancel=None):
    """每个光场最多传一个观察面。相位、轴向图和纵向图不传强度体。"""
    key, args = snapshot.key, snapshot.args
    arrays, views = {}, []

    def add_field(r, index):
        n = len(views)
        fields = ("x", "z", "r86", "transmission", "gaussian_w")
        for name in fields:
            arrays[name + str(n)] = getattr(r, name)
        if key == "profile":
            limit, horizontal, vertical = profile_lines(r, index, *args[2:])
            arrays.update(half=limit, horizontal=horizontal, vertical=vertical)
        elif key == "compare" and len(args) > 5 and args[5] == 1:
            arrays[f"center{n}"] = comparison_line(r,index)
        elif key in ("spot", "surface", "energy", "compare"):
            arrays[f"plane{n}"] = r.intensity[index]
        views.append(dict(project=asdict(r.project), index=index, focus_index=r.focus_index,
                          provenance={"input_power_integral": r.provenance.get("input_power_integral")},
                          beam_axes={a: {"diameter_m": v["diameter_m"]} for a, v in r.beam_axes.items()},
                          reference={"manual_m2_axes": r.reference.get("manual_m2_axes", {})}))

    if key in _CURVE_COUNTS:
        arrays.update({f"line{i}": line for i, line in enumerate(args)})
        extra = ()
    elif key == "scan":
        extra = ([dict(row) for row in args[0]], args[1])
    elif key == "longitudinal":
        r, axis, data = args
        add_field(r, None)
        arrays["db"], dark = longitudinal_data(r, axis, cancel) if data is None else data
        extra = (axis, bool(dark))
    else:
        add_field(*args[:2])
        extra = args[2:]
        if key == "phase":
            arrays["phase"], extra = args[2], ()
        elif key == "compare":
            add_field(*args[2:4])
            extra = args[4:]

    metadata = dict(key=key, limits=snapshot.limits, preview=snapshot.preview, title=snapshot.title,
                    hidden=snapshot.hidden, views=views, extra=extra)
    info = json.dumps(metadata, ensure_ascii=False, default=lambda value: value.tolist())
    (directory / "plot.json").write_text(info, encoding="utf-8")
    np.savez(directory / "arrays.npz", **arrays)


def _unpack(directory):
    """只在渲染子进程的主线程加载绘图组件。"""
    from .plot_export import PlotSnapshot, SNAPSHOT_LABELS
    meta = json.loads((directory / "plot.json").read_text(encoding="utf-8"))
    key, extra = meta["key"], meta.pop("extra")
    if key not in SNAPSHOT_LABELS:
        raise ValueError("未知图表类型")
    meta["limits"] = tuple((i, name, tuple(bounds)) for i, name, bounds in meta["limits"])
    meta["hidden"] = tuple(meta.get("hidden",()))
    args = []
    with np.load(directory / "arrays.npz", allow_pickle=False) as arrays:
        for n, fields in enumerate(meta.pop("views")):
            index = fields.pop("index")
            fields["project"] = from_dict(fields["project"])
            for name in ("x", "z", "r86", "transmission", "gaussian_w"):
                fields[name] = arrays[name + str(n)]
            if key == "profile":
                fields["profile_lines"] = (float(arrays["half"]), arrays["horizontal"], arrays["vertical"])
            elif f"center{n}" in arrays:
                fields["comparison_line"] = arrays[f"center{n}"]
            elif f"plane{n}" in arrays:
                fields["intensity"] = {index: arrays[f"plane{n}"]}
            for dim in fields["beam_axes"].values():
                dim["diameter_m"] = np.asarray(dim["diameter_m"])
            args.append(_View(**fields))
            if index is not None:
                args.append(index)
        if key in _CURVE_COUNTS:
            if len(arrays.files) not in _CURVE_COUNTS[key]:
                raise ValueError("分析图像快照缺少曲线")
            args.extend(arrays[f"line{i}"] for i in range(len(arrays.files)))
        elif key == "phase":
            args.append(arrays["phase"])
        elif key == "longitudinal":
            args.extend((extra[0], (arrays["db"], extra[1])))
        else:
            args.extend(extra)
    return PlotSnapshot(args=tuple(args), **meta)


def render_main():
    """内部命令只在专属临时目录写固定文件名，不接受用户目标路径。"""
    job = os.environ.pop("GAUSSIANLAB_RENDER_JOB", "")
    suffix = os.environ.pop("GAUSSIANLAB_RENDER_FORMAT", "")
    directory = Path(job)
    if (sys.argv[1:] != ["--render-plot"] or suffix not in _FORMATS or not directory.is_absolute()
            or directory.is_symlink() or not directory.name.startswith(_PREFIX)
            or directory.resolve().parent != Path(tempfile.gettempdir()).resolve()
            or not directory.is_dir()):
        return 2
    target = directory / ("image" + suffix)
    error = directory / "error.txt"
    if any(path.exists() or path.is_symlink() for path in (target, error)):
        return 2
    try:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        _unpack(directory).save(target)
        return 0
    except Exception as exc:
        with error.open("x", encoding="utf-8") as log:
            log.write(str(exc) or type(exc).__name__)
        return 1


def _command():
    cmd = [sys.executable]
    if not getattr(sys, "frozen", False):
        cmd += ["-m", "gaussian_lab.export_worker"]
    return [*cmd, "--render-plot"]


class _FileTask(threading.Thread):
    """界面通过定时器轮询完成状态，工作线程不操作控件。"""

    def __init__(self, snapshot):
        super().__init__(daemon=False)
        self.snapshot = snapshot
        self.saved = self.error = None
        self.progress = None
        self._stop_event = threading.Event()

    @property
    def cancelled(self):
        return self._stop_event.is_set() and self.saved is None

    def cancel(self):
        self._stop_event.set()


class DataExportTask(_FileTask):
    """借用完成的传播结果，数据写入和半径分组均在本线程执行。"""

    kind = "传播数据"
    progress_label = "焦面包围能量"
    paths = staticmethod(csv_export_paths)

    def __init__(self, result, path, report=None, *, expected=None):
        super().__init__(result)
        self.path = Path(path).absolute()
        self.report = report
        self.expected = export_destination_state(self.paths(self.path)) if expected is None else expected

    def _advance(self, count, total):
        self.progress = (count,total)

    def _write(self):
        export_result(self.snapshot, self.path, self.report, expected=self.expected,
                      cancel=self._stop_event, progress=self._advance)

    def run(self):
        try:
            self._write()
            self.saved = self.path
        except Cancelled:
            self.cancel()
        except Exception as exc:
            # 回滚错误要明确显示，即使用户恰在此时点击取消也不能吞掉异常。
            self.error = str(exc) or type(exc).__name__
        finally:
            self.snapshot = self.report = None


class ApertureExportTask(DataExportTask):
    """分批保存试算面的全部圆环记录，沿用工作台统一的取消和关闭流程。"""

    kind = "圆孔试算"
    progress_label = "观察面圆环"
    paths = staticmethod(paired_export_paths)

    def _write(self):
        export_aperture(self.snapshot,self.path,self.report,expected=self.expected,
                        cancel=self._stop_event, progress=self._advance)


class ExportTask(_FileTask):
    """构造时固定目标状态。仅在子进程成功且仍获准写入时提交图片。"""

    kind = "图片"

    def __init__(self, snapshot, path, *, timeout=180):
        super().__init__(snapshot)
        path = Path(path).absolute()
        self.path = path if path.suffix else path.with_suffix(".png")
        if self.path.suffix.lower() not in _FORMATS:
            raise ValueError("导出文件须使用 PNG、SVG 或 PDF 格式")
        self.expected = export_destination_state([self.path])
        self.timeout = timeout

    def _render(self, folder):
        # 子进程会切换工作目录。沿用本次任务实际创建成功的临时根目录，避免另行回落。
        root_dir = str(folder.parent.resolve())
        env = dict(os.environ, TMPDIR=root_dir, TMP=root_dir, TEMP=root_dir,
                   GAUSSIANLAB_RENDER_JOB=str(folder.absolute()),
                   GAUSSIANLAB_RENDER_FORMAT=self.path.suffix.lower())
        root = Path(__file__).resolve().parents[1]
        with subprocess.Popen(_command(), cwd=root, env=env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as child:
            deadline = time.monotonic() + self.timeout
            while child.poll() is None:
                if self._stop_event.wait(.04):
                    child.kill()
                    return
                if time.monotonic() >= deadline:
                    child.kill()
                    raise TimeoutError("图像导出超时，请尝试降低分辨率")
            if child.returncode:
                error = folder / "error.txt"
                detail = error.read_text(encoding="utf-8") if error.is_file() else ""
                if child.returncode == 2 and not detail:
                    detail = "绘图进程退出，任务目录或文件校验未通过。请检查系统临时目录是否可写。"
                raise RuntimeError(detail or f"绘图进程异常退出，代码 {child.returncode}")

    def run(self):
        try:
            if self.cancelled:
                return
            try:
                scratch = ScratchDirectory(prefix=_PREFIX)
            except OSError as exc:
                raise OSError("无法创建绘图临时目录，请确认系统临时目录可写且空间充足。") from exc
            with scratch as tmp:
                folder = Path(tmp)
                _pack(self.snapshot, folder, self._stop_event)
                if self.cancelled:
                    return
                self._render(folder)
                if self.cancelled:
                    return

                def stage(target):
                    shutil.copyfile(folder / ("image" + self.path.suffix.lower()), target)
                    if self.cancelled:
                        raise InterruptedError()

                write_export_bundle([self.path], stage, expected=self.expected)
                self.saved = self.path
        except Exception as exc:
            if not self.cancelled:
                self.error = str(exc) or type(exc).__name__
        finally:
            self.snapshot = None


if __name__ == "__main__":
    sys.exit(render_main())

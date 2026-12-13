"""平面高斯接收模的复场投影。沿两轴平移接收模，不重算整条光路。"""
from dataclasses import dataclass
import csv
import json
import math

import numpy as np

from .analysis import reconstruct_plane
from .model import Project, project_json
from .optics import check_cancel
from .storage import paired_export_paths, write_export_bundle

LOSS_1DB = 10**(-.1)


@dataclass(frozen=True)
class CouplingReport:
    project: Project
    provenance: dict
    z_m: float
    mfd_m: float
    offsets_m: tuple
    transmission: float
    overlap: float
    shift_m: np.ndarray
    x_total: np.ndarray
    y_total: np.ndarray
    margins_m: tuple
    warnings: tuple

    @property
    def total(self):
        return self.overlap*self.transmission

    def plot_data(self):
        return self.shift_m*1e6, self.x_total*100, self.y_total*100


def _margin(curve, step):
    """从当前点向一侧找首次降低 1 dB 的位置。越窗、零起点和无交点不外推。"""
    if curve[0] < 1e-12:
        return None
    threshold = curve[0]*LOSS_1DB
    for i, value in enumerate(curve[1:], 1):
        if not np.isfinite(value):
            break
        if value <= threshold:
            return float((i-1+(curve[i-1]-threshold)/(curve[i-1]-value))*step)
    return None


class CouplingStudy:
    """每个诊断页只保留一个小截面的复场，全部请求由同一个分析队列串行执行。"""

    def __init__(self, result):
        self.result = result
        self._cached = None

    def _plane(self, index, cancel):
        if self._cached is not None and self._cached[0] == index:
            return self._cached[1:]
        self._cached = None
        r = self.result
        field, _, warnings = reconstruct_plane(r.project, float(r.z[index]), r.x, cancel)
        check_cancel(cancel)
        power = sum(float(np.einsum("ij,ij->", v, v)) for v in (field.real, field.imag))
        if not np.isfinite(power) or power <= 0:
            raise ValueError("当前面没有可用光功率，无法定义模式匹配率。")
        if field.nbytes <= min(16, r.project.memory_limit_mib/4)*1024**2:
            self._cached = (index, field, power, tuple(warnings))
        return field, power, tuple(warnings)

    def evaluate(self, selection, cancel=None):
        """返回 x、y 分别沿当前中心平移的总耦合效率，所有长度输入按米。"""
        check_cancel(cancel)
        index, mfd, x0, y0 = selection
        r = self.result
        if not isinstance(index, (int, np.integer)) or not 0 <= index < len(r.z):
            raise ValueError("请重新选择观察面。")
        if not all(math.isfinite(v) for v in (mfd, x0, y0)) or mfd <= 0:
            raise ValueError("模场直径须为正数，偏移须为有限值。")
        step = r.project.window/len(r.x)
        radius = mfd/2
        if mfd < 6*step:
            raise ValueError(f"模场直径不足 6 个像素。请增大网格或缩小窗口。本面建议至少 {6*step*1e6:.2f} μm。")
        if max(abs(x0), abs(y0), radius) > r.project.window:
            raise ValueError("接收模式超出窗口，请减小偏移或扩大窗口。")

        # 分母和分子都采用同一网格的积分，公共面积因子相消。以无限面高斯能量检查窗口覆盖。
        def axis_modes(centers):
            a = np.exp(-np.square((r.x[None, :]-centers[:, None])/radius))
            norm = np.einsum("ij,ij->i", a, a)
            return a, norm

        shifts = np.arange(-60,61)*(.05*radius)
        mid = len(shifts)//2
        x, nx = axis_modes(x0+shifts)
        y, ny = axis_modes(y0+shifts)
        full = math.pi/2*(radius/step)**2
        if nx[mid]*ny[mid] < .999*full:
            raise ValueError("窗口未覆盖当前接收模式 99.9% 的功率。请减小偏移或扩大窗口。")

        field, power, warnings = self._plane(index, cancel)
        # 先压缩正交方向。每条曲线只需一次二维归约和一组一维内积，保留复相位。
        along_x = np.zeros(len(r.x), dtype=np.complex128)
        along_y = np.empty_like(along_x)
        for start in range(0,len(r.x),128):
            check_cancel(cancel)
            rows = slice(start, start+128)
            along_x += np.einsum("ij,i->j", field[rows], y[mid, rows])
            along_y[rows] = np.einsum("ij,j->i", field[rows], x[mid])

        def project(modes, vector, norm):
            values = np.abs(np.einsum("ij,j->i", modes, vector))**2
            valid = norm >= .999*full
            values[valid] /= power*norm[valid]
            values[~valid] = np.nan
            return np.clip(values,0,1)

        check_cancel(cancel)
        eta_x = project(x, along_x, nx*ny[mid])
        eta_y = project(y, along_y, ny*nx[mid])
        overlap = float(eta_x[mid])
        t = float(np.clip(r.transmission[index], 0, 1))
        a,b = eta_x*t, eta_y*t
        b[mid] = a[mid]
        margins = tuple(_margin(side, .05*radius) for curve in (a,b)
                        for side in (curve[mid::-1], curve[mid:]))
        if 2*r.r86[index] < 8*step:
            warnings = ("本面入射光斑的 2r86 不足 8 像素，建议加密。",) + warnings
        if mfd < 8*step:
            warnings += ("接收模直径不足 8 像素，建议加密。",)
        if not np.isfinite(a).all() or not np.isfinite(b).all():
            warnings += ("越窗区段已留空。",)
        return CouplingReport(r.project, r.provenance, float(r.z[index]), mfd, (x0, y0),
                              t, overlap, shifts, a, b, margins, warnings)


def export_coupling(report, path, *, expected=None):
    """成组导出平移读数、光路项目和单独的接收模设置，空值代表扫描点越窗。"""
    meta = {key: getattr(report,key) for key in ("z_m","mfd_m","offsets_m","transmission","overlap",
                                                 "total","margins_m","warnings","provenance")}
    meta.update(method="gaussian-mode-overlap-v1", reconstruction_backend="cpu",
                receiver="平面高斯接收模，模场直径为 1/e² 强度直径。偏移顺序 x、y。",
                definitions="total = transmission × overlap。两列分别从当前偏移沿 x 或 y 平移，按入射功率归一。空值为越窗。",
                margins="以当前总效率为基准，首次下降 1 dB 的距离，顺序 −x、+x、−y、+y。无交点或基准接近零时为 null。")

    def write(table, project, description):
        with table.open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.writer(stream)
            writer.writerow(["shift_m", "x_total", "y_total"])
            for row in zip(report.shift_m, report.x_total, report.y_total):
                writer.writerow(v if np.isfinite(v) else "" for v in row)
        project.write_text(project_json(report.project),encoding="utf-8")
        description.write_text(json.dumps(meta, ensure_ascii=False, allow_nan=False, indent=2),encoding="utf-8")

    write_export_bundle(paired_export_paths(path),write,expected=expected)

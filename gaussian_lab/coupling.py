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
    edge_fraction: float
    detail: tuple | None

    @property
    def total(self):
        return self.overlap*self.transmission

    def plot_data(self, detail=False):
        data = self.detail if detail and self.detail is not None else (self.shift_m, self.x_total, self.y_total)
        return data[0]*1e6, data[1]*100, data[2]*100


def _power(field):
    return sum(float(np.einsum("ij,ij->", v, v)) for v in (field.real, field.imag))


def _modes(axis, centers, radius):
    a = np.exp(-np.square((axis[None, :]-centers[:, None])/radius))
    return a, np.einsum("ij,ij->i", a, a)


class _AxisProjection:
    """在正交方向完成归约后，只需计算一维接收模与复振幅向量的内积。"""

    def __init__(self, axis, center, radius, vector, other_norm, power, full):
        self.axis, self.center, self.radius = axis, center, radius
        self.vector = vector / math.sqrt(power*other_norm)
        self.min_norm = .999*full/other_norm
        self.norm_bound = full**.25
        self.vector_len = float(np.linalg.norm(self.vector))

    def samples(self, modes, norms):
        amplitudes = np.einsum("ij,j->i", modes, self.vector)
        values = np.full_like(norms, np.nan)
        np.divide(np.abs(amplitudes)**2, norms, out=values, where=norms >= self.min_norm)
        return np.clip(values, 0, 1), amplitudes

    def detail(self, shifts):
        return self.samples(*_modes(self.axis, self.center+shifts, self.radius))[0]

    def margin(self, shifts, amplitudes, norms, target, cancel):
        """从近到远细分可能经过暗点的区间，先找首次下降，再考虑更远的交点。"""
        remaining = 4096

        def search(left, a, n, right, b, m):
            nonlocal remaining
            # 复振幅连线到原点的最近距离。即使两端都在阈值以上，连线也可能穿过暗点。
            delta = b-a
            square = abs(delta)**2
            t = min(1., max(0., -(a.conjugate()*delta).real/square)) if square else 0.
            h = abs(right-left)/self.radius
            # 以半径为位移单位。高斯向量二阶导数的范数不超过无限窗模长的 4 倍
            # （半径至少 3 像素），线性插值余项不超过二阶导数上界乘 h²/8。
            error = .5*self.norm_bound*h*h*(self.vector_len+target)
            if abs(a+t*delta) > target*math.sqrt(max(n, m)) + error:
                return None
            if h <= 1e-9:
                da, db = abs(a)-target*math.sqrt(n), abs(b)-target*math.sqrt(m)
                if m >= self.min_norm and da > 0 >= db:
                    return abs(float(left+(right-left)*da/(da-db)))
                return None
            check_cancel(cancel)
            if remaining == 0:
                raise _RefinementLimit
            remaining -= 1
            middle = .5*(left+right)
            g = np.exp(-np.square((self.axis-(self.center+middle))/self.radius))
            z = np.einsum("i,i->", g, self.vector)
            k = float(np.dot(g, g))
            near = search(left, a, n, middle, z, k)
            if near is not None or k < self.min_norm:
                return near
            return search(middle, z, k, right, b, m)

        for i in range(1,len(shifts)):
            value = search(shifts[i-1], amplitudes[i-1], norms[i-1], shifts[i], amplitudes[i], norms[i])
            if value is not None or norms[i] < self.min_norm:
                return value
        return None


class _RefinementLimit(Exception):
    """极平坦的曲线可能在阈值附近产生太多候选区间。"""


def _scan(projections, modes, norms, shifts, transmission, cancel):
    mid = len(shifts)//2
    pairs = [p.samples(g,n) for p,g,n in zip(projections, modes, norms)]
    overlap = float(pairs[0][0][mid])
    a, b = (eta*transmission for eta,_ in pairs)
    b[mid] = a[mid]
    if a[mid] < 1e-12:
        return overlap, a, b, (None,)*4, None, ()
    target = math.sqrt(overlap*LOSS_1DB)
    margins, warnings = [], ()
    for p, (_, amp), norm in zip(projections, pairs, norms):
        for side in (slice(mid,None,-1),slice(mid,None)):
            try:
                margins.append(p.margin(shifts[side], amp[side], norm[side], target, cancel))
            except _RefinementLimit:
                warnings = ("部分方向在 1 dB 阈值附近无法可靠判定，余量已留空。",)
                margins.append(None)
    nearest = min((v for v in margins if v is not None), default=math.inf)
    detail = None
    if 0 < 2*nearest < shifts[-1]:
        d = np.arange(-40,41)*(nearest/20)
        x, y = (p.detail(d)*transmission for p in projections)
        x[40] = y[40] = a[mid]
        detail = d, x, y
    return overlap, a, b, tuple(margins), detail, warnings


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
        power = _power(field)
        if not np.isfinite(power) or power <= 0:
            raise ValueError("当前面没有可用光功率，无法定义模式匹配率。")
        strips = (field[:8], field[-8:], field[8:-8,:8], field[8:-8,-8:])
        edge = sum(_power(s) for s in strips)/power
        if edge > .005:
            warnings = (f"本面边界能量占 {edge:.2%}，请扩大窗口复核。", *warnings)
        elif any("边界能量" in w for w in r.warnings):
            warnings = ("传播中检测到边界能量偏高，请扩大窗口复核。", *warnings)
        if field.nbytes <= min(16, r.project.memory_limit_mib/4)*1024**2:
            self._cached = (index, field, power, tuple(warnings), edge)
        return field, power, tuple(warnings), edge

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
        shifts = np.arange(-60,61)*(.05*radius)
        mid = len(shifts)//2
        x, nx = _modes(r.x, x0+shifts, radius)
        y, ny = _modes(r.x, y0+shifts, radius)
        full = math.pi/2*(radius/step)**2
        if nx[mid]*ny[mid] < .999*full:
            raise ValueError("窗口未覆盖当前接收模式 99.9% 的功率。请减小偏移或扩大窗口。")

        field, power, warnings, edge = self._plane(index, cancel)
        # 先压缩正交方向。每条曲线只需一次二维归约和一组一维内积，保留复相位。
        along_x = np.zeros(len(r.x), dtype=np.complex128)
        along_y = np.empty_like(along_x)
        for start in range(0,len(r.x),128):
            check_cancel(cancel)
            rows = slice(start, start+128)
            along_x += np.einsum("ij,i->j", field[rows], y[mid, rows])
            along_y[rows] = np.einsum("ij,j->i", field[rows], x[mid])

        check_cancel(cancel)
        projections = (_AxisProjection(r.x, x0, radius, along_x, ny[mid], power, full),
                       _AxisProjection(r.x, y0, radius, along_y, nx[mid], power, full))
        t = float(np.clip(r.transmission[index], 0, 1))
        overlap, a, b, margins, detail, issues = _scan(projections, (x,y), (nx,ny), shifts, t, cancel)
        warnings = issues + warnings
        if 2*r.r86[index] < 8*step:
            warnings = ("本面入射光斑的 2r86 不足 8 像素，建议加密。",) + warnings
        if mfd < 8*step:
            warnings += ("接收模直径不足 8 像素，建议加密。",)
        if not np.isfinite(a).all() or not np.isfinite(b).all():
            warnings += ("越窗区段已留空。",)
        return CouplingReport(r.project, r.provenance, float(r.z[index]), mfd, (x0, y0),
                              t, overlap, shifts, a, b, margins, warnings, edge, detail)


def export_coupling(report, path, *, expected=None):
    """成组导出平移读数、光路项目和单独的接收模设置，空值代表扫描点越窗。"""
    meta = {key: getattr(report,key) for key in ("z_m","mfd_m","offsets_m","transmission","overlap",
                                                 "total","margins_m","warnings","provenance","edge_fraction")}
    meta["detail"] = None if report.detail is None else {
        k: [float(v) if np.isfinite(v) else None for v in array]
        for k, array in zip(("shift_m","x_total","y_total"), report.detail)
    }
    meta.update(method="gaussian-mode-overlap-v2", reconstruction_backend="cpu",
                receiver="平面高斯接收模，模场直径为 1/e² 强度直径。偏移顺序 x、y。",
                definitions="total = transmission × overlap。两列分别从当前偏移沿 x 或 y 平移，按入射功率归一。有限窗口计算，edge_fraction 为本面最外 8 像素的功率占比。空值为越窗。",
                margins="以当前总效率为基准，自适应细分求首次下降 1 dB 的距离，顺序 −x、+x、−y、+y。无交点或基准接近零时为 null。")

    def write(table, project, description):
        with table.open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.writer(stream)
            writer.writerow(["shift_m", "x_total", "y_total"])
            for row in zip(report.shift_m, report.x_total, report.y_total):
                writer.writerow(v if np.isfinite(v) else "" for v in row)
        project.write_text(project_json(report.project),encoding="utf-8")
        description.write_text(json.dumps(meta, ensure_ascii=False, allow_nan=False, indent=2),encoding="utf-8")

    write_export_bundle(paired_export_paths(path),write,expected=expected)

"""将已保存的 FFT 截面和独立参考放在同一坐标和强度单位下比较。"""
import csv
from dataclasses import dataclass, replace
import json
import math

import numpy as np

from .model import Project, project_json
from .analysis import reconstruct_plane
from .memory import system_memory
from .optics import check_cancel
from .radial import Reference, ReferenceUnavailable, beam_reference
from .storage import paired_export_paths, write_export_bundle


METHODS = {"gaussian": "高斯解析解", "image": "圆瞳面或其共轭像", "collins": "圆瞳径向积分"}
RANGES = {"core": "主光斑", "fixed": "0 至 0.4 mm", "full": "完整正半轴"}


@dataclass(frozen=True, slots=True)
class ExpandedPlane:
    """扩大窗口的 CPU 单面复算，保留原观察范围中的同坐标行数据。"""

    grid: int
    window_m: float
    calculated: np.ndarray
    difference: np.ndarray
    warnings: tuple

    @property
    def max_difference(self):
        return float(np.max(np.abs(self.difference)))


@dataclass(frozen=True, slots=True)
class ReferenceReport:
    """保留小型截面副本和输入快照，导出不依赖已关闭的磁盘映射。"""

    project: Project
    provenance: dict
    warnings: tuple
    z_m: float
    span: str
    radius_m: np.ndarray
    calculated: np.ndarray
    transmission: float
    ref: Reference
    difference: np.ndarray
    worst_index: int
    expanded: ExpandedPlane | None = None

    @property
    def max_difference(self):
        return abs(float(self.difference[self.worst_index]))

    def plot_data(self):
        """两条线都除以核验区间内的参考峰值，保留计算与参考之间的整体缩放差。"""
        peak = self.ref.intensity.max()
        base = self.radius_m*1e3, self.calculated/peak, self.ref.intensity/peak, self.difference*100
        if self.expanded is None:
            return base
        return (*base, self.expanded.calculated/peak, self.expanded.difference*100)


def _compare_row(p, row, scale, ref):
    mode = next(m for m in p.modes if m.amplitude)
    axis_intensity = (mode.amplitude / scale)**2
    if axis_intensity <= 0 or not np.isfinite(row).all() or ref.intensity.max() <= 0:
        raise ReferenceUnavailable("无法建立非零强度标尺，请检查输入和观察位置。")
    with np.errstate(over="ignore",invalid="ignore",divide="ignore"):
        calculated = np.asarray(row, dtype=float)/axis_intensity
        difference = (calculated-ref.intensity)/ref.intensity.max()
    if not np.isfinite(difference).all():
        raise ReferenceUnavailable("核验值超出可表示的范围，请检查单位或更换观察面。")
    return calculated, difference


def compare_reference(result, selection, cancel=None):
    """从中心向正 x 方向逐点比较。所有采样点来自原始坐标，未重采样图像。"""
    check_cancel(cancel)
    index, span = selection
    if not 0 <= index < len(result.z) or span not in RANGES:
        raise ValueError("核验位置或范围无效")
    p = result.project
    z = float(result.z[index])
    center = p.grid//2
    limits = {"core": max(2.2*result.r86[index], 8*p.window/p.grid),
              "fixed": .0004, "full": p.window/2}
    stop = int(np.searchsorted(result.x, limits[span], side="right"))
    x = result.x[center:stop].copy()
    if len(x) < 2:
        raise ReferenceUnavailable("所选范围不足两个样点，请扩大核验范围或加密网格。")
    ref = beam_reference(p, z, x, checkpoint=lambda: check_cancel(cancel))
    check_cancel(cancel)
    scale = result.provenance.get("input_amplitude_scale", 1.)
    row = result.intensity[index,center,center:stop]
    calculated, difference = _compare_row(p, row, scale, ref)
    transmission = float(result.transmission[index])
    if not math.isfinite(transmission):
        raise ReferenceUnavailable("核验值超出可表示的范围，请检查单位或更换观察面。")
    return ReferenceReport(p.clone(volume=False), dict(result.provenance), tuple(result.warnings), z, span,
                           x, calculated, transmission, ref, difference, int(np.argmax(abs(difference))))


def expand_reference(report, cancel=None):
    """在同一批物理坐标上比较扩窗前后，不创建任何传播体积或新的积分参考。"""
    check_cancel(cancel)
    baseline = report.project
    if baseline.grid >= 4096:
        raise ReferenceUnavailable("已是 4096 网格，无法继续同间距加倍扩窗。")
    p = replace(baseline, grid=2*baseline.grid, window=2*baseline.window)
    p.validate(volume=False)
    available = system_memory()["available_bytes"]
    # 同时存在的复场、光源构造和 FFT 临时数组按每像素约 128 字节预估。
    if available is not None and available < p.grid**2 * 128:
        raise ReferenceUnavailable("当前可用内存不足以进行此次扩窗复核，请先释放部分内存。")
    center = p.grid//2
    axis = (np.arange(p.grid) - center) * (p.window/p.grid)
    selected = slice(center, center+len(report.radius_m))
    if not np.array_equal(axis[selected], report.radius_m):
        raise ValueError("扩窗后的坐标与原采样点不一致")
    field, scale, warnings = reconstruct_plane(p, report.z_m, axis, cancel)
    check_cancel(cancel)
    # 采用与完整结果相同的 float32 存储精度，再换算入口轴上强度。
    row = (abs(field[center,selected])**2).astype(np.float32)
    calculated, delta = _compare_row(p, row, scale, report.ref)
    return replace(report, expanded=ExpandedPlane(p.grid, p.window, calculated, delta, tuple(warnings)))


def export_reference(report, path, *, expected=None):
    """三份文件一次写齐，保留计算快照、核验范围、差异定义及求积稳定性。"""
    ref = report.ref
    metadata = {
        "reference_version": "axisymmetric-abcd-v1",
        "scope": "仅本观察面 y=0 的正 x 半轴所列采样点。参考不含方形窗口和周期边界。",
        "definitions": {
            "I0": "入口元件之前的光轴强度",
            "delta_over_ref_peak": "(I_fft − I_ref) / max(I_ref)，分母取本表的参考峰值",
            "max_difference": "本表归一化强度差绝对值的最大值",
            "quadrature_change": "连续两级参考强度差的最大绝对值除以本表细级参考峰值，仅表示求积稳定性",
            "transmission": "FFT 对有限入口功率归一，参考对无限面入射功率归一",
        },
        "method": ref.method, "method_name": METHODS[ref.method], "order": ref.order,
        "quadrature_change": ref.change, "pupil_z_m": ref.pupil_z_m, "A": ref.a, "B_m": ref.b_m,
        "z_m": report.z_m, "span": report.span, "samples": len(report.radius_m),
        "x_max_m": float(report.radius_m[-1]), "reference_peak_over_I0": float(ref.intensity.max()),
        "worst_x_m": float(report.radius_m[report.worst_index]), "max_difference": report.max_difference,
        "reference_transmission": ref.throughput, "calculated_transmission": report.transmission,
        "absolute_transmission_difference": abs(report.transmission-ref.throughput),
        "warnings": report.warnings, "provenance": report.provenance,
    }

    columns = {"x_m": report.radius_m, "I_fft_over_I0": report.calculated,
               "I_ref_over_I0": ref.intensity, "delta_over_ref_peak": report.difference}
    wide = report.expanded
    if wide is not None:
        columns.update(I_wide_over_I0=wide.calculated, delta_wide_over_ref_peak=wide.difference)
        metadata["expanded"] = {
            "grid": wide.grid, "window_m": wide.window_m, "backend": "cpu",
            "max_difference": wide.max_difference, "warnings": wide.warnings,
            "scope": "仅把窗口和网格加倍，复算同一观察面。两列均使用与原表相同的强度单位和参考峰值。",
            "worst_x_m": float(report.radius_m[np.argmax(np.abs(wide.difference))]),
        }

    def write(table, project, meta):
        with table.open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.writer(stream)
            writer.writerow(columns.keys())
            writer.writerows(zip(*columns.values()))
        project.write_text(project_json(report.project), encoding="utf-8")
        meta.write_text(json.dumps(metadata, ensure_ascii=False, allow_nan=False, indent=2), encoding="utf-8")

    write_export_bundle(paired_export_paths(path), write, expected=expected)

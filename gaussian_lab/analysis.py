"""从计算快照生成相位、纵向强度与包围能量数据，不依赖窗口或绘图库。"""
from dataclasses import replace

import numpy as np

from .optics import Propagation, check_cancel, grid_radial_energy, scaled_entrance


def energy_data(result, index, cancel=None):
    """读取请求时指定的观察面。网格分组过程中可取消。"""
    check_cancel(cancel)
    return grid_radial_energy(result.intensity[index],result.x,cancel=cancel)


def comparison_energy(comparison, view, cancel=None):
    """对比的两个截面共用一次请求，相同快照的同一面只分组一次。"""
    a,i,b,j,_ = comparison
    if view != 2:
        raise ValueError("请在包围能量对比页请求曲线。")
    first = energy_data(a,i,cancel)
    check_cancel(cancel)
    second = first if a is b and i == j else energy_data(b,j,cancel)
    return first,second


def reconstruct_plane(project, z, axis, cancel=None):
    """仅传播到目标面。相位重建和同间距扩窗共用，逐段释放前一段的场和频谱。"""
    check_cancel(cancel)
    upstream = [e for e in project.elements if e.enabled and e.z <= z]
    project = replace(project, elements=upstream)
    squared = axis**2
    r2 = np.add.outer(squared, squared)
    check_cancel(cancel)
    field, scale = scaled_entrance(project, r2)
    propagation = Propagation(project, r2, cancel=cancel, only_last=True, entrance=field)
    del r2, field
    return propagation.at(z), scale, propagation.warnings


def phase_data(result, index, cancel=None):
    """按观察面重建包裹相位（rad），相对强度不高于 −60 dB 处返回 NaN。"""
    check_cancel(cancel)
    z = float(result.z[index])
    field, _, _ = reconstruct_plane(result.project, z, result.x, cancel)
    # 先逐块写相位，再复用临时复场的实部存放振幅，避免全图浮点副本。
    phase = np.empty(field.shape, dtype=np.float32)
    for start in range(0, len(field), 128):
        check_cancel(cancel)
        rows = slice(start, start + 128)
        block = field[rows]
        np.arctan2(block.imag, block.real, out=phase[rows])
        np.absolute(block, out=block.real)
    check_cancel(cancel)
    phase[field.real <= field.real.max() * .001] = np.nan
    return phase


def longitudinal_data(r, axis="x", cancel=None):
    """返回纵向图的相对强度（dB）与暗纹提示，按整张图的峰值归一化。"""
    if axis not in ("x", "y", "integral"):
        raise ValueError("纵向图仅支持 x、y 中心剖面和沿 y 的积分投影")
    check_cancel(cancel)
    center = r.project.grid // 2
    projection = axis == "integral"
    values = np.empty((len(r.z), r.project.grid), dtype=float if projection else r.intensity.dtype)
    for i, image in enumerate(r.intensity):
        check_cancel(cancel)
        if projection:
            # 均匀网格的 Δy 对所有平面相同，在全图峰值归一化时约去。
            np.sum(image, axis=0, dtype=float, out=values[i])
        else:
            values[i] = image[center, :] if axis == "x" else image[:, center]
    check_cancel(cancel)
    peak = float(values.max())
    dark = not projection and peak <= float(r.intensity[0].max()) * 1e-12
    values /= peak or 1.
    np.maximum(values, 1e-5, out=values)
    np.log10(values, out=values)
    values *= 10
    return values, dark

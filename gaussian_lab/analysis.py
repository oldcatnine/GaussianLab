"""从计算快照生成相位和纵向强度数据，不依赖窗口或绘图库。"""
from dataclasses import replace

import numpy as np

from .optics import Propagation, check_cancel, scaled_entrance


def phase_data(result, index, cancel=None):
    """按观察面重建包裹相位（rad），相对强度不高于 −60 dB 处返回 NaN。"""
    check_cancel(cancel)
    z = float(result.z[index])
    # 同一位置的所有元件均生效。只替换快照的列表，不改变原始项目。
    upstream = [e for e in result.project.elements if e.enabled and e.z <= z]
    project = replace(result.project, elements=upstream)
    squared = result.x**2
    r2 = np.add.outer(squared, squared)
    check_cancel(cancel)
    field = Propagation(project, r2, cancel=cancel, only_last=True,
                        entrance=scaled_entrance(project, r2)[0]).at(z)
    del r2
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

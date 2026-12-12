"""对已保存的单面强度作圆盘面积积分，不改变原有离散焦面和半径。"""
import math
from numbers import Real

import numpy as np


_HALF_DIAGONAL = math.sqrt(.5)


def fold_energy(image, scale=1.):
    """合并两条轴上的镜像像素，光强不必轴对称。"""
    n = len(image)
    m = n // 2
    stop = n - m
    # 偶数网格最左侧没有正向对应点，坐标轴上的像素也只计一次。
    folded = np.array(image[m::-1, m::-1], dtype=float, copy=True)
    if scale != 1:
        folded /= scale
    for rows, cols, dst in (
        (slice(m + 1, None), slice(m, None, -1), folded[1:stop, :]),
        (slice(m, None, -1), slice(m + 1, None), folded[:, 1:stop]),
        (slice(m + 1, None), slice(m + 1, None), folded[1:stop, 1:stop]),
    ):
        data = image[rows, cols]
        dst += data if scale == 1 else np.divide(data, scale, dtype=float)
    return folded


def _boundary_ring(image, fraction):
    """合并同半径的镜像像素，以一像素宽的同心环定位，只细算目标环及相邻四环。"""
    m = len(image) // 2
    peak = float(image.max())
    if not math.isfinite(peak) or peak <= 0 or image.min() < 0:
        raise ValueError("强度须为有限非负值，总能量须大于零")
    folded = fold_energy(image, peak if peak < 1e-150 or peak > 1e150 else 1.)

    squares = np.arange(m + 1, dtype=float)**2
    rings = np.zeros(int(math.sqrt(2) * m) + 1)
    for start in range(0, m + 1, 128):
        section = slice(start, start + 128)
        indices = np.sqrt(squares[section, None] + squares).astype(np.intp)
        rings += np.bincount(indices.ravel(), folded[section].ravel(), minlength=len(rings))
    cumulative = np.cumsum(rings)
    target = fraction * cumulative[-1]
    k = int(np.searchsorted(cumulative, target))
    # 点到所在像素内任意位置的距离不超过半条对角线。
    # 从中心分位半径到可能部分覆盖的像素中心，最多相差一条对角线。
    first = max(k - 2, 0)
    def column(edge):
        return np.minimum(m + 1, np.ceil(np.sqrt(np.maximum(0, edge**2 - squares))).astype(np.intp))

    col = column(first)
    counts = column(k + 3) - col
    y = np.repeat(np.arange(m + 1), counts)
    x = np.arange(len(y)) + (col + counts - np.cumsum(counts))[y]
    return x, y, folded[y, x], target - (cumulative[first - 1] if first else 0)


def _integrate_radius(x, y, weights, target, center):
    """在像素单位下二分，直边面积加弓形面积即圆盘与单元的交面积。"""
    left, right = np.maximum(x - .5, 0), x + .5
    bottom, top = np.maximum(y - .5, 0), y + .5
    weights = weights * np.where(x == 0, 2., 1.) * np.where(y == 0, 2., 1.)
    lo, hi = max(0., center - _HALF_DIAGONAL), center + _HALF_DIAGONAL
    for _ in range(38):
        radius = (lo + hi) * .5
        r2 = radius**2
        a = np.clip(np.sqrt(np.maximum(0., r2 - top**2)), left, right)
        b = np.clip(np.sqrt(np.maximum(0., r2 - bottom**2)), left, right)
        ya = np.sqrt(np.maximum(0., r2 - a**2))
        yb = np.sqrt(np.maximum(0., r2 - b**2))
        angle = 2 * np.arcsin(np.hypot(b - a, ya - yb) / (2 * radius))
        segment = .5 * r2 * (angle - np.sin(angle))
        area = (a - left) * (top - bottom) + (b - a) * (.5 * (ya + yb) - bottom) + segment
        if float(np.sum(area * weights)) >= target:
            hi = radius
        else:
            lo = radius
    return hi


def measure_spot(image, x, fraction=.86):
    """以光轴为圆心，对中心等距方格的强度按像素内常数估计包围能量半径。

    lower_m 和 upper_m 仅描述同一份采样能量在各自像素内重分布的几何范围。
    未计入截断、混叠、光轴定位及传播模型误差。直径不足八像素为经验提示。
    """
    image, x = np.asarray(image), np.asarray(x)
    if (x.ndim != 1 or len(x) < 2 or x.dtype.kind not in "fiu"
            or image.shape != (len(x), len(x)) or image.dtype.kind not in "fiu"):
        raise ValueError("请提供方形强度图和对应的一维实数坐标")
    if not isinstance(fraction, Real) or not 0 < fraction < 1:
        raise ValueError("包围能量比例须在 0 与 1 之间")
    m = len(x) // 2
    dx = -float(x[0]) / m
    if (not math.isfinite(dx) or dx <= 0 or not np.allclose(
            x, (np.arange(len(x)) - m) * dx, atol=0, rtol=1e-6)):
        raise ValueError("横向坐标须为光轴居中的递增等距网格")
    col, row, values, target = _boundary_ring(image, float(fraction))
    radii = np.hypot(row, col)
    order = np.argsort(radii)
    index = np.searchsorted(np.cumsum(values[order]), target)
    center = float(radii[order[min(index, len(order) - 1)]])
    radius = _integrate_radius(col, row, values, target, center)
    return {"fraction": float(fraction), "center_radius_m": center * dx,
            "area_radius_m": radius * dx, "half_diagonal_m": _HALF_DIAGONAL * dx,
            "lower_m": max(0., center - _HALF_DIAGONAL) * dx,
            "upper_m": (center + _HALF_DIAGONAL) * dx, "diameter_px": 2 * radius,
            "undersampled": radius < 4}

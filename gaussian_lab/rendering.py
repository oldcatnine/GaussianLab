"""观察面显示尺度和强度曲面采样。显示处理不修改原始物理读数。"""
import numpy as np


def common_scale(result):
    """返回全程共用的视野半宽（mm）与所有已保存平面的强度峰值。"""
    p = result.project
    half = min(max(2.2 * float(np.max(result.r86)), 4*p.window/p.grid), p.window/2)
    return (half*1e3, result.volume_peak or 1.)


def plane_scale(result, index, common=None, factor=2.2):
    """局部模式按单个平面的 r86 和峰值缩放。"""
    if common is not None:
        return common
    p = result.project
    half = min(max(factor * result.r86[index], 4*p.window/p.grid), p.window/2)
    return half*1e3, float(result.intensity[index].max()) or 1.


def _axis_samples(start, end, peak, center, maximum, profile, extra=()):
    if end - start <= maximum:
        return np.arange(start, end)
    # 沿亮区加密，并保留均匀背景权重。只选择原始顶点，不插值强度。
    pinned = {i for i in (peak, center, 2*center - peak, *extra) if start <= i < end}
    weight = np.sqrt(profile, dtype=np.float64)
    weight += weight.mean() or 1.
    distance = np.cumsum(weight) - .5*weight
    positions = np.linspace(distance[0], distance[-1], maximum-len(pinned))
    base = np.rint(np.interp(positions, distance, np.arange(start, end))).astype(np.intp)
    return np.union1d(base, np.asarray(sorted(pinned), dtype=np.intp))


def surface_grid(x, image, half_width, reference_peak, maximum=41, limits=None):
    """从实际坐标中挑选曲面顶点，保留可视区域峰值，强度仍除以完整参考峰值。"""
    limits = limits or {}

    def bounds(axis):
        low, high = limits.get(axis, (-half_width, half_width))
        start = max(0, min(len(x)-2, int(np.searchsorted(x, low))))
        end = min(len(x), max(start + 2, int(np.searchsorted(x, high, side="right"))))
        return start, end

    left, right = bounds("x")
    bottom, top = bounds("y")
    region = image[bottom:top, left:right]
    # 按行归约可避免 argmax 为非连续窗口生成整幅临时副本。
    rows = region.max(axis=1)
    y_peak = bottom + int(np.argmax(rows))
    x_peak = left + int(np.argmax(image[y_peak, left:right]))
    ix = _axis_samples(left, right, x_peak, len(x)//2, maximum, region.max(axis=0))
    iy = _axis_samples(bottom, top, y_peak, len(x)//2, maximum, rows)
    xx, yy = np.meshgrid(x[ix], x[iy])
    return xx, yy, image[np.ix_(iy, ix)] / reference_peak


def screen_samples(x, image, half_width, maximum):
    """三维观察屏的两个方向共用坐标，保留视野内真实峰值在两个方向的索引。"""
    start, end = np.searchsorted(x, -half_width), np.searchsorted(x, half_width, side="right")
    if end - start <= maximum:
        return np.arange(start, end)
    region = image[start:end, start:end]
    rows = region.max(axis=1)
    iy = start + int(np.argmax(rows))
    ix = start + int(np.argmax(image[iy, start:end]))
    return _axis_samples(start, end, iy, len(x)//2, maximum, np.maximum(rows, region.max(axis=0)),
                         extra=(ix, 2*(len(x)//2) - ix))


def layout_key(plot):
    """仅在同一布局、相同画布和足够刻度空间时复用可见窗口的坐标布局。"""
    if (plot._frame_ref is None or plot.ax is None or not plot.isVisible() or plot.is_saving()
            or not plot.figure.get_layout_engine()):
        return None
    ax = plot.ax
    kind = plot._frame_kind
    if isinstance(kind, tuple):
        kind = kind[0]
    if kind not in ("spot", "profile", "energy"):
        return None
    # 文字精度或科学计数法改变时重新排版。手动坐标和窗口尺寸各自独立。
    labels = []
    for axis in (ax.xaxis, ax.yaxis):
        ticks = axis.get_ticklabels()
        labels.append((max((len(label.get_text()) for label in ticks), default=0),
                       axis.get_major_formatter().get_offset()))
    return (plot._frame_kind, plot.width(), plot.height(), plot.figure.dpi,
            ax.get_title().count("\n"), tuple(labels))

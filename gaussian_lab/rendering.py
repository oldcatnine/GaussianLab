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


def nearest_planes(source, targets):
    """从有序轴向采样中找各目标面的最近索引，等距或重复时按首次出现选取。"""
    right = np.searchsorted(source, targets)
    left = np.maximum(right-1, 0)
    right = np.minimum(right, len(source)-1)
    selected = np.where(abs(source[right]-targets) < abs(source[left]-targets), right, left)
    return np.searchsorted(source, source[selected])


def comparison_line(result, index):
    """A/B 剖面统一按入射功率归一化，先取中心行，避免分配整面临时数组。"""
    cached = getattr(result, "comparison_line", None)
    if cached is not None:
        return cached
    line = result.intensity[index][result.project.grid//2]
    return line / result.provenance["input_power_integral"] / 1e6


def profile_lines(result, index, common=None):
    """单方案采用全图峰值或全程共用标尺，不能按截线峰值重标暗纹。"""
    cached = getattr(result, "profile_lines", None)
    if cached is not None:
        return cached
    center = result.project.grid // 2
    image = result.intensity[index]
    limit, peak = plane_scale(result, index, common)
    return limit, image[center] / peak, image[:, center] / peak


def comparison_title(a, i, b, j, mode):
    """同一方向的绝对差值。透过率差以百分点表示，避免基线为零时计算相对百分比。"""
    dr = (b.r86[j]-a.r86[i])*1e6
    ta, tb = float(a.transmission[i]), float(b.transmission[j])
    dt = 0. if abs(tb-ta) <= 32*np.finfo(float).eps*max(abs(ta),abs(tb)) else (tb-ta)*100
    dz = (b.z[j]-a.z[i])*1e3
    return (f"{mode}    B − A    r86 {dr:+.4g} μm    透过率 {dt:+.4g} 个百分点"
            f"    z {dz:+.4g} mm")


class EnergyCurve:
    """包围能量的完整单调序列。x 为图上半径，y 为累计百分比。"""

    BINS = 2048

    def __init__(self, radii, fraction, scale):
        self.x = radii * scale
        self.y = fraction * 100

    def _interval(self, xlim, ylim):
        """同时满足横、纵范围的连续区间，保留相同百分比的所有原始点。"""
        lo = max(self.x.searchsorted(min(xlim)),self.y.searchsorted(min(ylim)))
        hi = min(self.x.searchsorted(max(xlim),"right"),self.y.searchsorted(max(ylim),"right"))
        return int(lo),int(hi)

    def visible(self, xlim, ylim):
        """保留两轴分格边界的相邻原始点，兼顾平台与窄环陡升段。"""
        n = len(self.x)
        if n <= 4*self.BINS:
            return self.x,self.y
        lo,hi = self._interval(xlim,ylim)
        anchors = [0,n-1,*self.y.searchsorted((50.,86.,95.,100.))]
        if hi-lo <= self.BINS:
            # 无点落入视野时也要留下跨过视野的线段，避免长直线连接产生假交点。
            borders = np.r_[self.x.searchsorted(xlim),self.y.searchsorted(ylim)]
            keep = np.r_[anchors,borders-1,borders,np.arange(lo-1,hi+1,dtype=np.intp)]
        else:
            xcuts = self.x.searchsorted(np.linspace(*xlim,self.BINS+1))
            ycuts = self.y.searchsorted(np.linspace(*ylim,self.BINS+1))
            keep = np.r_[anchors,xcuts-1,xcuts,ycuts-1,ycuts]
        idx = np.unique(np.clip(keep,0,n-1))
        return self.x[idx],self.y[idx]

    def candidates(self, transform, x, y, tolerance):
        """用屏幕方框反求坐标范围。最终仍在屏幕坐标中比较欧氏距离。"""
        if transform.is_affine and transform.is_separable:
            pad = tolerance+1.
            bounds = transform.inverted().transform(((x-pad,y-pad),(x+pad,y+pad)))
            lo,hi = self._interval(bounds[:,0],bounds[:,1])
        else:
            lo,hi = 0,len(self.x)
        # 极大手动范围可能让整条曲线挤进同一像素，分组限制临时占用。
        for start in range(lo,hi,8192):
            portion = slice(start,min(hi,start+8192))
            yield np.column_stack((self.x[portion],self.y[portion]))

"""图像导出。选择路径前固定读数与绘图参数，确认后只在独立画布绘制一次。"""
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from .charts import PlotCanvas
from .rendering import common_scale
from .scanning import ScanPlan
from .storage import stage_image
from .workbench import plot_phase


PLANE_KEYS = ("spot", "profile", "surface", "energy", "phase")
PLOT_LABELS = MappingProxyType({
    "spot": "光斑图", "profile": "剖面强度曲线", "surface": "强度曲面",
    "energy": "包围能量", "beam": "轴向传播", "scan": "参数扫描",
    "compare": "A/B 对比", "longitudinal": "纵向强度", "phase": "包裹相位",
})


# 独立核验只在诊断窗口中有明确的截面与范围，不加入工作台的全局导出列表。
SNAPSHOT_LABELS = MappingProxyType({**PLOT_LABELS, "radial": "独立核验", "coupling": "单模耦合", "coupling_map": "二维对准图",
                                   "aperture": "圆孔试算"})


@dataclass(frozen=True, slots=True, eq=False)
class PlotSnapshot:
    """固定图表参数，借用已完成的结果数组，避免复制整份光场或持有窗口。"""

    key: str
    args: tuple
    limits: tuple[tuple[int, str, tuple[float, float]], ...]
    preview: bool
    title: str
    hidden: tuple[str, ...] = ()

    @property
    def label(self):
        return SNAPSHOT_LABELS[self.key]

    @property
    def filename(self):
        return self.key + ("-preview.png" if self.preview else ".png")

    def _draw(self, plot):
        plot.full_energy_curves = True
        plot.curves.restore(self.hidden)
        for index, axis, limits in self.limits:
            plot.axis_limits.setdefault(index, {})[axis] = limits
        if self.key == "compare":
            plot.figure.set_size_inches(10, 7)
        if self.key == "phase":
            plot_phase(plot, *self.args)
        else:
            method = {"surface": "intensity_surface", "scan": "scanning"}.get(self.key, self.key)
            getattr(plot, method)(*self.args)
        if self.title:
            plot.figure.suptitle(self.title)

    def save(self, path):
        """返回实际文件名。绘制和写入任一步失败都应释放独立画布并保留原文件。"""
        path = Path(path)
        if not path.suffix:
            path = path.with_suffix(".png")
        plot = PlotCanvas(surface=self.key == "surface")
        try:
            self._draw(plot)
            labels = list(plot.figure.texts)
            for axes in plot.figure.axes:
                labels.extend((axes.xaxis.label, axes.yaxis.label, axes.title))
                if hasattr(axes, "zaxis"):
                    labels.append(axes.zaxis.label)
            with stage_image(path) as staged:
                plot.figure.savefig(staged, dpi=300, facecolor="white", edgecolor="white",
                                    transparent=False, bbox_inches="tight", pad_inches=.15,
                                    bbox_extra_artists=labels)
        finally:
            plot.close()
            plot.deleteLater()
        return path


def capture_plot(window, key):
    """读取点击时的结果及坐标轴设置，不切换页面或初始化隐藏画布。"""
    if key == "current":
        tab = window.tabs.currentIndex()
        if not 0 <= tab < len(PLANE_KEYS):
            raise ValueError("请先选择光斑分析页")
        key = PLANE_KEYS[tab]
    if key not in PLOT_LABELS:
        raise ValueError("请选择可导出的图表")
    result = None
    if key == "compare":
        if window.comparison is None:
            raise ValueError("请先生成 A/B 对比")
        args = (*window.comparison, window.compare_view.currentIndex())
    elif key == "scan":
        if not window.scan_rows:
            raise ValueError("请先完成参数扫描")
        kind = ScanPlan(*window.scan_options).kind(window.scan_project)
        selected = window.scan_review.index
        fields = ("value_m", "min_r86_m", "transmission", "status", "probe_z_m", "probe_r86_m")
        rows = tuple(MappingProxyType({**{field: row.get(field) for field in fields}, "selected": i == selected})
                     for i, row in enumerate(window.scan_rows))
        args = (rows, kind)
    elif key == "longitudinal":
        result = window.longitudinal_result
        if result is None:
            raise ValueError("请先生成纵向强度图")
        args = (result, window.longitudinal_kind, window.longitudinal_data)
    else:
        result = window.result
        index = window.plane_slider.value()
        if key == "phase" and (result is None or window.phase_index != index or window.phase_data is None):
            raise ValueError("请打开相位页并等候当前观察面的相位重建完成")
        if result is None:
            raise ValueError("请先完成光场计算")
        args = (result, min(index, len(result.z) - 1))
        scale = common_scale(result) if window.lock_scale.isChecked() else None
        if key == "spot":
            args += (window.log_scale.isChecked(), window.spot_render.isChecked(), scale)
        elif key == "profile":
            args += (scale,)
        elif key == "surface":
            axis = window.surface_plot.ax
            angles = (float(axis.elev), float(axis.azim), float(axis.roll)) if axis is not None else None
            args += (scale, angles)
        elif key == "phase":
            args += (window.phase_data,)
    plot = getattr(window, key + "_plot")
    limits = tuple((index, axis, tuple(pair)) for index, ranges in plot.axis_limits.items()
                   for axis, pair in ranges.items())
    preview = result is not None and result.provenance.get("quality") == "preview"
    title = ""
    if preview:
        title = f"快速预览 · N={result.project.grid} · 未完成精度验证"
    elif key == "longitudinal":
        title = f"完整计算 · N={result.project.grid}"
    return PlotSnapshot(key, args, limits, preview, title, plot.curves.hidden)

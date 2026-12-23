"""二维分析图和强度曲面，读取计算结果并生成可导出的图像。"""
import numpy as np
import weakref
from .analysis import longitudinal_data
from .curve_controls import Curve, CurveControls
from .optics import grid_radial_energy
from .model import element_caption, input_mode_label
from .rendering import (EnergyCurve, comparison_line, comparison_title, layout_key, plane_scale,
                        profile_lines, surface_grid)
from .scanning import PARAMETERS
from .theme import BACKGROUND, TEXT, BORDER, BLUE, ORANGE, INTENSITY_CMAP
from matplotlib import rcParams
from matplotlib.figure import Figure
from matplotlib.patches import Circle
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from PySide6.QtWidgets import QToolTip, QPushButton, QLabel
from PySide6.QtGui import QCursor

rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
                 "axes.unicode_minus": False, "font.size": 9})


def _energy_radius_limit(result, index, radii):
    """兼顾紧凑光斑的可读性，并在横轴内保留 86% 能量位置。"""
    marker = result.r86[index]
    window = result.project.window
    return min(radii[-1], max(min(window / 2, marker * 4), marker * 1.05,
                             window / result.project.grid))


class PlotCanvas(FigureCanvasQTAgg):
    def __init__(self, surface=False):
        self.figure = Figure(facecolor=BACKGROUND, layout="constrained")
        super().__init__(self.figure)
        self.surface = surface
        self.ax = None
        self.hover_data = None
        self.axis_limits = {}
        self.full_energy_curves = False
        self._energy_curves = {}
        self._energy_bounds = {}
        self._aperture_artists = None
        self._line_title = None
        self._axis_defaults = weakref.WeakKeyDictionary()
        self._frame_ref = None
        self._layout_key = None
        self._surface_artist = None
        self._cursor = self._background = None
        self._element_marks = []
        self._selected_element = -1
        self._section = self._scan_marker = self._comparison_text = None
        self._guide = QLabel(self)
        self._guide.setStyleSheet("color:#49617a; font-size:11px; background:transparent;")
        self.axes_button = QPushButton("坐标轴…", self)
        self.axes_button.setToolTip("调整本图各子图的横轴、纵轴范围；支持恢复自动范围。")
        self.axes_button.clicked.connect(self.edit_axes)
        self.curves = CurveControls(self)
        self.position_tools()
        self.mpl_connect("motion_notify_event", self.show_nearest_data)
        self.mpl_connect("figure_leave_event", self.hide_data)
        self.mpl_connect("draw_event", self._capture_background)

    def draw(self):
        """只省去重复布局，数据、标注和坐标轴仍逐帧重绘。导出使用完整布局。"""
        surface = self.surface and self._frame_ref is not None and self.isVisible() and not self.is_saving()
        if self._comparison_text and self.isVisible() and not self.is_saving():
            self._position_comparison()
        if self._line_title and self.isVisible() and not self.is_saving():
            self._fit_line_title()
        key = layout_key(self)
        if surface:
            self._position_surface()
        elif key is None or key != self._layout_key:
            super().draw()
            self._layout_key = key
            return
        engine = self.figure.get_layout_engine()
        self.figure.set_layout_engine("none")
        try:
            super().draw()
        finally:
            self.figure.set_layout_engine(engine)

    def _fit_line_title(self):
        """窄图仅在单位与指标之间断行，保留完整读数。"""
        sep = "\n" if self.width() < 354 else " · "
        text = sep.join(self._line_title)
        if self.ax.get_title()!=text:
            self.ax.set_title(text,fontsize=8.5 if self.width()<354 else 9.5)

    def _position_comparison(self):
        """总标题独立于子图布局，需要显式让开顶部的悬停提示和坐标轴按钮。"""
        renderer = self.get_renderer()
        figure = self.figure
        title = figure.texts[0]
        available = figure.bbox.width - 16*self.devicePixelRatioF()
        lines = []
        for part in self._comparison_text.split("    "):
            candidate = f"{lines[-1]}    {part}" if lines else part
            width, _, _ = renderer.get_text_width_height_descent(candidate, title.get_fontproperties(), False)
            if lines and width <= available:
                lines[-1] = candidate
            else:
                lines.append(part)
        top = 1-30/max(100,self.height())
        figure.suptitle("\n".join(lines),y=top,fontsize=9.5)
        bound = title.get_window_extent(renderer)
        layout = figure.get_layout_engine()
        if layout is not None:
            layout.set(rect=(0,0,1,max(.4,(bound.y0-3*self.devicePixelRatioF())/figure.bbox.height)))

    def _position_surface(self):
        """旋转时为刻度和顶栏预留固定空间，避免自动布局在小窗中反复收缩。"""
        ax = self.ax
        width, height = max(self.width(), 1), max(self.height(), 1)
        small = min(width, height) < 390
        side = min(.22, (36 if small else 55)/width)
        bottom = min(.24, 34/height)
        top = min(.39, 58/height)
        ax.set_position((side, bottom, 1-2*side, 1-top-bottom))
        ax.set_box_aspect((1, 1, .78), zoom=.94)
        ax.tick_params(axis="both", pad=0, labelsize=7 if small else 8)
        for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
            axis.labelpad = 0
            axis.label.set_fontsize(8 if small else 9)
        ax.zaxis.label.set_visible(not small)
        title = self._surface_title + (" · " + ax.get_zlabel() if small else "")
        ax.set_title(title, fontsize=8 if small else 10, pad=2)

    def _capture_background(self, event):
        """保存不含观察游标的静态图层，矢量导出使用 Matplotlib 的完整绘制。"""
        self._background = None
        if self._cursor is not None and event.canvas is self and not self.is_saving() and self.isVisible():
            self._background = self.copy_from_bbox(self.ax.bbox)
            self.ax.draw_artist(self._cursor)

    def _move_cursor(self, z):
        self._cursor.set_xdata([z, z])
        if not self._cursor.get_visible():
            return
        if self._background is None or self.figure.stale or not self.isVisible():
            self.draw_idle()
        else:
            self.restore_region(self._background)
            self.ax.draw_artist(self._cursor)
            self.blit(self.ax.bbox)

    def resizeEvent(self, event):
        self._layout_key = self._background = None
        # 分隔条切换可见性时会短暂分配零尺寸。保留上次有效图幅，避免坐标变换失去逆矩阵。
        if event.size().isEmpty():
            return
        super().resizeEvent(event)
        if hasattr(self, "axes_button"):
            self.position_tools()
            # 仅为可见画布保留工具行。独立创建的导出画布不需要预留 Qt 控件位置。
            layout = self.figure.get_layout_engine()
            if layout is not None:
                layout.set(rect=(0, 0, 1, 1 - 28 / max(100, self.height())))

    def position_tools(self):
        """给两组操作留独立点击空间。窄图先收起说明文字。"""
        right = max(0,self.width()-4)
        slot = min(82,max(0,(right-5)//2)) if self.curves.entries else min(82,right)
        self.axes_button.setGeometry(right-slot,2,slot,26)
        right -= slot+5
        if self.curves.entries:
            width = min(86,max(0,right))
            self.curves.button.setGeometry(right-width,2,width,26)
            right -= width+5
        self._guide.setGeometry(10,2,max(0,right-10),26)
        self._guide.setVisible(right>=174)

    def data_axes(self):
        """仅编辑数据坐标，不将颜色条当作曲线子图。"""
        return [ax for ax in self.figure.axes if ax.get_label() != "<colorbar>"]

    def draw_idle(self):
        """每次重绘恢复本次自动范围，再应用会话内独立的用户范围。"""
        self._background = None
        axes = self.data_axes()
        if axes:
            custom = any(self.axis_limits.values())
            hint = ("单击曲线选点" if self._scan_marker is not None else "拖动旋转曲面" if self.surface else
                    "单击定位观察面" if self._section is not None else
                    "单击试算圆孔直径" if self._aperture_artists is not None else
                    "单击热图选点" if axes[0].images and axes[0].images[0].get_gid()=="coupling_map" else
                    "悬停读取像素" if axes[0].images else "悬停读取采样点")
            self._guide.setText(("手动范围" if custom else "自动范围") + "   ·   " + hint)
        else:
            self._guide.clear()
        # 先读取全部自动范围，避免共享轴在逐个应用时污染后续子图的默认值。
        for ax in axes:
            names = ("x", "y", "z") if ax.name == "3d" else ("x", "y")
            if ax not in self._axis_defaults:
                self._axis_defaults[ax] = {name: getattr(ax, f"get_{name}lim")() for name in names}
        for index, ax in enumerate(axes):
            names = ("x", "y", "z") if ax.name == "3d" else ("x", "y")
            for name in names:
                limits = self.axis_limits.get(index, {}).get(name, self._axis_defaults[ax][name])
                if getattr(ax, f"get_{name}lim")() != limits:
                    getattr(ax, f"set_{name}lim")(*limits)
        for line, curve in self._energy_curves.items():
            bounds = line.axes.get_xlim(),line.axes.get_ylim()
            if self._energy_bounds.get(line) != bounds:
                line.set_data(*curve.visible(*bounds))
                self._energy_bounds[line] = bounds
        super().draw_idle()

    def set_axis_ranges(self, index, ranges):
        """先校验所有输入再应用；共享坐标同步，防止双轴覆盖冲突。"""
        axes = self.data_axes()
        ax = axes[index]
        parsed = {}
        for name, limits in ranges.items():
            if name not in (("x", "y", "z") if ax.name == "3d" else ("x", "y")):
                raise ValueError("未知坐标轴")
            if limits is None:
                continue
            low, high = map(float, limits)
            if not np.isfinite([low, high]).all() or low >= high:
                raise ValueError("坐标范围须为有限数值，且最小值小于最大值")
            if getattr(ax, f"get_{name}scale")() == "log" and low <= 0:
                raise ValueError("对数坐标的最小值须大于零")
            parsed[name] = (low, high)
        self._layout_key = None
        for name in ranges:
            for other_index, other in enumerate(axes):
                shared = name in ("x", "y") and getattr(ax, f"get_shared_{name}_axes")().joined(ax, other)
                if other is ax or shared:
                    self.axis_limits.setdefault(other_index, {}).pop(name, None)
                    if name in parsed:
                        self.axis_limits[other_index][name] = parsed[name]
        self.refresh_ranges()

    def refresh_ranges(self):
        """应用或恢复手动范围时按当前视野重取曲面顶点，保留设置窗口。"""
        result = self._frame_ref() if self.surface and self._frame_ref is not None else None
        if result is not None:
            self._surface_artist.remove()
            self._draw_surface(result, *self._surface_params)
        self.draw_idle()

    def edit_axes(self):
        """以非模态中文窗口编辑各数据子图，关闭窗口不影响计算。"""
        if not self.data_axes():
            QToolTip.showText(QCursor.pos(), "请先生成此图的数据。", self)
            return
        from .axis_editor import AxisEditor
        if getattr(self, "axis_editor", None) is not None:
            self.axis_editor.close()
        self.axis_editor = AxisEditor(self)
        editor = self.axis_editor
        editor.destroyed.connect(lambda: setattr(self, "axis_editor", None)
                                if self.axis_editor is editor else None)
        self.axis_editor.show()

    def hide_data(self, event=None):
        """悬停提示使用 Qt 浮窗，不写进导出的图形。"""
        self.hover_data = None
        QToolTip.hideText()

    def _near_line(self, line, transform, event, tolerance):
        """能量图从完整数组筛选，其余曲线沿用图元中的数值。"""
        if line in self._energy_curves:
            yield from self._energy_curves[line].candidates(transform,event.x,event.y,tolerance)
        else:
            values = np.asarray(line.get_xydata(), dtype=float)
            valid = np.isfinite(values).all(axis=1)
            if valid.any():
                yield values if valid.all() else values[valid]

    def show_nearest_data(self, event):
        """按屏幕像素距离查找真实曲线采样点，兼容双纵轴和多子图。"""
        if event.inaxes is None or event.x is None or event.y is None:
            self.hide_data()
            return
        best = None
        for ax in self.figure.axes:
            if ax.name == "3d" or not ax.bbox.contains(event.x, event.y):
                continue
            for line in ax.lines:
                if not line.get_visible() or line.get_transform() is not ax.transData:
                    continue
                for points in self._near_line(line,ax.transData,event,12):
                    screen = ax.transData.transform(points)
                    distances = np.hypot(screen[:, 0] - event.x, screen[:, 1] - event.y)
                    k = int(np.argmin(distances))
                    if distances[k] <= 12 and (best is None or distances[k] < best[0]):
                        label = line.get_label()
                        if label.startswith("_"):
                            label = "曲线"
                        best = float(distances[k]), ax, label, points[k]
        if best is None:
            if self._section is not None and event.inaxes is self.ax and event.xdata is not None and event.ydata is not None:
                z, transverse, db, axis = self._section
                if z[0] <= event.xdata <= z[-1] and transverse[0] <= event.ydata <= transverse[-1]:
                    i = int(np.argmin(abs(z - event.xdata)))
                    j = int(np.argmin(abs(transverse - event.ydata)))
                    value = float(db[i, j])
                    self.hover_data = {"label": "纵向强度", "x": z[i], "y": transverse[j], "value": value}
                    QToolTip.showText(QCursor.pos(), f"z={z[i]:.6g} mm，{axis}={transverse[j]:.6g} mm\n"
                                      f"相对强度={value:.4g} dB", self)
                    return
            if event.inaxes.images and event.xdata is not None and event.ydata is not None:
                image = event.inaxes.images[0]
                data = image.get_array()
                left, right, bottom, top = image.get_extent()
                col = int(np.floor((event.xdata - left) / (right - left) * data.shape[1]))
                row = int(np.floor((event.ydata - bottom) / (top - bottom) * data.shape[0]))
                if 0 <= row < data.shape[0] and 0 <= col < data.shape[1]:
                    x = left + (col + .5) * (right - left) / data.shape[1]
                    y = bottom + (row + .5) * (top - bottom) / data.shape[0]
                    pixel = data[row, col]
                    phase = image.get_gid() == "phase"
                    value = None if np.ma.is_masked(pixel) else float(pixel)
                    label = "包裹相位" if phase else "像素强度"
                    unit = " rad" if phase else " dB" if image.get_clim()[0] < 0 else ""
                    reading = "低强度遮罩区" if value is None else f"{label}={value:.7g}{unit}"
                    if image.get_gid() == "coupling_map":
                        label = "总效率"
                        reading = "越窗，接收模覆盖不足" if value is None else f"总效率={value:.7g}%"
                    self.hover_data = {"label": label, "x": x, "y": y, "value": value, "row": row, "col": col}
                    QToolTip.showText(QCursor.pos(), f"采样点 x={x:.7g}，y={y:.7g}\n{reading}\n"
                                     f"{event.inaxes.get_xlabel()} / {event.inaxes.get_ylabel()}", self)
                    return
            self.hide_data()
            return
        _, ax, label, (x, y) = best
        xlabel = ax.get_xlabel() or next((a.get_xlabel() for a in ax.get_shared_x_axes().get_siblings(ax) if a.get_xlabel()), "横坐标")
        self.hover_data = {"label": label, "x": float(x), "y": float(y),
                           "xlabel": xlabel, "ylabel": ax.get_ylabel()}
        QToolTip.showText(QCursor.pos(), f"{label}\n{xlabel}：{x:.7g}\n"
                          f"{ax.get_ylabel() or '纵坐标'}：{y:.7g}", self)

    def _end_inspection(self):
        if self.hover_data is not None:
            self.hide_data()
        editor = getattr(self, "axis_editor", None)
        if editor is not None:
            editor.close()

    def clear_data(self):
        """清除画布及旧坐标引用，关闭已失去对应数据的设置窗口。"""
        self._end_inspection()
        self._element_marks.clear()
        self._selected_element = -1
        self._cursor = self._background = self._section = self._frame_ref = self._scan_marker = None
        self._layout_key = self._surface_artist = None
        if self._comparison_text and self.isVisible() and self.figure.get_layout_engine() is not None:
            self.figure.get_layout_engine().set(rect=(0,0,1,1-28/max(100,self.height())))
        self._comparison_text = None
        self.curves.clear()
        self.position_tools()
        self._energy_curves.clear()
        self._energy_bounds.clear()
        self._aperture_artists = None
        self._line_title = None
        self.figure.clear()
        self.ax = None
        self.draw_idle()

    def _frame(self, r, kind):
        """只复用同一结果的静态图元，避免隐藏图表延长旧磁盘结果的寿命。"""
        if self._frame_ref is not None and self._frame_ref() is r and self._frame_kind == kind:
            self._end_inspection()
            return self.ax, True
        ax = self.reset()
        self._frame_ref = weakref.ref(r)
        self._frame_kind = kind
        return ax, False

    def reset(self):
        self.clear_data()
        self.ax = self.figure.add_subplot(111, projection="3d" if self.surface else None)
        self.ax.set_facecolor("#f7fafc" if not self.surface else BACKGROUND)
        self.ax.tick_params(colors=TEXT, labelsize=8, length=3, width=.7, color=BORDER)
        self.ax.set_axisbelow(True)
        for name, spine in self.ax.spines.items():
            spine.set_color(BORDER)
            if name in ("top", "right"):
                spine.set_visible(False)
        self.ax.xaxis.label.set_color(TEXT)
        self.ax.yaxis.label.set_color(TEXT)
        self.ax.title.set_color(TEXT)
        self.ax.title.set_weight("semibold")
        self.ax.title.set_fontsize(9)
        if self.surface:
            for axis in (self.ax.xaxis, self.ax.yaxis, self.ax.zaxis):
                axis.set_pane_color((1, 1, 1, 1))
                axis.line.set_color(BORDER)
                axis.label.set_color(TEXT)
            self.ax.tick_params(axis="z", colors=TEXT)
        return self.ax

    def beam(self, r, index):
        ax, reused = self._frame(r, "beam")
        if reused:
            self._move_cursor(r.z[index] * 1e3)
            return
        ax.plot(r.z * 1e3, r.gaussian_w * 1e6, color=BLUE, lw=1.7, label="理想高斯参考 w")
        ax.plot(r.z * 1e3, r.r86 * 1e6, color=ORANGE, lw=1.5, label="衍射 r86")
        choices = [Curve("ideal",ax.lines[0]),Curve("r86",ax.lines[1])]
        for axis, color, style in (("x", "#047857", "--"), ("y", "#7c3aed", "-.")):
            values = r.beam_axes.get(axis)
            if values:
                ax.plot(r.z * 1e3, values["diameter_m"] * .5e6, color=color, ls=style,
                        lw=1.4, label=f"{axis} · D4σ/2")
                choices.append(Curve("d4-"+axis,ax.lines[-1]))

        for axis, color in (("x", "#047857"), ("y", "#7c3aed")):
            manual = r.reference.get("manual_m2_axes", {}).get(axis)
            if manual:
                ax.plot(r.z * 1e3, np.asarray(manual["diameter_m"]) * .5e6, color=color, ls=":",
                        lw=1.7, label=f"{axis} · 手动 M² 参考")
                choices.append(Curve("manual-"+axis,ax.lines[-1]))
        handles = list(ax.lines)
        self._cursor = ax.axvline(r.z[index] * 1e3, color=TEXT, ls="--", lw=1.2, animated=True)
        choices.append(Curve("cursor",self._cursor,"当前观察面"))
        marks = [ax.axvline(e.z*1e3,color="#94a3b8",alpha=.5,lw=.7) for e in r.project.ordered()]
        if marks:
            choices.append(Curve("elements",marks[0],"元件位置",tuple(marks[1:])))
        ax.set(xlabel="传播位置 z / mm", ylabel="半径 / μm")
        ax.grid(alpha=.45, color=BORDER)
        style = dict(facecolor=BACKGROUND,edgecolor=BORDER,labelcolor=TEXT,fontsize=8,ncols=2)
        self.curves.bind("beam",choices,legend=(ax,handles,style))
        self.draw_idle()

    def spot(self, r, index, log=False, smooth=True, scale=None):
        ax, reused = self._frame(r, ("spot", log, scale is not None))
        limit, peak = plane_scale(r, index, scale)
        image = r.intensity[index] / peak
        if log:
            np.maximum(image, 1e-6, out=image)
            np.log10(image, out=image)
            image *= 10
        dx = r.project.window / r.project.grid
        interpolation = "bilinear" if smooth else "nearest"
        if not reused:
            extent = [(r.x[0] - dx / 2) * 1e3, (r.x[-1] + dx / 2) * 1e3] * 2
            plot = ax.imshow(image, origin="lower", extent=extent, cmap=INTENSITY_CMAP,
                             vmin=-50 if log else 0, vmax=0 if log else 1,
                             interpolation=interpolation, interpolation_stage="data", aspect="equal")
            ax.add_patch(Circle((0, 0), 0, fill=False, edgecolor=TEXT, lw=.95, ls=(0, (4, 3)), alpha=.8))
            ax.text(.5, .015, "", transform=ax.transAxes, fontsize=7, va="bottom", ha="center",
                    bbox={"facecolor": "white", "alpha": .9, "edgecolor": "none", "pad": 2})
            ax.set(xlabel="x / mm", ylabel="y / mm")
            cb = self.figure.colorbar(plot, ax=ax, shrink=.8, pad=.035, aspect=26)
            cb.outline.set_edgecolor(BORDER)
            cb.ax.tick_params(colors=TEXT, labelsize=7, length=2)
            label = "相对强度 / dB" if log else "I / Imax"
            if scale is not None:
                label = "相对全程峰值 / dB" if log else "I / 全程峰值"
            cb.set_label(label, fontsize=8, color=TEXT)
        else:
            ax.images[0].set_data(image)
            ax.images[0].set_interpolation(interpolation)
        ax.patches[0].set_radius(r.r86[index] * 1e3)
        self._axis_defaults[ax] = {"x": (-limit, limit), "y": (-limit, limit)}
        ax.set_title(f"{input_mode_label(r.project)}\nz {r.z[index]*1e3:.4f} mm · 虚线 r86 {r.r86[index]*1e6:.2f} μm",
                     fontsize=8.5)
        diameter_pixels = 2 * r.r86[index] / dx
        quality = "仅显示平滑" if smooth else "原始像素"
        quality += " · 建议加密网格" if diameter_pixels < 8 else ""
        ax.texts[0].set_text(f"Δx {dx*1e6:.3f} μm  ·  离散 2r86 ≈ {diameter_pixels:.1f} 像素\n{quality}")
        ax.texts[0].set_color(ORANGE if diameter_pixels < 8 else TEXT)
        self.draw_idle()

    def profile(self, r, index, scale=None):
        ax, reused = self._frame(r, ("profile", scale is not None))
        limit, horizontal, vertical = profile_lines(r, index, scale)
        if not reused:
            ax.plot(r.x * 1e3, horizontal, color=BLUE, lw=1.9, label="x 剖面")
            ax.plot(r.x * 1e3, vertical, color=ORANGE, lw=1.6, ls="--", label="y 剖面")
            ax.set(xlabel="横向位置 / mm", ylabel="峰值归一化强度" if scale is None else "I / 全程峰值")
            ax.grid(alpha=.5, color=BORDER)
            style = dict(facecolor=BACKGROUND,edgecolor=BORDER,labelcolor=TEXT,fontsize=8,loc="upper right")
            self.curves.bind("profile",[Curve("x",ax.lines[0]),Curve("y",ax.lines[1])],
                             legend=(ax,list(ax.lines),style))
        else:
            ax.lines[0].set_ydata(horizontal)
            ax.lines[1].set_ydata(vertical)
        self._axis_defaults[ax] = {"x": (-limit, limit), "y": (-.03, 1.06)}
        warning = " · 中心有暗纹" if min(horizontal.max(), vertical.max()) <= 1e-12 else ""
        self._line_title = (f"z = {r.z[index]*1e3:.2f} mm",f"中心剖面{warning}")
        self._fit_line_title()
        self.draw_idle()

    def intensity_surface(self, r, index, scale=None, angles=None, fast=False):
        ax, reused = self._frame(r, "surface")
        if reused:
            self._surface_artist.remove()
        else:
            ax.set(xlabel="x / mm", ylabel="y / mm")
            ax.view_init(28, -55)
        if angles is not None:
            ax.view_init(*angles)
        self._draw_surface(r, index, scale, fast)
        self.draw_idle()

    def _draw_surface(self, r, index, scale, fast):
        ax = self.ax
        limit, peak = plane_scale(r, index, scale, factor=2.)
        xx, yy, heights = surface_grid(r.x*1e3, r.intensity[index], limit, peak,
                                       23 if fast else 41, self.axis_limits.get(0))
        self._surface_artist = ax.plot_surface(
            xx, yy, heights, cmap=INTENSITY_CMAP, vmin=0, vmax=1,
            linewidth=0, antialiased=True, rstride=1, cstride=1)
        ax.set_zlabel("I / 全程峰值" if scale is not None else "I / Imax")
        self._surface_params = (index, scale, fast)
        self._surface_title = f"z = {r.z[index]*1e3:.2f} mm · 强度曲面"
        ax.set_title(self._surface_title)
        self._axis_defaults[ax] = {"x": (-limit, limit), "y": (-limit, limit), "z": (0., 1.)}

    def aperture(self, diameters, fraction, marks):
        """以直径为横轴，用阶梯线展示圆孔内累计功率。按当前基准绘制整条曲线。"""
        ax = self.reset()
        line, = ax.plot([],[],drawstyle="steps-post",color=BLUE,lw=1.9,label="圆内功率")
        self._energy_line(line,diameters,fraction,1e3)
        ax.set(xlabel="同轴圆孔直径 / mm",ylabel="占入口功率 / %" if marks[4] else "占本面功率 / %")
        ax.grid(alpha=.45,color=BORDER)
        target = ax.axhline(0,color=ORANGE,ls="--",lw=1.3,label="目标比例")
        minimum = ax.axvline(0,color=ORANGE,ls=":",lw=1.25,label="达标直径")
        position = ax.axvline(0,color="#087f81",lw=1.35)
        sample = ax.scatter([],[],s=58,color="#087f81",edgecolors="white",linewidths=1.25,
                            zorder=5,label="试算位置")
        window = marks[5]
        ax.axvspan(window,max(window,diameters[-1]*1e3),color="#9cabb9",alpha=.22)
        self._aperture_artists = target,minimum,position,sample
        style = dict(loc="lower center",bbox_to_anchor=(.5,1.01),ncol=4,borderaxespad=.15,fontsize=8,
                     handlelength=1.7,columnspacing=.95,handletextpad=.4,frameon=False,labelcolor=TEXT)
        self.curves.bind("aperture",[Curve("power",line),Curve("sample",position,"试算位置",(sample,)),
                                     Curve("target",target),Curve("minimum",minimum,available=bool(np.isfinite(marks[3])))],
                         legend=(ax,[line,sample,target,minimum],style))
        self.mark_aperture(marks)

    def mark_aperture(self, marks):
        """只移动标记，不为试算框的每次编辑重新分组或创建图元。"""
        diameter,percent,goal,recommended,_,window,reference,ceiling = marks
        target,minimum,position,sample = self._aperture_artists
        target.set_ydata((goal,goal))
        position.set_xdata((diameter,diameter))
        available = bool(np.isfinite(recommended))
        self.curves.available("minimum",available)
        if available:
            minimum.set_xdata((recommended,recommended))
        sample.set_offsets([[diameter,percent]])
        upper = max(diameter*1.08,min(window,reference*1.35),0 if np.isnan(recommended) else recommended*1.12)
        top = 1.04*max(ceiling,goal)
        self._axis_defaults[self.ax] = {"x":(0,upper),"y":(-.01*top,top)}
        self.draw_idle()

    def coupling_map(self, shifts, percent, best_rc, selected_rc):
        """接收中心在二维平面平移时的总效率，图像坐标按采样中心对齐。"""
        from matplotlib import colormaps
        self.clear_data()
        ax = self.ax = self.figure.add_subplot(111)
        half = (shifts[1]-shifts[0])/2
        bounds = (shifts[0]-half,shifts[-1]+half)
        cmap = colormaps["viridis"].with_extremes(bad="#d3dfea")
        peak = max(1e-10,float(np.nanmax(percent)))
        image = ax.imshow(percent,origin="lower",extent=bounds*2,cmap=cmap,vmin=0,vmax=peak,
                          interpolation="nearest",aspect="equal")
        image.set_gid("coupling_map")
        ax.set(xlabel="相对 x 位移 / μm",ylabel="相对 y 位移 / μm")
        ax.tick_params(labelsize=8,colors=TEXT)
        for spine in ax.spines.values():
            spine.set_color(BORDER)
        cb = self.figure.colorbar(image, ax=ax, pad=.035, aspect=20,panchor=(.5,.5))
        cb.set_label("总效率 / %",fontsize=9,color=TEXT)
        cb.ax.tick_params(labelsize=8,colors=TEXT)
        cb.outline.set_visible(False)
        ax.scatter([0],[0],s=60,marker="o",facecolors="none",edgecolors="white",
                   linewidths=1.65,label="当前中心",zorder=4,clip_on=False)
        for rc, label, marker, color in ((best_rc,"最高采样点","*","#ffb739"),
                                          (selected_rc,"选点","D","#ff7564")):
            row,col = rc
            if row >= 0:
                ax.scatter(shifts[col],shifts[row],s=105 if marker=="*" else 48,marker=marker,
                           color=color,edgecolors="#213951",linewidths=.85,label=label,zorder=3,clip_on=False)
        # 白色中心标记的图例放在深色底上，避免白底导出时不可辨认。
        legend = ax.legend(loc="lower center",bbox_to_anchor=(.5,1.02),ncol=3,borderaxespad=0,
                           fontsize=8,frameon=True,facecolor="#17354b",labelcolor="white",edgecolor="none",
                           borderpad=.45,columnspacing=.9,handletextpad=.25,framealpha=1.)
        legend.set_in_layout(True)
        self.draw_idle()

    def coupling(self, shifts, x_total, y_total):
        """两个独立方向的接收位移对照，以入射功率为共同分母。"""
        from .coupling import LOSS_1DB
        self.clear_data()
        ax = self.ax = self.figure.add_subplot(111)
        peak = max(float(np.nanmax(x_total)), float(np.nanmax(y_total)))
        center = x_total[len(shifts)//2]
        ax.set(xlabel="相对当前接收中心的位移 / μm", ylabel="总效率 / %",
               ylim=(0, min(100.,max(1e-9,peak*1.07))), xlim=(shifts[0],shifts[-1]))
        center_line = ax.axvline(0, lw=.9, color="#8397ab")
        ax.plot(shifts,x_total,color=BLUE,lw=2,label="沿 x 移动")
        ax.plot(shifts,y_total,color=ORANGE,lw=1.6,ls="--",label="沿 y 移动")
        choices = [Curve("x",ax.lines[1]),Curve("y",ax.lines[2])]
        if center >= 1e-10:
            ax.axhline(center*LOSS_1DB,color="#008478",ls=":",lw=1.25,label="当前值 −1 dB")
            choices.append(Curve("loss",ax.lines[-1]))
        handles = [item.artist for item in choices]
        dot, = ax.plot(0,center,"o",color="#008478",mec="white",ms=7,clip_on=False)
        choices.append(Curve("center",center_line,"当前接收中心",(dot,)))
        ax.grid(color=BORDER,lw=.7,alpha=.6)
        ax.set_axisbelow(True)
        ax.tick_params(labelsize=8, colors=TEXT)
        for name, spine in ax.spines.items():
            spine.set_color(BORDER)
            spine.set_visible(name in ("bottom","left"))
        style = dict(loc="lower center",bbox_to_anchor=(.5,1),borderaxespad=.05,ncol=3,fontsize=8,frameon=False)
        self.curves.bind("coupling",choices,legend=(ax,handles,style))
        self.draw_idle()

    def radial(self, x_mm, calculated, reference, delta_percent, wide=None, wide_delta=None):
        """参考峰值统一标尺，差值另画在共享横轴上。"""
        from matplotlib.ticker import FormatStrFormatter, MaxNLocator
        self.clear_data()
        grid = self.figure.add_gridspec(2, 1, height_ratios=(2, 1))
        ax = self.ax = self.figure.add_subplot(grid[0])
        residual = self.figure.add_subplot(grid[1], sharex=ax)
        ax.plot(x_mm, reference, color=BLUE, linewidth=1.8, label="独立参考")
        ax.plot(x_mm, calculated, color=ORANGE, marker="o", ms=3.8, mfc="none",
                markevery=max(1, len(x_mm)//70), ls="--", lw=1., label="二维 FFT")
        if wide is not None:
            ax.plot(x_mm, wide, color="#007c80", lw=1.3, ls=":", label="扩窗 FFT")
        ax.set(xlim=(0, x_mm[-1]), ylabel="I / 参考峰值")
        ax.yaxis.label.set_fontsize(8)
        ax.set_ylim(bottom=0)
        ax.tick_params(labelbottom=False)
        choices = [Curve("reference",ax.lines[0]),Curve("fft",ax.lines[1])]
        if wide is not None:
            choices.append(Curve("wide",ax.lines[2]))
        style = dict(loc="lower center",bbox_to_anchor=(.5,1.01),ncols=3,fontsize=8,
                     frameon=False,borderaxespad=0.,borderpad=.2)
        residual.plot(x_mm, delta_percent, color=ORANGE, label="计算减参考", lw=1.4)
        residual.fill_between(x_mm, 0, delta_percent, color="#ed8c50", alpha=.17)
        if wide_delta is not None:
            residual.plot(x_mm, wide_delta, color="#007c80", lw=1.4, label="扩窗减参考")
        zero = residual.axhline(0, color="#8195ab", lw=.85, zorder=0)
        peak = int(np.argmax(np.abs(delta_percent)))
        residual.plot(x_mm[peak], delta_percent[peak], "o", color=ORANGE, ms=5,
                      mec="white", label="最大绝对差", clip_on=False)
        choices.append(Curve("delta",residual.lines[0],linked=(residual.collections[0],residual.lines[-1])))
        if wide_delta is not None:
            choices.append(Curve("wide-delta",residual.lines[1]))
        choices.append(Curve("zero",zero,"差值零线"))
        self.curves.bind("radial",choices,legend=(ax,list(ax.lines),style))
        bound = max(1e-10, abs(delta_percent[peak])*1.24)
        if wide_delta is not None:
            bound = max(bound, 1.24*np.max(np.abs(wide_delta)))
        residual.set(xlabel="正 x 半轴 / mm", ylabel="差 / %", ylim=(-bound, bound))
        residual.yaxis.label.set_fontsize(8)
        for panel, ticks in ((ax, 4), (residual, 3)):
            panel.yaxis.set_major_locator(MaxNLocator(nbins=ticks, min_n_ticks=2))
            panel.yaxis.set_major_formatter(FormatStrFormatter("%.3g"))
            panel.grid(color=BORDER, lw=.7, alpha=.6)
            panel.set_axisbelow(True)
            panel.tick_params(labelsize=8, colors=TEXT)
            for name, spine in panel.spines.items():
                spine.set_color(BORDER)
                spine.set_visible(name in ("bottom", "left"))
        self.draw_idle()

    def scanning(self, rows, kind):
        """焦面、指定面与透过率共用横轴，失败点中断曲线。"""
        ax = self.reset()
        values = np.array([r["value_m"] for r in rows]) * 1e3
        sizes = np.array([r["min_r86_m"] for r in rows]) * 1e6
        ax.plot(values, sizes, "o-", color=ORANGE, ms=4, label="焦面最小 r86")
        probe = rows[0].get("probe_z_m")
        if probe is not None:
            radii = np.asarray([r.get("probe_r86_m") for r in rows], dtype=float)
            ax.plot(values, radii*1e6, "s-", color="#087a74", ms=4, lw=1.5,
                    label=f"指定面 {probe*1e3:.6g} mm")
        ax.set(xlabel=PARAMETERS[kind] + " / mm", ylabel="r86 / μm" if probe is not None else "最小 r86 / μm")
        ax.grid(alpha=.45, color=BORDER)
        ax2 = ax.twinx()
        ax2.plot(values, [r["transmission"] * 100 for r in rows], color=BLUE, ls="--", label="透过率")
        ax2.set_ylabel("透过率 / %", color=BLUE)
        ax2.set_ylim(0, 105)
        ax2.tick_params(colors=BLUE, labelsize=8)
        failed = np.array([r["status"] == "error" for r in rows])
        if failed.any():
            margin = .05 * (values.max() - values.min())
            ax.set_xlim(values.min() - margin, values.max() + margin)
            ax.scatter(values[failed], np.full(failed.sum(), .05), transform=ax.get_xaxis_transform(),
                       marker="x", color="#b91c1c", label="失败点")
            if failed.all():
                ax.text(.5, .5, "全部扫描点失败，请查看扫描数据。", ha="center", va="center",
                        transform=ax.transAxes)
        handles = ax.get_legend_handles_labels()[0] + [ax2.lines[0]]
        choices = [Curve("focus",ax.lines[0])]
        if probe is not None:
            choices.append(Curve("probe",ax.lines[1]))
        self._scan_marker = ax.axvline(values[0], color="#304e69", ls=":", lw=1.3, visible=False)
        choices.extend((Curve("transmission",ax2.lines[0]),
                        Curve("selection",self._scan_marker,"当前选点",available=False)))
        self.curves.bind("scan",choices,legend=(ax,handles,dict(loc="best",fontsize=8,framealpha=.94)))
        self.mark_scan_point(next((i for i, row in enumerate(rows) if row.get("selected")), None))

    def mark_scan_point(self, index):
        if self._scan_marker is not None:
            values = self.ax.lines[0].get_xdata()
            valid = index is not None and 0 <= index < len(values)
            self.curves.available("selection",valid)
            if valid:
                self._scan_marker.set_xdata([values[index]]*2)
            self.draw_idle()

    def _energy_line(self, line, radii, fraction, scale):
        curve = EnergyCurve(radii,fraction,scale)
        self._energy_bounds.pop(line,None)
        if self.full_energy_curves or len(radii) <= 4*EnergyCurve.BINS:
            self._energy_curves.pop(line,None)
            line.set_data(curve.x,curve.y)
        else:
            # 在 draw_idle 恢复手动范围后才选取绘制点，避免重复构造完整折线路径。
            self._energy_curves[line] = curve

    def energy(self, r, index, *, curve=None):
        """显示包围能量分布，用于比较光阑引起的主斑与外侧能量变化。"""
        ax, reused = self._frame(r, "energy")
        radii, fraction = curve if curve is not None else grid_radial_energy(r.intensity[index], r.x)
        marker = r.r86[index] * 1e6
        if not reused:
            ax.plot([], [], color=BLUE, lw=1.9, label="包围能量")
            ax.axhline(86, color=ORANGE, ls="--", lw=.9)
            ax.axvline(marker, color=ORANGE, ls="--", lw=.9)
            self.curves.bind("energy",[Curve("energy",ax.lines[0]),Curve("threshold",ax.lines[1],"86% 能量线"),
                                       Curve("radius",ax.lines[2],"r86 半径线")])
            ax.set(xlabel="距光轴半径 / μm", ylabel="包围能量 / %")
            ax.grid(alpha=.45, color=BORDER)
        else:
            ax.lines[2].set_xdata([marker, marker])
        self._energy_line(ax.lines[0],radii,fraction,1e6)
        radius_limit = _energy_radius_limit(r, index, radii)
        self._axis_defaults[ax] = {"x": (0, radius_limit * 1e6), "y": (0, 101)}
        self._line_title = (f"z = {r.z[index]*1e3:.2f} mm",f"r86 = {marker:.2f} μm")
        self._fit_line_title()
        self.draw_idle()

    def compare(self, a, i, b, j, mode, view=0, *, curves=None):
        """采用相同入射功率标尺，并保留各方案独立的包围能量百分比。"""
        self.clear_data()
        pairs = ((a, i, "A", BLUE), (b, j, "B", ORANGE))
        limit = max(min(max(r.r86[k] * 3, .15e-3), r.project.window / 2)
                    for r, k, _, _ in pairs) * 1e3
        if view == 0:
            images = [r.intensity[k] / r.provenance["input_power_integral"] / 1e6
                      for r, k, _, _ in pairs]
            peak = max(float(image.max()) for image in images)
            axes = self.figure.subplots(1, 2, sharex=True, sharey=True)
            for (r, k, name, _), image, ax in zip(pairs, images, axes):
                dx = r.project.window / r.project.grid
                extent = [(r.x[0] - dx / 2) * 1e3, (r.x[-1] + dx / 2) * 1e3] * 2
                plot = ax.imshow(image, origin="lower", extent=extent, cmap=INTENSITY_CMAP,
                                 vmin=0, vmax=peak, interpolation="nearest")
                title = f"{name} · z={r.z[k]*1e3:.3f} mm · 透过率 {r.transmission[k]:.1%}"
                lenses = [e for e in r.project.ordered() if e.kind == "lens"]
                if len(lenses) == 1:
                    lens = lenses[0]
                    diameter = element_caption(lens).rsplit("  ", 1)[1]
                    title += f"\nf={lens.value*1e3:g} mm · {diameter}"
                ax.set(xlim=(-limit, limit), ylim=(-limit, limit), xlabel="x / mm", ylabel="y / mm")
                ax.set_title(title, fontsize=9)
            self.figure.colorbar(plot, ax=axes, label=r"单位入射功率的强度 / $\mathrm{mm}^{-2}$")
        else:
            ax = self.figure.subplots()
            radius_limit = 0.0
            for number,(r, k, name, color) in enumerate(pairs):
                style = {"color":color,"ls":"--" if number else "-","lw":1.7}
                if view == 1:
                    ax.plot(r.x * 1e3, comparison_line(r,k), **style, label=name)
                else:
                    radii, fraction = curves[number] if curves is not None else grid_radial_energy(r.intensity[k], r.x)
                    line, = ax.plot([], [], **style, label=f"{name} · r86 {r.r86[k]*1e6:.1f} μm")
                    self._energy_line(line,radii,fraction,1e3)
                    radius_limit = max(radius_limit, _energy_radius_limit(r, k, radii))
            if view == 1:
                ax.set(xlim=(-limit, limit), xlabel="x / mm", ylabel=r"中心剖面 / $\mathrm{mm}^{-2}$")
            else:
                ax.set(xlim=(0, radius_limit * 1e3), ylim=(0, 101), xlabel="距光轴半径 / mm", ylabel="各自观察面的包围能量 / %")
            ax.grid(alpha=.35)
            scope = "compareProfile" if view==1 else "compareEnergy"
            self.curves.bind(scope,[Curve("a",ax.lines[0]),Curve("b",ax.lines[1])],
                             legend=(ax,list(ax.lines),{}))
        self._comparison_text = comparison_title(a,i,b,j,mode)
        self.figure.suptitle(self._comparison_text,fontsize=9.5)
        self.draw_idle()

    def longitudinal(self, r, axis="x", data=None):
        """保留非均匀 z 坐标，以全图统一的强度标尺显示剖面或积分投影。"""
        db, dark = longitudinal_data(r, axis) if data is None else data
        transverse = "y" if axis == "y" else "x"
        name = {"x": "x–z 中心剖面", "y": "y–z 中心剖面", "integral": "x–z 投影 · 沿 y 积分"}[axis]
        ax = self.reset()
        z, x = r.z * 1e3, r.x * 1e3
        self._section = z, x, db, transverse
        plot = ax.pcolormesh(z, x, db.T, shading="nearest", rasterized=True,
                             cmap=INTENSITY_CMAP, vmin=-50, vmax=0)
        focus = z[r.focus_index]
        ax.axvline(focus, color=TEXT, ls=(0, (4, 3)), lw=1)
        ax.set(xlabel="传播位置 z / mm", ylabel=f"横向位置 {transverse} / mm",
               xlim=(z[0], z[-1]), title=f"{name} · 全图峰值归一化  |  焦面 {focus:.3f} mm" +
               ("\n中心线接近暗纹，建议查看积分投影" if dark else ""))
        if dark:
            ax.title.set_color(ORANGE)
        cb = self.figure.colorbar(plot, ax=ax, label="相对强度 / dB", pad=.025, aspect=25)
        cb.outline.set_edgecolor(BORDER)
        cb.ax.tick_params(colors=TEXT, labelsize=7)
        self.draw_idle()

    def element_at(self, event):
        """只让可见标注和元件竖线响应点选，画布其他位置继续定位观察面。"""
        if getattr(event, "x", None) is None or getattr(event, "y", None) is None:
            return None
        for part in (1, 0):
            for i, mark in enumerate(self._element_marks):
                artist = mark[part]
                if artist.get_visible() and artist.contains(event)[0]:
                    return i
        return None

    def select_element(self, index):
        if not self._element_marks or self._selected_element == index:
            return
        self._selected_element = index
        for i, (line, label, color) in enumerate(self._element_marks):
            selected = i == index
            line.set_color("#007583" if selected else color)
            line.set_linewidth(1.8 if selected else 1.)
            label.set_color("#006775" if selected else TEXT)
            label.set_fontweight("bold" if selected else "normal")
            label.set_zorder(6 if selected else 4)
        self._background = None
        self.draw_idle()

    def schematic(self, r, index):
        """轻量二维光路示意，不使用 VTK；轮廓为 r86，不能替代真实光斑。"""
        ax, reused = self._frame(r, "schematic")
        if reused:
            self._move_cursor(r.z[index] * 1e3)
            return
        z, radius = r.z * 1e3, r.r86 * 1e3
        fill = ax.fill_between(z, -radius, radius, color=BLUE, alpha=.15)
        ax.plot(z, radius, color=BLUE, label="r86 上边界")
        ax.plot(z, -radius, color=BLUE, label="r86 下边界")
        ax.axhline(0, color="#94a3b8", lw=.7)
        marks = []
        # 错开相邻镜片的读数。同位置元件按传播顺序排列，可从列表逐片确认。
        lanes = []
        for e in r.project.ordered():
            fraction = e.z / r.project.length
            lane = next((i for i, end in enumerate(lanes) if fraction-end >= .34), len(lanes))
            if lane == len(lanes):
                lanes.append(fraction)
            else:
                lanes[lane] = fraction
            color = ORANGE if e.kind == "aperture" else "#64748b"
            line = ax.axvline(e.z*1e3, color=color, ls="--", lw=1)
            align = "left" if fraction < .18 else "right" if fraction > .82 else "center"
            name, size = element_caption(e).rsplit("  ", 1)
            label = ax.text(e.z*1e3, .97 - .17*(lane % 5), f"{name}\n{size}",
                            transform=ax.get_xaxis_transform(), ha=align, va="top", fontsize=8,
                            bbox=dict(facecolor="white", alpha=.90, edgecolor="none", pad=2),
                            color=TEXT, parse_math=False, clip_on=True)
            self._element_marks.append((line, label, color))
            marks.extend((line, label))
        self._cursor = ax.axvline(z[index], color=ORANGE, lw=1.8, label="观察面", animated=True)
        choices = [Curve("upper",ax.lines[0]),Curve("lower",ax.lines[1]),Curve("fill",fill,"包络填色"),
                   Curve("axis",ax.lines[2],"光轴"),Curve("cursor",self._cursor)]
        if marks:
            choices.append(Curve("elements",marks[0],"元件位置和标注",tuple(marks[1:])))
        self.curves.bind("schematic",choices)
        ax.set(xlabel="传播位置 z / mm", ylabel="距光轴 / mm", title="二维光路 · r86 包络")
        ax.grid(alpha=.45, color=BORDER)
        self.draw_idle()

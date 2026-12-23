"""三维场景：显示纵轴对应物理 z，横向坐标按视觉倍率放大。"""
import numpy as np
from pathlib import Path
import os
import sys
from matplotlib.colors import LinearSegmentedColormap
from scipy.ndimage import map_coordinates
import pyvista as pv
from pyvistaqt import QtInteractor
from PySide6.QtCore import Qt, Signal
from vtkmodules.vtkRenderingCore import vtkCellPicker
from .theme import TEXT, INTENSITY_CMAP
from .rendering import common_scale, plane_scale, screen_samples
from .scene_environment import BenchEnvironment
from .model import element_caption, input_mode_label


_SURFACE_CMAP = LinearSegmentedColormap.from_list("mode_isosurfaces", ["#44cbd9", "#136bb5"])


def _geometry_signature(project):
    """只把真正会改变静态镜架、镜片和标注的参数作为重建条件。"""
    return project.length, tuple(
        (e.kind, e.z, e.value > 0 if e.kind == "lens" else e.value, e.clear_diameter, e.label)
        for e in project.ordered()
    )


def _lens_glass(z, radius, positive):
    """薄透镜仅在轴向作厚度示意，横向保留指定通光半径。"""
    r = np.linspace(0., 1., 18)
    half = min(3.6, radius * .25) * (.18 + .82 * ((1 - r**2) if positive else r**2))
    axial = np.r_[-half, half[::-1]][:, None]
    radial = np.r_[r, r[::-1]][:, None] * radius
    theta = np.linspace(0, 2 * np.pi, 81)[None, :]
    longitudinal = np.broadcast_to(z + axial, (axial.size, theta.size))
    return pv.StructuredGrid(longitudinal, radial * np.cos(theta), radial * np.sin(theta))


def _element_radius(element, scale):
    """返回镜框或挡板的外半径，未限定口径时镜片半径为示意值。"""
    if element.kind == "aperture":
        return max(element.value * 500 * scale + 5, 24.)
    return (element.clear_diameter * 500 * scale if element.clear_diameter else 16.) + 2.5


class _ObservationLabel(pv.Text):
    """固定字号的观察面读数，避免切面时重复求解四角注记的自适应字号。"""

    def GetText(self, position=0):
        """保留按左下角位置读取标注的场景接口。"""
        return self.input if position in (0, "lower_left") else ""


class OpticalScene(QtInteractor):
    element_picked = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent, auto_update=False)
        self.set_background("#e8edf2", top="#fbfdff")
        # Windows 上 Qt 已持有图形上下文。直接配置当前渲染器，避免 PyVista 为
        # 探测 EGL 另建并销毁原生窗口，后者曾在初始化阶段触发 0xC0000008。
        if sys.platform == "win32" and self.render_window.IsA("vtkGenericOpenGLRenderWindow"):
            self.render_window.SetMultiSamples(0)
            for renderer in self.renderers:
                renderer.SetUseFXAA(True)
        else:
            self.enable_anti_aliasing("fxaa")
        self._front = None
        self.environment = "lab"
        self.environment_actors = ()
        self._forecolor = TEXT
        self.scale_transverse = 25
        self.result = None
        self.screen_actor = None
        self.input_actor = None
        self.mode_label = None
        self.screen_options = self.screen_scale = None
        self._screen_cache = {}
        self._press_position = None
        self.selected_element = -1
        self._labels = []
        self._label_boxes = {}
        self.renderer.AddObserver("StartEvent", self._place_labels)
        font = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/msyh.ttc"
        self.text_font = {"font_file": str(font)} if font.is_file() else {}

    def set_result(self, result, *, scale=None, index=None, options=None):
        previous = self.suppress_rendering
        self.suppress_rendering = True
        try:
            self._screen_cache.clear()
            facing = self.facing_observer
            self._leave_observer()
            auto_frame = self._in_overview()
            self._set_result(result)
            self.update_mode_volume()
            log, smooth = options or self.screen_options or (False, True)
            # 依赖加载时仍可浏览二维结果，创建场景时使用最新观察面。
            selected = result.focus_index if index is None else min(max(index,0),len(result.z)-1)
            self.set_plane(selected, log, smooth, scale=scale)
            if auto_frame and self._in_overview():
                self._fit_overview()
            self.reset_camera_clipping_range()
            if facing:
                self._enter_observer()
        finally:
            self.suppress_rendering = previous
        self.render()

    def _set_result(self, result):
        p = result.project
        preserve_camera = self.result is not None and self.result.project.length == p.length
        self.result = result
        self.plane_index = None
        z = result.z * 1e3
        angle = np.linspace(0, 2 * np.pi, 48)
        radii = result.r86 * 1e3 * self.scale_transverse
        zz = np.broadcast_to(z[:, None], (len(z), len(angle)))
        mesh = pv.StructuredGrid(zz, radii[:, None] * np.cos(angle), radii[:, None] * np.sin(angle))
        mesh["energy"] = np.broadcast_to(result.transmission[:, None], zz.shape).ravel(order="F")
        # 取整段光路的最大屏框。即使逐面切换不同视野，导轨也保持静止。
        self.screen_radius = max(common_scale(result)[0]*self.scale_transverse,float(np.max(radii)))
        signature = _geometry_signature(p)
        if getattr(self, "geometry_signature", None) == signature:
            # 细化焦区后观察面数可增减，连同网格维度一起更新。
            self.envelope_meshes[0][0].copy_from(mesh, deep=False)
            self._place_bench(float(z[result.focus_index]))
            return

        camera = self.camera_position if preserve_camera else None
        scale = self.camera.parallel_scale if preserve_camera else None
        self.clear()
        self.screen_actor = self.input_actor = self.mode_label = self._mode_actor = None
        self.envelope_meshes = [(mesh, 1.0)]
        self.add_mesh(mesh, color="#0891b2", opacity=.105, lighting=False,
                      show_edges=False, name="energy_envelope")
        elements = p.ordered()
        self.rack_radius = max((_element_radius(e, self.scale_transverse) for e in elements), default=18.)
        self._stand_actors, self._posts, self._labels = [], [], []
        self._mounts, self._pick_targets = [], {}
        self._label_boxes.clear()
        if self.selected_element >= len(elements):
            self.selected_element = -1
        self._lab = BenchEnvironment(self,p.length*1e3)
        self.environment_actors = tuple(self._lab.actors)
        self._add_bench(p.length * 1e3)
        tube = pv.Disc(center=(-8., 0., 0.), inner=.82, outer=1., normal=(1, 0, 0), c_res=64)
        self._source = self.add_mesh(tube.extrude((8., 0., 0.), capping=True),
                                     color="#355467", ambient=.35, specular=.55, name="source")
        self._pick_targets[self._source] = -2
        for number, element in enumerate(elements):
            self._add_element(element, number)

        # 焦面用橙色轨道刻线和上方三角标记，避开仿真光斑中心。
        flag = pv.Triangle(np.array([[-3.3,0.,6.],[3.3,0.,6.],[0.,0.,0.]]))
        mark = pv.Cube(center=(0,-30,.25),x_length=2.2,y_length=17,z_length=.6)
        self.focus_actor = self.add_mesh(flag,color="#ea580c",lighting=False,name="focus")
        self._focus_tick = self.add_mesh(mark,color="#ea580c",lighting=False,name="focus_tick")
        self._focus_label = pv.Text()
        self._focus_label.prop = pv.TextProperty(font_size=13, **self.text_font)
        self.add_actor(self._focus_label, name="focus_label", pickable=False, reset_camera=False, render=False)
        self._place_bench(float(z[result.focus_index]))
        frame = pv.lines_from_points(np.array([[0., -1, -1], [0., 1, -1], [0., 1, 1], [0., -1, 1]]),
                                     close=True)
        self._screen_frame = self.add_mesh(frame, color="#087c91", line_width=1.6,
                                           lighting=False, name="screen_frame")
        self._pick_targets[self._screen_frame] = -3
        self._orientation = self.add_axes(xlabel="z", ylabel="x", zlabel="y", line_width=2, color=TEXT,
                      viewport=(.84, 0., 1., .18), interactive=False)
        legend = self.add_text("r86 横向 ×25   ·   青框 观察屏   ·   橙标 最小光斑面",
                               position=(.018, .975), viewport=True, font_size=7, color=TEXT,
                               name="scale_label", **self.text_font)
        legend.prop.SetVerticalJustificationToTop()
        self._legend = legend
        self._apply_environment()
        self.setToolTip("单击元件或口径标注可选中，拖动可旋转。Ø 表示实际通光直径。"
                        "横向放大 25 倍。青色轮廓表示 r86，内部为逐面峰值归一化强度的 15% 和 50% 抽样等值面。"
                        "入口屏与当前屏采用原始强度。镜片曲率、轴向厚度及未限口径的镜框为示意。"
                        "环境中的台面、孔阵列、照明和阴影只帮助辨认空间位置，不参与光场计算。")
        if camera is None:
            self.reset_view()
        else:
            self.camera_position = camera
            self.camera.parallel_scale = scale
        self.geometry_signature = signature

    def set_environment(self, style):
        """切换台面和照明风格，不重置相机或重建光场。"""
        if style not in ("lab","night","plain"):
            raise ValueError("未知三维环境")
        if style == self.environment:
            return
        self.environment = style
        if self.result is None:
            return
        previous = self.suppress_rendering
        self.suppress_rendering = True
        try:
            self._apply_environment()
        finally:
            self.suppress_rendering = previous
        self.render()

    def _apply_environment(self):
        dark = self.environment=="night"
        self._forecolor = "#e0efff" if dark else TEXT
        self.set_background("#152333" if dark else "#e8edf2",top="#081425" if dark else "#fbfdff")
        self._lab.apply(self.environment,self.base_z)
        if self.facing_observer:
            for actor in self.environment_actors:
                actor.SetVisibility(False)
        for item in (self._legend,self.mode_label):
            if item is not None:
                item.prop.SetColor(pv.Color(self._forecolor).float_rgb)
        self._focus_label.prop.color = "#ffb363" if dark else "#984000"
        self._style_caption(self._focus_label)
        if self.mode_label is not None:
            self._style_caption(self.mode_label)
        if self._orientation is not None:
            for axis in "XYZ":
                caption = getattr(self._orientation,f"Get{axis}AxisCaptionActor2D")()
                caption.GetCaptionTextProperty().SetColor(pv.Color(self._forecolor).float_rgb)
        self._screen_frame.prop.color = "#7ff1f8" if dark else "#087c91"
        self.focus_actor.prop.color = self._focus_tick.prop.color = "#ffad55" if dark else "#ea580c"
        self._highlight_selection()

    def _place_bench(self, focus):
        """小光路也要给方形屏幕留出空间。只移动已有台面和伸缩立柱。"""
        self.base_z = -max(35.,self.rack_radius+12.,self.screen_radius+10.)
        source_radius = max(5., float(self.result.r86[0]) * 1e3 * self.scale_transverse * 1.24)
        self._source.SetScale(1., source_radius, source_radius)
        for actor in self._stand_actors:
            actor.SetPosition(0,0,self.base_z)
        bottom = self.base_z+5.
        for actor,top in self._posts:
            actor.SetScale(1.,1.,top-bottom)
            actor.SetPosition(0,0,(bottom+top)*.5)
        self._focus_tick.SetPosition(focus,0,self.base_z)
        self.focus_actor.SetPosition(focus,0,max(self.rack_radius+6.,self.screen_radius+2.))
        self._focus_label.input = f"最小光斑 {focus:.2f} mm"
        self._lab.apply(self.environment,self.base_z)

    def _stand(self, mesh, **kwargs):
        self._stand_actors.append(self.add_mesh(mesh,**kwargs))

    def _add_bench(self, length):
        """用双导轨、细分刻线和分层台面标示传播方向与元件支撑位置。"""
        base = 0.
        self.remove_all_lights()
        for position, intensity in (((length*.75, -240, 320), .85), ((length*.25, 160, 140), .55)):
            self.add_light(pv.Light(position=position, focal_point=(length*.5, 0, 0),
                                    intensity=intensity, light_type="scene light"))
        for z, width, height, color in ((base-4.5, 76, 3, "#30445a"), (base-1.5, 80, 3, "#a6bdce")):
            self._stand(pv.Cube(center=(length*.5, 0, z), x_length=length*1.05, y_length=width,
                                  z_length=height), color=color, ambient=.36, diffuse=.54)
        for y in (-15, 15):
            self._stand(pv.Cylinder(center=(length*.5, y, base+2), direction=(1, 0, 0),
                                      radius=2, height=length*1.025, resolution=32),
                          color="#476175", specular=.65, specular_power=45, ambient=.24)
        ticks = np.linspace(0., length, 51)
        ends = np.where(np.arange(51) % 5 == 0, -28, -33)
        points = np.column_stack((np.repeat(ticks, 2), np.column_stack((np.full(51, -38.), ends)).ravel(),
                                  np.full(102, base+.06)))
        self._stand(pv.line_segments_from_points(points), color="#526e86", lighting=False, line_width=1)

    def _add_element(self, e, number):
        z = e.z * 1e3
        outer = _element_radius(e, self.scale_transverse)
        lens = e.kind == "lens"
        if lens:
            radius = e.clear_diameter * 500 * self.scale_transverse if e.clear_diameter else 16.
            glass = self.add_mesh(_lens_glass(z, radius, e.value > 0), color="#28bfd5", opacity=.37,
                                  smooth_shading=True, specular=.85, specular_power=40, ambient=.34,
                                  name=f"lens_{number}")
            self._pick_targets[glass] = number
        else:
            radius = e.value * 500 * self.scale_transverse
        normal = (1, 0, 0)
        bezel = pv.Disc(center=(z-1., 0, 0), inner=radius, outer=outer, normal=normal, c_res=80)
        mount = self.add_mesh(bezel.extrude((2., 0, 0), capping=True), color="#25445c" if lens else "#344357",
                              ambient=.28, specular=.45, specular_power=30, name=f"mount_{number}")
        self._mounts.append((mount, mount.prop.color, z, outer))
        self._pick_targets[mount] = number
        accent = pv.Disc(center=(z+1.04, 0, 0), inner=radius, outer=radius+.85, normal=normal, c_res=80)
        self.add_mesh(accent, color="#24d3da" if lens else "#91a9ba", lighting=False)
        label = pv.Text(element_caption(e))
        label.prop = pv.TextProperty(font_size=14, color=TEXT, **self.text_font)
        self.add_actor(label,name=f"element_label_{number}",pickable=False,reset_camera=False,render=False)
        self._labels.append(label)
        post = pv.Cylinder(center=(z,0,0), direction=(0,0,1),radius=1.9,height=1.,resolution=24)
        actor = self.add_mesh(post,color="#58778c",specular=.65,name=f"post_{number}")
        self._pick_targets[actor] = number
        self._posts.append((actor,-outer+.5))
        self._stand(pv.Cube(center=(z,0,4.),x_length=14,y_length=36,z_length=4),
                    color="#2b485c",ambient=.29)
        self._stand(pv.Cube(center=(z,0,6.5),x_length=10,y_length=18,z_length=1.5),
                    color="#37acc3" if lens else "#8195aa")

    def _place_labels(self, renderer, _event):
        """按当前相机投影排布标注。优先保留选中项，相邻元件沿竖向错开。"""
        if self.result is None or self.facing_observer or not hasattr(self, "_focus_label"):
            return
        self._label_boxes.clear()
        width, height = renderer.GetSize()
        scale = height / (2 * self.camera.parallel_scale)
        order = sorted(range(len(self._labels)), key=lambda i: i != self.selected_element)
        for index in [*order, None]:
            if index is None:
                label = self._focus_label
                z, _, radius = self.focus_actor.GetPosition()
                radius += 6.
            else:
                label = self._labels[index]
                _, _, z, radius = self._mounts[index]
            renderer.SetWorldPoint(z, 0., 0., 1.)
            renderer.WorldToDisplay()
            u, v, depth = renderer.GetDisplayPoint()
            size = [0., 0.]
            label.GetSize(renderer, size)
            w, h = size
            x = round(max(4., min(u - w / 2, width - w - 4.)))
            y = round(v + radius * scale + 7.)
            if index is not None:
                y = min(y, height - h - 33.)
            while any(x < right + 6 and x + w + 6 > left and y < top + 3 and y + h + 3 > bottom
                      for left, bottom, right, top in self._label_boxes.values()):
                y += h + 5
            visible = 0 < depth < 1 and 0 <= u <= width and 0 <= v <= height and 35 < y <= height - h - 30
            label.SetVisibility(visible)
            if visible:
                label.position = (x, y)
                if index is not None:
                    self._label_boxes[index] = x, y, x + w, y + h

    def set_selected_element(self, index):
        """按启用元件的轴向顺序高亮。-1 清除，-2 光源，-3 观察屏。不触发求解。"""
        if self.result is not None and index >= len(self._labels):
            index = -1
        if self.selected_element == index:
            return
        self.selected_element = index
        if self.result is not None:
            self._highlight_selection()
            self.render()

    def _highlight_selection(self):
        dark = self.environment == "night"
        self._screen_frame.prop.line_width = 3.5 if self.selected_element == -3 else 1.6
        self._source.prop.color = "#03c3d1" if self.selected_element == -2 else "#355467"
        for index, (mount, color, _, _) in enumerate(self._mounts):
            selected = index == self.selected_element
            mount.prop.color = "#03c3d1" if selected else color
            prop = self._labels[index].prop
            prop.SetBold(selected)
            prop.color = ("#73f7fc" if dark else "#006173") if selected else self._forecolor
            self._style_caption(self._labels[index], opacity=.88 if selected else .64)

    def _style_caption(self, label, opacity=.8):
        """旋转或放大后，文字落在深浅不同的台面上也应可读。"""
        label.prop.SetBackgroundColor(pv.Color("#142b40" if self.environment == "night" else "#ffffff").float_rgb)
        label.prop.SetBackgroundOpacity(opacity)

    def mousePressEvent(self, event):
        self._press_position = event.position() if event.button() == Qt.LeftButton else None
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._press_position is not None and (event.position() - self._press_position).manhattanLength() > 4:
            self._press_position = None
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        """先交还 VTK 的相机控制权，仅在左键单击时拾取，使用设备像素处理高分屏。"""
        super().mouseReleaseEvent(event)
        start, self._press_position = self._press_position, None
        if (self.result is None or self.facing_observer or event.button() != Qt.LeftButton
                or start is None or (event.position() - start).manhattanLength() > 4):
            return
        x, y = self.iren.get_event_position()
        for index, (left, bottom, right, top) in self._label_boxes.items():
            if left <= x <= right and bottom <= y <= top:
                self.element_picked.emit(index)
                return
        # 仅让光学元件参与拾取，透明包络、等值面和台面不会截走点击。
        picker = vtkCellPicker()
        picker.PickFromListOn()
        for actor in self._pick_targets:
            picker.AddPickList(actor)
        if picker.Pick(x, y, 0, self.renderer):
            self.element_picked.emit(self._pick_targets[picker.GetActor()])

    def plane_samples(self, index, maximum=257):
        """与二维光斑同视野，从原始像素选取坐标，保留光轴并限制渲染点数。"""
        key = (index, maximum, self.screen_scale)
        if key in self._screen_cache:
            return self._screen_cache[key]
        r = self.result
        limit, peak = plane_scale(r, index, self.screen_scale)
        image = r.intensity[index]
        indices = screen_samples(r.x*1e3, image, limit, maximum)
        # 只缓存独立的抽样矩阵，不能让磁盘映射随观察历史一直驻留。
        sampled = np.asarray(image)[np.ix_(indices, indices)] / peak
        if len(self._screen_cache) >= 8:
            self._screen_cache.pop(next(iter(self._screen_cache)))
        self._screen_cache[key] = indices, sampled
        return indices, sampled

    def update_mode_volume(self):
        """用有界抽样网格提取真实多瓣/空心形状，不复制完整三维强度体积。"""
        r = self.result
        indices = np.unique(np.r_[np.linspace(0,len(r.z)-1,min(33,len(r.z)),dtype=int),r.focus_index,
                                   [int(np.argmin(abs(r.z-e.z))) for e in r.project.ordered()]]).astype(int)
        count = 65
        shape = (len(indices),count,count)
        zz, xx, yy = (np.empty(shape) for _ in range(3))
        values = np.empty(shape,dtype=np.float32)
        dx = r.project.window / r.project.grid
        for k, index in enumerate(indices):
            limit = min(max(float(r.r86[index])*2.2,4*dx),r.project.window/2)
            coords = np.linspace(-limit,limit,count)
            a,b = np.meshgrid(coords,coords,indexing="xy")
            pixel_a, pixel_b = (a-r.x[0])/dx, (b-r.x[0])/dx
            image = map_coordinates(r.intensity[index], [pixel_b,pixel_a], order=1, mode="constant", cval=0, prefilter=False)
            values[k] = image / (float(image.max()) or 1.0)
            zz[k] = r.z[index]*1e3
            xx[k], yy[k] = a*1e3*self.scale_transverse, b*1e3*self.scale_transverse
        self.mode_volume = pv.StructuredGrid(zz,xx,yy)
        self.mode_volume["Intensity"] = values.ravel(order="F")
        self.mode_plane_indices = indices
        self.mode_surface = self.mode_volume.contour([.15,.5],scalars="Intensity",compute_normals=True)
        if not self.mode_surface.n_points:
            if self._mode_actor is not None:
                self._mode_actor.SetVisibility(False)
        elif self._mode_actor is None:
            self._mode_actor = self.add_mesh(
                self.mode_surface, scalars="Intensity", cmap=_SURFACE_CMAP, clim=(.15, .5),
                opacity=[.22,.52],lighting=True,ambient=.67,diffuse=.4,specular=.19,specular_power=22,
                show_scalar_bar=False,name="mode_intensity",
                reset_camera=False, render=False)
        else:
            self._mode_actor.mapper.dataset = self.mode_surface
            self._mode_actor.SetVisibility(True)

    def update_screen(self, index, name, actor, log, smooth):
        """替换屏幕网格，保留渲染对象和透明度映射。"""
        r = self.result
        indices,image = self.plane_samples(index)
        coords = r.x[indices]*1e3*self.scale_transverse
        a,b = np.meshgrid(coords,coords,indexing="xy")
        mesh = pv.StructuredGrid(np.full_like(a,r.z[index]*1e3),a,b)
        if log:
            image = 10*np.log10(np.maximum(image,1e-6))
        mesh["Intensity"] = image.ravel(order="F")
        limits = (-50, 0) if log else (0, 1)
        if actor is None:
            actor = self.add_mesh(mesh, scalars="Intensity", cmap=INTENSITY_CMAP, clim=limits,
                                  opacity=[0,.12,.35,.7,1], lighting=False, show_scalar_bar=False,
                                  interpolate_before_map=smooth, name=name, reset_camera=False, render=False)
        else:
            actor.mapper.dataset = mesh
            actor.mapper.scalar_range = limits
            actor.mapper.interpolate_before_map = smooth
        return actor, mesh, indices

    def set_plane(self, index, log=False, smooth=True, *, scale=None):
        r = self.result
        if r is None:
            return
        refresh = self.screen_options != (log, smooth) or self.screen_scale != scale
        if getattr(self, "plane_index", None) == index and not refresh:
            return
        self.screen_scale = scale
        if self.plane_index is None or refresh:
            self.input_actor, self.input_mesh, self.input_indices = self.update_screen(
                0, "input_screen", self.input_actor, log, smooth)
        self.plane_index = index
        self.screen_options = (log,smooth)
        self.screen_actor, self.screen_mesh, self.screen_indices = self.update_screen(
            index, "observation_screen", self.screen_actor, log, smooth)
        self._pick_targets[self.input_actor] = -2
        self._pick_targets[self.screen_actor] = -3
        self.input_actor.SetVisibility(index != 0 and not self.facing_observer)
        low, high = r.x[self.screen_indices[[0, -1]]] * 1e3 * self.scale_transverse
        self._screen_frame.SetScale(1., (high-low)/2, (high-low)/2)
        self._screen_frame.SetPosition(r.z[index]*1e3, (high+low)/2, (high+low)/2)
        mode = input_mode_label(r.project)
        position = f"当前屏 z={r.z[index]*1e3:.4f} mm" + ("   / dB" if log else "")
        # 长模式列表置于读数之后，窄窗下仍能先看到当前位置。
        caption = (f"{mode}   ·   {position}" if len(mode) <= 12 else f"{position}\n{mode}")
        caption += ("\n逐面峰值归一化   ·   15% / 50% 等值面" if scale is None else
                    "\n屏幕全程同标尺   ·   等值面按逐面峰值")
        if self.mode_label is None:
            self.mode_label = _ObservationLabel(text=caption, position=(.018, .025))
            self.mode_label.prop = pv.TextProperty(color=self._forecolor, font_size=14, **self.text_font)
            self._style_caption(self.mode_label)
            self.mode_label.GetActualPositionCoordinate().SetCoordinateSystemToNormalizedViewport()
            self.add_actor(self.mode_label, name="mode_label", pickable=False, reset_camera=False, render=False)
        else:
            self.mode_label.input = caption
        self._caption = caption
        if self.facing_observer:
            self._fit_observer()
        self.render()

    @property
    def facing_observer(self):
        return self._front is not None

    def toggle_observer(self):
        """正看时仅保留当前真实屏幕，第二次点击恢复此前的相机和可见部件。"""
        if self.result is None:
            return
        previous = self.suppress_rendering
        self.suppress_rendering = True
        try:
            if self.facing_observer:
                self._leave_observer()
            else:
                self._enter_observer()
        finally:
            self.suppress_rendering = previous
        self.render()

    def _enter_observer(self):
        keep = {"observation_screen","screen_frame","scale_label","mode_label"}
        visibility = [(a,a.GetVisibility()) for name,a in self.actors.items() if name not in keep]
        lut = self.screen_actor.mapper.lookup_table
        self._front = (self.camera_position,self.camera.parallel_scale,visibility,
                       lut.values.copy(),self._legend.GetInput())
        for actor,_ in visibility:
            actor.SetVisibility(False)
        # 使用同一组颜色与强度。单独看屏时不需要半透明叠加。
        opaque = lut.values.copy()
        opaque[:,3] = 255
        lut.values = opaque
        self._legend.SetInput("正看光斑   ·   水平 x / 竖直 y")
        self._fit_observer()

    def _fit_observer(self):
        """光轴垂直于屏幕，横向尺度取实际顶点。短焦距下不受光路总长限制。"""
        _,_,x1,x2,y1,y2 = self._screen_frame.bounds
        z = self.result.z[self.plane_index]*1e3
        x,y = (x1+x2)*.5,(y1+y2)*.5
        half = max(x2-x1,y2-y1)*.5
        dist = max(6*half,10.)
        self.camera.SetFocalPoint(z,x,y)
        self.camera.SetPosition(z+dist,x,y)
        self.camera.SetViewUp(0.,0.,1.)
        aspect = max(self.width(),1)/max(self.height(),1)
        reserve = min(.46,max(.20,92./max(self.height(),1)))
        self.camera.parallel_scale = max(half/(1-reserve),half/(.91*aspect))
        self.camera.clipping_range = (.01*dist,2*dist)
        width = (x2-x1)/self.scale_transverse
        label = "逐面峰值" if self.screen_scale is None else "全程峰值"
        self.mode_label.input = self._caption.rsplit("\n",1)[0]+f"\n屏宽 {width:.5g} mm   ·   {label}归一化"

    def _leave_observer(self):
        if not self.facing_observer:
            return
        camera,scale,visibility,colors,label = self._front
        self._front = None
        for actor,visible in visibility:
            actor.SetVisibility(visible)
        self._lab.apply(self.environment,self.base_z)
        self.input_actor.SetVisibility(self.plane_index!=0)
        self.screen_actor.mapper.lookup_table.values = colors
        self._legend.SetInput(label)
        self.mode_label.input = self._caption
        self.camera_position = camera
        self.camera.parallel_scale = scale
        self.reset_camera_clipping_range()

    def side_view(self):
        """以实算最小光斑面为中心，沿横轴看焦区，保持当前观察屏位置。"""
        if self.result is None:
            return
        self._leave_observer()
        focus = float(self.result.z[self.result.focus_index]) * 1e3
        length = self.result.project.length * 1e3
        radius = max(self.screen_radius, self.rack_radius)
        distance = max(length, 4 * radius, 150.)
        self.camera_position = [(focus, -distance, 0.), (focus, 0., 0.), (0., 0., 1.)]
        self.camera.parallel_scale = max(radius + 22., length * .18 * self.height() / max(1, self.width()))
        self.reset_camera_clipping_range()
        self.render()

    def reset_view(self):
        """默认正交构图按视口宽高比留白，同时保留镜架与横向光束边界。"""
        if self.result is None:
            return
        self._leave_observer()
        length = self.result.project.length*1e3
        center = (length*.5,0.,-11.)
        distance = max(length,3.2*self.screen_radius,3.2*self.rack_radius,150.)
        self.camera_position = [(length*.5+.42*distance,-distance,.42*distance-11.),center,(0,0,1)]
        self.enable_parallel_projection()
        self._fit_overview()
        self.render()

    def _in_overview(self):
        overview = getattr(self,"_overview",None)
        return bool(overview and self.camera_position==overview[0] and self.camera.parallel_scale==overview[1])

    def _fit_overview(self):
        """按相机水平与竖直投影分别检查光路和台面的包围盒。"""
        length = self.result.project.length*1e3
        radius = max(self.rack_radius+13., self.screen_radius+9.)
        eye,center,up = np.asarray(list(self.camera_position),float)
        direction = center-eye
        direction /= np.linalg.norm(direction)
        right = np.cross(direction,up)
        right /= np.linalg.norm(right)
        up = np.cross(right,direction)
        axes = np.abs([right,up])
        field = axes @ [length*.5+7.,radius,radius+abs(center[2])]
        bench = axes @ [self._lab.length*.5,self._lab.width*.5,abs(self.base_z-25.-center[2])]
        width,height = np.maximum(field,bench)
        aspect = max(self.width(),1)/max(self.height(),1)
        reserve = min(.39,max(.17,90./max(self.height(),1)))
        self.camera.parallel_scale = float(max(width/(.94*aspect),height/(1-reserve)))
        self._overview = self.camera_position,self.camera.parallel_scale
        self.reset_camera_clipping_range()

    def resizeEvent(self, event):
        """仅自动调整尚未手动移动或缩放的总览镜头。"""
        super().resizeEvent(event)
        if not self._closed and self.result is not None:
            if self.facing_observer:
                self._fit_observer()
            elif self._in_overview():
                self._fit_overview()

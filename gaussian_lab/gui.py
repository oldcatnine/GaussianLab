"""桌面界面及任务调度，连接输入、后台计算、图表和三维场景。"""
from contextlib import suppress

from .jobs import AnalysisQueue, Job
from .energy_view import EnergyRequest
from .theme import STYLE
from .diagnostics import diagnosis, DiagnosticDialog
from .element_panel import ElementPanel
from .optical_tools import DesignDialog, ElementDialog, ElementTable, millimeters
from .export_worker import DataExportTask, ExportTask
from .scan_view import ScanInput, ScanReview, ScanTable
from .scanning import ScanPlan, PARAMETERS
from .plot_export import PLANE_KEYS, PLOT_LABELS, capture_plot
from .workbench import BeamMark, ConvergenceDialog, difference_rows, plot_phase
from .controls import SceneTools, NumericDoubleSpinBox, NumericSpinBox, DisclosureButton, RefinedComboBox, WrappingLabel
import os
os.environ.setdefault("QT_API", "pyside6")
import json
import copy
from datetime import datetime
from dataclasses import asdict
from decimal import Decimal, DecimalException
from io import BytesIO
from pathlib import Path
import sys
import numpy as np
from PySide6.QtCore import Qt, Slot, QTimer, QSettings, QSignalBlocker, QUrl
from PySide6.QtGui import QActionGroup, QDesktopServices
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QInputDialog, QGridLayout, QLineEdit, QComboBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QTabWidget, QSlider, QFileDialog, QMessageBox, QProgressBar, QSplitter,
    QFormLayout, QGroupBox, QCheckBox, QScrollArea, QStackedWidget,
    QTabBar, QSizePolicy, QMenu)
from . import __version__
from .model import Project, Element, Mode, preset, load_project, project_json, save_project, MAX_ELEMENTS, MODE_PRESET_KEYS, mode_preset
from .optics import export_csv, export_result, ALGORITHM_VERSION
from .charts import PlotCanvas
from .rendering import common_scale, nearest_planes
from .backend import preview_project
from .session import ResultCache
from .scene_loader import SceneLoader, import_scene
from .storage import csv_export_paths, export_destination_state, stage_image, write_export_bundle
from .memory import estimate_memory, system_memory, format_memory

_AXIS_TITLE = "双轴光束指标 · 固定 x/y 投影"
_AXIS_COLUMNS = (
    ("入口 M²", "input_m2", 1),
    ("出射 M²", "output_m2", 1),
    ("最小 D4σ / μm", "min_diameter_m", 1e6),
    ("最小值 z / mm", "min_z_m", 1e3),
    ("出射半角 / mrad", "half_angle_rad", 1e3),
)


def startup_size(width, height):
    """根据工作区的逻辑像素给系统边框和任务栏留出空间。"""
    return min(1520, max(960, width-32)), min(980, max(560, height-50))


def button(text, callback, primary=False):
    widget = QPushButton(text)
    widget.setCursor(Qt.PointingHandCursor)
    widget.clicked.connect(callback)
    if primary:
        widget.setObjectName("primary")
    return widget


def spin(value, low, high, decimals=3, suffix=""):
    widget = NumericDoubleSpinBox()
    widget.setRange(low, high)
    widget.setDecimals(decimals)
    widget.setValue(value)
    widget.setSuffix(suffix)
    widget.setKeyboardTracking(True)
    return widget


class MainWindow(QMainWindow):
    def __init__(self, auto_compute=True, display_mode=None):
        super().__init__()
        self.settings = QSettings("GaussianLab", "GaussianLab") if display_mode is None else None
        self.initial_display_mode = display_mode or str(self.settings.value("display_mode", "2d"))
        self.scene = None
        self.scene_loader = SceneLoader(self)
        self.scene_loader.ready.connect(self._show_loaded_scene)
        self.scene_loader.failed.connect(self._scene_failed)
        self.analysis = AnalysisQueue(self)
        self.analysis.ready.connect(self.accept_analysis)
        self.analysis.failed.connect(self.analysis_error)
        self._awaiting_delivery = None
        self.phase_index = self.phase_data = self.longitudinal_data = None
        self.longitudinal_kind = "x"
        self.phase_timer = QTimer(self)
        self.phase_timer.setSingleShot(True)
        self.phase_timer.setInterval(110)
        self.phase_timer.timeout.connect(self.request_phase)
        self.setWindowTitle(f"GaussianLab · 高斯光束传输与光束质量分析 V{__version__}")
        area = self.screen().availableGeometry()
        width, height = startup_size(area.width(), area.height())
        self.resize(width, height)
        self.setMinimumSize(min(width, 1060), min(height, 700))
        self.result = None
        self.last_convergence = None
        self.export_task = None
        self.export_timer = QTimer(self)
        self.export_timer.setInterval(60)
        self.export_timer.timeout.connect(self.poll_export)
        self.result_request_project = None
        self.result_request_backend = None
        self.baseline = None
        self.comparison = None
        self.longitudinal_result = None
        self.scan_rows = []
        self.job = None
        self.loading = False
        self.dirty = True
        self.revision = 0
        self.pending_preview = False
        self.pending_full = None
        self.compare_revision = None
        self.full_project = None
        self.full_backend = None
        self.loaded_values = {}
        self.closing = False
        self.result_cache = ResultCache()
        self.preview_timer = QTimer(self)
        self.preview_timer.setSingleShot(True)
        self.preview_timer.setInterval(400)
        self.preview_timer.timeout.connect(self.request_preview)
        self.plane_timer = QTimer(self)
        self.plane_timer.setSingleShot(True)
        self.plane_timer.setInterval(40)
        self.plane_timer.timeout.connect(self.draw_plane)
        self.play_timer = QTimer(self)
        self.play_timer.setInterval(200)
        self.play_timer.timeout.connect(self.advance_plane)
        self.last_directory = str(Path.cwd() / "outputs")
        self.setStyleSheet(STYLE)
        central = QWidget()
        central.setObjectName("desk")
        root = QVBoxLayout(central)
        root.setContentsMargins(12, 10, 12, 8)
        root.setSpacing(7)
        toolbar = self._build_header(root)
        splitter = QSplitter(Qt.Horizontal)
        self._build_parameters(splitter, auto_compute)
        self._build_results(splitter)
        parameter_width = 358
        splitter.setSizes([parameter_width, 1130])

        def restore_parameters():
            available = sum(splitter.sizes())
            splitter.setSizes([parameter_width, available - parameter_width])
            restore_button.hide()

        restore_button = button("展开参数栏", restore_parameters)
        restore_button.hide()
        toolbar.insertWidget(4, restore_button)
        splitter.splitterMoved.connect(lambda _position, _index: restore_button.setVisible(splitter.sizes()[0] == 0))
        root.addWidget(splitter, 1)
        self.status = QLabel("标量近轴模型 · 所有数值结果需按网格与窗口验证 · 元件外形为示意")
        self.status.setWordWrap(True)
        self.status.setStyleSheet("color:#475569;font-size:11px;")
        root.addWidget(self.status)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setTextVisible(False)
        self.progress.setValue(0)
        root.addWidget(self.progress)
        self.setCentralWidget(central)
        self.workspace.currentChanged.connect(self.change_workspace)
        self.change_workspace(0)
        self.scan_plot.figure.text(.5, .5, "选择左侧元件及范围，点击开始扫描", ha="center")
        self.scan_plot.draw_idle()
        self.display_mode.setCurrentIndex(max(0, self.display_mode.findData(self.initial_display_mode)))
        self.display_mode.currentIndexChanged.connect(self.apply_display_mode)
        # 首次显示前装好三维控件。窗口显示后再加入首个 QOpenGLWidget，
        # Qt 可能会销毁并重建原生窗口。用户手动切换时仍按需异步加载。
        self.apply_display_mode(immediate=True)
        self.fill_project(preset("单透镜聚焦"))
        self.memory_timer = QTimer(self)
        self.memory_timer.setInterval(5000)
        self.memory_timer.timeout.connect(self.update_sampling_info)
        self.memory_timer.start()
        if auto_compute:
            self._initial_revision = self.revision
            QTimer.singleShot(0, self._initial_preview)

    def _initial_preview(self):
        if not self.closing and self.job is None and self._initial_revision == self.revision:
            self.preview_timer.stop()
            self.request_preview()

    def open_handbook(self, *, section=""):
        """只打开本次启动的应用附带的手册，不查找当前工作目录中的同名文件。"""
        frozen = getattr(sys, "frozen", False)
        base = Path(sys.executable).resolve().parent if frozen else Path(__file__).resolve().parents[1]
        page = base/"docs/项目学习手册.html"
        if not page.is_file():
            action = "请完整解压便携包，保留 docs 目录。" if frozen else "请在项目根目录运行 python scripts/build_handbook.py。"
            self.show_error(f"没有找到离线手册。{action}\n{page}")
            return
        url = QUrl.fromLocalFile(str(page))
        if section:
            url.setFragment(section)
        if not QDesktopServices.openUrl(url):
            self.show_error(f"系统未能打开网页。请在浏览器中打开以下文件。\n{page}")

    def _build_header(self, root):
        header = QWidget()
        header.setObjectName("workspaceHeader")
        toolbar = QHBoxLayout(header)
        toolbar.setContentsMargins(14, 8, 12, 8)
        toolbar.addWidget(BeamMark())
        brand = QVBoxLayout()
        brand.setSpacing(1)
        title = QLabel("GaussianLab")
        title.setObjectName("productTitle")
        self.handbook_button = QPushButton(f"V{__version__}  ·  使用手册  F1")
        self.handbook_button.setObjectName("productCaption")
        self.handbook_button.setAccessibleName("打开本版离线使用手册")
        self.handbook_button.setToolTip("用默认浏览器打开本版的操作步骤、计算公式与示例")
        self.handbook_button.setCursor(Qt.PointingHandCursor)
        self.handbook_button.setShortcut("F1")
        self.handbook_button.clicked.connect(self.open_handbook)
        brand.addWidget(title)
        brand.addWidget(self.handbook_button)
        toolbar.addLayout(brand)
        toolbar.addSpacing(15)
        self.workspace = QTabBar()
        self.workspace.setObjectName("navigation")
        self.workspace.setDrawBase(False)
        self.workspace.setExpanding(False)
        self.workspace.setCursor(Qt.PointingHandCursor)
        for name in ("光路设计", "结果分析", "参数扫描"):
            self.workspace.addTab(name)
        self.workspace.setAccessibleName("工作区")
        toolbar.addWidget(self.workspace)
        toolbar.addStretch()
        self.presets = RefinedComboBox()
        self.presets.addItems(["单透镜聚焦", "双透镜扩束", "光阑衍射", "有限口径截光", "球差与 M²"])
        self.presets.setAccessibleName("预置案例")
        toolbar.addWidget(self.presets)
        toolbar.addWidget(button("加载案例", self.load_preset))
        toolbar.addWidget(button("打开", self.open_file))
        toolbar.addWidget(button("保存项目", self.save_file))
        self.run_button = button("完整计算", self.compute, True)
        toolbar.addWidget(self.run_button)
        self.cancel_button = button("取消", self.cancel_job)
        self.cancel_button.setEnabled(False)
        toolbar.addWidget(self.cancel_button)
        root.addWidget(header)
        return toolbar

    def _build_parameters(self, splitter, auto_compute):
        left = QWidget()
        left.setMinimumWidth(310)
        left.setMaximumWidth(420)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 6, 0)
        self.element_panel = self._build_elements(left_layout)
        self.source_panel = self._build_source(left_layout)
        self.mode_panel = self._build_modes()
        self.performance_panel = self._build_performance(auto_compute)
        # 每组内容紧接自己的标题，展开时只推开下面的设置。
        self.advanced_toggle = DisclosureButton("计算与性能设置")
        self.advanced_toggle.toggled.connect(self.performance_panel.setVisible)
        left_layout.addWidget(self.advanced_toggle)
        left_layout.addWidget(self.performance_panel)
        self.performance_panel.hide()
        self.mode_toggle = DisclosureButton("输入横模与相干叠加")
        self.mode_toggle.toggled.connect(self.mode_panel.setVisible)
        left_layout.addWidget(self.mode_toggle)
        left_layout.addWidget(self.mode_panel)
        self.mode_panel.hide()
        self._build_scan(left_layout)
        left_layout.addStretch()
        self.parameter_scroll = QScrollArea()
        self.parameter_scroll.setWidgetResizable(True)
        self.parameter_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.parameter_scroll.setMinimumWidth(330)
        self.parameter_scroll.setMaximumWidth(440)
        self.parameter_scroll.setWidget(left)
        splitter.addWidget(self.parameter_scroll)

    def _build_source(self, left_layout):
        source_box = QGroupBox("光源与传播")
        form = QFormLayout(source_box)
        sampling_options = QWidget()
        sampling_form = QFormLayout(sampling_options)
        sampling_form.setContentsMargins(0, 0, 0, 0)
        self.wave = spin(632.8, 100, 20000, 2, " nm")
        self.waist = spin(.45, .005, 10, 4, " mm")
        self.waist_z = spin(0, -5000, 5000, 2, " mm")
        self.length = spin(400, 10, 5000, 1, " mm")
        self.window_size = spin(6, .2, 100, 2, " mm")
        self.source_fields = (
            (self.wave, "wavelength", "波长", 1e9, "nm"),
            (self.waist, "waist", "束腰半径", 1e3, "mm"),
            (self.waist_z, "waist_z", "束腰位置", 1e3, "mm"),
            (self.length, "length", "传播长度", 1e3, "mm"),
            (self.window_size, "window", "横向窗口", 1e3, "mm"),
        )
        for widget, *_ in self.source_fields:
            widget.valueChanged.connect(lambda _, w=widget: self.forget_loaded_value(w))
            widget.lineEdit().textEdited.connect(lambda _, w=widget: self.forget_loaded_value(w))
        self.grid = RefinedComboBox()
        self.grid.addItems(["128", "256", "512", "1024", "2048", "4096"])
        self.grid.setCurrentText("256")
        self.samples = NumericSpinBox()
        self.samples.setRange(17, 2049)
        self.samples.setValue(65)
        self.focus_refinement = NumericSpinBox()
        self.focus_refinement.setRange(0, 4)
        self.focus_refinement.setValue(2)
        for label, widget, field_layout in (
            ("波长 λ", self.wave, form), ("束腰半径 w₀", self.waist, form),
            ("束腰位置 z₀", self.waist_z, form), ("传播长度", self.length, form),
            ("计算窗口边长", self.window_size, sampling_form), ("横向网格 N×N", self.grid, sampling_form),
            ("轴向采样点", self.samples, sampling_form), ("焦区细化级数", self.focus_refinement, sampling_form),
        ):
            field_layout.addRow(label, widget)
            widget.setAccessibleName(label)
            if isinstance(widget, QComboBox):
                widget.currentTextChanged.connect(self.mark_dirty)
            else:
                widget.valueChanged.connect(self.mark_dirty)
        self.probe_edit = QLineEdit()
        self.probe_edit.setAccessibleName("指定观察面")
        self.probe_edit.setPlaceholderText("全局 z / mm，可留空")
        self.probe_edit.setToolTip("在均匀采样与元件面之外精确计算此观察面。反求焦距后自动填写。")
        self.probe_edit.textChanged.connect(self.mark_dirty)
        sampling_form.addRow("指定观察面", self.probe_edit)
        self.manual_m2_inputs = {}
        for axis in "xy":
            editor = QLineEdit()
            editor.setPlaceholderText("留空：按横模计算")
            label = f"入射 M² {axis}"
            editor.setAccessibleName(label)
            editor.setToolTip("输入不小于 1 的实测值，计算该方向的二阶矩参考传播。留空时显示横模自动值。")
            editor.textChanged.connect(self.mark_dirty)
            self.manual_m2_inputs[axis] = editor
            form.addRow(label, editor)
        self.sampling_toggle = DisclosureButton("精细采样设置")
        self.sampling_toggle.toggled.connect(sampling_options.setVisible)
        form.addRow(self.sampling_toggle)
        form.addRow(sampling_options)
        sampling_options.hide()
        left_layout.addWidget(source_box)
        self.sampling_info = QLabel()
        self.sampling_info.setWordWrap(True)
        left_layout.addWidget(self.sampling_info)
        return source_box

    def _build_modes(self):
        mode_box = QGroupBox("相干输入光 / 横模")
        mode_layout = QVBoxLayout(mode_box)
        self.mode_preset = RefinedComboBox()
        for key in MODE_PRESET_KEYS:
            self.mode_preset.addItem(key.replace("+", " + ") + (" 相干叠加" if "+" in key else ""), key)
        self.mode_preset.setCurrentIndex(self.mode_preset.findData("TEM00"))
        self.mode_preset.setToolTip("LG 编号为径向 p、方位 l；TEM 以 HG 横模计算。TEM01+TEM10 默认为等振幅、同相，可在表中修改相位。")
        mode_layout.addWidget(self.mode_preset)
        mode_layout.addWidget(button("应用输入光", self.apply_mode_preset))
        self.mode_table = QTableWidget(0, 5)
        self.mode_table.setHorizontalHeaderLabels(["类型", "n / p", "m / l", "振幅", "相位°"])
        self.mode_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.mode_table.setMaximumHeight(160)
        self.mode_table.setMinimumHeight(110)
        self.mode_table.itemChanged.connect(self.mark_dirty)
        mode_layout.addWidget(self.mode_table)
        mode_buttons = QHBoxLayout()
        mode_buttons.addWidget(button("添加模式", lambda: self.add_mode(Mode("HG", 1, 0))))
        mode_buttons.addWidget(button("删除模式", self.remove_mode))
        mode_layout.addLayout(mode_buttons)
        mode_hint = QLabel("同波长、同轴、共用束腰。按复振幅相加，\n相位以入口面为参考；HG: n、m，LG: p、l。\n单模式等振幅具有相同理论功率；最多 8 项。")
        mode_hint.setWordWrap(True)
        mode_layout.addWidget(mode_hint)
        return mode_box

    def _build_performance(self, auto_compute):
        performance_box = QGroupBox("计算与交互")
        performance_form = QFormLayout(performance_box)
        self.backend_choice = RefinedComboBox()
        for text, key in (("CPU（默认）", "cpu"), ("自动选择", "auto"), ("CUDA 优先", "cuda")):
            self.backend_choice.addItem(text, key)
        self.backend_choice.setToolTip("自动模式小网格优先 CPU。CUDA 不可用时回退 CPU。\n"
                                       "便携版首次启用时可联网获取头文件，也可把指定的官方 .whl 放在 EXE 旁。\n"
                                       "按 F1 搜索“离线加速”。计算后请核对结果状态中的实际后端。")
        self.backend_choice.currentIndexChanged.connect(self.mark_dirty)
        performance_form.addRow("计算后端", self.backend_choice)
        self.display_mode = RefinedComboBox()
        for text, key in (("2D 光路示意（低占用）", "2d"), ("3D 光路", "3d"), ("仅计算（关闭绘图）", "none")):
            self.display_mode.addItem(text, key)
        performance_form.addRow("显示模式", self.display_mode)
        self.display_hint = WrappingLabel("2D / 仅计算不创建 VTK 三维窗口。3D 额外占用 RAM/显存；切换后已加载库与驱动缓存可能保留。")
        self.display_hint.setWordWrap(True)
        performance_form.addRow(self.display_hint)
        self.memory_limit = NumericSpinBox()
        self.memory_limit.setRange(32, 65536)
        self.memory_limit.setSingleStep(128)
        self.memory_limit.setSuffix(" MiB")
        self.memory_limit.setValue(384)
        self.memory_limit.setAccessibleName("结果 RAM 预算")
        self.memory_limit.setToolTip("自动模式超预算转存磁盘；仅 RAM 模式超预算阻止计算。FFT 工作区、绘图及系统文件缓存另计。")
        self.memory_limit.valueChanged.connect(self.mark_dirty)
        performance_form.addRow("结果 RAM 预算", self.memory_limit)
        self.storage_mode = RefinedComboBox()
        for text, key in (("自动：超预算用磁盘（推荐）", "auto"), ("始终使用磁盘缓存", "disk"), ("仅 RAM：超预算停止", "ram")):
            self.storage_mode.addItem(text, key)
        self.storage_mode.currentIndexChanged.connect(self.mark_dirty)
        performance_form.addRow("结果存储", self.storage_mode)
        self.spot_render = QCheckBox("平滑显示")
        self.spot_render.setChecked(True)
        self.spot_render.setToolTip("平滑不增加采样精度；鼠标读数、曲线和导出数值仍来自原始数据。")
        self.spot_render.toggled.connect(self.draw_plane)
        performance_form.addRow("二维光斑", self.spot_render)
        self.memory_info = WrappingLabel()
        self.memory_info.setWordWrap(True)
        self.memory_info.setAccessibleName("内存估算")
        self.memory_info.setToolTip("运行范围为经验估算，FFT/驱动可能超出。显示的系统可用 RAM 会变化，不代表显存。")
        performance_form.addRow(self.memory_info)
        performance_form.addRow(button("刷新可用内存", self.update_sampling_info))
        performance_form.addRow(button("清空缓存与方案 A", self.release_memory_cache))
        self.auto_preview = QCheckBox("改参后自动预览")
        self.auto_preview.setChecked(auto_compute)
        self.auto_preview.setToolTip("停止输入 400 ms 后更新，预览最多使用 33 个基础观察面。")
        self.auto_preview.toggled.connect(self.preview_toggled)
        performance_form.addRow(self.auto_preview)
        self.detail_preview = QCheckBox("清晰预览（最高 512²）")
        self.detail_preview.setToolTip("最多细化一级焦区。关闭时使用轻量预览，网格上限 256²，不细化焦区。"
                                       "若清晰档的强度体积超出预算，将自动使用轻量档。")
        self.detail_preview.setChecked(self.settings is None or self.settings.value("detail_preview", True, type=bool))
        self.detail_preview.toggled.connect(self.change_preview_detail)
        performance_form.addRow(self.detail_preview)
        return performance_box

    def _build_elements(self, left_layout):
        element_box = QGroupBox("光路元件")
        el = QVBoxLayout(element_box)
        el.setContentsMargins(3, 1, 3, 3)
        self.table = ElementTable()
        self.element_editor = ElementPanel(self)
        self.element_editor.element_selected.connect(self._select_component)
        el.addWidget(self.element_editor)
        tools = QHBoxLayout()
        self.element_button = button("元件设置", self.edit_element)
        self.design_button = button("反求焦距", self.design_lens)
        self.design_button.setObjectName("accentTool")
        self.design_button.setToolTip("按指定观察面和目标 1/e² 半径，反求单片理想透镜的焦距。")
        tools.addWidget(self.element_button)
        tools.addWidget(self.design_button)
        el.addLayout(tools)
        self.table.itemChanged.connect(self.element_changed)
        self.table.itemSelectionChanged.connect(self.update_element_hint)
        self.table.cellDoubleClicked.connect(lambda row, col: self.edit_element() if col == 0 else None)
        row = QHBoxLayout()
        row.addWidget(button("＋透镜", lambda: self.add_element("lens")))
        row.addWidget(button("＋光阑", lambda: self.add_element("aperture")))
        self.remove_button = button("移除选中", self.remove_element)
        row.addWidget(self.remove_button)
        el.addLayout(row)
        self.table_toggle = DisclosureButton("元件表格")
        self.table_toggle.toggled.connect(self.table.setVisible)
        el.addWidget(self.table_toggle)
        el.addWidget(self.table)
        self.table.hide()
        self.element_hint = WrappingLabel()
        self.element_hint.setStyleSheet("color:#48637a;font-size:11px;")
        self.element_hint.setWordWrap(True)
        el.addWidget(self.element_hint)
        self.table_toggle.toggled.connect(self.element_hint.setVisible)
        self.element_hint.hide()
        left_layout.addWidget(element_box)
        return element_box

    def _select_component(self, index):
        """列表、表格与视口共用选择。点选和查看位置都不提交新计算。"""
        self._sync_selection()
        if index == -2:
            self.parameter_scroll.ensureWidgetVisible(self.wave)
            self.wave.setFocus()
        elif index == -3:
            self.plane_slider.setFocus()

    def _sync_selection(self):
        row = self.table.currentRow()
        optical = self.element_editor.selected_element not in (-2, -3)
        self.remove_button.setEnabled(optical and row >= 0)
        self.element_button.setEnabled(optical and self.table.selected_index() >= 0)
        if self.result is None:
            return
        # 未更新的快照可能具有不同的元件顺序，不能用旧图索引编辑新光路。
        selected = -1 if self.dirty else self.element_editor.selected_element
        if self.scene is not None:
            self._scene_action("set_selected_element", selected)
        elif self.display_mode.currentData() == "2d":
            self.schematic_plot.select_element(selected)

    def _pick_component(self, index):
        if self.dirty:
            self.status.setText("当前光路图为上次结果，计算更新后可点选元件。")
            return
        self.element_editor.select_element(index)
        if index >= 0:
            self.parameter_scroll.ensureWidgetVisible(self.element_editor)

    @staticmethod
    def sync_probe(editor, text):
        if editor.text() != text:
            editor.setText(text)

    def _build_scan(self, left_layout):
        scan_box = QGroupBox("单参数扫描")
        sf = QFormLayout(scan_box)
        self.scan_target = RefinedComboBox()
        self.scan_target.currentIndexChanged.connect(self.scan_defaults)
        self.scan_parameter = RefinedComboBox()
        self.scan_parameter.setAccessibleName("扫描参数")
        self.scan_parameter.currentIndexChanged.connect(self.scan_defaults)
        self.scan_low = ScanInput(60)
        self.scan_high = ScanInput(180)
        self.scan_default_range = None
        self.scan_count = NumericSpinBox()
        self.scan_count.setRange(3, 51)
        self.scan_count.setValue(9)
        sf.addRow("扫描元件", self.scan_target)
        sf.addRow("扫描参数", self.scan_parameter)
        sf.addRow("起点", self.scan_low)
        sf.addRow("终点", self.scan_high)
        sf.addRow("点数", self.scan_count)
        self.scan_probe = QLineEdit()
        self.scan_probe.setAccessibleName("扫描指定观察面")
        self.scan_probe.setPlaceholderText("可选，全局 z / mm")
        self.scan_probe.setToolTip("与光路设计的指定观察面同步。留空时仅比较各自最小光斑。")
        # 不把同一个值回写给正在输入的编辑器，否则会清空撤销历史并移动光标。
        self.scan_probe.textChanged.connect(lambda text: self.sync_probe(self.probe_edit, text))
        self.probe_edit.textChanged.connect(lambda text: self.sync_probe(self.scan_probe, text))
        sf.addRow("指定观察面", self.scan_probe)
        self.scan_button = button("开始扫描", self.start_scan, True)
        sf.addRow(self.scan_button)
        left_layout.addWidget(scan_box)
        self.convergence_button = button("检查多指标收敛", self.start_convergence)
        convergence_controls = QHBoxLayout()
        convergence_controls.addWidget(self.convergence_button, 1)
        self.convergence_report_button = button("查看结果", self.show_convergence_report)
        self.convergence_report_button.setEnabled(False)
        convergence_controls.addWidget(self.convergence_report_button)
        left_layout.addLayout(convergence_controls)
        self.scan_panel = scan_box

    def _build_results(self, splitter):
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        self._build_metrics(rv)
        self.scan_review = ScanReview()
        self.scan_review.selected.connect(self.select_scan_point)
        self.scan_review.apply_requested.connect(self.apply_scan_point)
        rv.addWidget(self.scan_review)
        main_views = self._build_main_views()
        views = QSplitter(Qt.Horizontal)
        views.setChildrenCollapsible(False)
        upper = QWidget()
        upper_layout = QVBoxLayout(upper)
        upper_layout.setContentsMargins(0, 0, 0, 0)
        upper_layout.addWidget(main_views, 1)
        self.upper_view = upper
        views.addWidget(upper)
        self._build_observer()
        self._build_analysis_tabs()
        views.addWidget(self.bottom)
        # 700 高度下保留完整图表空间。A/B 仍独占右侧，轴向曲线与观察面并列。
        upper.setMinimumWidth(300)
        self.bottom.setMinimumWidth(338)
        views.setSizes([460, 600])
        self.main_views = main_views
        self.workspace_views = views
        rv.addWidget(views, 1)
        rv.addWidget(self.observer_bar)
        self._build_exports(rv)
        splitter.addWidget(right)

    def _build_metrics(self, rv):
        self.design_header = QWidget()
        design = QHBoxLayout(self.design_header)
        design.setContentsMargins(6, 0, 0, 0)
        self.design_title = QLabel("光路设计")
        self.design_title.setObjectName("designTitle")
        self.design_title.setTextFormat(Qt.PlainText)
        self.design_title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        design.addWidget(self.design_title, 1)
        self.expand_scene = button("放大光路", lambda: self.update_workspace_views())
        self.expand_scene.setCheckable(True)
        self.expand_scene.setToolTip("暂时收起并排图表。结果分析和参数扫描保留原来的布局。")
        design.addWidget(self.expand_scene)
        rv.addWidget(self.design_header)
        metrics = QHBoxLayout()
        self.cards = []
        for caption in ("参考束腰与位置", "最小光斑与位置", "参考 θ / 衍射 θ86", "末端透过率"):
            card = QLabel(caption + "\n—")
            card.setObjectName("reading")
            card.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            card.setMinimumHeight(60)
            card.setAlignment(Qt.AlignCenter)
            self.cards.append(card)
            metrics.addWidget(card)
        self.field_header = QWidget()
        header_layout = QVBoxLayout(self.field_header)
        header_layout.setContentsMargins(0, 0, 0, 0)
        self.metrics_bar = QWidget()
        metrics.setContentsMargins(0, 0, 0, 0)
        self.metrics_bar.setLayout(metrics)
        header_layout.addWidget(self.metrics_bar)
        strip = QHBoxLayout()
        self.diagnostic_button = button("光场诊断", self.show_diagnostics)
        self.diagnostic_button.setObjectName("accentTool")
        self.diagnostic_button.setEnabled(False)
        self.diagnostic_button.setToolTip("查看焦面、采样、元件损耗，并用独立参考核验当前屏的强度。")
        self.quality_line = QLabel("计算后可检查分辨率、截光与焦面读数")
        self.quality_line.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.quality_line.setStyleSheet("color:#36576f;font-size:12px;")
        self.probe_button = button("指定观察面", self.locate_probe)
        self.probe_button.hide()
        strip.addWidget(self.diagnostic_button)
        strip.addWidget(self.quality_line, 1)
        strip.addWidget(self.probe_button)
        header_layout.addLayout(strip)
        rv.addWidget(self.field_header)
        self.axis_summary = QGroupBox(_AXIS_TITLE)
        self.axis_summary.setStyleSheet("QGroupBox {padding:24px 8px 4px;} QGroupBox::title {top:5px;}")
        self.axis_summary.setToolTip(
            "入口 M² 由输入复光场计算，出射 M² 由最后一个启用元件后的复光场计算。"
            "两列都独立于手动参考值，— 表示无可靠读数。\n"
            "最小直径取最后启用元件后的已计算观察面。硬边截光时请改变网格与窗口复核二阶矩。"
        )
        axis_layout = QGridLayout(self.axis_summary)
        axis_layout.setVerticalSpacing(2)
        axis_layout.setContentsMargins(5, 3, 5, 4)
        axis_layout.addWidget(QLabel("方向"), 0, 0)
        for col, (title, _, _) in enumerate(_AXIS_COLUMNS, 1):
            axis_layout.addWidget(QLabel(title), 0, col)
        self.axis_values = {}
        for row, axis in enumerate("xy", 1):
            axis_layout.addWidget(QLabel(axis), row, 0)
            values = [QLabel("—") for _ in _AXIS_COLUMNS]
            for col, label in enumerate(values, 1):
                axis_layout.addWidget(label, row, col)
            self.axis_values[axis] = values
        self.manual_m2_summary = WrappingLabel()
        self.manual_m2_summary.setToolTip("等效二阶矩传播沿用输入束腰参数，并忽略口径截光。")
        self.manual_m2_summary.hide()
        axis_layout.addWidget(self.manual_m2_summary, 3, 0, 1, -1)
        rv.addWidget(self.axis_summary)

    def _build_main_views(self):
        main_views = QSplitter(Qt.Horizontal)
        main_views.setChildrenCollapsible(False)
        self.scene_frame = QWidget()
        self.scene_frame.setObjectName("scenePanel")
        sv = QVBoxLayout(self.scene_frame)
        sv.setContentsMargins(5, 5, 5, 5)
        self.scene_stack = QStackedWidget()
        self.schematic_plot = PlotCanvas()
        self.schematic_plot.mpl_connect("button_press_event", self.pick_observer)
        self.compute_placeholder = QLabel("仅计算模式：已关闭绘图与三维渲染。\n计算强度数据仍保留，可保存项目或导出结果。")
        self.compute_placeholder.setAlignment(Qt.AlignCenter)
        self.compute_placeholder.setWordWrap(True)
        self.scene_stack.addWidget(self.schematic_plot)
        self.scene_stack.addWidget(self.compute_placeholder)
        sv.addWidget(self.scene_stack)
        self.scene_tools = SceneTools()
        scene_toolbar = self.scene_tools.main
        self.scene_caption = QLabel("2D 光路 · r86 示意")
        self.scene_caption.setWordWrap(True)
        self.scene_caption.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.quick_display = button("3D", self.switch_display)
        self.quick_display.setToolTip("直接切换二维与三维光路，保留计算结果")
        scene_toolbar.addWidget(self.quick_display)
        scene_toolbar.addWidget(self.scene_caption, 1)
        self._build_environment_menu(scene_toolbar)
        self.play_button = button("播放传播", self.toggle_play)
        scene_toolbar.addWidget(self.play_button)
        self.side_view = button("侧视焦区", lambda: self._scene_action("side_view"))
        self.front_view = button("正看光斑", lambda: self._scene_action("toggle_observer"))
        self.front_view.setToolTip("正对当前屏幕查看强度，切面时自动跟随。再次点击返回原视角。")
        self.scene_tools.views.addWidget(self.side_view)
        self.scene_tools.views.addWidget(self.front_view)
        self.reset_view_button = button("光路总览", self.reset_scene_view)
        self.scene_tools.views.addWidget(self.reset_view_button)
        self.scene_tools.views.addWidget(button("场景截图",self.screenshot))
        sv.insertWidget(0, self.scene_tools)
        main_views.addWidget(self.scene_frame)
        self.tabs = QTabWidget()
        self.spot_plot, self.profile_plot = PlotCanvas(), PlotCanvas()
        self.surface_plot = PlotCanvas(surface=True)
        self.tabs.addTab(self.spot_plot, "光斑")
        self.tabs.addTab(self.profile_plot, "剖面")
        self.tabs.addTab(self.surface_plot, "强度曲面")
        self.energy_plot = PlotCanvas()
        self.energy_request = EnergyRequest(self.analysis,self.energy_plot,"energy")
        self.tabs.addTab(self.energy_plot, "包围能量")
        self.phase_plot = PlotCanvas()
        self.tabs.addTab(self.phase_plot, "相位")
        self.tabs.setTabToolTip(4, "按当前观察面在 CPU 重算复场，低于峰值 −60 dB 的区域隐藏。")
        self.tabs.setMinimumWidth(300)
        self.tabs.currentChanged.connect(self.draw_plane)
        self.tabs.setCornerWidget(button("导出此图", lambda: self.start_image_export(PLANE_KEYS[self.tabs.currentIndex()])))
        main_views.addWidget(self.tabs)
        main_views.setSizes([590, 530])
        return main_views

    def _build_observer(self):
        observer = QHBoxLayout()
        observer.addWidget(QLabel("观察屏 z"))
        self.plane_slider = QSlider(Qt.Horizontal)
        self.plane_slider.setRange(0, 64)
        self.plane_slider.setAccessibleName("观察屏位置")
        self.plane_slider.valueChanged.connect(self.request_plane_draw)
        self.plane_slider.sliderReleased.connect(self.finish_plane_drag)
        observer.addWidget(self.plane_slider, 1)
        self.plane_label = QLabel("— mm")
        self.plane_label.setMinimumWidth(155)
        observer.addWidget(self.plane_label)
        self.lock_scale = QCheckBox("全程同标尺")
        self.lock_scale.setToolTip("光斑、剖面、强度曲面与三维观察屏共用视野和所有已保存面的最高强度。"
                                  "包围能量、相位和三维等值面维持各自定义。")
        self.lock_scale.toggled.connect(self.draw_plane)
        observer.addWidget(self.lock_scale)
        self.log_scale = QCheckBox("对数光斑")
        self.log_scale.toggled.connect(self.draw_plane)
        observer.addWidget(self.log_scale)
        observer.addWidget(button("定位最小光斑", self.locate_focus))
        self.observer_bar = QWidget()
        self.observer_bar.setObjectName("observer")
        self.observer_bar.setLayout(observer)

    def _build_analysis_tabs(self):
        self.bottom = QTabWidget()
        self.beam_plot, self.scan_plot = PlotCanvas(), PlotCanvas()
        self.beam_plot.mpl_connect("button_press_event", self.pick_observer)
        self.bottom.addTab(self.beam_plot, "轴向传播")
        self.bottom.addTab(self.scan_plot, "扫描曲线")
        self.scan_table = ScanTable()
        self.scan_plot.mpl_connect("button_press_event", self.pick_scan_point)
        self.scan_table.currentCellChanged.connect(self.select_scan_point)
        self.bottom.addTab(self.scan_table, "扫描数据")
        compare_panel = QWidget()
        compare_layout = QVBoxLayout(compare_panel)
        compare_controls = QHBoxLayout()
        self.baseline_label = QLabel("尚未固定方案 A")
        compare_controls.addWidget(self.baseline_label, 1)
        compare_controls.addWidget(button("固定当前为 A", self.pin_baseline))
        compare_controls.addWidget(button("清除 A", self.clear_baseline))
        self.compare_mode = RefinedComboBox()
        self.compare_mode.addItems(["共用观察面", "各自最小光斑面"])
        self.compare_mode.currentIndexChanged.connect(
            lambda _: self.compare_results() if self.comparison is not None else None)
        compare_controls.addWidget(self.compare_mode)
        self.compare_button = button("计算 B 并比较", self.compare_results, True)
        compare_controls.addWidget(self.compare_button)
        self.compare_view = RefinedComboBox()
        self.compare_view.addItems(["光斑", "剖面", "包围能量"])
        self.compare_axis_limits = [{}, {}, {}]
        self.compare_view.currentIndexChanged.connect(self.draw_comparison)
        compare_controls.addWidget(self.compare_view)
        compare_layout.addLayout(compare_controls)
        self.compare_details = WrappingLabel("")
        compare_layout.addWidget(self.compare_details)
        self.compare_plot = PlotCanvas()
        self.compare_request = EnergyRequest(self.analysis,self.compare_plot,"compare_energy")
        compare_layout.addWidget(self.compare_plot, 1)
        self.compare_tab = self.bottom.addTab(compare_panel, "A/B 对比")
        longitudinal_panel = QWidget()
        longitudinal_layout = QVBoxLayout(longitudinal_panel)
        longitudinal_tools = QHBoxLayout()
        self.longitudinal_axis = RefinedComboBox()
        self.longitudinal_axis.setAccessibleName("纵向截面")
        for title, key in (("x–z 中心剖面", "x"), ("y–z 中心剖面", "y"), ("沿 y 积分投影", "integral")):
            self.longitudinal_axis.addItem(title, key)
        self.longitudinal_axis.setToolTip("积分投影可避开中心暗纹，需读取所有观察面。")
        longitudinal_tools.addWidget(self.longitudinal_axis)
        longitudinal_tools.addWidget(button("生成纵向强度图", self.show_longitudinal))
        self.longitudinal_note = QLabel("点击热图可定位观察屏")
        self.longitudinal_note.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.longitudinal_note.setToolTip("点击已生成的纵向图可定位观察面")
        longitudinal_tools.addWidget(self.longitudinal_note, 1)
        longitudinal_layout.addLayout(longitudinal_tools)
        self.longitudinal_plot = PlotCanvas()
        self.longitudinal_plot.mpl_connect("button_press_event", self.locate_longitudinal_plane)
        longitudinal_layout.addWidget(self.longitudinal_plot, 1)
        self.bottom.addTab(longitudinal_panel, "纵向强度")
        self.bottom.setCornerWidget(button("导出本页", lambda: self.export_bottom(background=True)))
        self.workspace_pages = {1: 0, 2: 1}
        self.bottom.currentChanged.connect(lambda _: self.update_workspace_views())
        self.bottom.setMinimumHeight(200)

    def _build_exports(self, rv):
        exports = QHBoxLayout()
        self.field_state = "尚未计算"
        self.result_state = QLabel(self.field_state)
        self.result_state.setStyleSheet("color:#475569;")
        exports.addWidget(self.result_state, 1)
        self.export_csv_button = button("导出传播数据", lambda: self.export_data(background=True))
        exports.addWidget(self.export_csv_button)
        self.export_target = RefinedComboBox()
        self.export_target.setAccessibleName("导出图像类型")
        self.export_target.addItem("当前光斑分析", "current")
        for key, label in PLOT_LABELS.items():
            self.export_target.addItem(label, key)
        exports.addWidget(self.export_target)
        self.export_image_button = button("导出图片", lambda: self.start_image_export(self.export_target.currentData()))
        self.stop_export_button = button("取消导出", self.cancel_export)
        self.stop_export_button.hide()
        exports.addWidget(self.export_image_button)
        exports.addWidget(self.stop_export_button)
        rv.addLayout(exports)

    def change_workspace(self, index):
        """共享输入和结果，只切换任务布局，不触发重新求解。"""
        self.refresh_result_state()
        self.scan_panel.setVisible(index == 2)
        self.field_header.setVisible(index != 2)
        self.design_header.setVisible(index == 0)
        self.scan_review.setVisible(index == 2)
        if index == 2:
            self._previous_export = self.export_target.currentData()
            self.export_target.setCurrentIndex(self.export_target.findData("scan"))
        elif getattr(self, "_previous_export", None) is not None:
            if self.export_target.currentData() == "scan":
                self.export_target.setCurrentIndex(self.export_target.findData(self._previous_export))
            self._previous_export = None
        self.source_panel.setVisible(index != 2)
        self.element_panel.setVisible(index != 2)
        self.sync_workspace_tabs()

    def sync_workspace_tabs(self):
        """每个工作区记住自己的分析页，仅计算时临时切到扫描表。"""
        workspace = self.workspace.currentIndex()
        compute_only = self.display_mode.currentData() == "none"
        if workspace == 2:
            pages = (2,) if compute_only else (1, 2)
        else:
            pages = () if compute_only else (0, self.compare_tab, 4)
        with QSignalBlocker(self.bottom):
            for page in pages:
                self.bottom.setTabVisible(page, True)
            if pages:
                selected = self.workspace_pages.get(workspace, 0)
                self.bottom.setCurrentIndex(selected if selected in pages else pages[0])
            for page in range(self.bottom.count()):
                if page not in pages:
                    self.bottom.setTabVisible(page, False)
        self.update_workspace_views()

    def update_workspace_views(self):
        if not hasattr(self, "main_views"):
            return
        index = self.workspace.currentIndex()
        compute_only = self.display_mode.currentData() == "none"
        page = self.bottom.currentIndex()
        expanded = index == 0 and self.expand_scene.isChecked() and not compute_only
        self.expand_scene.setEnabled(not compute_only)
        self.expand_scene.setText("并排看图" if expanded else "放大光路")
        comparing = index == 1 and not compute_only and page == self.compare_tab
        self.metrics_bar.setVisible(not expanded and not comparing)
        self.tabs.setVisible(not compute_only and not expanded)
        if index in self.workspace_pages and not compute_only:
            self.workspace_pages[index] = page
        export = self.bottom.cornerWidget()
        export.setVisible(page != 2)
        export.setText("导出扫描图" if index == 2 else "导出本页")
        show_upper = index == 0 or (index == 1 and (compute_only or self.bottom.currentIndex() != self.compare_tab))
        self.scene_frame.setVisible(index == 0 or (index == 1 and compute_only))
        self.bottom.setVisible(index == 2 or (index == 1 and not compute_only))
        self.upper_view.setVisible(show_upper)
        self.main_views.setVisible(show_upper)
        self.axis_summary.setVisible(index == 1 and not comparing)
        self.observer_bar.setVisible(index != 2)
        can_play = index == 0 and not compute_only
        self.play_button.setEnabled(can_play)
        if not can_play and self.play_timer.isActive():
            self.play_timer.stop()
            self.play_button.setText("播放传播")
        self.export_csv_button.setText("导出扫描表" if index == 2 else "导出传播数据")
        if self.result is not None:
            self.draw_plane()
            if self._showing_pair_energy():
                a,_,b,_,_ = self.comparison
                if EnergyRequest.large(a,b):
                    self.draw_comparison()
            else:
                self.compare_request.clear()

    def switch_display(self):
        if self.scene_loader.requested:
            self.scene_loader.cancel()
            self.quick_display.setText("切到 3D")
            self.scene_caption.setText("点击光路定位观察屏")
            self.status.setText("已取消切换，继续使用二维光路。")
            return
        target = "3d" if self.display_mode.currentData() == "2d" else "2d"
        self.display_mode.setCurrentIndex(self.display_mode.findData(target))

    def pick_observer(self, event):
        """点击光路或传播曲线，定位距离最近的已计算观察面。"""
        if self.result is None or event.inaxes is None or event.button != 1 or event.xdata is None:
            return
        if event.inaxes is self.schematic_plot.ax:
            picked = self.schematic_plot.element_at(event)
            if picked is not None:
                self._pick_component(picked)
                return
        if event.inaxes in self.schematic_plot.data_axes() + self.beam_plot.data_axes():
            self.plane_slider.setValue(int(np.argmin(abs(self.result.z - event.xdata * 1e-3))))

    def _build_environment_menu(self, toolbar):
        """环境只控制显示。这里不导入三维库，二维启动仍然按需加载。"""
        self.environment_button = QPushButton("环境")
        self.environment_button.setAccessibleName("选择三维环境")
        self.environment_button.setCursor(Qt.PointingHandCursor)
        self.environment_button.setStyleSheet("QPushButton{padding:6px 17px 6px 8px;color:#075b63;"
                                              "background:#e8f6f5;border-color:#abd8d7;}"
                                              "QPushButton:hover{background:#ceeeeb;}")
        menu = QMenu(self.environment_button)
        menu.setStyleSheet("QMenu{background:#fff;border:1px solid #c4d6e3;padding:5px;}"
                           "QMenu::item{padding:8px 28px;border-radius:4px;color:#1c3d58;}"
                           "QMenu::item:selected{background:#e4f3f6;}")
        self.environment_group = QActionGroup(menu)
        self.environment_actions = {}
        for key,label in (("lab","明亮实验台"),("night","暗场实验台"),("plain","简洁背景")):
            option = menu.addAction(label)
            option.setCheckable(True)
            option.setData(key)
            self.environment_group.addAction(option)
            self.environment_actions[key] = option
        self.environment_button.setMenu(menu)
        saved = self.settings.value("scene_environment","lab") if self.settings is not None else "lab"
        self._select_environment(self.environment_actions.get(str(saved),self.environment_actions["lab"]))
        self.environment_group.triggered.connect(self._select_environment)
        toolbar.addWidget(self.environment_button)

    def _select_environment(self, action):
        action.setChecked(True)
        self.scene_environment = action.data()
        self.environment_button.setToolTip("当前为"+action.text()+"。环境只改变画面，保留光场和视角。")
        if self.scene is not None:
            self._scene_action("set_environment",self.scene_environment)
            if self.scene is not None and self.settings is not None:
                self.settings.setValue("scene_environment",self.scene_environment)

    def reset_scene_view(self):
        self._scene_action("reset_view")

    def _scene_action(self, action, *args, **kwargs):
        """图形环境失效时保留光场及操作位置，切回二维后仍能继续工作。"""
        if self.scene is None:
            return
        try:
            getattr(self.scene, action)(*args, **kwargs)
            if action in ("toggle_observer","side_view","reset_view"):
                self.front_view.setText("返回光路" if self.scene.facing_observer else "正看光斑")
        except Exception as exc:
            self._scene_failed(exc)

    def release_memory_cache(self):
        """显式释放可重建的结果和显卡缓存，保留当前计算结果供查看与导出。"""
        if self.job and self.job.isRunning():
            self.status.setText("请等待当前计算完成后清空缓存。")
            return
        self.result_cache.clear()
        self.clear_baseline()
        self.longitudinal_result = None
        # 清空已缓存结果不应取消正在为可见窗口重建的相位。
        self.stop_analysis("longitudinal")
        self.longitudinal_data = None
        self.longitudinal_plot.clear_data()
        cp = sys.modules.get("cupy")
        if cp is not None:
            try:
                cp.fft.config.get_plan_cache().clear()
                cp.get_default_memory_pool().free_all_blocks()
                cp.get_default_pinned_memory_pool().free_all_blocks()
            except RuntimeError:
                self.status.setText("结果缓存已清空；部分 CUDA 缓存未能释放。")
                return
        self.update_sampling_info()
        self.status.setText("已清空缓存和方案 A，保留当前结果；系统和驱动可能保留部分内存。")

    def _show_loaded_scene(self):
        if not self.closing:
            self.display_mode.setCurrentIndex(self.display_mode.findData("3d"))

    def _scene_failed(self, message):
        if self.closing:
            return
        with QSignalBlocker(self.display_mode):
            self.display_mode.setCurrentIndex(self.display_mode.findData("2d"))
        self.apply_display_mode()
        reason = str(message).replace("\n", " ")[:180]
        self.status.setText("三维场景不可用，已回到二维光路。"+reason)

    def apply_display_mode(self, *_, immediate=False):
        """按需创建三维上下文；退出三维时释放场景，计算模式不自动绘图。"""
        mode = self.display_mode.currentData()
        if self.settings is not None:
            # 进入三维前写入安全启动方式。仅在正常退出并释放图形环境后恢复三维偏好。
            self.settings.setValue("display_mode", "2d" if mode == "3d" else mode)
            if mode == "3d":
                self.settings.sync()
        if (mode == "3d" and self.scene is None and not immediate
                and self.scene_loader.factory is None):
            # 等待期间保留二维画布及观察屏操作。依赖可用后才切换控件。
            with QSignalBlocker(self.display_mode):
                self.display_mode.setCurrentIndex(self.display_mode.findData("2d"))
            self.apply_display_mode()
            self.quick_display.setText("取消加载")
            self.scene_caption.setText("正在加载三维组件…")
            self.scene_loader.request()
            return
        self.scene_loader.cancel()
        if mode != "3d" and self.scene is not None:
            old, self.scene = self.scene, None
            # 已失效的 Qt 控件可能抛出 RuntimeError，仍应继续释放后续资源。
            with suppress(RuntimeError):
                self.scene_stack.removeWidget(old.interactor)
            old.result = None
            for release in (old.clear, old.close, old.deleteLater):
                with suppress(RuntimeError):
                    release()
        if mode == "3d":
            if self.scene is None:
                try:
                    factory = self.scene_loader.factory or import_scene()
                    self.scene_loader.factory = factory
                    self.scene = factory(self.scene_stack)
                    self.scene.element_picked.connect(self._pick_component)
                    self.front_view.setText("正看光斑")
                    self.scene_stack.addWidget(self.scene.interactor)
                    if self.scene_environment!="lab":
                        self.scene.set_environment(self.scene_environment)
                    if self.result is not None:
                        self.scene.set_result(self.result, scale=self._display_scale(),
                                              index=self.plane_slider.value(),
                                              options=(self.log_scale.isChecked(), self.spot_render.isChecked()))
                        self._sync_selection()
                except Exception as exc:
                    self._scene_failed(exc)
                    return
            self.scene_stack.setCurrentWidget(self.scene.interactor)
        else:
            self.scene_stack.setCurrentWidget(self.schematic_plot if mode == "2d" else self.compute_placeholder)
        self.sync_workspace_tabs()
        if mode != self.display_mode.currentData():
            # 首帧绘制失败时，内层调用已重建二维工具栏。
            return
        for control in (self.side_view, self.front_view, self.reset_view_button, self.environment_button):
            control.setVisible(mode == "3d")
            control.setEnabled(mode == "3d")
        if mode == "none":
            self.stop_analysis()
            self.phase_data = self.phase_index = None
            self.phase_plot.clear_data()
        self.quick_display.setText("切到 3D" if mode == "2d" else "切到 2D")
        self.scene_caption.setText({"3d":"", "2d":"点选元件，或点击空白处定位观察屏", "none":"仅计算"}[mode])
        self.scene_tools.reflow()
        if mode == "none":
            for plot in (self.schematic_plot, self.spot_plot, self.profile_plot, self.surface_plot,
                         self.energy_plot, self.beam_plot, self.scan_plot, self.compare_plot, self.longitudinal_plot):
                plot.clear_data()
        else:
            if self.scan_rows and not self.scan_plot.figure.axes:
                kind = ScanPlan(*self.scan_options).kind(self.scan_project)
                self.scan_plot.scanning(self.scan_rows, kind)
                self.scan_plot.mark_scan_point(self.scan_review.index)
            if self.longitudinal_result is not None and not self.longitudinal_plot.figure.axes:
                self.draw_longitudinal()
        if mode != "none" and self.comparison is not None:
            if self.comparison[-1] != self.compare_mode.currentText():
                self.compare_results()
            else:
                self.draw_comparison()
        if hasattr(self, "project_name"):
            self.update_sampling_info()

    def mark_dirty(self, *_):
        if not self.loading:
            self.update_sampling_info()
            self.revision += 1
            if self.scan_rows:
                self.update_scan_context()
            try:
                self.dirty = (self.result is None or self.read_project(validate=False) != self.result_request_project
                              or self.backend_choice.currentData() != self.result_request_backend)
            except ValueError:
                self.dirty = True
            self._sync_selection()
            self.compare_revision = None
            if hasattr(self, "diagnostic_button"):
                self.refresh_diagnosis()
            if hasattr(self, "compare_button"):
                self.compare_button.setText("计算 B 并比较")
                self.clear_comparison()
            if hasattr(self, "result_state"):
                if self.result is not None and not self.dirty:
                    quality = "快速预览" if self.result.provenance.get("quality") == "preview" else "完整计算"
                    self.refresh_result_state(quality + " · 参数已恢复 · 显示已计算结果")
                else:
                    self.refresh_result_state("参数已修改 · 当前图为上次结果" if self.result is not None else "参数已修改 · 尚无光场结果")
            if hasattr(self, "auto_preview") and self.auto_preview.isChecked():
                self.pending_preview = True
                self.preview_timer.start()
                if self.job and self.job.isRunning() and self.job.kind in ("simulate", "preview"):
                    self.job.cancel.set()

    def change_preview_detail(self, enabled):
        if self.settings is not None:
            self.settings.setValue("detail_preview", enabled)
        self.update_sampling_info()
        if self.closing or not self.auto_preview.isChecked():
            return
        if self.job and self.job.kind == "preview" and self.job.isRunning():
            self.job.cancel.set()
        elif self.result is not None and self.result.provenance.get("quality") != "preview" and not self.dirty:
            return
        elif self.job and self.job.isRunning():
            return
        self.pending_preview = True
        self.preview_timer.start()

    def preview_toggled(self, enabled):
        if enabled:
            current_job = (self.job and self.job.isRunning() and self.job.revision == self.revision
                           and self.job.kind in ("simulate", "preview") and not self.job.cancel.is_set())
            if (self.result is None or self.dirty) and not current_job:
                self.pending_preview = True
                self.preview_timer.start()
        else:
            self.preview_timer.stop()
            self.pending_preview = False
            if self.job and self.job.isRunning() and self.job.kind == "preview":
                self.job.cancel.set()

    def request_preview(self):
        if self.closing or not self.auto_preview.isChecked():
            return
        self.pending_preview = True
        # 工作线程退出至 finished 槽执行期间，扫描表和收敛报告仍在事件队列中。
        if self._awaiting_delivery is None and not self.pending_full:
            self.launch_job("preview", automatic=True)

    def forget_loaded_value(self, widget):
        if not self.loading and self.loaded_values.pop(widget, None) is not None:
            self.mark_dirty()

    def fill_project(self, p):
        p.validate()
        for widget, field, label, scale, unit in self.source_fields:
            value = getattr(p, field) * scale
            if not widget.minimum() - 1e-10 <= value <= widget.maximum() + 1e-10:
                raise ValueError(f"{label}为 {value:g} {unit}，允许范围为 "
                                 f"{widget.minimum():g}—{widget.maximum():g} {unit}")
        self.loading = True
        try:
            self.loaded_values = {widget: getattr(p, field) for widget, field, *_ in self.source_fields}
            self.project_name = p.name
            if self.presets.findText(p.name) >= 0:
                self.presets.setCurrentText(p.name)
            for widget, field, _, scale, _ in self.source_fields:
                widget.setValue(getattr(p, field) * scale)
            for axis, editor in self.manual_m2_inputs.items():
                value = getattr(p, f"input_m2_{axis}")
                editor.setText("" if value is None else str(value))
            self.probe_edit.setText(millimeters(p.probe_z) if p.probe_z is not None else "")
            self.samples.setValue(p.samples)
            self.memory_limit.setValue(p.memory_limit_mib)
            self.focus_refinement.setValue(p.focus_refinement)
            self.grid.setCurrentText(str(p.grid))
            self.storage_mode.setCurrentIndex(self.storage_mode.findData(p.storage_mode))
            for key in MODE_PRESET_KEYS:
                if mode_preset(key) == p.modes:
                    self.mode_preset.setCurrentIndex(self.mode_preset.findData(key))
                    break
            else:
                self.mode_preset.setCurrentIndex(-1)
            self.mode_table.setRowCount(0)
            for mode in p.modes:
                self.add_mode(mode)
            self.table.setRowCount(0)
            for e in p.elements:
                self.insert_element(e)
            if p.elements:
                first = next((i for i, e in enumerate(p.elements) if e.enabled and e.kind == "lens"), 0)
                self.table.selectRow(first)
        finally:
            self.loading = False
        self.refresh_targets()
        self.update_element_hint()
        self.saved_project = self.read_project(validate=False)
        self.mark_dirty()

    def update_sampling_info(self, *_):
        if self.loading or not hasattr(self, "table") or not hasattr(self, "memory_info"):
            return
        dx = self.window_size.value() * 1000 / int(self.grid.currentText())
        dz = self.length.value() / (self.samples.value() - 1)
        detail = "清晰预览最高 512²，超预算回落至 256×256" if self.detail_preview.isChecked() else "轻量预览最高 256×256，最多 33 个基础面"
        self.sampling_info.setText(f"完整计算：Δx={dx:.3f} μm，Δz={dz:.3f} mm。\n{detail}。")
        try:
            p = self.read_project(validate=False)
            if (not np.isfinite(p.length) or p.length <= 0
                    or (p.probe_z is not None and not 0 <= p.probe_z <= p.length)
                    or any(not np.isfinite(e.z) or (e.enabled and not 0 <= e.z <= p.length)
                           for e in p.elements)):
                raise ValueError()
            estimate = estimate_memory(p)
        except (ValueError, AttributeError):
            self.memory_info.setText("请完成有效的参数输入后查看内存估算。")
            return
        system = system_memory()
        fmt = format_memory
        cpu = f"{fmt(estimate['cpu_increment_low_bytes'])}—{fmt(estimate['cpu_increment_high_bytes'])}"
        host = f"{fmt(estimate['cuda_host_low_bytes'])}—{fmt(estimate['cuda_host_high_bytes'])}"
        device = f"{fmt(estimate['cuda_device_low_bytes'])}—{fmt(estimate['cuda_device_high_bytes'])}"
        message = (f"结果数据：{fmt(estimate['result_bytes'])} / RAM 预算 {fmt(p.memory_limit_mib * 1024**2)}\n"
                   f"存储：{'磁盘缓存' if estimate['storage_mode'] == 'disk' else 'RAM'}；写入批次约 {fmt(estimate['resident_result_bytes'])}\n"
                   f"磁盘文件：{fmt(estimate['disk_bytes'])}（文件页缓存由系统管理）\n"
                   f"CPU 计算新增 RAM 约 {cpu}\nCUDA 计算新增 RAM 约 {host}\nCUDA 显存工作区约 {device}\n"
                   f"当前进程 RAM：{fmt(system['process_bytes'])}\n"
                   f"系统可用 RAM：{fmt(system['available_bytes'])} / 总量 {fmt(system['total_bytes'])}")
        message += f"\n显示：{self.display_mode.currentText()}"
        if self.display_mode.currentData() == "3d":
            message += "\n3D 场景/帧缓冲额外占用 RAM 和显存，可改为 2D 或仅计算。"
        if system["process_bytes"] is not None:
            message += f"\nCPU 进程峰值估计约 {fmt(system['process_bytes'] + estimate['cpu_increment_high_bytes'])}"
        if p.storage_mode == "ram" and estimate["result_bytes"] > p.memory_limit_mib * 1024**2:
            message += "\n结果超出上限：提高上限或减少采样后才能完整计算。"
            color = "#b91c1c"
        elif system["available_bytes"] is not None and estimate["cpu_increment_high_bytes"] > system["available_bytes"]:
            message += "\nCPU 估算超过当前可用 RAM，可能内存不足。"
            color = "#92400e"
        else:
            message += "\n运行范围为估算；保留旧结果、A/B、缓存与绘图会额外占用。"
            color = "#334155"
        self.memory_info.setText(message)
        style = f"color:{color};font-size:11px;"
        if self.memory_info.styleSheet() != style:
            self.memory_info.setStyleSheet(style)

    def add_mode(self, mode):
        row = self.mode_table.rowCount()
        if row >= 8:
            return
        self.mode_table.insertRow(row)
        family = RefinedComboBox()
        family.addItems(["HG", "LG"])
        family.setCurrentText(mode.family)
        family.currentTextChanged.connect(self.mark_dirty)
        self.mode_table.setCellWidget(row, 0, family)
        for col, value in enumerate((mode.n, mode.m, mode.amplitude, mode.phase_deg), 1):
            self.mode_table.setItem(row, col, QTableWidgetItem(str(value)))
        self.mark_dirty()

    def remove_mode(self):
        row = self.mode_table.currentRow()
        if row >= 0 and self.mode_table.rowCount() > 1:
            self.mode_table.removeRow(row)
            self.mark_dirty()

    def apply_mode_preset(self):
        key = self.mode_preset.currentData()
        if key is None:
            return
        self.loading = True
        self.mode_table.setRowCount(0)
        for mode in mode_preset(key):
            self.add_mode(mode)
        self.loading = False
        self.mark_dirty()

    def insert_element(self, e):
        self.table.set_element(self.table.rowCount(), e)
        if not self.loading:
            self.table.selectRow(self.table.rowCount()-1)
            self.update_element_hint()
            self.mark_dirty()

    def update_element_hint(self):
        if not self.loading:
            self.element_hint.setText(self.table.description())
            self.element_editor.refresh()
            self._sync_selection()

    def edit_element(self):
        row = self.table.selected_index()
        if row < 0:
            return
        try:
            dialog = ElementDialog(self, self.read_project(validate=False), row)
        except ValueError as exc:
            self.show_error(str(exc))
            return
        if dialog.exec() and dialog.element is not None:
            self.apply_element(row, dialog.element)
        dialog.deleteLater()

    def apply_element(self, row, element):
        target = self.scan_target.currentData()
        follow = self.scan_default_range == (self.scan_low.value(), self.scan_high.value())
        self.table.set_element(row, element)
        self.table.selectRow(row)
        self.refresh_targets(keep_row=target)
        if target == row and follow:
            self.scan_defaults()
        self.update_element_hint()
        self.mark_dirty()

    def design_lens(self):
        if self.job and self.job.isRunning() and self.job.kind != "preview":
            self.status.setText("请等待当前任务完成或取消后再反求焦距。")
            return
        try:
            project = self.read_project()
        except ValueError as exc:
            self.show_error(str(exc))
            return
        dialog = DesignDialog(self, project)
        if dialog.exec() and dialog.choice is not None:
            row = dialog.design.lens_index
            element = project.elements[row]
            focal = dialog.choice.focal_length
            if focal is None:
                element.enabled = False
            else:
                element.value = focal
            with QSignalBlocker(self.probe_edit), QSignalBlocker(self.scan_probe):
                self.probe_edit.setText(millimeters(dialog.design.target_z))
                self.scan_probe.setText(self.probe_edit.text())
            self.apply_element(row, element)
            self.workspace.setCurrentIndex(0)
            self.compute()
        dialog.deleteLater()

    def read_project(self, validate=True):
        modes = []
        try:
            for row in range(self.mode_table.rowCount()):
                modes.append(Mode(self.mode_table.cellWidget(row, 0).currentText(),
                                  int(self.mode_table.item(row, 1).text()), int(self.mode_table.item(row, 2).text()),
                                  float(self.mode_table.item(row, 3).text()), float(self.mode_table.item(row, 4).text())))
        except (ValueError, AttributeError) as exc:
            raise ValueError("模式阶数须为整数，振幅与相位须为数值") from exc
        elements = self.table.read_elements()
        try:
            text = self.probe_edit.text().strip()
            probe = float(Decimal(text).scaleb(-3)) if text else None
            if probe is not None and not np.isfinite(probe):
                raise ValueError()
        except (ValueError, DecimalException, OverflowError) as exc:
            raise ValueError("指定观察面请输入有限的 z 坐标，单位为 mm，或留空") from exc
        source = [self.loaded_values[widget] if widget in self.loaded_values else
                  float(Decimal(str(widget.value())) / int(scale))
                  for widget, _, _, scale, _ in self.source_fields]
        manual_m2 = {}
        for axis, editor in self.manual_m2_inputs.items():
            entry = editor.text().strip()
            try:
                manual_m2[f"input_m2_{axis}"] = float(entry) if entry else None
            except ValueError as exc:
                raise ValueError(f"入射 M² {axis} 请输入数值或留空") from exc
        project = Project(self.project_name, *source,
                       int(self.grid.currentText()), self.samples.value(), elements, self.focus_refinement.value(),
                       modes=modes, memory_limit_mib=self.memory_limit.value(), storage_mode=self.storage_mode.currentData(),
                       probe_z=probe, **manual_m2)
        return project.validate() if validate else project

    def add_element(self, kind):
        if self.table.rowCount() >= MAX_ELEMENTS:
            self.status.setText(f"最多支持 {MAX_ELEMENTS} 个元件，请先移除一个元件。")
            return
        selected = self.scan_target.currentData()
        prefix = "L" if kind == "lens" else "A"
        used = {self.table.item(row, 3).text() for row in range(self.table.rowCount())}
        n = 1
        while prefix + str(n) in used:
            n += 1
        self.insert_element(Element(kind, min(.1, self.length.value()/2000),
                                    .1 if kind == "lens" else .001, prefix + str(n)))
        self.refresh_targets(keep_row=selected)

    def remove_element(self):
        row = self.table.currentRow()
        if row >= 0:
            selected = self.scan_target.currentData()
            if selected == row:
                selected = None
            elif selected is not None and selected > row:
                selected -= 1
            self.table.removeRow(row)
            self.update_element_hint()
            self.mark_dirty()
            self.refresh_targets(keep_row=selected)

    def refresh_targets(self, *, keep_row=None):
        blocked = self.scan_target.blockSignals(True)
        try:
            self.scan_target.clear()
            for i in range(self.table.rowCount()):
                enabled = self.table.item(i, 4)
                if enabled is not None and enabled.checkState() == Qt.Checked:
                    self.scan_target.addItem(self.scan_target_label(i), i)
            index = self.scan_target.findData(keep_row) if keep_row is not None else -1
            if index >= 0:
                self.scan_target.setCurrentIndex(index)
        finally:
            self.scan_target.blockSignals(blocked)
        if index < 0:
            self.scan_defaults()
        self.scan_button.setEnabled(self.scan_target.count() > 0 and not self.cancel_button.isEnabled())

    def scan_target_label(self, row):
        return f"{row + 1} · {self.table.item(row, 3).text()} / {self.table.item(row, 0).text()}"

    def element_changed(self, item):
        if not self.loading:
            self.update_element_hint()
        if not self.loading and item.column() == 4:
            self.refresh_targets(keep_row=self.scan_target.currentData())
        if not self.loading and item.column() in (1, 2, 3, 5):
            index = self.scan_target.findData(item.row())
            if item.column() == 3 and index >= 0:
                self.scan_target.setItemText(index, self.scan_target_label(item.row()))
            elif (item.column() == {"z": 1, "value": 2, "clear_diameter": 5}.get(self.scan_parameter.currentData())
                  and index >= 0 and index == self.scan_target.currentIndex()
                  and self.scan_default_range == (self.scan_low.value(), self.scan_high.value())):
                self.scan_defaults()
        self.mark_dirty()

    def scan_defaults(self, *_):
        i = self.scan_target.currentData()
        if i is None or not self.table.item(i, 2):
            with QSignalBlocker(self.scan_parameter):
                self.scan_parameter.clear()
            return
        lens = self.table.item(i, 0).text() == "透镜"
        kind = "lens" if lens else "aperture"
        if self.scan_parameter.itemText(0) != PARAMETERS[kind]:
            with QSignalBlocker(self.scan_parameter):
                self.scan_parameter.clear()
                self.scan_parameter.addItem(PARAMETERS[kind], "value")
                if lens:
                    self.scan_parameter.addItem(PARAMETERS["clear_diameter"], "clear_diameter")
                self.scan_parameter.addItem(PARAMETERS["z"], "z")
        parameter = self.scan_parameter.currentData()
        try:
            if parameter == "z":
                value = float(self.table.item(i, 1).text())
                length = self.length.value()
                a, b = max(0., value - .2*length), min(length, value + .2*length)
            else:
                if parameter == "clear_diameter":
                    text = self.table.item(i, 5).text().strip()
                    value = float(text) if text else 2 * self.waist.value()
                else:
                    value = float(self.table.item(i, 2).text())
                a, b = sorted([value*.5, value*1.5])
            if not np.isfinite([a, b]).all():
                return
            limit = max(1e6, abs(a), abs(b))
            self.scan_low.setRange(-limit, limit)
            self.scan_high.setRange(-limit, limit)
            self.scan_low.setValue(a)
            self.scan_high.setValue(b)
            self.scan_default_range = (self.scan_low.value(), self.scan_high.value())
        except ValueError:
            pass

    def load_preset(self):
        if self.job and self.job.isRunning() and self.job.kind != "preview":
            self.status.setText("请等待当前任务完成或取消后再加载案例。")
            return
        if not self.confirm_project_replacement():
            return
        self.fill_project(preset(self.presets.currentText()))
        self.compute()

    def launch_job(self, kind, options=None, automatic=False):
        if self.job and self.job.isRunning():
            return
        if self.job:
            # finished 信号入队与线程 TLS 析构并不同时完成；替换任务引用前也必须等待。
            self.job.wait()
            self.job.release_cuda_cache()
        self.play_timer.stop()
        self.play_button.setText("播放传播")
        try:
            p = self.read_project(validate=kind != "preview")
            actual = preview_project(p, detailed=self.detail_preview.isChecked()) if kind == "preview" else p
        except Exception as exc:
            if automatic:
                self.status.setText("等待有效参数：" + str(exc))
                self.pending_preview = False
            else:
                if kind == "simulate":
                    self.compare_revision = None
                self.show_error(str(exc))
            return
        self.preview_timer.stop()
        self.pending_preview = False
        self.pending_full = None
        self.job = Job(kind, actual, options, self.backend_choice.currentData(), self.revision, self.result_cache)
        self.job.request_project = p
        self.job.completed.connect(self.accept_job_result, Qt.QueuedConnection)
        self.job.failed.connect(self.job_failed, Qt.QueuedConnection)
        self.job.progress.connect(self.job_progress, Qt.QueuedConnection)
        self.job.finished.connect(self.job_finished, Qt.QueuedConnection)
        self.run_button.setEnabled(kind == "preview")
        self.scan_button.setEnabled(False)
        self.update_scan_context(busy=True)
        self.convergence_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.progress.setValue(0)
        self.status.setText({"preview": "预览更新中 · 可继续修改参数",
                             "convergence": "正在比较基准、加密网格、扩大窗口与加密轴向采样 · 仅保留焦面和末面",
                             "scan": "正在逐点扫描 · 仅保留指标和必要观察面"}.get(kind, "完整任务计算中 · 可继续操作视图"))
        self._awaiting_delivery = self.job
        self.job.start()

    def compute(self, *, compare_after=False, observe_at=None, locate_minimum=False):
        running = self.job is not None and self.job.isRunning()
        if running and self.job.kind != "preview":
            self.status.setText("请等待当前任务完成或取消后再计算光场。")
            return
        if compare_after:
            self.compare_revision = self.revision
        self.preview_timer.stop()
        self.pending_preview = False
        if running:
            self.pending_full = {"observe_at": observe_at, "locate_minimum": locate_minimum}
            self.job.cancel.set()
            return
        # 在读取表格之前消费请求。即使输入校验失败，下一次有效编辑也能恢复预览。
        self.pending_full = None
        options = None if observe_at is None else {"observer_z": observe_at}
        if locate_minimum:
            options = {"locate_minimum": True}
        self.launch_job("simulate", options=options)

    def start_scan(self):
        target = self.scan_target.currentData()
        if target is None:
            self.status.setText("请先启用要扫描的元件。")
            return
        low = float(Decimal(str(self.scan_low.value())).scaleb(-3))
        high = float(Decimal(str(self.scan_high.value())).scaleb(-3))
        self.launch_job("scan", (target, low, high, self.scan_count.value(), self.scan_parameter.currentData()))

    def start_convergence(self):
        self.launch_job("convergence")

    def show_convergence_report(self):
        ConvergenceDialog(self, self.last_convergence, self.convergence_text).exec()

    def cancel_job(self):
        self.preview_timer.stop()
        self.pending_preview = False
        self.pending_full = None
        self.compare_revision = None
        if self.job:
            self.job.cancel.set()

    @Slot()
    def job_finished(self):
        job = self.sender()
        if job is None or job is not self.job or self.closing:
            return
        job.wait()
        job.release_cuda_cache()
        self._awaiting_delivery = None
        self.run_button.setEnabled(True)
        self.scan_button.setEnabled(self.scan_target.count() > 0)
        self.convergence_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        self.update_scan_context()
        if not self.closing:
            if self.pending_full:
                request = self.pending_full
                QTimer.singleShot(0, self, lambda: self.compute(**request)
                                  if self.job is job and self.pending_full is request and not self.closing else None)
                return
            if self.compare_revision == self.revision and job.kind == "simulate":
                self.compare_revision = None
                if job.request_project == self.full_project and not self.dirty:
                    self.compare_results()
            if self.pending_preview and self.auto_preview.isChecked() and not self.preview_timer.isActive():
                # 输入合并时间已经到期。只补做这一次，不改写后续输入的等待间隔。
                QTimer.singleShot(0, self, lambda: self._resume_preview(job))

    def _resume_preview(self, job):
        if (not self.closing and self.job is job and self.pending_preview
                and not self.preview_timer.isActive() and not self.pending_full):
            self.request_preview()

    @Slot(int)
    def job_progress(self, value):
        if self.sender() is self.job and self.job is not None and not self.job.cancel.is_set() and not self.closing:
            self.progress.setValue(value)

    @Slot(str)
    def job_failed(self, message):
        if self.sender() is self.job and self.job is not None and not self.closing:
            self.report_job_failure(message)

    def report_job_failure(self, message):
        if not self.pending_full:
            self.compare_revision = None
        self.status.setText(message)
        if "已取消" not in message and self.job.kind != "preview":
            self.show_error(message)

    @Slot(object)
    def accept_job_result(self, result):
        job = self.sender()
        if job is None or job is not self.job or self.closing:
            return
        if job.cancel.is_set():
            self.report_job_failure("计算已取消；保留上一次完成的结果")
            return
        self.job_done(result)

    def job_done(self, result):
        if self.job.kind in ("simulate", "preview") and self.job.revision is not None and self.job.revision != self.revision:
            self.status.setText("参数已修改，本次结果已丢弃")
            self.progress.setValue(0)
            return
        if self.job.kind == "scan":
            self._present_scan(result)
        elif self.job.kind == "convergence":
            self._present_convergence(result)
        else:
            self.result_request_project = copy.deepcopy(self.job.request_project)
            self.result_request_backend = self.job.backend
            try:
                self.dirty = self.read_project(validate=self.job.kind != "preview") != self.job.request_project
            except ValueError:
                self.dirty = True
            self.full_project = self.job.request_project.clone() if self.job.kind == "simulate" else None
            self.full_backend = self.job.backend if self.job.kind == "simulate" else None
            self.compare_button.setText("与当前 B 对比" if self.full_project is not None and not self.dirty else "计算 B 并比较")
            self._present_field(result)
            backend = result.provenance.get("backend", {})
            quality = "快速预览 · 未完成精度验证" if self.job.kind == "preview" else "完整计算"
            self.refresh_result_state("参数已修改 · 显示任务快照结果" if self.dirty else
                f"{quality} · N={result.project.grid} · {backend.get('used', 'cpu').upper()}" +
                (" · 复用缓存" if self.job.cache_hit else ""))
            self.result_state.setToolTip(backend.get("reason", ""))
        self.progress.setValue(100)

    def refresh_result_state(self, field_message=None):
        """切换扫描页仅切换显示状态，保留完整计算或预览的质量提示。"""
        if field_message is not None:
            self.field_state = field_message
        message = self.field_state
        if self.workspace.currentIndex() == 2 and self.scan_rows:
            message = "扫描为任务参数快照 · 主场景保留上次光场结果"
        self.result_state.setText(message)

    def _present_scan(self, result):
        self.scan_rows = result
        self.refresh_result_state()
        self.scan_project = self.job.project.clone()
        self.scan_options = self.job.options
        plan = ScanPlan(*self.scan_options)
        kind = plan.kind(self.scan_project)
        source = f"{self.scan_project.elements[plan.index].label} {PARAMETERS[kind]}"
        if self.display_mode.currentData() != "none":
            self.scan_plot.scanning(result, kind)
        self.scan_table.present(result, kind, self.scan_project.probe_z)
        self.scan_review.set_data(result, source, self.scan_project.probe_z is not None)
        self.update_scan_context()
        self.workspace.setCurrentIndex(2)
        self.bottom.setCurrentIndex(2 if self.display_mode.currentData() == "none" else 1)
        counts = [sum(row["status"] == key for row in result) for key in ("ok", "warning", "error")]
        self.status.setText(f"扫描完成 · 成功 {counts[0]} 点 · 警告 {counts[1]} 点 · 失败 {counts[2]} 点")

    def update_scan_context(self, *, busy=None):
        if not self.scan_rows:
            return
        try:
            draft = self.read_project(validate=False)
            stale = draft != self.scan_project and draft != self.scan_review.last_applied
        except (ValueError, AttributeError):
            stale = True
        if busy is None:
            busy = bool(self.job and self.job.isRunning() and self.job.kind != "preview")
        self.scan_review.set_context(stale=stale, busy=busy)

    def select_scan_point(self, row, *_):
        """图、数据表与条件筛选共用一个索引，不改写项目。"""
        if not self.scan_rows:
            return
        index = row if 0 <= row < len(self.scan_rows) else None
        with QSignalBlocker(self.scan_table):
            if index is None:
                self.scan_table.clearSelection()
                self.scan_table.setCurrentCell(-1, -1)
            elif self.scan_table.currentRow() != index:
                self.scan_table.setCurrentCell(index, 0)
        self.scan_review.display(index)
        self.scan_plot.mark_scan_point(index)

    def pick_scan_point(self, event):
        if (not self.scan_rows or event.button != 1 or event.xdata is None
                or event.inaxes not in self.scan_plot.data_axes()):
            return
        self.select_scan_point(min(range(len(self.scan_rows)),
                                   key=lambda i: abs(self.scan_rows[i]["value_m"]*1e3 - event.xdata)))

    def apply_scan_point(self):
        """仅在当前项目与扫描来源或上次回填相同时，允许回填对应行的参数。"""
        review = self.scan_review
        self.update_scan_context()
        if review.stale:
            self.status.setText("项目参数已变动，请重新扫描后再应用。")
            return
        if review.busy or review.index is None or self.scan_rows[review.index]["status"] == "error":
            self.status.setText("请等待任务结束并选择有效扫描点。")
            return
        plan = ScanPlan(*self.scan_options)
        try:
            candidate = plan.candidate(self.scan_project, self.scan_rows[review.index]["value_m"])
            candidate.validate()
        except ValueError as exc:
            self.show_error(str(exc))
            return
        review.last_applied = candidate
        self.apply_element(plan.index, candidate.elements[plan.index])
        self.workspace.setCurrentIndex(0)
        self.compute()

    def _present_convergence(self, result):
        self.result_state.setText("收敛检查使用独立参数快照 · 主场景仍为上次光场结果")
        changes = result["changes"]
        variants = result["variants"]
        measures = (("focus_r86_m", "焦区 r86", 1e6, "μm"),
                    ("focus_z_m", "最小值位置", 1e3, "mm"),
                    ("transmission", "透过率", 100, "%"),
                    ("endpoint_r86_m", "末端 r86", 1e6, "μm"),
                    ("theta86_rad", "远场 θ86", 1e3, "mrad"))
        sections = [self.job.project.name]
        for key, label in (("grid", "网格"), ("window", "窗口"), ("axial", "轴向")):
            lines = [label]
            for metric, caption, scale, unit in measures:
                base, value = (variants[side][metric] * scale for side in ("base", key))
                lines.append(f"{caption}：{base:.5g} → {value:.5g} {unit}（变化 {value-base:+.5g}）")
            lines.append(f"归一化剖面 RMS 差值：{changes[key]['focus_profile_rms']:.4g}")
            lines.extend(f"{title}：{value}" for title, value in difference_rows(changes[key]))
            sections.append("\n".join(lines))
        archive = Path(self.last_directory) / "convergence" / datetime.now().strftime("%Y%m%d-%H%M%S-%f.json")
        try:
            archive.parent.mkdir(parents=True, exist_ok=True)
            archive.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            sections.append("记录已保存到 " + str(archive))
        except OSError as exc:
            sections.append("记录保存失败：" + str(exc))
        self.last_convergence = result
        self.refresh_diagnosis()
        self.convergence_text = "\n\n".join([*sections, result.get("image_comparison", ""), result["note"]])
        self.convergence_report_button.setEnabled(True)
        self.status.setText("焦区 r86 等收敛指标已计算，点击「查看结果」查看基准、加密值及记录路径。")

    def _present_field(self, result):
        active_scene = self.scene
        changed = self.result is not result
        self.result = result
        if changed:
            # 新观察结果只替换随屏幕变化的视图。已确认的 A/B 由独立的比较快照管理。
            for kind in ("phase","longitudinal","energy"):
                self.stop_analysis(kind)
            self.phase_data = self.phase_index = self.longitudinal_data = None
            if self.phase_plot.figure.axes:
                self.phase_plot.clear_data()
            if self.longitudinal_result is not None:
                self.longitudinal_result = None
                self.longitudinal_plot.reset()
                self.longitudinal_plot.draw_idle()
            if self.scene is not None:
                self._scene_action("set_result", result, scale=self._display_scale())
        self._sync_selection()
        source = result.project
        title = f"{source.name}   ·   λ {source.wavelength*1e9:g} nm   ·   束腰半径 {source.waist*1e3:g} mm"
        self.design_title.setText(title)
        self.design_title.setToolTip("当前结果   ·   " + title)
        ref = result.reference
        k = result.focus_index
        quality = "快速预览" if self.job.kind == "preview" else "完整计算"
        readings = (
            ("参考束腰  /  全局 z", f"{ref['waist']*1e6:.1f} μm  ·  {ref['waist_z']*1e3:.1f} mm"),
            ("最小 r86  /  位置", f"{result.r86[k]*1e6:.1f} μm  ·  {result.z[k]*1e3:.1f} mm"),
            ("参考 θ  /  衍射 θ86", f"{ref['divergence']*1e3:.2f}  /  {result.theta86*1e3:.2f} mrad"),
            ("末端透过率", f"{result.transmission[-1]*100:.2f} %"))
        for j, (title, value) in enumerate(readings):
            color = "#007c80" if j == 1 else "#103952"
            self.cards[j].setText(f'<span style="color:#506b80">{title}</span><br>'
                                  f'<b style="font-size:15px;color:{color}">{value}</b>')
            self.cards[j].setToolTip(f"{quality} · {title} · {value}")
        self.cards[1].setToolTip(f"焦区细化 {result.focus['levels']} 级；括区宽 {result.focus['axial_bracket_width_m']*1e3:.4f} mm。横向分位平台仍需复核。")
        hard_edge = any(element.get("diameter_m") is not None for element in result.elements)
        self.axis_summary.setTitle(_AXIS_TITLE + (" · 硬边截光时出射 M² 依赖采样" if hard_edge else ""))
        for axis, labels in self.axis_values.items():
            measurements = result.beam_axes.get(axis, {})
            for label, (_, key, scale) in zip(labels, _AXIS_COLUMNS):
                value = measurements.get(key)
                display = "—" if value is None else f"{value*scale:.5g}"
                if key == "min_z_m" and value is not None and measurements.get("boundary_minimum"):
                    display += "（边界）"
                label.setText(display)

        manual = ref.get("manual_m2_axes", {})
        lines = [
            f"{axis} M²={values['input_m2']:g} · 束腰直径 {values['waist_diameter_m']*1e6:.4g} μm"
            f" · z={values['waist_z_m']*1e3:.4g} mm · 半角 {values['half_angle_rad']*1e3:.4g} mrad"
            for axis, values in manual.items()
        ]
        self.manual_m2_summary.setText("手动输入参考（忽略截光）\n" + " ｜ ".join(lines) if lines else "")
        self.manual_m2_summary.setVisible(bool(lines))

        self.refresh_diagnosis()
        message = ("；".join(result.warnings) if result.warnings else
                   "计算完成 · 采样诊断无明显异常；尚需网格与窗口收敛验证 · 高斯与 r86 指标不同")
        options = getattr(self.job, "options", None)
        selected = options.get("observer_z") if isinstance(options, dict) else None
        locate_minimum = isinstance(options, dict) and options.get("locate_minimum")
        if changed or selected is not None or locate_minimum:
            target = result.project.probe_z if selected is None else selected
            index = k if locate_minimum or target is None else int(np.argmin(abs(result.z-target)))
            if selected is not None and result.z[index] != selected:
                message = f"原核验面未单列，已定位最近观察面 {result.z[index]*1e3:.6g} mm。"+message
            with QSignalBlocker(self.plane_slider):
                self.plane_slider.setRange(0, len(result.z)-1)
                self.plane_slider.setValue(index)
            self.draw_plane()
        if active_scene is None or self.scene is not None:
            self.status.setText(message)

    def refresh_diagnosis(self):
        info = diagnosis(self.result, self.last_convergence, self.dirty)
        self.diagnostic_button.setText("光场诊断  ·  " + info.state)
        self.diagnostic_button.setEnabled(self.result is not None)
        self.diagnostic_button.setObjectName("cautionTool" if info.caution else "accentTool")
        self.diagnostic_button.style().polish(self.diagnostic_button)
        self.quality_line.setText(info.summary)
        self.quality_line.setToolTip(info.summary)
        probe = self.result.project.probe_z if self.result is not None else None
        self.probe_button.setVisible(probe is not None)
        if probe is not None:
            self.probe_button.setText(f"指定面 {probe*1e3:.6g} mm")

    def adopt_expanded_window(self, source, data):
        """采用已复算的窗口和网格，保留其余输入、项目路径及上次保存的基准。"""
        if data.provenance.get("quality") == "preview":
            raise ValueError("当前为快速预览，请先完整计算再复核。")
        if (self.result is not source or self.dirty or self.read_project() != data.project
                or data.expanded is None):
            raise ValueError("当前光路和核验快照不一致，请重新计算并复核。")
        if (self.job and self.job.isRunning()) or self._awaiting_delivery is not None:
            raise ValueError("请等待当前任务结束后重新核验。")
        p = data.project.clone()
        p.window, p.grid = data.expanded.window_m, data.expanded.grid
        p.validate()
        if p.window*1e3 > self.window_size.maximum():
            raise ValueError("扩窗值超出当前窗口控件允许的范围，保留核验结果。")
        with QSignalBlocker(self.window_size), QSignalBlocker(self.grid):
            self.window_size.setValue(p.window*1e3)
            self.loaded_values[self.window_size] = p.window
            self.grid.setCurrentText(str(p.grid))
        self.mark_dirty()

    def show_diagnostics(self):
        if self.result is not None:
            dialog = DiagnosticDialog(self, self.result, self.last_convergence, self.dirty,
                                      current_index=self.plane_slider.value())
            try:
                dialog.exec()
            finally:
                dialog.shutdown()
                dialog.deleteLater()

    def locate_probe(self):
        if self.result is not None and self.result.project.probe_z is not None:
            self.plane_slider.setValue(int(np.searchsorted(self.result.z, self.result.project.probe_z)))

    def finish_plane_drag(self):
        """停止拖动时立刻恢复精细曲面，取消队列中重复的绘制。"""
        self.plane_timer.stop()
        self.draw_plane()

    def _display_scale(self):
        return common_scale(self.result) if self.lock_scale.isChecked() else None

    def draw_plane(self, *_):
        if self.result is None:
            return
        r = self.result
        i = min(self.plane_slider.value(), len(r.z)-1)
        self.element_editor.set_plane(float(r.z[i]))
        self.plane_label.setText(f"{r.z[i]*1e3:.2f} mm · r86={r.r86[i]*1e6:.1f} μm")
        mode = self.display_mode.currentData()
        if mode == "none":
            return
        workspace = self.workspace.currentIndex()
        scale = self._display_scale()
        if workspace == 0:
            if self.scene is not None:
                self._scene_action("set_plane", i, log=self.log_scale.isChecked(),
                                   smooth=self.spot_render.isChecked(), scale=scale)
                if self.scene is None:
                    return
            elif mode == "2d":
                self.schematic_plot.schematic(r, i)
                self.schematic_plot.select_element(-1 if self.dirty else self.element_editor.selected_element)
        if workspace == 1 and self.bottom.currentIndex() == 0:
            self.beam_plot.beam(r, i)
        hide_upper = (workspace == 2 or (workspace == 0 and self.expand_scene.isChecked())
                      or (workspace == 1 and self.bottom.currentIndex() == self.compare_tab))
        if hide_upper or self.tabs.currentIndex() != 3:
            self.energy_request.clear()
        if hide_upper:
            self.stop_analysis("phase")
            return
        tab = self.tabs.currentIndex()
        if tab != 4:
            self.stop_analysis("phase")
        if tab == 0:
            self.spot_plot.spot(r, i, self.log_scale.isChecked(), smooth=self.spot_render.isChecked(), scale=scale)
        elif tab == 1:
            self.profile_plot.profile(r, i, scale)
        elif tab == 2:
            self.surface_plot.intensity_surface(r, i, scale, fast=self.plane_slider.isSliderDown() or self.play_timer.isActive())
        elif tab == 3:
            if EnergyRequest.large(r):
                self.energy_request.request(r,i)
            else:
                self.energy_request.clear()
                self.energy_plot.energy(r,i)
        elif self.phase_index != i:
            self.stop_analysis("phase")
            if self.phase_plot.ax is not None:
                self.phase_plot.clear_data()
                self.phase_index = self.phase_data = None
            if not self.phase_plot.figure.texts:
                self.phase_plot.figure.text(.5, .5, "正在重建观察面相位…", ha="center")
                self.phase_plot.draw_idle()
            self.phase_timer.start()

    def _showing_pair_energy(self):
        return (self.comparison is not None and self.display_mode.currentData() != "none"
                and self.workspace.currentIndex() == 1 and self.bottom.currentIndex() == self.compare_tab
                and self.compare_view.currentIndex() == 2)

    def _receive_energy(self, task):
        if self.closing:
            return
        if task.kind == "energy":
            request = self.energy_request
            valid = (task.result is self.result and task.index == self.plane_slider.value()
                     and self.tabs.currentIndex() == 3)
        else:
            request = self.compare_request
            valid = task.result is self.comparison and self._showing_pair_energy()
        if not valid:
            if request.source is task.result and request.index == task.index:
                request.clear()
            return
        error = request.finish(task)
        if error:
            self.status.setText(error)

    def stop_analysis(self, kind=None):
        if kind in (None,"energy"):
            self.energy_request.clear()
        if kind in (None,"compare_energy"):
            self.compare_request.clear()
        if kind in (None, "phase"):
            self.phase_timer.stop()
        if kind in (None, "longitudinal"):
            self.longitudinal_note.setText("点击热图可定位观察屏" if self.longitudinal_result is not None
                                           else "请选择方向并生成纵向图")
        self.analysis.cancel(kind)

    def request_phase(self):
        if self.result is not None and self.tabs.currentIndex() == 4 and not self.closing:
            self.analysis.submit(self.result, "phase", self.plane_slider.value())

    @Slot(object)
    def analysis_error(self, task):
        if task.kind in ("energy","compare_energy"):
            self._receive_energy(task)
            return
        if self.closing or task.result is not self.result:
            return
        self.status.setText(task.error)
        if task.kind == "phase":
            self.phase_plot.clear_data()
            self.phase_plot.figure.text(.5, .5, "相位重建失败，请查看下方状态", ha="center")
            self.phase_plot.draw_idle()
        else:
            self.longitudinal_note.setText("投影失败，请查看下方状态")

    @Slot(object)
    def accept_analysis(self, task):
        if task.kind in ("energy","compare_energy"):
            self._receive_energy(task)
            return
        if self.closing or task.result is not self.result:
            return
        if task.kind == "phase":
            if self.plane_slider.value() == task.index and self.tabs.currentIndex() == 4:
                self.phase_index, self.phase_data = task.index, task.data
                plot_phase(self.phase_plot, task.result, task.index, task.data)
        else:
            self.longitudinal_result = task.result
            self.longitudinal_data, self.longitudinal_kind = task.data, task.index
            self.draw_longitudinal()

    def request_plane_draw(self, *_):
        if self.result is None:
            return
        i = min(self.plane_slider.value(), len(self.result.z) - 1)
        self.plane_label.setText(f"{self.result.z[i]*1e3:.2f} mm · r86={self.result.r86[i]*1e6:.1f} μm")
        if self.plane_slider.isSliderDown():
            if not self.plane_timer.isActive():
                self.plane_timer.start()
        else:
            self.plane_timer.stop()
            self.draw_plane()

    def locate_focus(self):
        try:
            current = self.full_snapshot()
        except ValueError:
            self.status.setText("当前参数需要完整计算，完成后将定位最小光斑。")
            self.compute(locate_minimum=True)
        else:
            self.plane_slider.setValue(current.focus_index)

    def full_snapshot(self):
        if (self.result is None or self.full_project is None or
                self.read_project() != self.full_project or
                self.backend_choice.currentData() != self.full_backend or
                self.result.provenance.get("quality") == "preview"):
            raise ValueError("请先对当前参数完成一次光场计算")
        return self.result

    def pin_baseline(self):
        try:
            self.baseline = self.full_snapshot()
        except ValueError as exc:
            self.status.setText(str(exc))
            return
        self.clear_comparison()
        self.baseline_label.setText(f"A · {self.baseline.project.name} · N={self.baseline.project.grid}")

    def clear_comparison(self):
        self.compare_request.clear()
        self.comparison = None
        self.compare_details.setText("")
        self.compare_plot.clear_data()

    def clear_baseline(self):
        self.baseline = None
        self.baseline_label.setText("尚未固定方案 A")
        self.clear_comparison()

    def restore_comparison_mode(self):
        """取消或拒绝新比较时，恢复与保留图表一致的模式选择。"""
        if self.comparison is None:
            return
        blocked = self.compare_mode.blockSignals(True)
        try:
            self.compare_mode.setCurrentText(self.comparison[-1])
        finally:
            self.compare_mode.blockSignals(blocked)

    def compare_results(self):
        if self.display_mode.currentData() == "none":
            self.status.setText("仅计算模式下不绘制 A/B 对比")
            return
        a = self.baseline
        if a is None:
            self.status.setText("请先固定方案 A")
            return
        try:
            current = self.read_project()
            if self.full_project != current or self.full_backend != self.backend_choice.currentData():
                self.compute(compare_after=True)
                return
            b = self.full_snapshot()
            mode = self.compare_mode.currentText()
            if self.compare_mode.currentIndex() == 1:
                i, j = a.focus_index, b.focus_index
            else:
                ia = nearest_planes(a.z, b.z)
                common = np.flatnonzero(np.abs(a.z[ia] - b.z) <= 1e-12)
                target = float(b.z[self.plane_slider.value()])
                if not len(common):
                    raise ValueError("没有共同采样面，请统一传播长度与轴向采样")
                order = common[np.argsort(np.abs(b.z[common] - target), kind="stable")]
                j = int(order[0])
                if abs(float(b.z[j]) - target) > 1e-12:
                    revision = self.revision
                    choices = [f"{b.z[k]*1e3:.6f} mm（偏差 {(b.z[k]-target)*1e3:+.6f} mm）"
                               for k in order]
                    choice, accepted = QInputDialog.getItem(self, "选择共用观察面",
                        f"所选 {target*1e3:.6f} mm 缺少共同截面，请确认比较位置：", choices, 0, False)
                    if not accepted or self.revision != revision or self.baseline is not a or self.result is not b:
                        self.restore_comparison_mode()
                        return
                    j = int(order[choices.index(choice)])
                i = int(ia[j])
            self.comparison = a, i, b, j, mode
            self.workspace.setCurrentIndex(1)
            self.bottom.setCurrentIndex(self.compare_tab)
            self.draw_comparison()
            self.status.setText(f"对比已生成 · A {a.z[i]*1e3:.3f} mm · B {b.z[j]*1e3:.3f} mm")
        except ValueError as exc:
            self.status.setText(str(exc))

    def draw_comparison(self, *_):
        view = self.compare_view.currentIndex()
        limits = self.compare_axis_limits[view]
        editor = getattr(self.compare_plot, "axis_editor", None)
        if editor is not None and self.compare_plot.axis_limits is not limits:
            editor.close()
        if self.comparison is None:
            return
        a, i, b, j, mode = self.comparison
        descriptions = [f"{name} · {r.project.name} · z={r.z[k]*1e3:.3f} mm · "
                        f"λ={r.project.wavelength*1e9:g} nm · w₀={r.project.waist*1e3:g} mm · "
                        f"传播 {r.project.length*1e3:g} mm · N={r.project.grid} · "
                        f"透过率 {r.transmission[k]:.2%} · "
                        f"后端 {r.provenance['backend']['requested'].upper()} → "
                        f"{r.provenance['backend']['used'].upper()}" for name, r, k in (("A", a, i), ("B", b, j))]
        self.compare_details.setText(" ｜ ".join(descriptions))
        changed = []
        for label, field in (("波长", "wavelength"), ("束腰", "waist"), ("束腰位置", "waist_z"),
                             ("传播长度", "length"), ("窗口", "window"), ("网格", "grid"),
                             ("采样点数", "samples"), ("焦区细化", "focus_refinement"),
                             ("光路元件", "elements"), ("横模", "modes"),
                             ("手动 M² x", "input_m2_x"), ("手动 M² y", "input_m2_y")):
            if getattr(a.project, field) != getattr(b.project, field):
                changed.append(label)
        if changed:
            self.compare_details.setText(self.compare_details.text() + "\n参数差异：" + "、".join(changed))
        self.compare_plot.axis_limits = limits
        if view == 2 and EnergyRequest.large(a,b):
            if self._showing_pair_energy():
                self.compare_request.request(self.comparison,view)
            else:
                self.compare_request.clear()
        else:
            self.compare_request.clear()
            self.compare_plot.compare(a, i, b, j, mode, view=view)

    def show_longitudinal(self):
        if self.display_mode.currentData() == "none":
            self.status.setText("仅计算模式下不绘制纵向强度图")
            return
        if self.result is None or self.dirty:
            self.status.setText("请先更新当前光场结果")
            return
        axis = self.longitudinal_axis.currentData()
        if axis == "integral" or isinstance(self.result.intensity, np.memmap):
            self.longitudinal_note.setText("正在读取光场…")
            self.analysis.submit(self.result, "longitudinal", axis)
            return
        self.stop_analysis("longitudinal")
        self.longitudinal_kind = axis
        self.longitudinal_data = None
        self.longitudinal_result = self.result
        self.draw_longitudinal()

    def draw_longitudinal(self):
        result = self.longitudinal_result
        self.longitudinal_plot.longitudinal(result, self.longitudinal_kind, self.longitudinal_data)
        self.longitudinal_note.setText("点击热图可定位观察屏")
        quality = "快速预览" if result.provenance.get("quality") == "preview" else "完整计算"
        self.longitudinal_plot.figure.suptitle(f"{quality} · N={result.project.grid}")

    def locate_longitudinal_plane(self, event):
        if event.inaxes is not self.longitudinal_plot.ax or event.xdata is None:
            return
        if self.longitudinal_result is not self.result:
            self.status.setText("请用当前结果重新生成纵向强度图")
            return
        self.plane_slider.setValue(int(np.argmin(abs(self.result.z - event.xdata * 1e-3))))

    def toggle_play(self):
        if self.result is None or not self.play_button.isEnabled():
            return
        if self.play_timer.isActive():
            self.play_timer.stop()
            self.play_button.setText("播放传播")
            if self.tabs.currentIndex() == 2:
                self.draw_plane()
        else:
            self.play_timer.start()
            self.play_button.setText("暂停播放")

    def advance_plane(self):
        # 自动播放等待当前能量曲线。手动拖动仍可立即换面并取消旧请求。
        if self.energy_request.pending:
            return
        self.plane_slider.setValue((self.plane_slider.value()+1) % (self.plane_slider.maximum()+1))

    def show_error(self, text):
        QMessageBox.warning(self, "参数或计算提示", text)

    def choose_path(self, title, filename, filters, saving=True, confirm_overwrite=True):
        directory = Path(self.last_directory)
        if not directory.is_dir():
            directory = Path.cwd()
        method = QFileDialog.getSaveFileName if saving else QFileDialog.getOpenFileName
        options = QFileDialog.Option(0) if confirm_overwrite else QFileDialog.DontConfirmOverwrite
        path, _ = method(self, title, str(directory / filename), filters, options=options)
        if path:
            self.last_directory = str(Path(path).parent)
        return path

    def ask_question(self, title, text, buttons, default):
        dialog = QMessageBox(QMessageBox.Question, title, text, buttons, self)
        for option, label in ((QMessageBox.Save, "保存"), (QMessageBox.Discard, "放弃修改"),
                              (QMessageBox.Cancel, "取消"), (QMessageBox.Yes, "覆盖"), (QMessageBox.No, "不覆盖")):
            if dialog.button(option) is not None:
                dialog.button(option).setText(label)
        dialog.setDefaultButton(default)
        return dialog.exec()

    def save_file(self, *, protected_path=None):
        try:
            p = self.read_project()
            path = self.choose_path("保存光学项目", "optical-project.json", "JSON (*.json)")
            if path:
                destination = Path(path)
                if protected_path is not None and (
                    destination.resolve() == protected_path.resolve() or
                    (destination.exists() and protected_path.exists() and destination.samefile(protected_path))
                ):
                    raise ValueError("保存位置与正在打开的项目相同。请先另存当前项目，再打开该文件。")
                save_project(p, path)
                self.saved_project = p
                self.status.setText("已保存项目：" + path)
                return True
        except Exception as exc:
            self.show_error(str(exc))
        return False

    def confirm_project_replacement(self, *, protected_path=None):
        # 关闭按钮可在表格编辑尚未提交时触发，先让编辑器失焦提交当前输入。
        editor = self.focusWidget()
        if editor is not None:
            editor.clearFocus()
        try:
            if self.read_project(validate=False) == self.saved_project:
                return True
        except ValueError:
            pass
        answer = self.ask_question(
            "项目尚未保存", "当前光路已有修改。是否先保存？",
            QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Cancel)
        if answer == QMessageBox.Save:
            return self.save_file(protected_path=protected_path)
        return answer == QMessageBox.Discard

    def open_file(self):
        if self.job and self.job.isRunning() and self.job.kind != "preview":
            self.status.setText("请等待当前任务完成或取消后再打开项目。")
            return
        try:
            path = self.choose_path("打开光学项目", "", "JSON (*.json)", False)
            if path and self.confirm_project_replacement(protected_path=Path(path)):
                self.fill_project(load_project(path))
                self.compute()
        except Exception as exc:
            self.show_error(str(exc))

    def select_data_target(self, title, filename, *, energy=False):
        """先检查整组路径，仅在用户确认后交给写入端核对文件状态。"""
        path = self.choose_path(title, filename, "CSV (*.csv)", True, False)
        if not path:
            return None
        targets = csv_export_paths(path, scan=not energy)
        if any(file.is_dir() for file in targets):
            raise ValueError("导出文件路径与已有目录重名，请选择其他文件名")
        expected = export_destination_state(targets)
        existing = [file.name for file, state in zip(targets, expected) if state is not None]
        if existing and self.ask_question(
            "覆盖导出文件", "以下导出文件已存在，是否覆盖？\n" + "\n".join(existing),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return None
        return path, targets, expected

    def _export_available(self):
        if self.closing:
            return False
        if self.export_task is not None:
            self.status.setText(f"已有{self.export_task.kind}正在导出，请稍候或取消导出。")
            return False
        return True

    def _start_export(self, task, label):
        task.start()
        self.export_task = task
        self.set_export_busy(True)
        self.status.setText(f"正在后台导出{label}，可继续查看其他观察面。")
        self.export_timer.start()

    def export_data(self, *, scan=None, background=False):
        """传播按钮后台写入，保留脚本同步接口与短扫描表的同步保存。"""
        if not self._export_available():
            return
        try:
            is_scan = self.workspace.currentIndex() == 2 if scan is None else scan
            if is_scan and not self.scan_rows:
                raise ValueError("当前扫描页没有结果，请先完成扫描")
            if not is_scan and self.result is None:
                raise ValueError("请先完成计算")
            snapshot = self.result
            scan_rows = self.scan_rows
            scan_options = self.scan_options if is_scan else None
            report = getattr(self, "last_convergence", None)
            preview = snapshot is not None and snapshot.provenance.get("quality") == "preview"
            filename = "scan.csv" if is_scan else "propagation-preview.csv" if preview else "propagation.csv"
            project = self.scan_project if is_scan else snapshot.project
            kind = "扫描表" if is_scan else ("传播预览数据" if preview else "传播数据")
            chosen = self.select_data_target(f"导出{kind} · {project.name}", filename, energy=not is_scan)
            if chosen and self._export_available():
                path, targets, expected = chosen
                if is_scan:
                    def write_files(csv_path, project_path, meta_path):
                        export_csv(scan_rows, csv_path)
                        project_path.write_text(project_json(project), encoding="utf-8")
                        plan = ScanPlan(*scan_options)
                        meta_path.write_text(json.dumps({"element_index": plan.index, "parameter": plan.parameter,
                            "parameter_label": PARAMETERS[plan.kind(project)], "units": "SI",
                            "low_m": scan_options[1], "high_m": scan_options[2], "count": scan_options[3],
                            "algorithm_version": ALGORITHM_VERSION,
                            "project": asdict(project),
                            "metric": "末片透镜后粗搜索与局部细化的最小 r86；警告点需复核"},
                            ensure_ascii=False, indent=2), encoding="utf-8")
                    write_export_bundle(targets, write_files, expected=expected)
                else:
                    if report is not None and report["project"] != asdict(snapshot.project):
                        report = None
                    if background:
                        self._start_export(DataExportTask(snapshot, path, report, expected=expected), kind)
                        return
                    export_result(snapshot, path, report, expected=expected)
                self.status.setText("已导出数据和对应参数快照：" + path)
        except Exception as exc:
            self.show_error(str(exc))

    def export_named(self, key):
        """就地图表导出指定对象，保留全局导出选择。"""
        previous = self.export_target.currentIndex()
        try:
            self.export_target.setCurrentIndex(self.export_target.findData(key))
            self.export_plot()
        finally:
            self.export_target.setCurrentIndex(previous)

    def export_bottom(self, *, background=False):
        """数据表导出 CSV，其余页导出所见图像。"""
        if self.bottom.currentIndex() == 2:
            self.export_data(scan=True)
        else:
            key = ("beam", "scan", "scan", "compare", "longitudinal")[self.bottom.currentIndex()]
            if background:
                self.start_image_export(key)
            else:
                self.export_named(key)

    def start_image_export(self, key):
        self.export_plot(key=key, background=True)

    def export_plot(self, *, key=None, background=False, snapshot=None):
        """按钮异步导出，脚本与自动验收可同步等待指定文件。"""
        if not self._export_available():
            return
        try:
            if snapshot is None:
                snapshot = capture_plot(self, key or self.export_target.currentData())
            path = self.choose_path("导出" + snapshot.label, snapshot.filename,
                                    "PNG (*.png);;SVG (*.svg);;PDF (*.pdf)")
            if not path or not self._export_available():
                return
            if not background:
                saved = snapshot.save(path)
                self.status.setText(f"已导出白底{snapshot.label}：{saved}")
                return
            self._start_export(ExportTask(snapshot, path), snapshot.label)
        except Exception as exc:
            self.show_error(str(exc))

    def set_export_busy(self, busy):
        for widget in (self.export_image_button, self.export_csv_button, self.tabs.cornerWidget(), self.bottom.cornerWidget()):
            widget.setEnabled(not busy)
        self.export_image_button.setVisible(not busy)
        self.stop_export_button.setVisible(busy)
        self.stop_export_button.setEnabled(busy)
        self.stop_export_button.setText("取消导出")
        self.stop_export_button.setToolTip("")

    def cancel_export(self):
        if self.export_task is not None:
            self.export_task.cancel()
            self.stop_export_button.setEnabled(False)
            self.status.setText(f"正在取消{self.export_task.kind}导出…")

    def poll_export(self):
        task = self.export_task
        if task is None:
            return
        if task.is_alive():
            if task.progress and not task.cancelled:
                rows, total = task.progress
                self.stop_export_button.setText(f"取消导出 {min(99,rows*100//total)}%")
                self.stop_export_button.setToolTip(f"{task.progress_label}已写入暂存文件 {rows:,} / {total:,} 行")
            return
        self.export_task = None
        self.export_timer.stop()
        self.set_export_busy(False)
        if task.error:
            self.status.setText(f"{task.kind}导出失败")
            self.show_error(task.error)
        elif task.saved:
            self.status.setText(f"已导出{task.kind}：{task.saved}")
        else:
            self.status.setText(f"{task.kind}导出已取消。")

    def screenshot(self):
        if self.result is None:
            return
        if self.scene is None and self.display_mode.currentData() != "2d":
            self.status.setText("仅计算模式没有场景图，可切换到 2D 或 3D。")
            return
        try:
            frame = BytesIO()
            if self.scene is not None:
                self.scene.screenshot(frame, return_img=False)
            else:
                self.schematic_plot.figure.savefig(frame, format="png", dpi=300, facecolor="white")
            path = self.choose_path("保存场景截图", "scene.png", "PNG (*.png)")
            if not path:
                return
            if not Path(path).suffix:
                path += ".png"
            elif Path(path).suffix.lower() != ".png":
                raise ValueError("场景截图须保存为 .png 文件。")
            with stage_image(path) as staged:
                staged.write_bytes(frame.getbuffer())
            self.status.setText("已保存场景：" + path)
        except Exception as exc:
            self.status.setText("场景截图保存失败")
            self.show_error(f"无法保存场景截图：{exc}")

    def closeEvent(self, event):
        if not self.confirm_project_replacement():
            event.ignore()
            return
        self.closing = True
        self.export_timer.stop()
        if self.export_task is not None:
            self.export_task.cancel()
            if isinstance(self.export_task, DataExportTask):
                self.export_task.join()
                self.export_task = None
        self.phase_timer.stop()
        self.energy_request.clear()
        self.compare_request.clear()
        self.analysis.close()
        self.scene_loader.close()
        self.preview_timer.stop()
        self.plane_timer.stop()
        self.play_timer.stop()
        self.memory_timer.stop()
        if self.job and self.job.isRunning():
            self.job.cancel.set()
            self.job.wait()
        if self.job:
            self.job.release_cuda_cache()
        if self.scene is not None:
            try:
                self.scene.close()
            except RuntimeError:
                # 下次从二维启动，避免继续使用未正常释放的图形环境。
                pass
            else:
                if self.settings is not None:
                    self.settings.setValue("display_mode", "3d")
                    self.settings.sync()
        super().closeEvent(event)


def main():
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.show()
    return app.exec()

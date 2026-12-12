"""桌面界面及任务调度，连接输入、后台计算、图表和三维场景。"""
from .workbench import AnalysisTask, BeamMark, ConvergenceDialog, difference_rows, plot_phase
from .controls import DisclosureButton, RefinedComboBox, WrappingLabel
import os
os.environ.setdefault("QT_API", "pyside6")
import json
import copy
from datetime import datetime
from dataclasses import asdict
from decimal import Decimal, DecimalException
from io import BytesIO
from pathlib import Path
import threading
import sys
import numpy as np
from PySide6.QtCore import Qt, QThread, Signal, Slot, QTimer, QSettings, QSignalBlocker
from PySide6.QtGui import QColor, QPainter, QPen, QPainterPath
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QInputDialog, QGridLayout, QLineEdit, QComboBox, QDoubleSpinBox, QSpinBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QTabWidget, QSlider, QFileDialog, QMessageBox, QProgressBar, QSplitter,
    QFormLayout, QGroupBox, QCheckBox, QAbstractItemView, QScrollArea, QStackedWidget,
    QStyle, QStyleOptionSpinBox, QAbstractSpinBox, QTabBar, QSizePolicy)
from . import __version__
from .model import Project, Element, Mode, preset, load_project, project_json, save_project, MAX_ELEMENTS, MODE_PRESET_KEYS, mode_preset
from .optics import simulate, scan, convergence, export_csv, export_result, ALGORITHM_VERSION, Cancelled
from .charts import PlotCanvas
from .backend import preview_project
from .session import ResultCache
from .storage import csv_export_paths, export_destination_state, stage_image, write_export_bundle
from .memory import estimate_memory, system_memory, format_memory

STYLE = """
QWidget {color:#20364b;font-family:'Microsoft YaHei UI';font-size:12px;}
QMainWindow, QWidget#desk, QScrollArea, QScrollArea > QWidget > QWidget {background:#edf2f7;}
QWidget#workspaceHeader {background:#102d45;border-radius:12px;}
QLabel#productTitle {font-size:21px;font-weight:700;color:#f6fbff;}
QLabel#productCaption {font-size:11px;color:#9ec8de;}
QLabel#reading {background:white;border:1px solid #dce6ef;border-radius:9px;padding:5px;}
QWidget#scenePanel, QWidget#observer {background:white;border:1px solid #dce6ef;border-radius:9px;}
QGroupBox {background:white;border:1px solid #dde6ef;border-radius:10px;margin-top:0;padding:32px 10px 9px;}
QGroupBox::title {subcontrol-origin:margin;subcontrol-position:top left;left:13px;top:8px;color:#134360;font-size:13px;font-weight:bold;}
QPushButton {background:#ffffff;border:1px solid #cad8e4;border-radius:7px;padding:6px 10px;}
QPushButton:hover {background:#eff6ff;border-color:#60a5fa;}
QPushButton:disabled {color:#94a3b8;background:#f1f5f9;}
QPushButton#sectionToggle {text-align:left;font-weight:bold;}
QPushButton#sectionToggle:checked {color:#174477;background:#e8f0fc;border-color:#a7bad5;}
QPushButton#primary {background:#007f83;border-color:#00777c;color:white;font-weight:bold;}
QPushButton#primary:hover {background:#00686d;}
QPushButton#primary:disabled {background:#e2e8f0;border-color:#e2e8f0;color:#64748b;}
QComboBox,QDoubleSpinBox,QSpinBox {background:#f8fafc;border:1px solid #cbd5e1;border-radius:8px;padding:5px;min-height:20px;}
QComboBox QAbstractItemView {background:#f8fafc;selection-background-color:#dbeafe;}
QDoubleSpinBox,QSpinBox {padding-right:27px;min-height:24px;}
QDoubleSpinBox::up-button,QSpinBox::up-button {subcontrol-origin:border;subcontrol-position:top right;width:23px;border:0;border-top-right-radius:8px;background:transparent;}
QDoubleSpinBox::down-button,QSpinBox::down-button {subcontrol-origin:border;subcontrol-position:bottom right;width:23px;border:0;border-bottom-right-radius:8px;background:transparent;}
QDoubleSpinBox::up-button:hover,QSpinBox::up-button:hover,QDoubleSpinBox::down-button:hover,QSpinBox::down-button:hover {background:#e8eef7;}
QDoubleSpinBox::up-button:pressed,QSpinBox::up-button:pressed,QDoubleSpinBox::down-button:pressed,QSpinBox::down-button:pressed {background:#dce7f6;}
QDoubleSpinBox::up-arrow,QSpinBox::up-arrow,QDoubleSpinBox::down-arrow,QSpinBox::down-arrow {image:none;width:0;height:0;}
QTableWidget {background:#ffffff;gridline-color:#e2e8f0;border:1px solid #cbd5e1;selection-background-color:#dbeafe;}
QHeaderView::section {background:#f1f5f9;color:#334155;padding:6px;border:0;}
QTabWidget::pane {background:white;border:1px solid #dbe4ed;border-radius:6px;}
QTabBar::tab {background:#f8fafc;color:#475569;padding:8px 9px;}
QTabBar::tab:selected {color:#1d4ed8;border-bottom:2px solid #2563eb;background:#eff6ff;}
QTabBar::tab:hover:!selected {background:#f1f5f9;}
QTabBar#navigation::tab {background:#102d45;color:#c8dce9;padding:9px 13px;border:0;border-radius:6px;font-size:13px;}
QTabBar#navigation::tab:hover {background:#1d425d;color:white;}
QTabBar#navigation::tab:selected {background:#275472;color:white;font-weight:bold;border-bottom:3px solid #4fd9c9;}
QPushButton#primary:pressed {background:#104e5e;}
QWidget#workspaceHeader QPushButton#primary {background:#5de0cd;color:#0b3540;border:0;padding:8px 14px;}
QWidget#workspaceHeader QPushButton#primary:hover {background:#9ef3e0;}
QWidget#workspaceHeader QPushButton#primary:disabled {background:#496676;color:#d4e5ee;}
QTableWidget {alternate-background-color:#f4f8fb;selection-color:#154566;}
QScrollArea {border:0;}
QSplitter::handle {background:#f1f5f9;}
QSlider::groove:horizontal {height:5px;background:#cbd5e1;border-radius:2px;}
QSlider::sub-page:horizontal {background:#138f97;border-radius:2px;}
QSlider::handle:horizontal {background:#087b86;width:14px;margin:-5px 0;border-radius:6px;}
QProgressBar {border:0;border-radius:2px;background:#e2e8f0;max-height:4px;}
QProgressBar::chunk {background:#2563eb;}
QScrollBar:vertical {background:#f8fafc;width:9px;margin:0;}
QScrollBar::handle:vertical {background:#cbd5e1;min-height:28px;border-radius:4px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:none;}
QToolTip {background:#ffffff;color:#1f2937;border:1px solid #94a3b8;}
"""


class ChevronStepper:
    """用抗锯齿细线绘制步进符号，点击、长按、键盘及无障碍行为由 Qt 保持。"""

    def wheelEvent(self, event):
        """让光标下的滚动区域接收滚轮，避免意外改值。"""
        event.ignore()

    def paintEvent(self, event):
        super().paintEvent(event)
        option = QStyleOptionSpinBox()
        self.initStyleOption(option)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        for control, direction, flag in (
            (QStyle.SC_SpinBoxUp, -1, QAbstractSpinBox.StepUpEnabled),
            (QStyle.SC_SpinBoxDown, 1, QAbstractSpinBox.StepDownEnabled),
        ):
            rect = self.style().subControlRect(QStyle.CC_SpinBox, option, control, self)
            if rect.isEmpty():
                continue
            active = self.isEnabled() and bool(self.stepEnabled() & flag)
            pen = QPen(QColor("#64748b" if active else "#cbd5e1"), 1.4)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            painter.setPen(pen)
            cx, cy = rect.center().x(), rect.center().y()
            path = QPainterPath()
            path.moveTo(cx-3, cy-direction*1.5)
            path.lineTo(cx, cy+direction*1.5)
            path.lineTo(cx+3, cy-direction*1.5)
            painter.drawPath(path)
        painter.end()


class NumericSpinBox(ChevronStepper, QSpinBox):
    """采用细线步进按钮的整数输入框。"""


class NumericDoubleSpinBox(ChevronStepper, QDoubleSpinBox):
    """采用细线步进按钮的小数输入框。"""


class Job(QThread):
    completed = Signal(object)
    failed = Signal(str)
    progress = Signal(int)

    def __init__(self, kind, project, options=None, backend="cpu", revision=None, cache=None):
        super().__init__()
        self.kind, self.project, self.options = kind, project, options
        self.backend, self.revision, self.cache = backend, revision, cache
        self.request_project = project.clone()
        self.cache_hit = False
        self.cancel = threading.Event()
        self.cuda_fft_cache = None
        self.cuda_device = None

    def run(self):
        try:
            if self.kind == "scan":
                result = scan(self.project, *self.options, cancel=self.cancel, progress=self.progress.emit, backend=self.backend)
            elif self.kind == "convergence":
                result = convergence(self.project, self.cancel, backend=self.backend)
            else:
                key = self.cache.key(self.request_project, self.backend, self.kind == "preview") if self.cache else None
                result = self.cache.get(key) if self.cache else None
                self.cache_hit = result is not None
                if result is None:
                    result = simulate(self.project, self.cancel, self.progress.emit, backend=self.backend)
                    if self.kind == "preview":
                        result.provenance["quality"] = "preview"
                        result.provenance["requested_project"] = asdict(self.request_project)
                    else:
                        result.provenance["quality"] = "full"
                    if self.cache and not self.cancel.is_set():
                        self.cache.put(key, result)
            if self.cancel.is_set():
                raise Cancelled()
            self.completed.emit(result)
        except Cancelled:
            self.failed.emit("计算已取消；保留上一次完成的结果")
        except MemoryError:
            self.failed.emit("实际可用内存不足：请降低网格或轴向采样、切换 2D/仅计算，或清空缓存与方案 A；保留上一次完成的结果")
        except Exception as exc:
            self.failed.emit(f"{type(exc).__name__}: {exc}")
        finally:
            # CuPy 的线程缓存析构会显式触发全局 GC；先持有引用，避免在工作线程回收 VTK 对象。
            cp = sys.modules.get("cupy")
            if cp is not None and self.backend != "cpu":
                try:
                    self.cuda_device = cp.cuda.runtime.getDevice()
                    self.cuda_fft_cache = cp.fft.config.get_plan_cache()
                except Exception:
                    pass

    def release_cuda_cache(self):
        """线程及其 TLS 完全退出后，在主界面线程释放 FFT 缓存和触发的循环回收。"""
        if self.cuda_fft_cache is None:
            return
        if threading.current_thread() is not threading.main_thread():
            raise RuntimeError("CUDA 任务缓存必须在界面主线程释放")
        self.wait()
        cp = sys.modules.get("cupy")
        if cp is not None:
            with cp.cuda.Device(self.cuda_device):
                self.cuda_fft_cache.clear()
                self.cuda_fft_cache = None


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
        self.analysis_task = self.pending_analysis = None
        self.phase_index = self.phase_data = self.longitudinal_data = None
        self.longitudinal_kind = "x"
        self.phase_timer = QTimer(self)
        self.phase_timer.setSingleShot(True)
        self.phase_timer.setInterval(110)
        self.phase_timer.timeout.connect(self.request_phase)
        self.setWindowTitle(f"GaussianLab · 高斯光束传输与光斑分析 V{__version__}")
        self.resize(1520, 980)
        self.setMinimumSize(1060, 700)
        self.result = None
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
        self.pending_full = False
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
        header = QWidget()
        header.setObjectName("workspaceHeader")
        toolbar = QHBoxLayout(header)
        toolbar.setContentsMargins(14, 8, 12, 8)
        toolbar.addWidget(BeamMark())
        brand = QVBoxLayout()
        brand.setSpacing(1)
        title = QLabel("GaussianLab")
        title.setObjectName("productTitle")
        subtitle = QLabel(f"光场仿真工作台   /   V{__version__}")
        subtitle.setObjectName("productCaption")
        brand.addWidget(title)
        brand.addWidget(subtitle)
        toolbar.addLayout(brand)
        toolbar.addSpacing(15)
        self.workspace = QTabBar()
        self.workspace.setObjectName("navigation")
        self.workspace.setDrawBase(False)
        self.workspace.setExpanding(False)
        self.workspace.setCursor(Qt.PointingHandCursor)
        for name in ("光路搭建", "结果分析", "参数扫描"):
            self.workspace.addTab(name)
        self.workspace.setAccessibleName("工作区")
        toolbar.addWidget(self.workspace)
        toolbar.addStretch()
        self.presets = RefinedComboBox()
        self.presets.addItems(["单透镜聚焦", "双透镜扩束", "光阑衍射"])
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
        splitter = QSplitter(Qt.Horizontal)
        left = QWidget()
        left.setMinimumWidth(310)
        left.setMaximumWidth(420)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 6, 0)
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
        for widget in (self.window_size, self.length, self.samples):
            widget.valueChanged.connect(self.update_sampling_info)
        self.grid.currentTextChanged.connect(self.update_sampling_info)
        left_layout.addWidget(self.sampling_info)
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
        performance_box = QGroupBox("计算与交互")
        performance_form = QFormLayout(performance_box)
        self.backend_choice = RefinedComboBox()
        for text, key in (("CPU（默认）", "cpu"), ("自动选择", "auto"), ("CUDA 优先", "cuda")):
            self.backend_choice.addItem(text, key)
        self.backend_choice.setToolTip("CUDA 不可用时回退 CPU；自动模式小网格优先 CPU。便携版首次 CUDA 需联网补充约 3.6 MB 头文件并建立缓存。")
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
        self.auto_preview.setToolTip("停止输入 400 ms 后更新；预览最多 256 网格、33 个轴向点，不进行焦区细化。")
        self.auto_preview.toggled.connect(self.preview_toggled)
        performance_form.addRow(self.auto_preview)
        element_box = QGroupBox("光路元件")
        el = QVBoxLayout(element_box)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["类型", "位置", "参数", "名称", "启用", "口径"])
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().hide()
        self.table.setMinimumHeight(125)
        self.table.setMaximumHeight(220)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.itemChanged.connect(self.element_changed)
        el.addWidget(self.table)
        row = QHBoxLayout()
        row.addWidget(button("＋透镜", lambda: self.add_element("lens")))
        row.addWidget(button("＋光阑", lambda: self.add_element("aperture")))
        row.addWidget(button("移除选中", self.remove_element))
        el.addLayout(row)
        hint = QLabel("位置、参数和口径均用 mm。参数为焦距或光阑直径。\n透镜口径留空表示不限，同位置按列表顺序执行。")
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#64748b;font-size:10px;")
        el.addWidget(hint)
        left_layout.addWidget(element_box)
        # 每组内容紧接自己的标题，展开时只推开下面的设置。
        self.advanced_toggle = DisclosureButton("计算与性能设置")
        self.advanced_toggle.toggled.connect(performance_box.setVisible)
        left_layout.addWidget(self.advanced_toggle)
        left_layout.addWidget(performance_box)
        performance_box.hide()
        self.mode_toggle = DisclosureButton("输入横模与相干叠加")
        self.mode_toggle.toggled.connect(mode_box.setVisible)
        left_layout.addWidget(self.mode_toggle)
        left_layout.addWidget(mode_box)
        mode_box.hide()
        scan_box = QGroupBox("单参数扫描")
        sf = QFormLayout(scan_box)
        self.scan_target = RefinedComboBox()
        self.scan_target.currentIndexChanged.connect(self.scan_defaults)
        self.scan_low = spin(60, -1e6, 1e6, 9, " mm")
        self.scan_high = spin(180, -1e6, 1e6, 9, " mm")
        self.scan_default_range = None
        self.scan_count = NumericSpinBox()
        self.scan_count.setRange(3, 51)
        self.scan_count.setValue(9)
        sf.addRow("扫描元件", self.scan_target)
        sf.addRow("起点", self.scan_low)
        sf.addRow("终点", self.scan_high)
        sf.addRow("点数", self.scan_count)
        self.scan_button = button("开始扫描", self.start_scan)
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
        self.source_panel = source_box
        self.element_panel = element_box
        self.performance_panel = performance_box
        self.mode_panel = mode_box
        left_layout.addStretch()
        self.parameter_scroll = QScrollArea()
        self.parameter_scroll.setWidgetResizable(True)
        self.parameter_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.parameter_scroll.setMinimumWidth(330)
        self.parameter_scroll.setMaximumWidth(440)
        self.parameter_scroll.setWidget(left)
        splitter.addWidget(self.parameter_scroll)
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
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
        rv.addLayout(metrics)
        self.axis_summary = QGroupBox("双轴光束指标 · 固定 x/y 投影")
        self.axis_summary.setToolTip("表中复场 M² 由相干输入光场计算；最小直径取最后启用元件后的已计算观察面。")
        axis_layout = QGridLayout(self.axis_summary)
        for col, title in enumerate(("方向", "复场入射 M²", "最小 D4σ / μm", "最小值 z / mm", "出射半角 / mrad")):
            axis_layout.addWidget(QLabel(title), 0, col)
        self.axis_values = {}
        for row, axis in enumerate("xy", 1):
            axis_layout.addWidget(QLabel(axis), row, 0)
            values = [QLabel("—") for _ in range(4)]
            for col, label in enumerate(values, 1):
                axis_layout.addWidget(label, row, col)
            self.axis_values[axis] = values
        self.manual_m2_summary = WrappingLabel()
        self.manual_m2_summary.setToolTip("等效二阶矩传播沿用输入束腰参数，并忽略口径截光。")
        self.manual_m2_summary.hide()
        axis_layout.addWidget(self.manual_m2_summary, 3, 0, 1, 5)
        rv.addWidget(self.axis_summary)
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
        scene_toolbar = QHBoxLayout()
        self.scene_caption = QLabel("2D 光路 · r86 示意")
        self.scene_caption.setWordWrap(True)
        self.scene_caption.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.quick_display = button("3D", self.switch_display)
        self.quick_display.setToolTip("直接切换二维与三维光路，保留计算结果")
        scene_toolbar.addWidget(self.quick_display)
        scene_toolbar.addWidget(self.scene_caption, 1)
        self.play_button = button("播放传播", self.toggle_play)
        scene_toolbar.addWidget(self.play_button)
        self.side_view = button("侧视", lambda: self.scene.view_xy() if self.scene else None)
        self.front_view = button("正看光斑", lambda: self.scene.view_yz() if self.scene else None)
        scene_toolbar.addWidget(self.side_view)
        scene_toolbar.addWidget(self.front_view)
        self.reset_view_button = button("复位视角", self.reset_scene_view)
        scene_toolbar.addWidget(self.reset_view_button)
        scene_toolbar.addWidget(button("场景截图", self.screenshot))
        sv.addLayout(scene_toolbar)
        main_views.addWidget(self.scene_frame)
        self.tabs = QTabWidget()
        self.spot_plot, self.profile_plot = PlotCanvas(), PlotCanvas()
        self.surface_plot = PlotCanvas(surface=True)
        self.tabs.addTab(self.spot_plot, "光斑")
        self.tabs.addTab(self.profile_plot, "剖面")
        self.tabs.addTab(self.surface_plot, "强度曲面")
        self.energy_plot = PlotCanvas()
        self.tabs.addTab(self.energy_plot, "包围能量")
        self.phase_plot = PlotCanvas()
        self.tabs.addTab(self.phase_plot, "相位")
        self.tabs.setTabToolTip(4, "按当前观察面在 CPU 重算复场，低于峰值 −60 dB 的区域隐藏。")
        self.tabs.setMinimumWidth(300)
        self.tabs.currentChanged.connect(self.draw_plane)
        self.tabs.setCornerWidget(button("导出此图", lambda: self.export_named(("spot","profile","surface","energy","phase")[self.tabs.currentIndex()])))
        main_views.addWidget(self.tabs)
        main_views.setSizes([590, 530])
        views = QSplitter(Qt.Vertical)
        views.setChildrenCollapsible(False)
        upper = QWidget()
        upper_layout = QVBoxLayout(upper)
        upper_layout.setContentsMargins(0, 0, 0, 0)
        upper_layout.addWidget(main_views, 1)
        self.upper_view = upper
        views.addWidget(upper)
        observer = QHBoxLayout()
        observer.addWidget(QLabel("观察屏 z"))
        self.plane_slider = QSlider(Qt.Horizontal)
        self.plane_slider.setRange(0, 64)
        self.plane_slider.setAccessibleName("观察屏位置")
        self.plane_slider.valueChanged.connect(self.request_plane_draw)
        observer.addWidget(self.plane_slider, 1)
        self.plane_label = QLabel("— mm")
        self.plane_label.setMinimumWidth(155)
        observer.addWidget(self.plane_label)
        self.log_scale = QCheckBox("对数光斑")
        self.log_scale.toggled.connect(self.draw_plane)
        observer.addWidget(self.log_scale)
        observer.addWidget(button("定位最小光斑", self.locate_focus))
        self.observer_bar = QWidget()
        self.observer_bar.setObjectName("observer")
        self.observer_bar.setLayout(observer)
        self.bottom = QTabWidget()
        self.beam_plot, self.scan_plot = PlotCanvas(), PlotCanvas()
        self.beam_plot.mpl_connect("button_press_event", self.pick_observer)
        self.bottom.addTab(self.beam_plot, "轴向传播")
        self.bottom.addTab(self.scan_plot, "扫描曲线")
        self.scan_table = QTableWidget()
        self.scan_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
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
        longitudinal_tools.addWidget(self.longitudinal_note, 1)
        longitudinal_layout.addLayout(longitudinal_tools)
        self.longitudinal_plot = PlotCanvas()
        self.longitudinal_plot.mpl_connect("button_press_event", self.locate_longitudinal_plane)
        longitudinal_layout.addWidget(self.longitudinal_plot, 1)
        self.bottom.addTab(longitudinal_panel, "纵向强度")
        self.bottom.setCornerWidget(button("导出本页", self.export_bottom))
        self.workspace_pages = {1: 0, 2: 1}
        self.bottom.currentChanged.connect(lambda _: self.update_workspace_views())
        self.bottom.setMinimumHeight(200)
        views.addWidget(self.bottom)
        views.setStretchFactor(0, 5)
        views.setStretchFactor(1, 3)
        self.main_views = main_views
        self.workspace_views = views
        rv.addWidget(views, 1)
        rv.addWidget(self.observer_bar)
        exports = QHBoxLayout()
        self.result_state = QLabel("尚未计算")
        self.result_state.setStyleSheet("color:#475569;")
        exports.addWidget(self.result_state, 1)
        self.export_csv_button = button("导出传播数据", self.export_data)
        exports.addWidget(self.export_csv_button)
        self.export_target = RefinedComboBox()
        self.export_target.setAccessibleName("导出图像类型")
        for label, key in (("当前光斑分析", "current"), ("光斑图", "spot"), ("剖面强度曲线", "profile"),
                           ("强度曲面", "surface"), ("包围能量", "energy"), ("轴向传播", "beam"), ("参数扫描", "scan"),
                           ("A/B 对比", "compare"), ("纵向强度", "longitudinal"), ("包裹相位", "phase")):
            self.export_target.addItem(label, key)
        exports.addWidget(self.export_target)
        exports.addWidget(button("导出图片", self.export_plot))
        rv.addLayout(exports)
        splitter.addWidget(right)
        parameter_width = 340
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
        self.apply_display_mode()
        self.fill_project(preset("单透镜聚焦"))
        self.memory_timer = QTimer(self)
        self.memory_timer.setInterval(5000)
        self.memory_timer.timeout.connect(self.update_sampling_info)
        self.memory_timer.start()
        if auto_compute:
            self.preview_timer.start()

    def change_workspace(self, index):
        """共享输入和结果，只切换任务布局，不触发重新求解。"""
        self.scan_panel.setVisible(index == 2)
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
        self.axis_summary.setVisible(index == 1)
        self.observer_bar.setVisible(index != 2)
        can_play = index == 0 and not compute_only
        self.play_button.setEnabled(can_play)
        if not can_play and self.play_timer.isActive():
            self.play_timer.stop()
            self.play_button.setText("播放传播")
        self.export_csv_button.setText("导出扫描表" if index == 2 else "导出传播数据")
        if self.result is not None:
            self.draw_plane()

    def switch_display(self):
        target = "3d" if self.display_mode.currentData() == "2d" else "2d"
        self.display_mode.setCurrentIndex(self.display_mode.findData(target))

    def pick_observer(self, event):
        """点击光路或传播曲线，定位距离最近的已计算观察面。"""
        if self.result is None or event.inaxes is None or event.button != 1 or event.xdata is None:
            return
        if event.inaxes in self.schematic_plot.data_axes() + self.beam_plot.data_axes():
            self.plane_slider.setValue(int(np.argmin(abs(self.result.z - event.xdata * 1e-3))))

    def reset_scene_view(self):
        if self.scene is not None:
            self.scene.reset_view()

    def release_memory_cache(self):
        """显式释放可重建的结果和显卡缓存，保留当前计算结果供查看与导出。"""
        if self.job and self.job.isRunning():
            self.status.setText("请等待当前计算完成后清空缓存。")
            return
        self.result_cache.clear()
        self.clear_baseline()
        self.longitudinal_result = None
        self.stop_analysis()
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

    def apply_display_mode(self, *_):
        """按需创建三维上下文；退出三维时释放场景，计算模式不自动绘图。"""
        mode = self.display_mode.currentData()
        if self.settings is not None:
            self.settings.setValue("display_mode", mode)
        if mode != "3d" and self.scene is not None:
            old, self.scene = self.scene, None
            self.scene_stack.removeWidget(old.interactor)
            old.result = None
            old.clear()
            old.close()
            old.deleteLater()
        if mode == "3d":
            if self.scene is None:
                from .scene import OpticalScene
                self.scene = OpticalScene(self.scene_stack)
                self.scene_stack.addWidget(self.scene.interactor)
                if self.result is not None:
                    self.scene.set_result(self.result)
            self.scene_stack.setCurrentWidget(self.scene.interactor)
        else:
            self.scene_stack.setCurrentWidget(self.schematic_plot if mode == "2d" else self.compute_placeholder)
        self.tabs.setVisible(mode != "none")
        self.sync_workspace_tabs()
        for control in (self.side_view, self.front_view, self.reset_view_button):
            control.setVisible(mode == "3d")
            control.setEnabled(mode == "3d")
        if mode == "none":
            self.stop_analysis()
            self.phase_data = self.phase_index = None
            self.phase_plot.clear_data()
        self.quick_display.setText("切到 3D" if mode == "2d" else "切到 2D")
        self.scene_caption.setText({"3d":"横向 ×25", "2d":"点击光路定位观察屏", "none":"仅计算"}[mode])
        if mode == "none":
            for plot in (self.schematic_plot, self.spot_plot, self.profile_plot, self.surface_plot,
                         self.energy_plot, self.beam_plot, self.scan_plot, self.compare_plot, self.longitudinal_plot):
                plot.clear_data()
        else:
            if self.scan_rows and not self.scan_plot.figure.axes:
                kind = self.scan_project.elements[self.scan_options[0]].kind
                self.scan_plot.scanning(self.scan_rows, kind)
            if self.longitudinal_result is not None and not self.longitudinal_plot.figure.axes:
                self.draw_longitudinal()
        if mode != "none" and self.comparison is not None:
            if self.comparison[-1] != self.compare_mode.currentText():
                self.compare_results()
            else:
                self.draw_comparison()
        if self.result is not None:
            self.draw_plane()
        if hasattr(self, "project_name"):
            self.update_sampling_info()

    def mark_dirty(self, *_):
        if not self.loading:
            self.update_sampling_info()
            self.revision += 1
            try:
                self.dirty = (self.result is None or self.read_project(validate=False) != self.result_request_project
                              or self.backend_choice.currentData() != self.result_request_backend)
            except ValueError:
                self.dirty = True
            self.compare_revision = None
            if hasattr(self, "compare_button"):
                self.compare_button.setText("计算 B 并比较")
                self.clear_comparison()
            if hasattr(self, "result_state"):
                if self.result is not None and not self.dirty:
                    quality = "快速预览" if self.result.provenance.get("quality") == "preview" else "完整计算"
                    self.result_state.setText(quality + " · 参数已恢复 · 显示已计算结果")
                else:
                    self.result_state.setText("参数已修改 · 当前图为上次结果" if self.result is not None else "参数已修改 · 尚无光场结果")
            if hasattr(self, "auto_preview") and self.auto_preview.isChecked():
                self.pending_preview = True
                self.preview_timer.start()
                if self.job and self.job.isRunning() and self.job.kind in ("simulate", "preview"):
                    self.job.cancel.set()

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
        if not self.job or not self.job.isRunning():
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
        finally:
            self.loading = False
        self.refresh_targets()
        self.saved_project = self.read_project(validate=False)
        self.mark_dirty()

    def update_sampling_info(self, *_):
        if self.loading or not hasattr(self, "table") or not hasattr(self, "memory_info"):
            return
        dx = self.window_size.value() * 1000 / int(self.grid.currentText())
        dz = self.length.value() / (self.samples.value() - 1)
        self.sampling_info.setText(f"完整计算：Δx={dx:.3f} μm，Δz={dz:.3f} mm。\n自动预览最多 256×256 / 33 点；精细结果请点完整计算。")
        try:
            p = self.read_project(validate=False)
            if not np.isfinite(p.length) or p.length <= 0 or any(not np.isfinite(e.z) for e in p.elements):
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
        def millimeters(value):
            # 通过十进制数移位，保持米制数值往返转换的精度。
            return format(Decimal(str(value)).scaleb(3), "f")

        row = self.table.rowCount()
        self.table.insertRow(row)
        for col, text in enumerate(("透镜" if e.kind == "lens" else "光阑", millimeters(e.z),
                                    millimeters(e.value), e.label)):
            item = QTableWidgetItem(text)
            if col == 0:
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(row, col, item)
        enabled = QTableWidgetItem()
        enabled.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsSelectable)
        enabled.setCheckState(Qt.Checked if e.enabled else Qt.Unchecked)
        self.table.setItem(row, 4, enabled)
        diameter = QTableWidgetItem("" if e.clear_diameter is None else millimeters(e.clear_diameter))
        if e.kind != "lens":
            diameter.setFlags(diameter.flags() & ~Qt.ItemIsEditable)
        self.table.setItem(row, 5, diameter)

    def read_project(self, validate=True):
        elements = []
        modes = []
        try:
            for row in range(self.mode_table.rowCount()):
                modes.append(Mode(self.mode_table.cellWidget(row, 0).currentText(),
                                  int(self.mode_table.item(row, 1).text()), int(self.mode_table.item(row, 2).text()),
                                  float(self.mode_table.item(row, 3).text()), float(self.mode_table.item(row, 4).text())))
        except (ValueError, AttributeError) as exc:
            raise ValueError("模式阶数须为整数，振幅与相位须为数值") from exc
        try:
            for row in range(self.table.rowCount()):
                diameter = self.table.item(row, 5).text().strip()
                elements.append(Element("lens" if self.table.item(row, 0).text() == "透镜" else "aperture",
                    float(Decimal(self.table.item(row, 1).text()).scaleb(-3)),
                    float(Decimal(self.table.item(row, 2).text()).scaleb(-3)),
                    self.table.item(row, 3).text(), self.table.item(row, 4).checkState() == Qt.Checked,
                    float(Decimal(diameter).scaleb(-3)) if diameter else None))
        except (ValueError, AttributeError, DecimalException) as exc:
            raise ValueError("元件位置与焦距/直径须为数值，透镜口径可留空") from exc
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
                       **manual_m2)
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
        if not self.loading and item.column() == 4:
            self.refresh_targets(keep_row=self.scan_target.currentData())
        if not self.loading and item.column() in (2, 3):
            index = self.scan_target.findData(item.row())
            if item.column() == 3 and index >= 0:
                self.scan_target.setItemText(index, self.scan_target_label(item.row()))
            elif (item.column() == 2 and index >= 0 and index == self.scan_target.currentIndex()
                  and self.scan_default_range == (self.scan_low.value(), self.scan_high.value())):
                self.scan_defaults()
        self.mark_dirty()

    def scan_defaults(self, *_):
        i = self.scan_target.currentData()
        if i is None or not self.table.item(i, 2):
            return
        try:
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
            actual = preview_project(p) if kind == "preview" else p
        except Exception as exc:
            if automatic:
                self.status.setText("等待有效参数：" + str(exc))
                self.pending_preview = False
            else:
                self.show_error(str(exc))
            return
        self.preview_timer.stop()
        self.pending_preview = False
        self.pending_full = False
        self.job = Job(kind, actual, options, self.backend_choice.currentData(), self.revision, self.result_cache)
        self.job.request_project = p
        self.job.completed.connect(self.accept_job_result, Qt.QueuedConnection)
        self.job.failed.connect(self.job_failed, Qt.QueuedConnection)
        self.job.progress.connect(self.job_progress, Qt.QueuedConnection)
        self.job.finished.connect(self.job_finished, Qt.QueuedConnection)
        self.run_button.setEnabled(kind == "preview")
        self.scan_button.setEnabled(False)
        self.convergence_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.progress.setValue(0)
        self.status.setText("预览更新中 · 可继续修改参数" if kind == "preview" else "完整任务计算中 · 可继续操作视图")
        self.job.start()

    def compute(self, *, compare_after=False):
        running = self.job is not None and self.job.isRunning()
        if running and self.job.kind != "preview":
            self.status.setText("请等待当前任务完成或取消后再计算光场。")
            return
        if compare_after:
            self.compare_revision = self.revision
        self.preview_timer.stop()
        self.pending_preview = False
        if running:
            self.pending_full = True
            self.job.cancel.set()
            return
        self.launch_job("simulate")

    def start_scan(self):
        target = self.scan_target.currentData()
        if target is None:
            self.status.setText("请先启用要扫描的元件。")
            return
        low = float(Decimal(str(self.scan_low.value())).scaleb(-3))
        high = float(Decimal(str(self.scan_high.value())).scaleb(-3))
        self.launch_job("scan", (target, low, high, self.scan_count.value()))

    def start_convergence(self):
        self.launch_job("convergence")

    def show_convergence_report(self):
        ConvergenceDialog(self, self.last_convergence, self.convergence_text).exec()

    def cancel_job(self):
        self.preview_timer.stop()
        self.pending_preview = self.pending_full = False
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
        self.run_button.setEnabled(True)
        self.scan_button.setEnabled(self.scan_target.count() > 0)
        self.convergence_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        if not self.closing:
            if self.pending_full:
                QTimer.singleShot(0, lambda: self.compute()
                                  if self.job is job and self.pending_full and not self.closing else None)
                return
            if self.compare_revision == self.revision and job.kind == "simulate":
                self.compare_revision = None
                if job.request_project == self.full_project and not self.dirty:
                    self.compare_results()
            if self.pending_preview and self.auto_preview.isChecked() and not self.preview_timer.isActive():
                self.preview_timer.start(1)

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
        if self.job.kind in ("simulate", "preview"):
            self.result_request_project = copy.deepcopy(self.job.request_project)
            self.result_request_backend = self.job.backend
            try:
                self.dirty = self.read_project(validate=self.job.kind != "preview") != self.job.request_project
            except ValueError:
                self.dirty = True
            self.full_project = self.job.request_project.clone() if self.job.kind == "simulate" else None
            self.full_backend = self.job.backend if self.job.kind == "simulate" else None
            self.compare_button.setText("与当前 B 对比" if self.full_project is not None and not self.dirty else "计算 B 并比较")
        if self.job.kind == "scan":
            self.scan_rows = result
            self.scan_project = self.job.project.clone()
            self.scan_options = self.job.options
            kind = self.job.project.elements[self.job.options[0]].kind
            if self.display_mode.currentData() != "none":
                self.scan_plot.scanning(result, kind)
            self.scan_table.setColumnCount(6)
            self.scan_table.setHorizontalHeaderLabels(["参数/mm", "最小r86/μm", "最小值位置/mm", "透过率/%", "状态", "说明"])
            self.scan_table.setRowCount(len(result))
            for row, item in enumerate(result):
                failed = item["status"] == "error"
                metrics = ("—", "—", "—") if failed else (
                    f"{item['min_r86_m']*1e6:.2f}",
                    f"{item['focus_z_m']*1e3:.2f}（{'边界' if item.get('boundary_minimum') else '内部'}）",
                    f"{item['transmission']*100:.2f}")
                label = {"ok": "成功", "warning": "警告", "error": "失败"}[item["status"]]
                for col, value in enumerate((f"{item['value_m']*1e3:.12g}", *metrics, label, item["note"])):
                    cell = QTableWidgetItem(value)
                    if col == 1 and not failed:
                        axes = []
                        for axis in "xy":
                            diameter = item.get(f"min_d4sigma_{axis}_m")
                            position = item.get(f"min_d4sigma_{axis}_z_m")
                            angle = item.get(f"half_angle_{axis}_rad")
                            if diameter is not None and position is not None:
                                boundary = "（边界）" if item.get(f"d4sigma_{axis}_boundary_minimum") else ""
                                text = f"{axis}：最小 D4σ {diameter*1e6:.2f} μm，z={position*1e3:.2f} mm{boundary}"
                                if angle is not None:
                                    text += f"，出射半角 {angle*1e3:.3g} mrad"
                                axes.append(text)
                        cell.setToolTip("\n".join(axes))
                    self.scan_table.setItem(row, col, cell)
            self.scan_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
            self.workspace.setCurrentIndex(2)
            self.bottom.setCurrentIndex(2 if self.display_mode.currentData() == "none" else 1)
            counts = [sum(row["status"] == key for row in result) for key in ("ok", "warning", "error")]
            self.status.setText(f"扫描完成 · 成功 {counts[0]} 点 · 警告 {counts[1]} 点 · 失败 {counts[2]} 点")
        elif self.job.kind == "convergence":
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
            self.convergence_text = "\n\n".join([*sections, result.get("image_comparison", ""), result["note"]])
            self.convergence_report_button.setEnabled(True)
            self.status.setText("焦区 r86 等收敛指标已计算，点击「查看结果」查看基准、加密值及记录路径。")
        else:
            changed = self.result is not result
            self.result = result
            if changed:
                self.stop_analysis()
                self.phase_data = self.phase_index = self.longitudinal_data = None
                if self.phase_plot.figure.axes:
                    self.phase_plot.clear_data()
                if self.longitudinal_result is not None:
                    self.longitudinal_result = None
                    self.longitudinal_plot.reset()
                    self.longitudinal_plot.draw_idle()
                if self.scene is not None:
                    self.scene.set_result(result)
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
            for axis, labels in self.axis_values.items():
                measurements = result.beam_axes.get(axis, {})
                columns = (("input_m2", 1), ("min_diameter_m", 1e6),
                           ("min_z_m", 1e3), ("half_angle_rad", 1e3))
                for label, (key, scale) in zip(labels, columns):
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

            if changed:
                self.plane_slider.blockSignals(True)
                self.plane_slider.setRange(0, len(result.z)-1)
                self.plane_slider.setValue(k)
                self.plane_slider.blockSignals(False)
                self.draw_plane()
            self.status.setText("；".join(result.warnings) if result.warnings else
                                "计算完成 · 采样诊断无明显异常；尚需网格与窗口收敛验证 · 高斯与 r86 指标不同")
        if self.job.kind == "scan":
            self.result_state.setText("扫描为任务参数快照 · 主场景与指标卡保留上次光场结果")
        elif self.job.kind == "convergence":
            self.result_state.setText("收敛检查使用独立参数快照 · 主场景仍为上次光场结果")
        else:
            backend = result.provenance.get("backend", {})
            quality = "快速预览 · 未完成精度验证" if self.job.kind == "preview" else "完整计算"
            self.result_state.setText("参数已修改 · 显示任务快照结果" if self.dirty else
                f"{quality} · N={result.project.grid} · {backend.get('used', 'cpu').upper()}" +
                (" · 复用缓存" if self.job.cache_hit else ""))
            self.result_state.setToolTip(backend.get("reason", ""))
        self.progress.setValue(100)

    def draw_plane(self, *_):
        if self.result is None:
            return
        r = self.result
        i = min(self.plane_slider.value(), len(r.z)-1)
        self.plane_label.setText(f"{r.z[i]*1e3:.2f} mm · r86={r.r86[i]*1e6:.1f} μm")
        mode = self.display_mode.currentData()
        if mode == "none":
            return
        workspace = self.workspace.currentIndex()
        if workspace == 0:
            if self.scene is not None:
                self.scene.set_plane(i, log=self.log_scale.isChecked(), smooth=self.spot_render.isChecked())
            elif mode == "2d":
                self.schematic_plot.schematic(r, i)
        if workspace == 1 and self.bottom.currentIndex() == 0:
            self.beam_plot.beam(r, i)
        if workspace == 2 or (workspace == 1 and self.bottom.currentIndex() == self.compare_tab):
            self.stop_analysis("phase")
            return
        tab = self.tabs.currentIndex()
        if tab != 4:
            self.stop_analysis("phase")
        if tab == 0:
            self.spot_plot.spot(r, i, self.log_scale.isChecked(), smooth=self.spot_render.isChecked())
        elif tab == 1:
            self.profile_plot.profile(r, i)
        elif tab == 2:
            self.surface_plot.intensity_surface(r, i)
        elif tab == 3:
            self.energy_plot.energy(r, i)
        elif self.phase_index != i:
            self.stop_analysis("phase")
            if self.phase_plot.ax is not None:
                self.phase_plot.clear_data()
                self.phase_index = self.phase_data = None
            if not self.phase_plot.figure.texts:
                self.phase_plot.figure.text(.5, .5, "正在重建观察面相位…", ha="center")
                self.phase_plot.draw_idle()
            self.phase_timer.start()

    def stop_analysis(self, kind=None):
        if kind in (None, "phase"):
            self.phase_timer.stop()
        if self.pending_analysis and kind in (None, self.pending_analysis[0]):
            self.pending_analysis = None
        if self.analysis_task and kind in (None, self.analysis_task.kind):
            self.analysis_task.cancel.set()

    def request_phase(self):
        if self.result is not None and self.tabs.currentIndex() == 4 and not self.closing:
            self.start_analysis("phase", self.plane_slider.value())

    def start_analysis(self, kind, index):
        if self.analysis_task is not None:
            if self.analysis_task.kind == kind:
                self.analysis_task.cancel.set()
            self.pending_analysis = (kind, index)
            return
        task = self.analysis_task = AnalysisTask(self.result, kind, index)
        task.ready.connect(self.accept_analysis, Qt.QueuedConnection)
        task.failed.connect(self.analysis_error, Qt.QueuedConnection)
        task.finished.connect(self.analysis_finished, Qt.QueuedConnection)
        task.start()

    @Slot(str)
    def analysis_error(self, message):
        task = self.sender()
        if self.closing or task is not self.analysis_task or task.cancel.is_set():
            return
        self.status.setText(message)
        if task.kind == "phase":
            self.phase_plot.clear_data()
            self.phase_plot.figure.text(.5, .5, "相位重建失败，请查看下方状态", ha="center")
            self.phase_plot.draw_idle()
        else:
            self.longitudinal_note.setText("投影失败，请查看下方状态")

    @Slot(object)
    def accept_analysis(self, data):
        task = self.sender()
        if self.closing or task is not self.analysis_task or task.cancel.is_set() or task.result is not self.result:
            return
        if task.kind == "phase":
            if self.plane_slider.value() == task.index and self.tabs.currentIndex() == 4:
                self.phase_index, self.phase_data = task.index, data
                plot_phase(self.phase_plot, task.result, task.index, data)
        else:
            self.longitudinal_result = task.result
            self.longitudinal_data, self.longitudinal_kind = data, task.index
            self.draw_longitudinal()

    @Slot()
    def analysis_finished(self):
        task = self.sender()
        if task is not self.analysis_task:
            return
        task.wait()
        self.analysis_task = None
        task.deleteLater()
        pending, self.pending_analysis = self.pending_analysis, None
        if pending and not self.closing:
            self.start_analysis(*pending)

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
            self.compute()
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
                ia = np.abs(a.z[:, None] - b.z[None, :]).argmin(axis=0)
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
        self.compare_plot.compare(a, i, b, j, mode, view=view)

    def show_longitudinal(self):
        if self.display_mode.currentData() == "none":
            self.status.setText("仅计算模式下不绘制纵向强度图")
            return
        if self.result is None or self.dirty:
            self.status.setText("请先更新当前光场结果")
            return
        axis = self.longitudinal_axis.currentData()
        self.stop_analysis("longitudinal")
        if axis == "integral" or isinstance(self.result.intensity, np.memmap):
            self.longitudinal_note.setText("正在读取光场…")
            self.start_analysis("longitudinal", axis)
            return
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
        else:
            self.play_timer.start()
            self.play_button.setText("暂停播放")

    def advance_plane(self):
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

    def export_data(self, *, scan=None):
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
            path = self.choose_path(f"导出{kind} · {project.name}", filename, "CSV (*.csv)", True, False)
            if path:
                targets = csv_export_paths(path, scan=is_scan)
                if any(file.is_dir() for file in targets):
                    raise ValueError("导出文件路径与已有目录重名，请选择其他文件名")
                expected = export_destination_state(targets)
                existing = [file.name for file, state in zip(targets, expected) if state is not None]
                if existing and self.ask_question(
                    "覆盖导出文件", "以下导出文件已存在，是否覆盖？\n" + "\n".join(existing),
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                    return
                if is_scan:
                    def write_files(csv_path, project_path, meta_path):
                        export_csv(scan_rows, csv_path)
                        project_path.write_text(project_json(project), encoding="utf-8")
                        meta_path.write_text(json.dumps({"element_index": scan_options[0],
                            "low_m": scan_options[1], "high_m": scan_options[2], "count": scan_options[3],
                            "algorithm_version": ALGORITHM_VERSION,
                            "project": asdict(project),
                            "metric": "末片透镜后粗搜索与局部细化的最小 r86；警告点需复核"},
                            ensure_ascii=False, indent=2), encoding="utf-8")
                    write_export_bundle(targets, write_files, expected=expected)
                else:
                    if report is not None and report["project"] != asdict(snapshot.project):
                        report = None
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

    def export_bottom(self):
        """数据表导出 CSV，其余页导出所见图像。"""
        if self.bottom.currentIndex() == 2:
            self.export_data(scan=True)
        else:
            self.export_named(("beam","scan","scan","compare","longitudinal")[self.bottom.currentIndex()])

    def export_plot(self):
        """按明确选择导出结果快照，支持未打开过的分析标签和白底矢量图。"""
        try:
            preview = False
            key = self.export_target.currentData()
            if key == "current":
                key = ("spot", "profile", "surface", "energy", "phase")[self.tabs.currentIndex()]
            labels = {"phase": "包裹相位", "spot": "光斑图", "profile": "剖面强度曲线", "surface": "强度曲面",
                      "energy": "包围能量", "beam": "轴向传播", "scan": "参数扫描",
                      "compare": "A/B 对比", "longitudinal": "纵向强度"}
            if key == "phase":
                if self.result is None or self.phase_index != self.plane_slider.value() or self.phase_data is None:
                    raise ValueError("请打开相位页并等候当前观察面的相位重建完成")
                r, index, phase = self.result, self.phase_index, self.phase_data
                plot = self.phase_plot
                preview = r.provenance.get("quality") == "preview"
            elif key == "compare":
                comparison = self.comparison
                if comparison is None:
                    raise ValueError("请先生成 A/B 对比")
                plot = self.compare_plot
                comparison_view = self.compare_view.currentIndex()
            elif key == "longitudinal":
                r = self.longitudinal_result
                if r is None:
                    raise ValueError("请先生成纵向强度图")
                preview = r.provenance.get("quality") == "preview"
                plot = self.longitudinal_plot
                section, section_data = self.longitudinal_kind, self.longitudinal_data
            elif key == "scan":
                if not self.scan_rows:
                    raise ValueError("请先完成参数扫描")
                kind = self.scan_project.elements[self.scan_options[0]].kind
                scan_rows = self.scan_rows
                plot = self.scan_plot
                if not plot.figure.axes:
                    plot.scanning(scan_rows, kind)
            else:
                if self.result is None:
                    raise ValueError("请先完成光场计算")
                r = self.result
                preview = r.provenance.get("quality") == "preview"
                logarithmic = self.log_scale.isChecked()
                smooth = self.spot_render.isChecked()
                index = min(self.plane_slider.value(), len(r.z) - 1)
                plot = {"spot": self.spot_plot, "profile": self.profile_plot, "surface": self.surface_plot,
                        "energy": self.energy_plot, "beam": self.beam_plot}[key]
                # 未打开的标签只初始化一次；已有画布保留设置窗口和未应用的草稿。
                if not plot.figure.axes:
                    if key == "spot":
                        plot.spot(r, index, logarithmic, smooth=smooth)
                    else:
                        method = {"profile": "profile", "surface": "intensity_surface", "energy": "energy", "beam": "beam"}[key]
                        getattr(plot, method)(r, index)
            axis_limits = copy.deepcopy(plot.axis_limits)
            path = self.choose_path("导出" + labels[key], key + ("-preview.png" if preview else ".png"), "PNG (*.png);;SVG (*.svg);;PDF (*.pdf)")
            if path:
                # 文件对话框打开期间允许自动预览继续，导出使用独立画布固定调用时的快照。
                plot = PlotCanvas(surface=key == "surface")
                plot.axis_limits = axis_limits
                if key == "compare":
                    plot.figure.set_size_inches(10, 7)
                    plot.compare(*comparison, view=comparison_view)
                elif key == "longitudinal":
                    plot.longitudinal(r, section, section_data)
                elif key == "phase":
                    plot_phase(plot, r, index, phase)
                elif key == "scan":
                    plot.scanning(scan_rows, kind)
                elif key == "spot":
                    plot.spot(r, index, logarithmic, smooth=smooth)
                else:
                    method = {"profile": "profile", "surface": "intensity_surface", "energy": "energy", "beam": "beam"}[key]
                    getattr(plot, method)(r, index)
                if preview:
                    snapshot_title = plot.figure.suptitle(f"快速预览 · N={r.project.grid} · 未完成精度验证")
                elif key == "longitudinal":
                    snapshot_title = plot.figure.suptitle(f"完整计算 · N={r.project.grid}")
                else:
                    snapshot_title = None
                labels_to_keep = []
                for axes in plot.figure.axes:
                    labels_to_keep.extend((axes.xaxis.label, axes.yaxis.label, axes.title))
                    if hasattr(axes, "zaxis"):
                        labels_to_keep.append(axes.zaxis.label)
                if snapshot_title is not None:
                    labels_to_keep.append(snapshot_title)
                try:
                    if not Path(path).suffix:
                        path += ".png"
                    with stage_image(path) as staged:
                        plot.figure.savefig(staged, dpi=300, facecolor="white", edgecolor="white", transparent=False,
                                            bbox_inches="tight", pad_inches=.15, bbox_extra_artists=labels_to_keep)
                finally:
                    plot.close()
                    plot.deleteLater()
                self.status.setText("已导出白底" + labels[key] + "：" + path)
        except Exception as exc:
            self.show_error(str(exc))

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
        self.stop_analysis()
        if self.analysis_task:
            self.analysis_task.wait()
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
            self.scene.close()
        super().closeEvent(event)


def main():
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.show()
    return app.exec()

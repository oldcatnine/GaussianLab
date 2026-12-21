"""光场诊断中的独立核验页。仅在首次打开时创建，在后台对照实际观察面。"""
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from .charts import PlotCanvas
from .controls import RefinedComboBox
from .jobs import AnalysisQueue
from .plot_export import PlotSnapshot
from .reference import METHODS, RANGES, export_reference


def _position_list(result, current_index):
    """常用位置先列出，再列出其余观察面，元件和指定面与均匀面共用原索引。"""
    combo = RefinedComboBox()
    combo.setAccessibleName("核验位置")
    combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    combo.setMinimumContentsLength(14)
    n = len(result.z)
    labels = {}

    def add(i, name):
        labels.setdefault(i, []).append(name)

    add(min(max(current_index, 0), n-1), "当前屏")
    add(result.focus_index, "焦面")
    if result.project.probe_z is not None:
        add(int(np.searchsorted(result.z, result.project.probe_z)), "指定面")
    add(n-1, "末端")
    add(0, "入口")
    for i, names in labels.items():
        combo.addItem(f"{' / '.join(names)}  ·  {result.z[i]*1e3:.7g} mm", i)
    combo.insertSeparator(combo.count())
    for i, z in enumerate(result.z):
        if i not in labels:
            combo.addItem(f"第 {i+1} 面  ·  {z*1e3:.9g} mm", i)
    return combo


def _text(style=""):
    label = QLabel()
    label.setTextFormat(Qt.PlainText)
    label.setTextInteractionFlags(Qt.TextSelectableByMouse)
    label.setWordWrap(True)
    if style:
        label.setObjectName(style)
    return label


class DiagnosticPlotPage(QWidget):
    """诊断曲线页面共用导出、取消、状态反馈及线程回收。"""

    def _message(self, text):
        self.feedback.setText(text)
        self.feedback.show()

    def image_label(self):
        return "导出曲线"

    def export_plot(self):
        if self._export:
            if self.desk.export_task is self._export:
                self.desk.cancel_export()
            return
        if self.desk.export_task:
            self._message("工作台正在导出其他文件，请稍候。")
            return
        if self.report is not None:
            self.desk.export_plot(snapshot=self.capture_plot(), background=True)
            self._export = self.desk.export_task
            if self._export:
                self.image_button.setText("取消导出")
                self._message("图像正在后台导出，可以更换观察面或关闭诊断窗口。")

    def _poll_export(self):
        if self._export and self.desk.export_task is not self._export:
            self._message(self.desk.status.text())
            self._export = None
            self.image_button.setText(self.image_label())
            self.image_button.setEnabled(self.report is not None)

    def shutdown(self):
        self.queue.close()
        self.result = None


class ReferenceView(DiagnosticPlotPage):
    def __init__(self, desk, result, current_index):
        super().__init__()
        self.desk = desk
        self.result = result
        self.report = self._export = None
        self._checking = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(7)
        top = QHBoxLayout()
        layout.addLayout(top)
        self.position = _position_list(result, current_index)
        self.span = RefinedComboBox()
        self.span.setAccessibleName("正半轴核验范围")
        self.span.setToolTip("主光斑取 2.2 倍本面 r86，至少取 8 个像素间距。所有范围受原始窗口限制。")
        for key, name in RANGES.items():
            self.span.addItem(name, key)
        self.expand_button = QPushButton("扩窗复核")
        self.expand_button.clicked.connect(self.expand)
        self.csv_button = QPushButton("导出数据")
        self.csv_button.setToolTip("保存逐点 CSV、可重新打开的项目及核验方法和读数。")
        self.csv_button.clicked.connect(self.export_data)
        self.image_button = QPushButton("导出曲线")
        self.image_button.setObjectName("accentTool")
        self.image_button.clicked.connect(self.export_plot)
        top.addWidget(QLabel("观察面"))
        top.addWidget(self.position, 2)
        top.addWidget(QLabel("范围"))
        top.addWidget(self.span, 1)
        top.addSpacing(12)
        top.addWidget(self.expand_button)
        top.addWidget(self.csv_button)
        top.addWidget(self.image_button)

        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)
        self.notice = _text()
        self.notice.setAlignment(Qt.AlignCenter)
        self.notice.setStyleSheet("color:#475f74; font-size:14px; padding:24px;")
        self.stack.addWidget(self.notice)
        page = QWidget()
        body = QVBoxLayout(page)
        body.setContentsMargins(0,0,0,0)
        body.setSpacing(4)
        self.stack.addWidget(page)
        self.reading = _text("toolInfo")
        self.reading.setToolTip("强度差按所选区间的参考峰值归一。功率透过率以各自的入口功率为分母。")
        body.addWidget(self.reading)
        self.chart = PlotCanvas()
        body.addWidget(self.chart, 1)
        self.explanation = _text()
        self.explanation.setStyleSheet("color:#49617a; padding:2px 4px;")
        body.addWidget(self.explanation)
        self.feedback = _text()
        self.feedback.hide()
        layout.addWidget(self.feedback)

        self.queue = AnalysisQueue(self)
        self.queue.ready.connect(self._ready)
        self.queue.failed.connect(self._failed)
        self.destroyed.connect(self.queue.close)
        self.position.currentIndexChanged.connect(self.request)
        self.span.currentIndexChanged.connect(self.request)
        self.desk.export_timer.timeout.connect(self._poll_export)
        self.request()

    def selection(self):
        return self.position.currentData(), self.span.currentData()

    def request(self):
        if self.result is None:
            return
        self.queue.cancel("expand")
        self._checking = False
        self.report = None
        self.expand_button.setEnabled(False)
        self.expand_button.setText("扩窗复核")
        self.csv_button.setEnabled(False)
        self.image_button.setEnabled(self._export is not None)
        self.stack.setCurrentIndex(0)
        self.chart.clear_data()
        self.notice.setText("正在核对参考强度与二维计算结果…")
        if self._export is None:
            self.feedback.hide()
        self.queue.submit(self.result, "reference", self.selection())

    def _failed(self, task):
        if task.kind == "expand" and task.result is self.report:
            self._set_checking(False)
            self._message(task.error)
        elif task.result is self.result and task.index == self.selection():
            self.notice.setText(task.error)

    def _ready(self, task):
        source = self.report if task.kind == "expand" else self.result
        if task.result is not source or task.index != self.selection():
            return
        data = self.report = task.data
        ref, wide = data.ref, data.expanded
        self._set_checking(False)
        if self._export is None:
            self.feedback.hide()
        x = data.radius_m[data.worst_index]*1e3
        change = f"扩窗后  {wide.max_difference*100:.4g}%" if wide else f"x = {x:.5g} mm"
        self.reading.setText(f"最大强度差  {data.max_difference*100:.4g}%    ·    {change}"
                             f"        透过率    二维计算 {data.transmission:.4%}    /    参考 {ref.throughput:.4%}")
        method = METHODS[ref.method]
        if ref.change is not None:
            method += f" {ref.order} 阶，阶数加倍变化 {ref.change*100:.2g}%"
        detail = ("两条曲线共用本区间的参考峰值。下图为计算减参考，橙点标出绝对差最大处。核验只覆盖所列样点。"
                  if not wide else f"扩窗复核使用 CPU，{wide.grid}² 网格，窗口 {wide.window_m*1e3:.7g} mm。"
                  "下图为计算减参考，橙色为原方案，青色为扩窗。仅核对当前样点。")
        self.explanation.setText(
            f"{method}    ·    正 x 半轴 0 – {data.radius_m[-1]*1e3:.5g} mm，共 {len(data.radius_m)} 个样点。\n" + detail)
        self.stack.setCurrentIndex(1)
        self.chart.radial(*data.plot_data())
        self.expand_button.setEnabled(data.project.grid < 4096)
        self.csv_button.setEnabled(True)
        self.image_button.setEnabled(True)

    def _set_checking(self, active):
        self._checking = active
        if active:
            self.expand_button.setText("取消复核")
            self.expand_button.setToolTip("停止本次单面复核，保留原始核验结果。")
        elif self.report.expanded is not None:
            self.expand_button.setText("采用扩窗")
            self.expand_button.setToolTip("将项目的网格和窗口同时加倍，关闭窗口并按当前后端完整计算。"
                                         "只检查了这一面，请结合其他位置的差异决定。")
        else:
            self.expand_button.setText("扩窗复核")
            self.expand_button.setToolTip("保持像素间距，网格与窗口同时加倍，仅用 CPU 复算本面。不改动项目。"
                                         if self.report.project.grid < 4096 else "网格已达 4096，无法继续加倍。")

    def expand(self):
        if self.report is None:
            return
        if self._checking:
            self.queue.cancel("expand")
            self._set_checking(False)
            self._message("已取消复核，保留原始核验。")
        elif self.report.expanded is not None:
            try:
                self.desk.adopt_expanded_window(self.result, self.report)
            except ValueError as exc:
                self._message(str(exc))
                return
            self.window().accept()
            self.desk.compute(observe_at=self.report.z_m)
        else:
            self._set_checking(True)
            self._message("正在按相同像素间距扩窗，只复算选中的观察面。")
            self.queue.submit(self.report, "expand", self.selection())

    def capture_plot(self):
        data = self.report
        preview = data.provenance.get("quality") == "preview"
        quality = "快速预览" if preview else "完整计算"
        title = (f"{METHODS[data.ref.method]} · {quality} {data.project.grid}² · z = {data.z_m*1e3:.7g} mm"
                 f" · 最大强度差 {data.max_difference*100:.4g}%")
        if data.expanded is not None:
            title += f" · 扩窗后 {data.expanded.max_difference*100:.4g}%"
        limits = tuple((index, axis, tuple(pair)) for index, axes in self.chart.axis_limits.items()
                       for axis, pair in axes.items())
        return PlotSnapshot("radial", data.plot_data(), limits, preview, title, self.chart.curves.hidden)

    def export_data(self):
        data = self.report
        if data is None:
            return
        try:
            preview = data.provenance.get("quality") == "preview"
            name = "radial-preview.csv" if preview else "radial.csv"
            chosen = self.desk.select_data_target("导出独立核验 · " + data.project.name, name)
            if chosen:
                path, _, expected = chosen
                export_reference(data, path, expected=expected)
                self._message(f"已保存核验数据、项目和说明    {path}")
        except Exception as exc:
            self._message(f"数据导出失败    {exc}")

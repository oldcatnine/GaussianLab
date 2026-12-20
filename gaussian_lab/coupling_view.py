"""观察面单模耦合及相对当前对准位置的横向偏移容差。"""
from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from .charts import PlotCanvas
from .controls import NumericDoubleSpinBox
from .coupling import CouplingStudy, export_coupling
from .jobs import AnalysisQueue
from .plot_export import PlotSnapshot
from .reference_view import DiagnosticPlotPage, _position_list, _text


def _percent(value):
    """保留弱信号的数量级，避免显示与实际非零效率矛盾。"""
    return f"{100*value:.3e}%" if 0 < value < 1e-5 else f"{value:.3%}"


def _length(label, value, step, positive=False):
    box = NumericDoubleSpinBox()
    box.setAccessibleName(label)
    box.setDecimals(3)
    box.setRange(.001 if positive else -1e6, 1e6)
    box.setValue(value)
    box.setSuffix(" μm")
    box.setSingleStep(max(.001,round(step,3)))
    box.setKeyboardTracking(False)
    return box


class CouplingView(DiagnosticPlotPage):
    def __init__(self, desk, result, current_index):
        super().__init__()
        self.desk, self.result = desk, result
        self.study = CouplingStudy(result)
        self.report = self._export = None
        self.queue = AnalysisQueue(self)
        self.destroyed.connect(self.queue.close)
        self.queue.ready.connect(self._ready)
        self.queue.failed.connect(self._failed)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._submit)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12,10,12,10)
        layout.setSpacing(6)
        top = QHBoxLayout()
        layout.addLayout(top)
        self.position = _position_list(result,current_index)
        self.position.setAccessibleName("耦合观察面")
        top.addWidget(QLabel("观察面"))
        top.addWidget(self.position,1)
        self.reset_button = QPushButton("按本面估算")
        self.reset_button.setToolTip("取本面 2r86 和 8 个像素中较大者作为试算直径，偏移归零。该值不代表最佳匹配。")
        self.reset_button.clicked.connect(self.reset_receiver)
        self.csv_button = QPushButton("导出数据")
        self.csv_button.clicked.connect(self.export_data)
        self.image_button = QPushButton("导出曲线")
        self.image_button.setObjectName("accentTool")
        self.image_button.clicked.connect(self.export_plot)
        for button in (self.reset_button,self.csv_button,self.image_button):
            top.addWidget(button)
        fields = QHBoxLayout()
        layout.addLayout(fields)
        value = self._estimate()
        self.mfd = _length("模场直径",value,value/20,True)
        self.mfd.setToolTip("平面高斯接收模的 1/e² 强度直径，区别于纤芯直径。初值仅供试算，请按接收端设置。")
        self.x_shift = _length("x 偏移",0,value/40)
        self.y_shift = _length("y 偏移",0,value/40)
        for label, box in (("模场直径",self.mfd),("x 偏移",self.x_shift),("y 偏移",self.y_shift)):
            fields.addWidget(QLabel(label))
            fields.addWidget(box,1)
            box.valueChanged.connect(self.request)
        self.stack = QStackedWidget()
        layout.addWidget(self.stack,1)
        self.notice = _text("toolInfo")
        self.notice.setAlignment(Qt.AlignCenter)
        self.stack.addWidget(self.notice)
        page = QWidget()
        self.stack.addWidget(page)
        body = QVBoxLayout(page)
        body.setContentsMargins(0,0,0,0)
        body.setSpacing(3)
        self.reading = _text("toolInfo")
        body.addWidget(self.reading)
        self.chart = PlotCanvas()
        body.addWidget(self.chart,1)
        self.margins = _text()
        self.margins.setToolTip("从当前位置向外细分，找首次降至总效率 79.43% 的距离。无可靠交点或基准接近零时显示横线。")
        bottom = QHBoxLayout()
        bottom.addWidget(self.margins,1)
        self.detail_button = QPushButton("放大余量")
        self.detail_button.setCheckable(True)
        self.detail_button.setToolTip("显示最近 1 dB 交点两倍距离内的细分曲线。再次点击回到全范围。")
        self.detail_button.toggled.connect(self._plot)
        bottom.addWidget(self.detail_button)
        body.addLayout(bottom)
        self.note = _text()
        self.note.setStyleSheet("color:#53687d; font-size:12px;")
        body.addWidget(self.note)
        self.feedback = _text()
        self.feedback.hide()
        layout.addWidget(self.feedback)
        desk.export_timer.timeout.connect(self._poll_export)
        self.position.currentIndexChanged.connect(self.request)
        self.request()

    def _estimate(self):
        r = self.result
        return 1e6*max(2*r.r86[self.position.currentData()], 8*r.project.window/r.project.grid)

    def reset_receiver(self):
        self.mfd.setValue(self._estimate())
        self.x_shift.setValue(0)
        self.y_shift.setValue(0)

    def selection(self):
        return (self.position.currentData(), self.mfd.value()*1e-6,
                self.x_shift.value()*1e-6, self.y_shift.value()*1e-6)

    def request(self):
        if self.study is None:
            return
        self.queue.cancel()
        self.report = None
        self.detail_button.setChecked(False)
        self.detail_button.setEnabled(False)
        self.csv_button.setEnabled(False)
        self.image_button.setEnabled(self._export is not None)
        self.stack.setCurrentIndex(0)
        self.notice.setText("正在计算复场重叠和偏移容差…")
        if self._export is None:
            self.feedback.hide()
        self.timer.start(140)

    def _submit(self):
        if self.study is not None:
            self.queue.submit(self.study,"coupling",self.selection())

    def _failed(self, task):
        if task.result is self.study and task.index == self.selection():
            self.notice.setText(task.error)

    def _ready(self, task):
        if task.result is not self.study or task.index != self.selection():
            return
        r = self.report = task.data
        self.reading.setText(f"到达观察面  {_percent(r.transmission)}    ×    模式匹配  {_percent(r.overlap)}    =    总效率  {_percent(r.total)}")
        labels = [f"{key}  {v*1e6:.3g}" if v is not None else key+"  —"
                  for key,v in zip(("−x","+x","−y","+y"), r.margins_m)]
        self.margins.setText("下降 1 dB 的距离 / μm      " + "       ".join(labels))
        self.note.setText("平面高斯接收模 · 相对入射功率 · 不含端面反射和偏振损耗。"+" ".join(r.warnings[:2]))
        self.stack.setCurrentIndex(1)
        self.note.setToolTip(f"本面最外 8 像素的能量占比 {r.edge_fraction:.4%}。" + "\n".join(r.warnings))
        self.detail_button.setEnabled(r.detail is not None)
        self._plot(False)
        self.csv_button.setEnabled(True)
        self.image_button.setEnabled(True)

    def _plot(self, detail):
        if self.report is None:
            return
        self.chart.axis_limits.clear()
        self.chart.coupling(*self.report.plot_data(detail))

    def capture_plot(self):
        r = self.report
        preview = r.provenance.get("quality") == "preview"
        x,y = r.offsets_m
        title = (f"单模耦合 · z = {r.z_m*1e3:.6g} mm · MFD {r.mfd_m*1e6:.6g} μm"
                 f" · 偏移 ({x*1e6:.5g}, {y*1e6:.5g}) μm · 总效率 {_percent(r.total)}")
        limits = tuple((i, name, tuple(pair)) for i, axes in self.chart.axis_limits.items()
                       for name, pair in axes.items())
        detail = self.detail_button.isChecked()
        if detail:
            title += " · 局部放大"
        return PlotSnapshot("coupling", r.plot_data(detail), limits, preview, title)

    def export_data(self):
        r = self.report
        if r is None:
            return
        try:
            name = "coupling-preview.csv" if r.provenance.get("quality")=="preview" else "coupling.csv"
            chosen = self.desk.select_data_target("导出单模耦合 · "+r.project.name, name)
            if chosen:
                path, _, expected = chosen
                export_coupling(r, path, expected=expected)
                self._message(f"已保存耦合曲线、项目和接收参数    {path}")
        except Exception as exc:
            self._message(f"数据导出失败    {exc}")

    def shutdown(self):
        self.timer.stop()
        super().shutdown()
        self.study = None

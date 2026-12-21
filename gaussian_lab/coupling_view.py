"""观察面单模耦合及相对当前对准位置的横向偏移容差。"""
from PySide6.QtCore import QSignalBlocker, QTimer, Qt
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
                               QScrollArea, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget)

from .charts import PlotCanvas
from .controls import NumericDoubleSpinBox, RefinedComboBox
from .coupling import CouplingStudy, export_coupling, export_coupling_map
from .jobs import AnalysisQueue
from .plot_export import PlotSnapshot
from .reference_view import DiagnosticPlotPage, _position_list, _text


def _percent(value):
    """保留弱信号的数量级，避免显示与实际非零效率矛盾。"""
    return f"{100*value:.3e}%" if 0 < value < 1e-5 else f"{value:.3%}"


def _length(label, value, step, positive=False):
    box = NumericDoubleSpinBox()
    box.setAccessibleName(label)
    box.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
    box.setMinimumWidth(120)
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
        self.fields = QHBoxLayout()
        self._inputs = []
        layout.addLayout(self.fields)
        value = self._estimate()
        self.mfd = _length("模场直径",value,value/20,True)
        self.mfd.setToolTip("平面高斯接收模的 1/e² 强度直径，区别于纤芯直径。初值仅供试算，请按接收端设置。")
        self.x_shift = _length("x 偏移",0,value/40)
        self.y_shift = _length("y 偏移",0,value/40)
        for label, box in (("模场直径",self.mfd),("x 偏移",self.x_shift),("y 偏移",self.y_shift)):
            self._inputs.append((QLabel(label),box))
            box.valueChanged.connect(self._receiver_changed)
        self.map_button = QPushButton("二维对准")
        self.map_button.setToolTip("在 x、y 两个方向同时平移接收模，查找单轴扫描可能遗漏的峰。")
        self.map_button.setCheckable(True)
        top.insertWidget(3,self.map_button)
        row = QHBoxLayout()
        layout.addLayout(row,1)
        self.sidebar = QScrollArea()
        self.sidebar.setFrameShape(QFrame.NoFrame)
        self.sidebar.setWidgetResizable(True)
        self.sidebar.setFixedWidth(max(260,self.mfd.fontMetrics().horizontalAdvance("-1000000.000 μm")+122))
        self.sidebar.setStyleSheet("QScrollArea, QWidget#alignmentOptions {background:white;}")
        options = QWidget()
        options.setObjectName("alignmentOptions")
        self.sidebar.setWidget(options)
        self.side = QGridLayout(options)
        self.side.setContentsMargins(0,0,7,0)
        self.side.setColumnStretch(1,1)
        self.side.setRowStretch(6,1)
        row.addWidget(self.sidebar)
        self.span_box = RefinedComboBox()
        self.span_box.setAccessibleName("二维扫描范围")
        self.span_box.setToolTip("以当前接收中心为原点，两个方向各取 61 个位置。先找亮区，再缩小范围细查。")
        for factor in (3.,.5,.1):
            self.span_box.addItem(f"±{factor/2:g} × 模场直径", factor)
        self.apply_peak_button = QPushButton("移到峰值")
        self.apply_peak_button.setObjectName("accentTool")
        self.apply_peak_button.setToolTip("只移动此处的接收中心，保留原光路。偏移按输入框的精度取整。")
        self.undo_button = QPushButton("撤销移动")
        self.undo_button.setToolTip("撤销最近一次按钮移动。手动修改接收参数或观察面后清除记录。")
        self._previous = self.selected_rc = None
        self.side.addWidget(QLabel("扫描范围"),3,0)
        self.side.addWidget(self.span_box,3,1)
        actions = QHBoxLayout()
        actions.addWidget(self.apply_peak_button)
        actions.addWidget(self.undo_button)
        self.side.addLayout(actions,4,0,1,2)
        self._layout_inputs(False)
        self.apply_peak_button.clicked.connect(self._move)
        self.undo_button.clicked.connect(self._undo)
        self.span_box.currentIndexChanged.connect(self.request)
        self.map_button.toggled.connect(self._switch)
        self.stack = QStackedWidget()
        row.addWidget(self.stack,1)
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
        self.chart.mpl_connect("button_press_event",self.pick_sample)
        self.peak_reading = _text()
        self.peak_reading.setToolTip("单击热图选择有效采样点，再次单击同一点取消。中心坐标相对于光轴。")
        self.peak_reading.setStyleSheet("background:#f2f6fa; color:#27465d; padding:9px; border-radius:7px;")
        self.side.addWidget(self.peak_reading,5,0,1,2)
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
        self.position.currentIndexChanged.connect(self._receiver_changed)
        self.request()

    def image_label(self):
        return "导出热图" if self.map_button.isChecked() else super().image_label()

    def _layout_inputs(self, vertical):
        """复用同一组接收参数。二维模式将控件放入可滚动的侧栏，为正方形热图保留高度。"""
        for i, (label,box) in enumerate(self._inputs):
            if vertical:
                self.side.addWidget(label,i,0)
                self.side.addWidget(box,i,1)
            else:
                self.fields.addWidget(label)
                self.fields.addWidget(box,1)
            label.show()
            box.show()
        self.sidebar.setVisible(vertical)

    def _switch(self, enabled):
        self.map_button.setText("返回单轴" if enabled else "二维对准")
        self._layout_inputs(enabled)
        for widget in (self.margins, self.detail_button):
            widget.setVisible(not enabled)
        if self._export is None:
            self.image_button.setText(self.image_label())
        self.request()

    def _receiver_changed(self):
        self._previous = None
        self.request()

    def _set_center(self, x_um, y_um):
        with QSignalBlocker(self.x_shift), QSignalBlocker(self.y_shift):
            self.x_shift.setValue(x_um)
            self.y_shift.setValue(y_um)
        self.request()

    def _target(self):
        if self.report is None or self.report.alignment is None:
            return None
        rc = self.selected_rc or self.report.alignment.best_rc
        if rc is not None:
            return tuple(round(v*1e6,3) for v in self.report.sample_offsets_m(rc))
        return None

    def _move(self):
        target = self._target()
        if target is not None and self.apply_peak_button.isEnabled():
            self._previous = (self.x_shift.value(),self.y_shift.value())
            self._set_center(*target)

    def _undo(self):
        if self._previous is not None:
            old, self._previous = self._previous, None
            self._set_center(*old)

    def pick_sample(self, event):
        r = self.report
        if (r is None or r.alignment is None or event.button != 1
                or event.inaxes is not self.chart.ax):
            return
        rc = r.alignment.sample_at(event.xdata,event.ydata)
        if rc is not None:
            self.selected_rc = None if rc == self.selected_rc else rc
            self._draw_map()

    def _draw_map(self):
        r = self.report
        grid = r.alignment
        self.chart.coupling_map(*grid.plot_data(self.selected_rc))
        lines = [f"采样间距   {grid.step_m*1e6:.5g} μm"]
        if grid.best_rc is None:
            lines.append("信号极弱，未推荐峰值")
        for label, rc in (("最高",grid.best_rc),("选点",self.selected_rc)):
            if rc is not None:
                x,y = r.sample_offsets_m(rc)
                lines.append(f"{label}   {_percent(grid.total[rc])}\n中心 ({x*1e6:.3f}, {y*1e6:.3f}) μm")
        if grid.boundary:
            lines.append("峰在有效边界，请扩大范围或窗口复核")
        target = self._target()
        can_move = target is not None and target != (self.x_shift.value(),self.y_shift.value())
        if can_move and not self.study.receiver_covered(r.mfd_m,*(v*1e-6 for v in target)):
            lines.append("偏移取整后越窗，请选择靠内的采样点")
            can_move = False
        self.peak_reading.setText("\n".join(lines))
        self.apply_peak_button.setText("移到选点" if self.selected_rc is not None else "移到峰值")
        self.apply_peak_button.setEnabled(can_move)
        self.undo_button.setEnabled(self._previous is not None)

    def _estimate(self):
        r = self.result
        return 1e6*max(2*r.r86[self.position.currentData()], 8*r.project.window/r.project.grid)

    def reset_receiver(self):
        self._previous = None
        with QSignalBlocker(self.mfd):
            self.mfd.setValue(self._estimate())
        self._set_center(0,0)

    def selection(self):
        receiver = (self.position.currentData(), self.mfd.value()*1e-6,
                    self.x_shift.value()*1e-6, self.y_shift.value()*1e-6)
        return (*receiver,self.span_box.currentData()) if self.map_button.isChecked() else receiver

    def request(self):
        if self.study is None:
            return
        self.queue.cancel()
        self.report = self.selected_rc = None
        self.peak_reading.clear()
        self.apply_peak_button.setText("移到峰值")
        self.apply_peak_button.setEnabled(False)
        self.undo_button.setEnabled(False)
        self.detail_button.setChecked(False)
        self.detail_button.setEnabled(False)
        self.csv_button.setEnabled(False)
        self.image_button.setEnabled(self._export is not None)
        self.stack.setCurrentIndex(0)
        self.notice.setText("正在扫描 61 × 61 个接收位置…" if self.map_button.isChecked()
                            else "正在计算复场重叠和偏移容差…")
        if self._export is None:
            self.feedback.hide()
        self.timer.start(140)

    def _submit(self):
        if self.study is not None:
            kind = "coupling_map" if self.map_button.isChecked() else "coupling"
            self.queue.submit(self.study,kind,self.selection())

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
        hint = ("单击选点，再次单击取消。灰色格点越窗。"
                if r.alignment is not None else "平面高斯接收模 · 相对入射功率 · 不含端面反射和偏振损耗。")
        self.note.setText(hint+" ".join(r.warnings[:2]))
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
        if self.report.alignment is not None:
            self._draw_map()
        else:
            self.chart.coupling(*self.report.plot_data(detail))

    def capture_plot(self):
        r = self.report
        preview = r.provenance.get("quality") == "preview"
        x,y = r.offsets_m
        quality = "快速预览" if preview else "完整计算"
        title = (f"{quality} · 单模耦合 · z = {r.z_m*1e3:.6g} mm · MFD {r.mfd_m*1e6:.6g} μm\n"
                 f"当前中心 ({x*1e6:.6g}, {y*1e6:.6g}) μm · 总效率 {_percent(r.total)}")
        limits = tuple((i, name, tuple(pair)) for i, axes in self.chart.axis_limits.items()
                       for name, pair in axes.items())
        if r.alignment is not None:
            if self.selected_rc is not None:
                sx,sy = r.sample_offsets_m(self.selected_rc)
                title += (f"\n选点中心 ({sx*1e6:.6g}, {sy*1e6:.6g}) μm · "
                          f"总效率 {_percent(r.alignment.total[self.selected_rc])}")
            return PlotSnapshot("coupling_map", r.alignment.plot_data(self.selected_rc), limits, preview, title)
        detail = self.detail_button.isChecked()
        if detail:
            title += " · 局部放大"
        return PlotSnapshot("coupling", r.plot_data(detail), limits, preview, title,self.chart.curves.hidden)

    def export_data(self):
        r = self.report
        if r is None:
            return
        try:
            selected = self.selected_rc
            base = "coupling-map" if r.alignment is not None else "coupling"
            name = base+("-preview.csv" if r.provenance.get("quality")=="preview" else ".csv")
            chosen = self.desk.select_data_target("导出单模耦合 · "+r.project.name, name)
            if chosen:
                path, _, expected = chosen
                if r.alignment is None:
                    export_coupling(r, path, expected=expected)
                    self._message(f"已保存耦合曲线、项目和接收参数    {path}")
                else:
                    export_coupling_map(r, path, expected=expected, selected=selected)
                    self._message(f"已保存二维对准数据、项目和接收参数    {path}")
        except Exception as exc:
            self._message(f"数据导出失败    {exc}")

    def shutdown(self):
        self.timer.stop()
        super().shutdown()
        self.study = None

"""诊断中的同轴圆孔试算。只读取已计算强度，不更改光路。"""
import math

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget

from .aperture import NM_PER_M
from .charts import PlotCanvas
from .controls import NumericDoubleSpinBox, RefinedComboBox
from .export_worker import ApertureExportTask
from .jobs import AnalysisQueue
from .plot_export import PlotSnapshot
from .reference_view import DiagnosticPlotPage, _position_list, _text


def _box(label,minimum,maximum,value,precision,step,unit):
    field = NumericDoubleSpinBox()
    field.setDecimals(precision)
    field.setRange(minimum,maximum)
    field.setAccessibleName(label)
    field.setValue(value)
    field.setSingleStep(step)
    field.setKeyboardTracking(False)
    field.setSuffix(" "+unit)
    field.setMinimumWidth(116 if precision==3 else 142)
    field.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
    return field


def _power(value):
    if 0<value<.00001:
        return f"{100*value:.3e}%"
    if .999995<value<1:
        return ">99.999%"
    return f"{value:.3%}"


class ApertureView(DiagnosticPlotPage):
    def __init__(self,desk,result,current_index):
        super().__init__()
        self.desk,self.result = desk,result
        self.queue = AnalysisQueue(self)
        self.destroyed.connect(self.queue.close)
        self.queue.ready.connect(self._ready)
        self.queue.failed.connect(self._failed)
        self.report = self.measurement = None
        self._export = self._data_task = None
        self._diameters = self._fractions = self._marks = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12,10,12,10)
        layout.setSpacing(6)
        top = QHBoxLayout()
        layout.addLayout(top)
        top.addWidget(QLabel("观察面"))
        self.position = _position_list(result,current_index)
        self.position.setAccessibleName("圆孔观察面")
        top.addWidget(self.position,1)
        self.csv_button = QPushButton("导出数据")
        self.csv_button.setToolTip("保存当前观察面所有圆环的 CSV、原项目和试算设置。")
        self.image_button = QPushButton(self.image_label())
        self.image_button.setObjectName("accentTool")
        top.addWidget(self.csv_button)
        top.addWidget(self.image_button)
        fields = QHBoxLayout()
        layout.addLayout(fields)
        self.diameter = _box("试算直径",.000001,1e6,1.,6,.05,"mm")
        self.diameter.setToolTip("按光轴居中。与透镜口径相同，填写直径。此处只统计通过功率。")
        self.goal = _box("目标比例",.001,100.,95.,3,1.,"%")
        self.basis = RefinedComboBox()
        self.basis.setAccessibleName("目标功率基准")
        self.basis.addItem("占本面功率","plane")
        self.basis.addItem("占入口功率","input")
        self.use_button = QPushButton("采用建议")
        self.use_button.setToolTip("使用满足目标的最小试算直径，步长 0.000001 mm。不会修改原光路。")
        fields.addWidget(QLabel("试算直径"))
        fields.addWidget(self.diameter,3)
        fields.addWidget(QLabel("目标"))
        fields.addWidget(self.goal,2)
        fields.addWidget(self.basis)
        fields.addWidget(self.use_button)
        self.stack = QStackedWidget()
        layout.addWidget(self.stack,1)
        self.notice = _text("toolInfo")
        self.notice.setAlignment(Qt.AlignCenter)
        self.stack.addWidget(self.notice)
        page = QWidget()
        self.stack.addWidget(page)
        body = QVBoxLayout(page)
        body.setContentsMargins(0,0,0,0)
        body.setSpacing(4)
        self.reading = _text("toolInfo")
        body.addWidget(self.reading)
        self.chart = PlotCanvas()
        body.addWidget(self.chart,1)
        self.advice = _text()
        body.addWidget(self.advice)
        self.note = _text()
        self.note.setStyleSheet("color:#53687d; font-size:12px;")
        body.addWidget(self.note)
        self.feedback = _text()
        self.feedback.hide()
        layout.addWidget(self.feedback)
        self.position.currentIndexChanged.connect(self.request)
        self.diameter.valueChanged.connect(self._measure)
        self.goal.valueChanged.connect(self._measure)
        self.basis.currentIndexChanged.connect(self._basis_changed)
        self.use_button.clicked.connect(self._use)
        self.chart.mpl_connect("button_press_event",self.pick_diameter)
        self.csv_button.clicked.connect(self.export_data)
        self.image_button.clicked.connect(self.export_plot)
        desk.export_timer.timeout.connect(self._poll_export)
        self.request()

    def _buttons(self):
        ready = self.report is not None
        self.image_button.setEnabled(self._export is not None or (ready and self._data_task is None))
        self.csv_button.setEnabled(self._data_task is not None or (ready and self._export is None))
        self.csv_button.setText("取消导出" if self._data_task is not None else "导出数据")

    def _discard(self):
        self.report = self.measurement = None
        self._diameters = self._fractions = self._marks = None
        self.use_button.setEnabled(False)
        self.chart.clear_data()
        self._buttons()

    def request(self):
        if self.result is None:
            return
        self._discard()
        self.chart.axis_limits.clear()
        self.stack.setCurrentIndex(0)
        self.notice.setText("正在按平方半径合并圆环…")
        if self._export is None and self._data_task is None:
            self.feedback.hide()
        self.queue.submit(self.result,"aperture",self.position.currentData())

    def _failed(self,task):
        if task.result is self.result and task.index == self.position.currentData():
            self.notice.setText(task.error)

    def _ready(self,task):
        if task.result is not self.result or task.index != self.position.currentData():
            return
        self.report = task.data
        self._diameters = self.report.diameters_m
        self.stack.setCurrentIndex(1)
        self._basis_changed()
        self._buttons()

    def _basis_changed(self):
        if self.report is None:
            return
        self.chart.axis_limits.clear()
        plane = self.report
        self._fractions = plane.fraction if self.basis.currentData()=="plane" else plane.fraction*plane.transmission
        self._measure(rebuild=True)

    def _measure(self,*_,rebuild=False):
        c = self.report
        if c is None:
            return
        # 先还原界面上的整数刻度，再换单位，避免重新输入建议直径后跨过圆孔边界。
        diameter = round(self.diameter.value()*1_000_000)/NM_PER_M
        goal = round(self.goal.value()*1_000)/100_000
        r = self.measurement = c.evaluate(diameter,goal,self.basis.currentData())
        labels = ("到达本面","圆内占本面","圆内占入口","新增损耗占入口")
        values = (c.transmission,r.fraction,r.collected,r.rejected)
        self.reading.setText("    ".join(f"{key}\u00a0{_power(value)}" for key,value in zip(labels,values)))
        recommended = None if r.recommended_m is None else r.recommended_m*1e3
        self.use_button.setEnabled(recommended is not None and r.diameter_m!=r.recommended_m)
        if r.reason:
            message = r.reason
        else:
            state = "已达标" if r.met else "未达标"
            message = (f"当前{state}    ·    最小试算直径 {recommended:.6f} mm"
                       f"    ·    本面像素间距 {c.project.window/c.project.grid*1e6:.5g} μm")
        self.advice.setText(message)
        notes = c.warnings+r.warnings
        hint = "仅统计本面圆内功率，不计算后续衍射。输入步长 1 nm，实际分辨率取决于网格。"
        self.note.setText(" ".join(notes) or hint)
        self.note.setToolTip("\n".join((*notes,hint)))
        k = self.position.currentData()
        reference = max(float(self.result.r86[k])*2,8*c.project.window/c.project.grid)
        by_input = r.basis=="input"
        self._marks = np.array((r.diameter_m*1e3,r.value*100,r.target*100,
                                np.nan if recommended is None else recommended,int(by_input),
                                c.project.window*1e3,reference*1e3,100*c.transmission if by_input else 100))
        if rebuild:
            self.chart.aperture(self._diameters,self._fractions,self._marks)
        else:
            self.chart.mark_aperture(self._marks)

    def _use(self):
        if self.measurement is not None and self.measurement.recommended_m is not None:
            self.diameter.setValue(self.measurement.recommended_m*1e3)

    def pick_diameter(self,event):
        if (self.report is not None and event.inaxes is self.chart.ax and event.button==1
                and event.xdata is not None and math.isfinite(event.xdata)
                and self.diameter.minimum()<=event.xdata<=self.diameter.maximum()):
            self.diameter.setValue(event.xdata)

    def capture_plot(self):
        c,r = self.report,self.measurement
        preview = c.provenance.get("quality")=="preview"
        quality = "快速预览" if preview else "完整计算"
        basis = "占入口" if r.basis=="input" else "占本面"
        suggestion = r.reason if r.reason else f"最小试算直径 {r.recommended_m*1e3:.6f} mm"
        title = (f"{quality} · 同轴圆孔 · z = {c.z_m*1e3:.7g} mm · 直径 {r.diameter_m*1e3:.6f} mm\n"
                 f"{basis} {_power(r.value)} · 目标 {_power(r.target)} · {suggestion}")
        caution = []
        if c.warnings:
            caution.append("同位置元件之后" if any("元件之后" in w for w in c.warnings) else "")
            if any("边界" in w for w in c.warnings):
                caution.append("边界能量偏高")
        if r.warnings:
            caution.extend(w.split("，",1)[0].rstrip("。") for w in r.warnings)
        if any(caution):
            title += "\n"+" · ".join(item for item in caution if item)
        limits = tuple((i,name,tuple(pair)) for i,axes in self.chart.axis_limits.items() for name,pair in axes.items())
        return PlotSnapshot("aperture",(self._diameters,self._fractions,self._marks),limits,preview,title,
                            self.chart.curves.hidden)

    def export_plot(self):
        super().export_plot()
        self._buttons()

    def export_data(self):
        if self._data_task is not None:
            if self.desk.export_task is self._data_task:
                self.desk.cancel_export()
            return
        c,r = self.report,self.measurement
        if c is None or not self.desk._export_available():
            self._message("工作台正在导出文件，请稍候。")
            return
        try:
            name = "aperture-preview.csv" if c.provenance.get("quality")=="preview" else "aperture.csv"
            chosen = self.desk.select_data_target("导出圆孔试算 · "+c.project.name,name)
            if chosen and self.desk._export_available():
                path,_,expected = chosen
                task = ApertureExportTask(c,path,r,expected=expected)
                self.desk._start_export(task,task.kind)
                self._data_task = task
                self._buttons()
                self._message("正在后台保存本面全部圆环、项目和试算设置。")
        except Exception as exc:
            self._message(f"数据导出失败    {exc}")

    def _poll_export(self):
        super()._poll_export()
        if self._data_task is not None and self.desk.export_task is not self._data_task:
            self._message(self.desk.status.text())
            self._data_task = None
        self._buttons()

    def shutdown(self):
        if self.result is not None:
            super().shutdown()
            self._discard()

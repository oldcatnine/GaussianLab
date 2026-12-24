"""扫描结果的条件筛选、点选摘要及可追溯的数据表。"""
from PySide6.QtCore import Qt, QSignalBlocker, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QHeaderView, QHBoxLayout, QLabel,
                               QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from .controls import NumericDoubleSpinBox, RefinedComboBox, WrappingLabel
from .scanning import OBJECTIVES, PARAMETERS, best_index


_STATES = {"ok": "成功", "warning": "警告", "error": "失败"}
_COLORS = {"ok": "#0f766e", "warning": "#a04c10", "error": "#b91c1c"}


class ScanInput(NumericDoubleSpinBox):
    """保留 9 位小数的输入精度，普通端点不强制补零。"""

    def __init__(self, value):
        super().__init__()
        self.setDecimals(9)
        self.setRange(-1e6, 1e6)
        self.setValue(value)
        self.setSuffix(" mm")

    def textFromValue(self, value):
        text = super().textFromValue(value)
        separator = self.locale().decimalPoint()
        return text.rstrip("0").rstrip(separator) if separator in text else text


class ScanReview(QWidget):
    """只选择已有样本，条件筛选与实际改写项目分成两个操作。"""

    selected = Signal(int)
    apply_requested = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("scanReview")
        self.setAttribute(Qt.WA_StyledBackground)
        self.rows = []
        self.index = None
        self.stale = self.busy = False
        self.source = ""
        self.last_applied = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        tools = QHBoxLayout()
        self.objective = RefinedComboBox()
        self.objective.setAccessibleName("扫描选择目标")
        self.minimum = NumericDoubleSpinBox()
        self.minimum.setAccessibleName("扫描透过率下限")
        self.minimum.setRange(0, 100)
        self.minimum.setDecimals(2)
        self.minimum.setSuffix(" %")
        self.minimum.setSingleStep(5)
        self.minimum.setFixedWidth(113)
        self.choose_button = QPushButton("按条件选点")
        self.choose_button.setToolTip("只比较已算的非失败点。半径相同时取透过率较高者。仍需复核警告。")
        self.choose_button.clicked.connect(self.choose)
        self.apply_button = QPushButton("应用此点并计算")
        self.apply_button.setObjectName("primary")
        self.apply_button.clicked.connect(self.apply_requested.emit)
        for control in (self.objective, QLabel("透过率 ≥"), self.minimum, self.choose_button):
            tools.addWidget(control)
        tools.addStretch()
        tools.addWidget(self.apply_button)
        layout.addLayout(tools)
        self.summary = WrappingLabel()
        self.summary.setTextFormat(Qt.PlainText)
        self.summary.setStyleSheet("font-size:13px; color:#134360;")
        row = QHBoxLayout()
        row.addWidget(self.summary, 1)
        self.more_button = QPushButton("查看警告")
        self.more_button.setCheckable(True)
        self.more_button.setObjectName("cautionTool")
        self.more_button.toggled.connect(self.toggle_note)
        row.addWidget(self.more_button)
        layout.addLayout(row)
        self.details = WrappingLabel()
        self.details.setTextFormat(Qt.PlainText)
        self.details.setStyleSheet("font-size:12px; color:#874213;")
        layout.addWidget(self.details)
        self.details.hide()
        self.set_data([], "", False)

    def toggle_note(self, checked):
        self.more_button.setText("收起说明" if checked else "查看说明")
        self.details.setVisible(checked)

    def set_data(self, rows, source, probe):
        self.more_button.setChecked(False)
        self.rows, self.source, self.last_applied = rows, source, None
        old = self.objective.currentData()
        self.objective.clear()
        for key, title in OBJECTIVES.items():
            if key != "probe_r86_m" or probe:
                self.objective.addItem(title, key)
        self.objective.setCurrentIndex(max(0, self.objective.findData(old)))
        for widget in (self.choose_button, self.objective, self.minimum):
            widget.setEnabled(bool(rows))
        if rows:
            self.choose()
        else:
            self.display(None)

    def choose(self):
        index = best_index(self.rows, self.objective.currentData(), self.minimum.value() / 100)
        self.selected.emit(-1 if index is None else index)

    def set_context(self, *, stale, busy):
        self.stale, self.busy = stale, busy
        self.display(self.index)

    def display(self, index):
        self.index = index
        can_apply = False
        tip = ""
        if not self.rows:
            text = "在左侧设置扫描范围并开始扫描。可点击曲线或数据行，再决定是否应用。"
        elif index is None:
            text = "未找到满足条件的有效点。请调整下限或查看扫描数据中的说明。"
        else:
            row = self.rows[index]
            tip = row["note"]
            key = row["status"]
            value = row["value_m"] * 1e3
            text = f"{index+1}/{len(self.rows)}  ·  {self.source} {value:.8g} mm"
            if key == "error":
                text += "  ·  计算失败，请查看扫描数据"
            else:
                can_apply = True
                text += f"  ·  最小 r86 {row['min_r86_m']*1e6:.2f} μm  ·  透过率 {row['transmission']*100:.2f}%"
                if row.get("probe_r86_m") is not None:
                    text += f"  ·  z={row['probe_z_m']*1e3:.6g} mm 处 r86 {row['probe_r86_m']*1e6:.2f} μm"
                if key == "warning":
                    self.more_button.setToolTip("展开当前点的全部警告")
        if self.rows and self.stale:
            text += "  ·  参数已更改，应用前请重新扫描"
        if not tip:
            self.more_button.setChecked(False)
        self.more_button.setVisible(bool(tip))
        if tip and not self.more_button.isChecked():
            self.more_button.setText("查看警告" if key == "warning" else "失败原因")
        self.details.setText(tip)
        self.summary.setText(text)
        self.summary.setToolTip(tip)
        self.apply_button.setEnabled(can_apply and not self.stale and not self.busy)


def _spot_tip(item):
    lines = []
    if item.get("area_r86_m") is not None:
        lines.append(f"同一焦面按像素相交面积估计 r86 = {item['area_r86_m']*1e6:.3f} μm")
    for axis in "xy":
        diameter = item.get(f"min_d4sigma_{axis}_m")
        position = item.get(f"min_d4sigma_{axis}_z_m")
        angle = item.get(f"half_angle_{axis}_rad")
        if diameter is not None and position is not None:
            boundary = "（边界）" if item.get(f"d4sigma_{axis}_boundary_minimum") else ""
            text = f"{axis}：最小 D4σ {diameter*1e6:.2f} μm，z={position*1e3:.2f} mm{boundary}"
            if angle is not None:
                text += f"，出射半角 {angle*1e3:.3g} mrad"
            if f"output_m2_{axis}" in item:
                quality = item[f"output_m2_{axis}"]
                text += "，出射 M² " + ("—" if quality is None else f"{quality:.5g}")
            lines.append(text)
    return "\n".join(lines)


class ScanTable(QTableWidget):
    """有效值、失败原因与同一位置的光斑宽度分开显示，保留数据行的原始次序。"""

    def __init__(self):
        super().__init__()
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setAlternatingRowColors(True)
        self.setWordWrap(False)
        self.verticalHeader().setVisible(False)

    def present(self, rows, kind, probe_z):
        titles = [PARAMETERS[kind] + "/mm", "最小r86/μm", "最小值位置/mm", "透过率/%", "状态"]
        if probe_z is not None:
            titles.append("指定面r86/μm")
        titles.append("说明")
        with QSignalBlocker(self):
            self.clear()
            self.setColumnCount(len(titles))
            self.setHorizontalHeaderLabels(titles)
            self.setRowCount(len(rows))
            for i, item in enumerate(rows):
                failed = item["status"] == "error"
                metrics = ("—", "—", "—") if failed else (
                    f"{item['min_r86_m']*1e6:.2f}",
                    f"{item['focus_z_m']*1e3:.2f}（{'边界' if item.get('boundary_minimum') else '内部'}）",
                    f"{item['transmission']*100:.2f}")
                cells = [f"{item['value_m']*1e3:.12g}", *metrics, _STATES[item["status"]]]
                if probe_z is not None:
                    radius = item.get("probe_r86_m")
                    cells.append("—" if radius is None else f"{radius*1e6:.2f}")
                cells.append(item["note"])
                for col, value in enumerate(cells):
                    cell = QTableWidgetItem(value)
                    if col != len(cells)-1:
                        cell.setTextAlignment(Qt.AlignCenter)
                    cell.setToolTip(value)
                    if col == 1 and not failed:
                        cell.setToolTip(_spot_tip(item))
                    elif col == 4:
                        cell.setForeground(QColor(_COLORS[item["status"]]))
                        cell.setToolTip(item["note"])
                    elif col == 5 and probe_z is not None and not failed:
                        axes = [f"D4σ {a} = {item[f'probe_d4sigma_{a}_m']*1e6:.3f} μm" for a in "xy"
                                if item.get(f"probe_d4sigma_{a}_m") is not None]
                        cell.setToolTip("\n".join([f"指定面 z = {probe_z*1e3:.8g} mm", *axes]))
                    self.setItem(i, col, cell)
            header = self.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.ResizeToContents)
            header.setSectionResizeMode(len(titles)-1, QHeaderView.Stretch)
            header.setMinimumSectionSize(62)

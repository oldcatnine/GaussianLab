"""编辑光路元件和反求目标光斑。对话框仅修改草稿，确认后交由窗口应用。"""
from dataclasses import replace
from decimal import Decimal, DecimalException
import math

from PySide6.QtCore import Qt, QPointF, QRectF, QSignalBlocker
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
                               QLineEdit, QLabel, QPushButton, QCheckBox, QWidget,
                               QTableWidget, QTableWidgetItem, QAbstractItemView, QHeaderView)

from .design import solve_lens
from .model import Element
from .optics import analytic


def millimeters(value):
    """米制浮点值经十进制移位，保留原有有效位数。"""
    return format(Decimal(str(value)).scaleb(3), "f")


def _edit(value, label, hint=""):
    field = QLineEdit(value)
    field.setAccessibleName(label)
    field.setPlaceholderText(hint)
    field.setClearButtonEnabled(True)
    return field


def _number(field, label, exponent=0):
    try:
        d = Decimal(field.text().strip()).scaleb(exponent)
        v = float(d)
        if d.is_finite() and math.isfinite(v) and (not d or v):
            return v
    except (ValueError, OverflowError, DecimalException):
        pass
    raise ValueError(f"请检查{label}的数值与单位")


def _message(text):
    label = QLabel(text)
    label.setTextFormat(Qt.PlainText)
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return label


def _header(dialog, title, description, width):
    dialog.setWindowTitle(title)
    dialog.setObjectName("opticalTool")
    dialog.resize(width, 490)
    layout = QVBoxLayout(dialog)
    layout.setSpacing(12)
    layout.setContentsMargins(20, 16, 20, 16)
    heading = _message(title)
    heading.setObjectName("toolTitle")
    layout.addWidget(heading)
    layout.addWidget(_message(description))
    return layout


def _actions(dialog, layout, text):
    footer = QHBoxLayout()
    close = QPushButton("取消")
    close.clicked.connect(dialog.reject)
    apply = QPushButton(text)
    apply.setObjectName("primary")
    apply.setDefault(True)
    apply.clicked.connect(dialog.accept)
    footer.addStretch()
    footer.addWidget(close)
    footer.addWidget(apply)
    layout.addLayout(footer)
    return apply


class ElementTable(QTableWidget):
    """元件位置与直径在表格中用 mm，内部以 m 保存。球差系数附在透镜的类型项上。"""

    def __init__(self):
        super().__init__(0, 6)
        titles = ["类型", "位置", "参数", "名称", "启用", "口径"]
        self.setHorizontalHeaderLabels(titles)
        for i, tip in enumerate(("双击类型查看元件设置与初级球差", "距入口的 z 坐标，mm",
                                 "透镜焦距或光阑直径，mm", "允许重名，以行号区分",
                                 "未勾选的元件将跳过", "透镜的有效通光直径，mm。留空时不限。")):
            self.horizontalHeaderItem(i).setToolTip(tip)
        self.setAlternatingRowColors(True)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.verticalHeader().hide()
        self.setMinimumHeight(96)
        self.setMaximumHeight(188)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.SingleSelection)

    def set_element(self, row, element):
        with QSignalBlocker(self):
            if row == self.rowCount():
                self.insertRow(row)
            lens = element.kind == "lens"
            diameter = "" if element.clear_diameter is None else millimeters(element.clear_diameter)
            values = ("透镜" if lens else "光阑", millimeters(element.z), millimeters(element.value),
                      element.label, "", diameter)
            for col, text in enumerate(values):
                item = QTableWidgetItem(text)
                if col == 0:
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                    item.setData(Qt.UserRole, element.spherical_waves)
                    message = "双击查看设置"
                    if element.spherical_waves:
                        message += f" · 初级球差 {element.spherical_waves:+.6g} λ"
                        item.setForeground(QColor("#a24d12"))
                        item.setBackground(QColor("#fff1db"))
                    item.setToolTip(message)
                if col == 4:
                    item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsSelectable)
                    item.setCheckState(Qt.Checked if element.enabled else Qt.Unchecked)
                if col == 5:
                    if not lens:
                        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                        item.setToolTip("光阑的有效直径填写在参数列")
                    else:
                        item.setToolTip("透镜有效通光直径，单位 mm。留空时不限。")
                self.setItem(row, col, item)

    def read_elements(self):
        result = []
        for row in range(self.rowCount()):
            kind = self.item(row, 0)
            if kind is None:
                raise ValueError(f"第 {row+1} 行元件信息不完整")
            diameter = self.item(row, 5)
            try:
                result.append(Element("lens" if kind.text() == "透镜" else "aperture",
                    _number(self.item(row, 1), "元件位置", -3),
                    _number(self.item(row, 2), "焦距或直径", -3),
                    self.item(row, 3).text(), self.item(row, 4).checkState() == Qt.Checked,
                    _number(diameter, "透镜口径", -3) if diameter.text().strip() else None,
                    kind.data(Qt.UserRole) or 0.))
            except (ValueError, AttributeError) as exc:
                raise ValueError(f"第 {row+1} 行元件位置与焦距/直径须为数值，透镜口径可留空") from exc
        return result

    def selected_index(self):
        if self.currentRow() >= 0:
            return self.currentRow()
        return 0 if self.rowCount() == 1 else -1

    def description(self):
        row = self.selected_index()
        if row >= 0:
            item = self.item(row, 0)
            if item is not None:
                if item.text() == "光阑":
                    return "光阑的参数为通光直径，单位 mm。圆外的光被挡住。"
                waves = item.data(Qt.UserRole)
                if waves:
                    return f"第 {row+1} 行 · 初级球差 {waves:+.5g} λ，请在元件设置中修改。"
        return "位置、焦距和直径均用 mm。透镜口径填通光直径，留空不限。同位置按行序执行。"


class PupilDiagram(QWidget):
    """径向示意。虚线为理想高斯半径，实线为当前通光边缘。"""

    def __init__(self):
        super().__init__()
        self.setMinimumSize(212, 204)
        self.data = None
        self.setAccessibleName("口径与入射光斑示意")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#102d45"))
        painter.drawRoundedRect(self.rect(), 10, 10)
        if self.data is None:
            painter.setPen(QColor("#e1f0fa"))
            painter.drawText(self.rect(), Qt.AlignCenter, "等待有效参数")
            return
        w, diameter, gaussian = self.data
        center = QPointF(self.width() / 2, self.height() / 2 - 10)
        scale = (min(self.height()-44, self.width()-26) / 2) / max(1.42 * w, (diameter or 0) / 2)
        beam = w * scale
        edge = diameter / 2 * scale if diameter else None
        if gaussian:
            gradient = QRadialGradient(center, max(2*beam, .1))
            for i in range(21):
                gradient.setColorAt(i / 20, QColor(72, 229, 215, round(255*math.exp(-2*(i/10)**2))))
            painter.setBrush(gradient)
            painter.drawEllipse(center, beam*2, beam*2)
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(QColor("#82e9ff"), 1.2, Qt.DashLine))
            painter.drawEllipse(center, beam, beam)
        if edge is not None:
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(QColor("#ffbd5f"), 2))
            painter.drawEllipse(center, edge, edge)
            painter.drawLine(center-QPointF(edge, 0), center+QPointF(edge, 0))
        painter.setPen(QColor("#ecf8ff"))
        legend = "虚线 w  ·  橙线为口径" if gaussian and edge is not None else (
            "虚线 w  ·  口径不限" if gaussian else "几何口径示意" if diameter else "口径不限")
        painter.drawText(QRectF(0, self.height()-31, self.width(), 25), Qt.AlignCenter, legend)


class ElementDialog(QDialog):
    """按表格原行编辑，避免同轴同名元件混淆。"""

    def __init__(self, parent, project, row):
        super().__init__(parent)
        self.project, self.row, self.element = project, row, None
        original = project.elements[row]
        lens = original.kind == "lens"
        title = ("透镜" if lens else "光阑") + f"设置   /   第 {row+1} 行"
        layout = _header(self, title,
            "口径填写有效通光直径。圆外的光被挡住，圆内的光继续传播。"
            + ("留空表示不截光，焦距决定会聚或发散。" if lens else "光阑只限制通光范围。"), 632)
        body = QHBoxLayout()
        form = QFormLayout()
        self.name = _edit(original.label, "元件名称")
        self.position = _edit(millimeters(original.z), "元件位置")
        self.value = _edit(millimeters(original.value), "焦距" if lens else "光阑直径")
        self.diameter = _edit("" if original.clear_diameter is None else millimeters(original.clear_diameter),
                              "透镜口径", "留空表示不限")
        self.spherical = _edit(str(original.spherical_waves or ""), "初级球差", "留空表示 0")
        self.spherical.setToolTip("Z₄⁰ 的有符号系数。绝对值为均匀单位圆瞳上的 RMS 波数，正号增加光程。")
        self.enabled_box = QCheckBox("启用该元件")
        self.enabled_box.setChecked(original.enabled)
        for label, field in (("名称", self.name), ("位置 / mm", self.position),
                             ("焦距 / mm" if lens else "直径 / mm", self.value),
                             ("口径 / mm", self.diameter), ("球差 / λ", self.spherical)):
            form.addRow(label, field)
            field.textChanged.connect(self.refresh)
        if not lens:
            for field in (self.diameter, self.spherical):
                form.setRowVisible(field, False)
        form.addRow(self.enabled_box)
        self.enabled_box.toggled.connect(self.refresh)
        body.addLayout(form, 5)
        self.diagram = PupilDiagram()
        body.addWidget(self.diagram, 4)
        layout.addLayout(body, 1)
        self.feedback = _message("")
        self.feedback.setMinimumHeight(47)
        layout.addWidget(self.feedback)
        if lens:
            layout.addWidget(_message("初级球差采用归一化 Z₄⁰，需要有限口径。单位为当前波长，符号表示像差方向。"))
        self.apply_button = _actions(self, layout, "应用设置")
        self.refresh()

    def refresh(self):
        self.element = None
        self.diagram.data = None
        old = self.project.elements[self.row]
        try:
            e = replace(old, label=self.name.text(), z=_number(self.position, "位置", -3),
                        value=_number(self.value, "焦距或直径", -3), enabled=self.enabled_box.isChecked(),
                        clear_diameter=_number(self.diameter, "透镜口径", -3) if self.diameter.text().strip() else None,
                        spherical_waves=_number(self.spherical, "球差系数") if self.spherical.text().strip() else 0.)
            elements = list(self.project.elements)
            elements[self.row] = e
            p = replace(self.project, elements=elements).validate()
            diameter = e.clear_diameter if e.kind == "lens" else e.value
            limited = any(a.enabled and (a.z, i) < (e.z, self.row)
                          and (a.kind == "aperture" or a.clear_diameter is not None)
                          for i, a in enumerate(elements))
            gaussian = not limited and len(p.modes) == 1 and p.modes[0].n == p.modes[0].m == 0
            w = float(analytic(p, [e.z])[0])
            self.diagram.data = (w, diameter, gaussian)
            if not e.enabled:
                text = "已停用。此元件不参与传播计算。"
            elif not diameter:
                text = "透镜口径不限。理想相位变换不损失能量。"
            else:
                text = f"口径跨 {diameter / p.window * p.grid:.1f} 像素。"
                if gaussian:
                    fraction = -math.expm1(-.5 * (diameter / w)**2)
                    text += f" 理想基模入射 w = {w*1e3:.4g} mm，理论透过 {fraction:.2%}，截去 {1-fraction:.2%}。"
                else:
                    text += " 上游截光或复杂横模下，请完整计算后查看逐元件损耗。"
            self.element = e
        except (ValueError, ArithmeticError) as exc:
            text = str(exc)
        self.feedback.setText(text)
        self.feedback.setObjectName("toolInfo" if self.element is not None else "toolWarning")
        self.feedback.style().polish(self.feedback)
        self.apply_button.setEnabled(self.element is not None)
        self.diagram.update()


class EnvelopeDiagram(QWidget):
    """绘制反求候选的理想光束半径。横轴与纵轴分别按实际范围缩放。"""

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(152)
        self.data = None
        self.setAccessibleName("目标面与各候选光束的理想包络")

    def paintEvent(self, event):
        q = QPainter(self)
        q.setRenderHint(QPainter.Antialiasing)
        q.setPen(Qt.NoPen)
        q.setBrush(QColor("#102d45"))
        q.drawRoundedRect(self.rect(), 10, 10)
        q.setPen(QColor("#dcecf5"))
        if self.data is None:
            q.drawText(self.rect(), Qt.AlignCenter, "输入目标参数以查看光束包络")
            return
        p, design, index = self.data
        lens = p.elements[design.lens_index]
        solutions = design.solutions or (design.optimal,)
        length = min(p.length, design.target_z + (design.target_z-lens.z) * .35)
        xs = sorted({lens.z, design.target_z, *(length*j/240 for j in range(241))})
        def radius(z, sol):
            z0, w = (p.waist_z, p.waist) if z < lens.z else (sol.waist_z, sol.waist_radius)
            return math.hypot(w, (z-z0)*p.wavelength/(math.pi*w))
        max_w = max(radius(z, sol) for z in (0., lens.z, length) for sol in solutions)
        def at(z):
            return 26+(self.width()-52)*z/length
        center = self.height()/2+3
        scale = (self.height()-72)/(2*max_w)
        q.setPen(QPen(QColor("#688499"), 1, Qt.DashLine))
        q.drawLine(QPointF(16,center), QPointF(self.width()-16,center))
        q.setBrush(Qt.NoBrush)
        for i in [j for j in range(len(solutions)) if j != index] + ([index] if 0 <= index < len(solutions) else []):
            sol = solutions[i]
            color = "#67e3d3" if i == index or not design.solutions else "#86a6df"
            for sign in (-1,1):
                path = QPainterPath()
                for j,z in enumerate(xs):
                    coord = QPointF(at(z),center+sign*scale*radius(z,sol))
                    if j:
                        path.lineTo(coord)
                    else:
                        path.moveTo(coord)
                q.setPen(QPen(QColor(color), 2.4 if i == index else 1.3,
                              Qt.SolidLine if i == index else Qt.DashLine))
                q.drawPath(path)
        for z, label, color, top in ((lens.z, "透镜", "#c0d9f4", True),
                                       (design.target_z, "目标面", "#ffbc5e", False)):
            x = at(z)
            q.setPen(QPen(QColor(color), 1.6))
            q.drawLine(QPointF(x,29), QPointF(x,self.height()-24))
            left = max(8.,min(self.width()-128.,x-60))
            q.drawText(QRectF(left,5 if top else self.height()-23,120,18), Qt.AlignCenter,
                       f"{label}  {z*1e3:.4g} mm")


class DesignDialog(QDialog):
    """比较正负焦距候选，用户选中后才改动工作台。"""

    def __init__(self, parent, project):
        super().__init__(parent)
        self.project = project
        self.design = None
        layout = _header(self, "反求焦距", "固定一片理想透镜的位置，按目标面 1/e² 半径求解。目标面可以位于束腰的前方或后方。", 746)
        row = QHBoxLayout()
        lens = next((e for e in project.elements if e.enabled and e.kind == "lens"), None)
        z = project.probe_z
        if z is None:
            z = min(lens.z+abs(lens.value), project.length) if lens else project.length
        self.z_input = _edit(millimeters(z), "目标面 z")
        self.radius_input = _edit("100", "目标半径")
        for title, editor in (("目标 z / mm", self.z_input), ("目标半径 / μm", self.radius_input)):
            row.addWidget(QLabel(title))
            row.addWidget(editor, 1)
            editor.textChanged.connect(self.refresh)
        self.limit_button = QPushButton("取可达最小值")
        self.limit_button.setAutoDefault(False)
        self.limit_button.clicked.connect(self.use_minimum)
        row.addWidget(self.limit_button)
        layout.addLayout(row)
        self.diagram = EnvelopeDiagram()
        layout.addWidget(self.diagram, 1)
        self.feedback = _message("")
        self.feedback.setMinimumHeight(52)
        layout.addWidget(self.feedback)
        self.solutions = QTableWidget(0, 5)
        self.solutions.setHorizontalHeaderLabels(["焦距 / mm", "目标面 w / μm", "束腰 z / mm", "束腰 w / μm", "说明"])
        self.solutions.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.solutions.setSelectionMode(QAbstractItemView.SingleSelection)
        self.solutions.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.solutions.verticalHeader().hide()
        self.solutions.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.solutions.setFixedHeight(106)
        self.solutions.itemSelectionChanged.connect(self.selection)
        layout.addWidget(self.solutions)
        layout.addWidget(_message("实线为当前方案，虚线为另一支解。应用后自动加入指定观察面，使用完整计算验证。"))
        self.apply_button = _actions(self, layout, "应用并计算")
        self.refresh()

    def use_minimum(self):
        if self.design is not None:
            self.radius_input.setText(str(Decimal(str(self.design.minimum_radius)).scaleb(6)))

    @property
    def choice(self):
        row = self.solutions.currentRow()
        if self.design and 0 <= row < len(self.design.solutions):
            return self.design.solutions[row]
        return None

    def selection(self):
        self.apply_button.setEnabled(self.choice is not None)
        self.diagram.data = (self.project, self.design, self.solutions.currentRow()) if self.design else None
        self.diagram.update()

    def refresh(self):
        self.design = None
        self.solutions.setRowCount(0)
        try:
            design = solve_lens(self.project, _number(self.z_input, "目标位置", -3),
                                _number(self.radius_input, "目标半径", -6))
            self.design = design
            self.solutions.setRowCount(len(design.solutions))
            for i, sol in enumerate(design.solutions):
                values = ("直通" if sol.focal_length is None else f"{sol.focal_length*1e3:.7g}",
                          f"{sol.radius*1e6:.5g}", f"{sol.waist_z*1e3:.6g}", f"{sol.waist_radius*1e6:.5g}", sol.note)
                for j, value in enumerate(values):
                    item = QTableWidgetItem(value)
                    item.setTextAlignment(Qt.AlignCenter)
                    item.setToolTip(value)
                    self.solutions.setItem(i, j, item)
            if design.solutions:
                self.solutions.selectRow(0)
            text = f"可达最小半径 {design.minimum_radius*1e6:.5g} μm。{design.note}"
        except ValueError as exc:
            text = str(exc)
        self.limit_button.setEnabled(self.design is not None)
        self.feedback.setObjectName("toolInfo" if self.choice else "toolWarning")
        self.feedback.setText(text)
        self.feedback.style().polish(self.feedback)
        self.selection()

"""按光路位置展示元件，快速编辑仍由主窗口的元件表统一保存。"""
from bisect import bisect_right
from dataclasses import replace

from PySide6.QtCore import Qt, Signal, QSignalBlocker
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QGridLayout, QLabel, QTreeWidget,
                               QTreeWidgetItem, QHeaderView)

from .model import element_caption
from .optical_tools import _edit, _number, millimeters


class ElementPanel(QWidget):
    """表格行号标识原元件。场景只对启用项按 z 稳定排序，允许同名、同位置。"""

    element_selected = Signal(int)

    def __init__(self, window):
        super().__init__(window)
        self._desk = window
        self._elements = None
        self._plane = None
        self._row = self.selected_element = -1
        self._active_rows = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        self.items = QTreeWidget()
        self.items.setAccessibleName("按轴向位置排列的光路元件")
        self.items.setHeaderLabels(["光路元件", "通光直径", "轴向位置"])
        self.items.setHeaderHidden(True)
        self.items.setRootIsDecorated(False)
        self.items.setUniformRowHeights(True)
        self.items.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.items.header().setStretchLastSection(False)
        self.items.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.items.setColumnWidth(1, 108)
        self.items.setColumnWidth(2, 79)
        self.items.setStyleSheet("""
            QTreeWidget {background:white;outline:0;border:0;}
            QTreeWidget::item {height:30px;border-bottom:1px solid #edf2f4;}
            QTreeWidget::item:hover {background:#f0f9fa;}
            QTreeWidget::item:selected {background:#dff3f4;color:#006b74;}
        """)
        self.items.currentItemChanged.connect(self._pick)
        layout.addWidget(self.items)
        self.editor = QWidget()
        self.editor.setStyleSheet("""
            QLineEdit {background:white;border:1px solid #c8d9e1;border-radius:5px;padding:5px;}
            QLineEdit:focus {border-color:#008592;}
        """)
        form = QGridLayout(self.editor)
        form.setContentsMargins(2, 3, 2, 2)
        form.setSpacing(5)
        self.position = _edit("", "轴向位置")
        self.value = _edit("", "焦距")
        self.diameter = _edit("", "有效通光直径", "留空不限口径")
        self.value_label = QLabel()
        for i, (label, field) in enumerate(((QLabel("轴向位置 z"), self.position),
                                            (self.value_label, self.value),
                                            (QLabel("有效通光直径"), self.diameter))):
            label.setBuddy(field)
            form.addWidget(label, i, 0)
            form.addWidget(field, i, 1)
            form.addWidget(QLabel("mm"), i, 2)
            field.setToolTip("按回车或移开焦点应用。透镜口径留空表示不限。")
            field.editingFinished.connect(self._apply)
        form.setColumnStretch(1, 1)
        self.editor.hide()
        layout.addWidget(self.editor)
        self.warning = QLabel()
        self.warning.setStyleSheet("color:#994400;")
        self.warning.setWordWrap(True)
        self.warning.hide()
        layout.addWidget(self.warning)
        self.refresh()

    def _rebuild(self, elements):
        self._elements = elements
        self._entries = {}
        self._active_rows = []
        self._positions = []
        self.items.clear()
        for row in [-2, *sorted(range(len(elements)), key=lambda i: elements[i].z), -3]:
            if row < 0:
                fields = ["光源", "", "0 mm"] if row == -2 else ["观察屏", "", "待计算"]
            else:
                e = elements[row]
                self._positions.append(e.z)
                if e.enabled:
                    self._active_rows.append(row)
                kind = "透镜" if e.kind == "lens" else "光阑"
                name, diameter = element_caption(e).rsplit("  ", 1)
                prefix = "" if e.enabled else "停用 · "
                fields = [f"{prefix}{name} {kind}", diameter, f"{e.z*1e3:.6g} mm"]
            item = QTreeWidgetItem(fields)
            item.setData(0, Qt.UserRole, row)
            item.setTextAlignment(2, Qt.AlignRight | Qt.AlignVCenter)
            if row >= 0:
                tip = f"第 {row+1} 行 · {fields[0]} · {diameter} · z = {millimeters(e.z)} mm"
                for column in range(3):
                    item.setToolTip(column, tip)
            self.items.addTopLevelItem(item)
            self._entries[row] = item
        self.items.setFixedHeight(min(len(elements)+2, 5) * self.items.sizeHintForRow(0) + 2)
        self.set_plane(self._plane)

    def set_plane(self, z_m):
        """拖动观察屏只改一行，跨过元件时再移动它，保留正在输入的内容。"""
        self._plane = z_m
        if self._elements is None:
            return
        screen = self._entries[-3]
        target = (len(self._positions) if z_m is None else bisect_right(self._positions, z_m)) + 1
        with QSignalBlocker(self.items):
            screen.setText(2, "待计算" if z_m is None else f"{z_m*1e3:.6g} mm")
            old = self.items.indexOfTopLevelItem(screen)
            if target != old:
                self.items.takeTopLevelItem(old)
                self.items.insertTopLevelItem(target, screen)
                if self._row == -3:
                    self.items.setCurrentItem(screen)

    def refresh(self):
        """从表格刷新。未完成的非法表格输入不能沿用上次有效值。"""
        table = self._desk.table
        try:
            elements = table.read_elements()
        except ValueError as exc:
            self._elements = None
            self._active_rows = []
            with QSignalBlocker(self.items):
                self.items.clear()
            self.editor.hide()
            self.warning.setText(str(exc))
            self.warning.show()
            self._set_index(-1)
            return
        row = table.currentRow()
        if row < 0 and self._row in (-2, -3):
            row = self._row
        with QSignalBlocker(self.items):
            if self._elements != elements:
                self._rebuild(elements)
            self.items.setCurrentItem(self._entries.get(row))
        self._row = row
        self._fill_editor()
        index = self._active_rows.index(row) if row in self._active_rows else -1
        self._set_index(row if row < 0 else index)

    def _set_index(self, index):
        if self.selected_element != index:
            self.selected_element = index
            self.element_selected.emit(index)

    def _pick(self, item):
        row = item.data(0, Qt.UserRole) if item else -1
        self._row = row
        if row >= 0:
            self._desk.table.selectRow(row)
        else:
            self._desk.table.setCurrentCell(-1, -1)
        self.refresh()

    def select_element(self, index):
        """接受场景索引。光源、观察屏分别为 -2、-3，-1 取消选择。"""
        if self._elements is None:
            return
        if 0 <= index < len(self._active_rows):
            row = self._active_rows[index]
        elif index in (-2, -3, -1):
            row = index
        else:
            return
        # 三维拾取有时早于输入框失焦。先记住原表行号，再提交可能改变轴向次序的位置。
        if self._row >= 0 and any(field.isModified() for field in (self.position, self.value, self.diameter)):
            if not self._apply():
                return
        self._pick(self._entries.get(row))

    def _fill_editor(self):
        self.warning.hide()
        self.editor.setVisible(self._row >= 0)
        if self._row < 0:
            return
        e = self._elements[self._row]
        lens = e.kind == "lens"
        self.value_label.setText("焦距 f" if lens else "光阑直径")
        self.value.setAccessibleName(self.value_label.text())
        for col in range(3):
            self.editor.layout().itemAtPosition(2, col).widget().setVisible(lens)
        self.position.setText(millimeters(e.z))
        self.value.setText(millimeters(e.value))
        self.diameter.setText("" if e.clear_diameter is None else millimeters(e.clear_diameter))

    def _apply(self):
        row = self._row
        if row < 0 or self._elements is None:
            return False
        try:
            old = self._elements[row]
            new = replace(old, z=_number(self.position, "位置", -3),
                          value=_number(self.value, self.value_label.text(), -3),
                          clear_diameter=_number(self.diameter, "口径", -3)
                          if self.diameter.text().strip() else None)
            if old == new:
                self._fill_editor()
                return True
            project = self._desk.read_project(validate=False)
            if project.elements != self._elements:
                self.refresh()
                return False
            project.elements[row] = new
            project.validate()
        except ValueError as exc:
            self._fill_editor()
            self.warning.setText(f"未应用，已恢复原值。{exc}")
            self.warning.show()
            return False
        self._desk.apply_element(row, new)
        return True

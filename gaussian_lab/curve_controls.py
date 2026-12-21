"""按当前图表的曲线含义保存显隐选择。图表重建时仅保留标识，不持有旧光场。"""
from dataclasses import dataclass

from matplotlib.colors import to_hex
from PySide6.QtCore import Qt, QSize, QPoint, QSignalBlocker
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QShortcut
from PySide6.QtWidgets import (QCheckBox, QFrame, QGridLayout, QLabel, QPushButton,
                               QToolButton)


@dataclass
class Curve:
    """同一条曲线可关联填色、标记或说明。暂时缺少数据与主动隐藏分开处理。"""

    key: str
    artist: object
    name: str = ""
    linked: tuple = ()
    available: bool = True

    @property
    def label(self):
        return self.name or self.artist.get_label()

    def display(self, shown):
        for obj in (self.artist, *self.linked):
            obj.set_visible(shown and self.available)


def _sample(artist):
    """颜色和线型沿用实际图元，复选框同时提供不依赖颜色的操作入口。"""
    icon = QPixmap(60, 24)
    icon.setDevicePixelRatio(2.)
    icon.fill(Qt.transparent)
    color = artist.get_color() if hasattr(artist,"get_color") else artist.get_facecolor()[0]
    pen = QPen(QColor(to_hex(color)), 2)
    style = artist.get_linestyle()
    if isinstance(style,str):
        pen.setStyle({"--":Qt.DashLine, ":":Qt.DotLine, "-.":Qt.DashDotLine}.get(style,Qt.SolidLine))
    painter = QPainter(icon)
    try:
        painter.setPen(pen)
        painter.drawLine(1,6,28,6)
    finally:
        painter.end()
    return QIcon(icon)


class _CurvePopup(QFrame):
    """允许连续勾选多条线，按 Esc 或点击外部收起。"""

    def __init__(self, owner):
        super().__init__(owner.button, Qt.Popup)
        self.owner = owner
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setObjectName("curvePanel")
        self.setAccessibleName("显示曲线")
        self.setStyleSheet("""
            QFrame#curvePanel{background:white;border:1px solid #acc5d5;border-radius:9px}
            QLabel{background:transparent;color:#174260;font-weight:bold}
            QCheckBox{background:transparent;color:#19374f;spacing:7px;padding:5px 3px}
            QCheckBox:hover{background:#edf6fa;border-radius:5px}
            QToolButton{background:#f1f6fa;color:#245675;border:0;border-radius:5px;padding:4px 8px}
            QToolButton:hover{background:#d6e9f6}
            QToolButton:disabled,QCheckBox:disabled{color:#8193a5}
            QPushButton{color:#066568;background:#e7f6f3;border:1px solid #bfdfdb;padding:4px 8px}
        """)
        grid = QGridLayout(self)
        grid.setContentsMargins(13,10,13,12)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(3)
        grid.addWidget(QLabel("显示曲线和辅助线"),0,0)
        self.show_all = QPushButton("全部显示")
        self.show_all.clicked.connect(owner.reset)
        grid.addWidget(self.show_all,0,1,Qt.AlignRight)
        self.checks, self.solo = {}, {}
        for row,(key,item) in enumerate(owner.entries.items(),1):
            check = QCheckBox(item.label.replace("&","&&"))
            check.setIcon(_sample(item.artist))
            check.setIconSize(QSize(30,12))
            check.toggled.connect(lambda on, k=key: owner.set_visible(k,on))
            only = QToolButton()
            only.setText("只看")
            only.setAccessibleName("只显示"+item.label)
            only.setToolTip("仅显示这一项，其他曲线与可选辅助线一起隐藏")
            only.clicked.connect(lambda _, k=key: owner.only(k))
            grid.addWidget(check,row,0)
            grid.addWidget(only,row,1,Qt.AlignRight)
            self.checks[key], self.solo[key] = check, only
        self.escape = QShortcut("Esc",self)
        self.escape.activated.connect(self.close)
        self.sync()

    def sync(self):
        for key,box in self.checks.items():
            item = self.owner.entries[key]
            with QSignalBlocker(box):
                box.setChecked(item.available and self.owner.visible(key))
            box.setEnabled(item.available)
            self.solo[key].setEnabled(item.available)
            box.setToolTip(item.label if item.available else "当前没有对应的标记")

    def open_at_button(self):
        anchor = self.owner.button
        self.adjustSize()
        bounds = anchor.screen().availableGeometry()
        pos = anchor.mapToGlobal(QPoint(anchor.width(),anchor.height()+4))
        top = pos.y()
        if top + self.height() > bounds.bottom():
            top -= self.height()+anchor.height()+8
        self.move(max(bounds.left(),min(pos.x(),bounds.right()+1)-self.width()),
                  max(bounds.top(),top))
        self.show()
        self.checks[next(iter(self.checks))].setFocus()

    def closeEvent(self, event):
        if self.owner.popup is self:
            self.owner.popup = None
        super().closeEvent(event)


class CurveControls:
    """绘图方法登记本次曲线和原图例参数。显隐变动不触发光场求解或坐标范围变化。"""

    def __init__(self, plot):
        self.plot = plot
        self.button = QPushButton("曲线",plot)
        self.button.setAccessibleName("选择显示的曲线")
        self.button.setToolTip("勾选要显示的曲线和辅助线。仅影响本图及图片导出，数值数据保留。")
        self.button.setStyleSheet("QPushButton{padding:1px 5px;font-size:12px;color:#145673;}"
                                  "QPushButton[filtered=true]{color:#075e59;background:#dcf3ef;border-color:#76c4ba;}")
        self.button.clicked.connect(self.open)
        self.popup = None
        self._hidden = set()
        self.clear()

    @property
    def hidden(self):
        """供独立绘图进程保存不可变快照。不同图共用画布时各自保留选择。"""
        return tuple(sorted(self._hidden))

    def restore(self, keys):
        self._hidden = set(keys)

    def clear(self):
        if self.popup is not None:
            self.popup.close()
        self.button.hide()
        self.entries = {}
        self.scope = ""
        self._legend = None

    def bind(self, scope, entries, *, legend=None):
        self.scope = scope + "-"
        self.entries = {item.key:item for item in entries}
        self._legend = legend
        for key,item in self.entries.items():
            item.artist.set_gid("curve-"+self.scope+key)
        self._apply()
        self.button.show()
        self.plot.position_tools()

    def open(self):
        if not self.entries:
            return
        if self.popup is not None:
            self.popup.close()
            return
        self.popup = _CurvePopup(self)
        self.popup.open_at_button()

    def visible(self, key):
        return self.scope+key not in self._hidden

    def set_visible(self, key, shown):
        if key not in self.entries or self.visible(key)==shown:
            return
        if shown:
            self._hidden.discard(self.scope+key)
        else:
            self._hidden.add(self.scope+key)
        self._redraw()

    def available(self, key, value):
        """切换是否存在有效标记，保留使用者的显隐选择。由调用者统一请求重绘。"""
        item = self.entries[key]
        if item.available != value:
            item.available = value
            self._apply()

    def only(self, key):
        if key in self.entries:
            self._hidden.update(self.scope+k for k in self.entries if k != key)
            self._hidden.discard(self.scope+key)
            self._redraw()

    def reset(self):
        self._hidden = {k for k in self._hidden if not k.startswith(self.scope)}
        self._redraw()

    def _redraw(self):
        self.plot.hide_data()
        self._apply()
        self.plot._layout_key = None
        self.plot.draw_idle()

    def _apply(self):
        for key,item in self.entries.items():
            item.display(self.visible(key))
        if self._legend is not None:
            ax,handles,style = self._legend
            visible = [line for line in handles if line.get_visible()]
            if visible:
                ax.legend(handles=visible,**style)
            elif ax.legend_ is not None:
                ax.legend_.remove()
        enabled = [k for k,item in self.entries.items() if item.available]
        count = sum(self.visible(k) for k in enabled)
        self.button.setText(f"曲线 {count}/{len(enabled)}")
        if self.button.property("filtered") != (count < len(enabled)):
            self.button.setProperty("filtered",count < len(enabled))
            self.button.style().unpolish(self.button)
            self.button.style().polish(self.button)
        if self.popup is not None:
            self.popup.sync()

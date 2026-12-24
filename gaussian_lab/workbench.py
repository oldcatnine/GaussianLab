"""工作台视图组件。相位和纵向投影只访问结果快照，主线程负责绘制。"""
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QWidget, QDialog, QVBoxLayout, QPlainTextEdit, QDialogButtonBox,
                               QLabel, QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView)


class BeamMark(QWidget):
    """两束会聚线与焦点，按设备缩放比例绘制。"""

    def __init__(self):
        super().__init__()
        self.setFixedSize(40, 40)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#143244"))
        painter.drawRoundedRect(0, 0, 40, 40, 9, 9)
        for sign in (1, -1):
            path = QPainterPath()
            path.moveTo(2, 20 + 13*sign)
            path.cubicTo(16, 20 + 13*sign, 21, 20 - 12*sign, 38, 20 - 12*sign)
            painter.setPen(QPen(QColor("#5eead4" if sign == 1 else "#76bcff"), 3, Qt.SolidLine, Qt.RoundCap))
            painter.drawPath(path)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#ffbb55"))
        painter.drawEllipse(16, 16, 8, 8)


def plot_phase(plot, r, index, data):
    """色相表示包裹相位，屏蔽强度低于峰值百万分之一的区域。"""
    ax = plot.reset()
    x = r.x * 1e3
    dx = x[1] - x[0]
    edges = (x[0] - dx/2, x[-1] + dx/2)
    image = ax.imshow(data, extent=edges*2, origin="lower", interpolation="nearest",
                      cmap="twilight_shifted", vmin=-np.pi, vmax=np.pi)
    image.set_gid("phase")
    scale = plot.figure.colorbar(image, ax=ax, shrink=.76, pad=.04)
    scale.set_ticks(np.linspace(-np.pi, np.pi, 5), labels=["−π", "−π/2", "0", "π/2", "π"])
    scale.set_label("相位 / rad")
    radius = min(x[-1], max(6*dx, r.r86[index]*2.2e3))
    ax.set(xlim=(-radius, radius), ylim=(-radius, radius), xlabel="x / mm", ylabel="y / mm")
    ax.set_title(f"包裹相位  ·  z = {r.z[index]*1e3:.3f} mm\n灰底为低强度区（≤ −60 dB）", pad=10)
    plot.draw_idle()


def difference_rows(change):
    def percent(value):
        return "基准为零" if value is None else f"{value:.3%}"
    rows = [("离散 r86", "focus_r86_m_relative"), ("面积估计 r86", "area_r86_m_relative"),
            ("焦面二维差", "focus_image_l2"), ("末面二维差", "endpoint_image_l2"),
            ("x 投影差", "projection_x_l2"), ("y 投影差", "projection_y_l2")]
    values = [(title, percent(change[key])) for title, key in rows if key in change]
    for axis, metrics in change.get("beam_axes", {}).items():
        for key, title in (("half_angle_rad_relative", "二阶矩半角"), ("min_diameter_m_relative", "最小 D4σ")):
            values.append((f"{axis} 轴{title}", percent(metrics[key])))
        if "output_m2_relative" in metrics:
            change_m2 = metrics["output_m2_relative"]
            values.append((f"{axis} 轴出射 M²", "无法比较" if change_m2 is None else percent(change_m2)))
    values.append(("水平中心剖面", "暗纹，请看二维差" if change.get("dark_profile") else "参见 RMS"))
    return values


class ConvergenceDialog(QDialog):
    """并列表格查看三组变化，保留可复制的原始读数。"""

    def __init__(self, parent, report, text):
        super().__init__(parent)
        self.setWindowTitle("多指标收敛结果")
        self.resize(780, 680)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("相对变化  ·  焦面分别定位，末面固定在相同 z。暗纹处的水平剖面可能失去代表性。"))
        columns = [dict(difference_rows(report["changes"][key])) for key in ("grid", "window", "axial")]
        table = QTableWidget(len(columns[0]), 4)
        table.setHorizontalHeaderLabels(["指标", "加密网格", "扩大窗口", "轴向细化"])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.verticalHeader().hide()
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setAlternatingRowColors(True)
        for i, title in enumerate(columns[0]):
            for j, value in enumerate([title] + [column[title] for column in columns]):
                item = QTableWidgetItem(value)
                if "暗纹" in value:
                    item.setForeground(QColor("#a44b0b"))
                table.setItem(i, j, item)
        layout.addWidget(table, 3)
        details = QPlainTextEdit(text)
        details.setReadOnly(True)
        layout.addWidget(details, 2)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.close)
        layout.addWidget(buttons)

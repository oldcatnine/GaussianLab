"""把采样、口径与独立加密结果放在同一份光场快照下解释。"""
from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QHBoxLayout, QHeaderView,
                               QLabel, QPlainTextEdit, QPushButton, QSizePolicy, QTableWidget,
                               QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from .optics import matching_report, probe_summary


@dataclass(frozen=True)
class Diagnosis:
    """界面状态不表示测量准确度或严格误差界。"""
    state: str
    summary: str
    comparison: dict | None
    caution: bool


def diagnosis(result, report=None, dirty=False):
    if result is None:
        return Diagnosis("尚未计算", "计算后可检查分辨率、截光与焦面读数", None, False)
    preview = result.provenance.get("quality") == "preview"
    comparison = matching_report(result, report)
    spot = result.focus.get("spot", {})
    px = spot.get("diameter_px", 2*result.r86[result.focus_index]*result.project.grid/result.project.window)
    issues = result.warnings
    if dirty:
        state = "参数已修改"
    elif preview:
        state = "快速预览"
    elif spot.get("undersampled") or any("加密网格" in message for message in issues):
        state = "建议加密"
    elif result.focus.get("boundary_minimum"):
        state = "检查范围"
    elif issues:
        state = "查看提示"
    elif comparison:
        state = "已有对照"
    else:
        state = "待对照"
    diameter = "焦面面积估计直径" if "diameter_px" in spot else "焦面离散直径"
    parts = [f"{diameter}约 {px:.1f} 像素"]
    if "bracket_m" in result.focus:
        lo, hi = result.focus["bracket_m"]
        parts.append(f"搜索区间 {lo*1e3:.3f} – {hi*1e3:.3f} mm")
    if any(a["diameter_m"] for a in result.elements):
        parts.append(f"截光 {sum(a['lost_fraction'] for a in result.elements):.2%}")
    if dirty:
        parts.insert(0, "上次结果")
    return Diagnosis(state, "   ·   ".join(parts), comparison,
                     bool(dirty or issues or spot.get("undersampled")))


def _label(text, style=""):
    label = QLabel(text)
    label.setTextFormat(Qt.PlainText)
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextSelectableByMouse)
    if style:
        label.setObjectName(style)
    return label


def _table(headers, rows):
    table = QTableWidget(len(rows), len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    table.verticalHeader().hide()
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.setAlternatingRowColors(True)
    for i, row in enumerate(rows):
        for j, value in enumerate(row):
            item = QTableWidgetItem(value)
            item.setToolTip(value)
            item.setTextAlignment(Qt.AlignCenter)
            table.setItem(i, j, item)
    return table


class PowerBar(QWidget):
    """按输入能量画出通过部分与逐元件的绝对损耗。"""

    def __init__(self, result):
        super().__init__()
        self.losses = [e["lost_fraction"] for e in result.elements]
        self.setFixedHeight(44)
        self.setAccessibleName("输入光能去向")
        self.setToolTip("青色为通过的能量，暖色各段表示从入口能量中截去的比例。")

    def paintEvent(self, event):
        painter = QPainter(self)
        right = self.width()
        total = 0.
        for i, loss in enumerate(self.losses):
            total += loss
            x = round(self.width() * max(0, 1-total))
            painter.fillRect(x, 6, right-x, 30, QColor(("#ef914e", "#f7bb61", "#da7752")[i % 3]))
            right = x
        painter.fillRect(0, 6, right, 30, QColor("#08858b"))


class _DiagnosticTabs(QTabWidget):
    """窗口按可用高度分配图表，避免用旧画布高度约束新窗口。"""

    def heightForWidth(self, width):
        return self.minimumHeight()


class DiagnosticDialog(QDialog):
    """只读取当前快照。对照结果须匹配同一套输入、版本和实际后端。"""

    def __init__(self, parent, result, report=None, dirty=False, *, current_index=None):
        super().__init__(parent)
        self.setObjectName("opticalTool")
        self.setWindowTitle("光场诊断")
        self.resize(864, 624)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)
        status = diagnosis(result, report, dirty)
        p = result.project
        k = result.focus_index
        snapshot = "预览" if result.provenance.get("quality") == "preview" else "完整"
        title = f"{status.state}    /    {p.name}   ·   {snapshot} {p.grid}²"
        layout.addWidget(_label(title, "toolTitle"))
        layout.addWidget(_label(status.summary, "toolWarning" if status.caution else "toolInfo"))
        self.tabs = _DiagnosticTabs()
        # 防止 Qt 用画布上一次尺寸与全部标签页的折行高度撑大 Windows 小窗口。
        self.tabs.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored)
        self.tabs.setMinimumHeight(358)
        layout.addWidget(self.tabs, 1)
        page = QWidget()
        summary = QVBoxLayout(page)
        summary.setContentsMargins(12, 12, 12, 12)
        page.setProperty("handbookTopic", "sampling")
        self.tabs.addTab(page, "采样与焦面")
        spot = result.focus.get("spot")
        title = f"z = {result.z[k]*1e3:.4f} mm   ·   离散 r86  {result.r86[k]*1e6:.3f} μm"
        if spot:
            title += f"   ·   面积估计  {spot['area_radius_m']*1e6:.3f} μm"
        self.radius_label = _label(title, "toolHeading")
        summary.addWidget(self.radius_label)
        if spot:
            summary.addWidget(_label(
                f"横向间距 {p.window/p.grid*1e6:.3f} μm。面积估计假设像素内强度均匀。"
                f"按同一份采样能量在像素内重新分布，半径几何范围为 {spot['lower_m']*1e6:.2f} – {spot['upper_m']*1e6:.2f} μm。"
                "此范围和轴向搜索区间都不能作为物理误差界。"))
        probe = probe_summary(result)
        if probe:
            summary.addWidget(_label(
                f"指定观察面 z = {probe['z_m']*1e3:.6g} mm，r86 = {probe['r86_m']*1e6:.3f} μm。"
                f"实算 2σ 半径 x / y 为 {probe['diameter_x_m']*5e5:.3f} / {probe['diameter_y_m']*5e5:.3f} μm。"
                "只有理想基模的 2σ 等于 1/e² 半径。", "toolInfo"))
        messages = []
        if dirty:
            messages.append("参数已改变，本页为上次结果，请重新计算后再判断。")
        if snapshot == "预览":
            refine = f"焦区细化上限 {p.focus_refinement} 级" if p.focus_refinement else "未做焦区细化"
            messages.append(f"预览使用 {p.grid}² 网格、{p.samples} 个基础面，{refine}。定量比较请先完整计算。")
        if spot and spot["undersampled"]:
            messages.append("焦面直径不足 8 像素。面积估计仅供诊断，建议增大横向网格，复核窗口。")
        if any(item["diameter_m"] is not None for item in result.elements):
            messages.append("圆瞳边缘落在像素之间。固定窗口下加密网格，误差可能先增后减，请同时核对透过率与光斑。")
        messages.extend(result.warnings)
        if not status.comparison:
            messages.append("尚无匹配的加密对照。点击左栏“检查多指标收敛”，比较网格、窗口和轴向采样的影响。")
        else:
            messages.append("请查看“加密对照”。离散半径相同仍可能处于像素台阶，需一并检查二维差和面积估计。")
        notes = QPlainTextEdit()
        notes.setReadOnly(True)
        notes.setPlainText("\n\n".join(f"•  {line}" for line in messages))
        summary.addWidget(notes, 1)

        power = QWidget()
        power.setProperty("handbookTopic", "power")
        self.tabs.addTab(power, "元件与能量")
        panel = QVBoxLayout(power)
        absorbed = sum(e["lost_fraction"] for e in result.elements)
        panel.addWidget(_label(f"末端透过 {result.transmission[-1]:.3%}    ·    圆孔共截去 {absorbed:.3%}", "toolHeading"))
        panel.addWidget(PowerBar(result))
        rows = []
        for e in result.elements:
            d = e["diameter_m"]
            rows.append([f"{e['row']+1}  {e['label']}", f"{e['z_m']*1e3:.6g}",
                         f"{d*1e3:.6g}" if d else "不限", f"{e['throughput']:.3%}",
                         f"{e['lost_fraction']:.3%}", f"{e['spherical_waves']:.5g}" if e["kind"] == "lens" else "—"])
        self.energy_table = _table(["元件", "z / mm", "口径 / mm", "自身透过", "占入口损耗", "球差 / λ"], rows)
        panel.addWidget(self.energy_table)
        panel.addWidget(_label("表格按光路顺序排列。同位置依照原表行号。自身透过以该元件前的光能为分母，损耗以光路入口为分母。未计材料吸收和镀膜反射。"))
        if status.comparison:
            variants = status.comparison["variants"]
            def row(key, label):
                data = variants[key]
                return [label, f"{data['focus_z_m']*1e3:.4f}", f"{data['focus_r86_m']*1e6:.4g}",
                        f"{data['area_r86_m']*1e6:.4g}", f"{data['transmission']:.3%}"]
            table = _table(["方案", "z / mm", "离散 r86 / μm", "面积估计 / μm", "透过率"],
                           [row(k, name) for k, name in (("base", "基准"), ("grid", "加密网格"),
                                                        ("window", "扩窗"), ("axial", "轴向细化"))])
            table.setProperty("handbookTopic", "convergence")
            self.tabs.addTab(table, "加密对照")
        self.reference_view = self.coupling_view = self.aperture_view = None
        self._aperture_tab = QWidget()
        self._aperture_layout = QVBoxLayout(self._aperture_tab)
        self._aperture_layout.setContentsMargins(0,0,0,0)
        self._aperture_tab.setProperty("handbookTopic", "aperture")
        self.tabs.addTab(self._aperture_tab, "圆孔试算")
        self._coupling_tab = QWidget()
        self._coupling_layout = QVBoxLayout(self._coupling_tab)
        self._coupling_layout.setContentsMargins(0, 0, 0, 0)
        self._coupling_tab.setProperty("handbookTopic", "coupling")
        self.tabs.addTab(self._coupling_tab, "单模耦合")
        self._source = (result, k if current_index is None else current_index)
        self._reference_tab = QWidget()
        self._reference_layout = QVBoxLayout(self._reference_tab)
        self._reference_layout.setContentsMargins(0, 0, 0, 0)
        self._reference_tab.setProperty("handbookTopic", "reference")
        self.tabs.addTab(self._reference_tab, "独立核验")
        self.tabs.currentChanged.connect(self._show_tab)
        self.finished.connect(self.shutdown)
        buttons = QHBoxLayout()
        self.guide_button = QPushButton("本页帮助  F1")
        self.guide_button.setToolTip("打开离线手册中当前诊断页的操作步骤")
        self.guide_button.setAutoDefault(False)
        # 按键时即取当前页，避免等待模拟按钮松开时已切换到另一页。
        self.guide_shortcut = QShortcut("F1", self)
        self.guide_shortcut.setAutoRepeat(False)
        self.guide_shortcut.activated.connect(self._open_help)
        self.guide_button.clicked.connect(self._open_help)
        buttons.addWidget(self.guide_button)
        buttons.addStretch()
        close = QPushButton("关闭")
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        layout.addLayout(buttons)

    def _open_help(self):
        """按页面本身定位，不受可选加密对照页和标签次序影响。"""
        page = self.tabs.currentWidget()
        topic = page.property("handbookTopic")
        if page is self._coupling_tab and self.coupling_view and self.coupling_view.map_button.isChecked():
            topic = "alignment"
        self.parentWidget().open_handbook(section="diagnose-" + topic)

    def _show_tab(self, index):
        if self.tabs.widget(index) is self._aperture_tab and self.aperture_view is None and self._source:
            from .aperture_view import ApertureView
            self.aperture_view = ApertureView(self.parentWidget(), *self._source)
            self._aperture_layout.addWidget(self.aperture_view)
        if self.tabs.widget(index) is self._reference_tab and self.reference_view is None and self._source:
            from .reference_view import ReferenceView
            self.reference_view = ReferenceView(self.parentWidget(), *self._source)
            self._reference_layout.addWidget(self.reference_view)
        if self.tabs.widget(index) is self._coupling_tab and self.coupling_view is None and self._source:
            from .coupling_view import CouplingView
            self.coupling_view = CouplingView(self.parentWidget(), *self._source)
            self._coupling_layout.addWidget(self.coupling_view)

    def shutdown(self):
        """释放诊断页的快照。结束前等待已取消的求积任务离开工作线程。"""
        self._source = None
        if self.reference_view is not None:
            self.reference_view.shutdown()
        if self.coupling_view is not None:
            self.coupling_view.shutdown()
        if self.aperture_view is not None:
            self.aperture_view.shutdown()

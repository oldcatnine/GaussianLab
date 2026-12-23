"""白色绘图主题与共享强度色标；颜色映射不改变计算数据。"""
from matplotlib.colors import LinearSegmentedColormap

BACKGROUND = "#ffffff"
TEXT = "#1f2937"
BORDER = "#cbd5e1"
BLUE = "#2563eb"
ORANGE = "#c2410c"
INTENSITY_CMAP = LinearSegmentedColormap.from_list(
    "white_intensity", [(0, "#ffffff"), (.1, "#eff6ff"), (.35, "#93c5fd"),
                        (.65, "#2563eb"), (.85, "#f59e0b"), (1, "#dc2626")])


STYLE = """
QWidget {color:#20364b;font-family:'Microsoft YaHei UI';font-size:12px;}
QMainWindow, QWidget#desk, QScrollArea, QScrollArea > QWidget > QWidget {background:#f6f9fa;}
QWidget#workspaceHeader {background:white;border-bottom:1px solid #d5e2e6;}
QLabel#productTitle {font-size:21px;font-weight:700;color:#122c39;}
QLabel#designTitle {font-size:15px;font-weight:600;color:#143545;}
QPushButton#productCaption {font-size:11px;color:#437180;background:transparent;border:0;padding:1px 0;text-align:left;}
QPushButton#productCaption:hover, QPushButton#productCaption:focus {color:#006979;text-decoration:underline;}
QLabel#reading {background:white;border:1px solid #dce6ef;border-radius:9px;padding:5px;}
QWidget#scenePanel, QWidget#observer, QWidget#scanReview {background:white;border:1px solid #dce6ef;border-radius:9px;}
QGroupBox {background:white;border:1px solid #dde6ef;border-radius:10px;margin-top:0;padding:32px 10px 9px;}
QGroupBox::title {subcontrol-origin:margin;subcontrol-position:top left;left:13px;top:8px;color:#134360;font-size:13px;font-weight:bold;}
QPushButton {background:#ffffff;border:1px solid #cad8e4;border-radius:7px;padding:6px 10px;}
QPushButton:hover {background:#eff6ff;border-color:#60a5fa;}
QPushButton:disabled {color:#94a3b8;background:#f1f5f9;}
QDialog#opticalTool {background:#f4f8fb;}
QLabel#toolTitle {color:#103952;font-size:19px;font-weight:700;}
QLabel#toolHeading {color:#105766;font-size:15px;font-weight:bold;padding:3px;}
QLabel#toolInfo {background:#e2f5f2;color:#075860;border-radius:7px;padding:8px 10px;}
QLabel#toolWarning {background:#fff0d9;color:#8c4011;border-radius:7px;padding:8px 10px;}
QPushButton#accentTool {background:#e3f5f3;color:#066568;border-color:#a6d9d2;font-weight:bold;}
QPushButton#accentTool:hover {background:#ccf0ea;border-color:#078487;}
QPushButton#cautionTool {background:#fff1dc;color:#874213;border-color:#f1cf97;font-weight:bold;}
QPushButton#cautionTool:hover {background:#ffe9c8;border-color:#d69050;}
QPushButton#accentTool:disabled {color:#738599;background:#eef4f7;border-color:#dae3ec;}
QDialog#opticalTool QLineEdit {background:white;border:1px solid #bfd0dd;border-radius:6px;padding:6px;}
QDialog#opticalTool QLineEdit:focus {border-color:#0a8e8c;}
QDialog#opticalTool QTableWidget {selection-background-color:#d9f2ef;selection-color:#09424a;}
QPushButton#sectionToggle {text-align:left;font-weight:bold;}
QPushButton#sectionToggle:checked {color:#174477;background:#e8f0fc;border-color:#a7bad5;}
QPushButton#primary {background:#007f83;border-color:#00777c;color:white;font-weight:bold;}
QPushButton#primary:hover {background:#00686d;}
QPushButton#primary:disabled {background:#e2e8f0;border-color:#e2e8f0;color:#64748b;}
QComboBox,QDoubleSpinBox,QSpinBox {background:#f8fafc;border:1px solid #cbd5e1;border-radius:8px;padding:5px;min-height:20px;}
QComboBox QAbstractItemView {background:#f8fafc;selection-background-color:#dbeafe;}
QDoubleSpinBox,QSpinBox {padding-right:27px;min-height:24px;}
QDoubleSpinBox::up-button,QSpinBox::up-button {subcontrol-origin:border;subcontrol-position:top right;width:23px;border:0;border-top-right-radius:8px;background:transparent;}
QDoubleSpinBox::down-button,QSpinBox::down-button {subcontrol-origin:border;subcontrol-position:bottom right;width:23px;border:0;border-bottom-right-radius:8px;background:transparent;}
QDoubleSpinBox::up-button:hover,QSpinBox::up-button:hover,QDoubleSpinBox::down-button:hover,QSpinBox::down-button:hover {background:#e8eef7;}
QDoubleSpinBox::up-button:pressed,QSpinBox::up-button:pressed,QDoubleSpinBox::down-button:pressed,QSpinBox::down-button:pressed {background:#dce7f6;}
QDoubleSpinBox::up-arrow,QSpinBox::up-arrow,QDoubleSpinBox::down-arrow,QSpinBox::down-arrow {image:none;width:0;height:0;}
QTableWidget {background:#ffffff;gridline-color:#e2e8f0;border:1px solid #cbd5e1;selection-background-color:#dbeafe;}
QHeaderView::section {background:#f1f5f9;color:#334155;padding:6px;border:0;}
QTabWidget::pane {background:white;border:1px solid #dbe4ed;border-radius:6px;}
QTabBar::tab {background:#f8fafc;color:#475569;padding:8px 9px;}
QTabBar::tab:selected {color:#006474;border-bottom:2px solid #007786;background:#edf9fa;}
QTabBar::tab:hover:!selected {background:#f1f5f9;}
QTabBar#navigation::tab {background:white;color:#526c7b;padding:10px 12px;border:0;font-size:14px;}
QTabBar#navigation::tab:hover {background:#eff8f9;color:#005c65;}
QTabBar#navigation::tab:selected {color:#006576;font-weight:bold;border-bottom:3px solid #007786;}
QPushButton#primary:pressed {background:#104e5e;}
QWidget#workspaceHeader QPushButton#primary {background:#006c7f;color:white;border:0;padding:8px 14px;}
QWidget#workspaceHeader QPushButton#primary:hover {background:#005868;}
QWidget#workspaceHeader QPushButton#primary:disabled {background:#dce7eb;color:#536877;}
QTableWidget {alternate-background-color:#f4f8fb;selection-color:#154566;}
QScrollArea {border:0;}
QSplitter::handle {background:#f1f5f9;}
QSlider::groove:horizontal {height:5px;background:#cbd5e1;border-radius:2px;}
QSlider::sub-page:horizontal {background:#138f97;border-radius:2px;}
QSlider::handle:horizontal {background:#087b86;width:14px;margin:-5px 0;border-radius:6px;}
QProgressBar {border:0;border-radius:2px;background:#e2e8f0;max-height:4px;}
QProgressBar::chunk {background:#2563eb;}
QScrollBar:vertical {background:#f8fafc;width:9px;margin:0;}
QScrollBar::handle:vertical {background:#cbd5e1;min-height:28px;border-radius:4px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:none;}
QToolTip {background:#ffffff;color:#1f2937;border:1px solid #94a3b8;}
"""

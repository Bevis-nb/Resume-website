"""Visual themes for the native desktop interface."""

APP_STYLESHEET = r"""
* {
    font-family: "Noto Sans SC", "Microsoft YaHei UI", "PingFang SC", "Segoe UI", sans-serif;
    font-size: 13px;
    color: #20283a;
}
QMainWindow, QWidget#appRoot {
    background: #f3f5fa;
}
QFrame#sidebar {
    background: #ffffff;
    border-right: 1px solid #e7eaf1;
}
QLabel#brandMark {
    background: #6158ed;
    border-radius: 12px;
    color: #ffffff;
    font-size: 16px;
    font-weight: 800;
}
QLabel#brandName {
    color: #20283a;
    font-size: 17px;
    font-weight: 750;
}
QLabel#brandSubtitle, QLabel#mutedText, QLabel#sidebarNote {
    color: #8790a2;
    font-size: 11px;
}
QLabel#offlineBadge {
    color: #1f8065;
    background: #e9f7f1;
    border: 1px solid #d6f0e5;
    border-radius: 10px;
    font-size: 11px;
    font-weight: 650;
    padding: 5px 9px;
}
QLabel#panelTitle {
    color: #20283a;
    font-size: 15px;
    font-weight: 700;
}
QLabel#panelSubtitle {
    color: #8790a2;
    font-size: 11px;
}
QLabel#fieldLabel {
    color: #5d6679;
    font-size: 12px;
    font-weight: 600;
}
QLabel#saveStatus {
    color: #718096;
    font-size: 11px;
}
QPushButton, QToolButton {
    background: #f3f5f9;
    color: #354056;
    border: 1px solid #e9ecf2;
    border-radius: 9px;
    padding: 8px 12px;
    font-weight: 600;
}
QToolButton {
    padding: 3px 7px;
}
QPushButton:hover, QToolButton:hover {
    background: #eaedf5;
    border-color: #d9deea;
}
QPushButton:pressed, QToolButton:pressed {
    background: #e2e6f0;
}
QPushButton:disabled, QToolButton:disabled {
    color: #a9b0bd;
    background: #f4f5f8;
    border-color: #eceef3;
}
QPushButton#primaryButton {
    background: #5b55e8;
    color: #ffffff;
    border: 1px solid #5b55e8;
    padding-left: 15px;
    padding-right: 15px;
}
QPushButton#primaryButton:hover {
    background: #4e48d9;
    border-color: #4e48d9;
}
QPushButton#sidebarAction {
    background: #f0efff;
    color: #554ee0;
    border: 1px solid #e5e3ff;
    padding: 10px 12px;
    text-align: left;
}
QPushButton#sidebarAction:hover {
    background: #e8e6ff;
}
QPushButton#plainButton {
    background: transparent;
    border-color: transparent;
    color: #677187;
}
QPushButton#plainButton:hover {
    background: #f1f3f8;
    color: #354056;
}
QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox {
    background: #fbfcfe;
    color: #20283a;
    border: 1px solid #e3e7ef;
    border-radius: 9px;
    padding: 8px 10px;
    selection-background-color: #7a73f4;
}
QLineEdit:hover, QPlainTextEdit:hover, QTextEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover {
    border-color: #d3d9e6;
}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    background: #ffffff;
    border: 1px solid #8c86f4;
}
QLineEdit#resumeTitle {
    background: #ffffff;
    border: 1px solid #e4e7ef;
    font-size: 14px;
    font-weight: 700;
    padding: 9px 12px;
}
QComboBox {
    background: #ffffff;
    color: #374151;
    border: 1px solid #e3e7ef;
    border-radius: 8px;
    padding: 7px 10px;
    min-width: 105px;
}
QComboBox:hover, QComboBox:focus {
    border-color: #aaa5f5;
}
QComboBox::drop-down {
    border: none;
    width: 22px;
}
QComboBox QAbstractItemView, QMenu {
    background: #ffffff;
    border: 1px solid #e3e7ef;
    selection-background-color: #efedff;
    selection-color: #5048d8;
    padding: 4px;
}
QListWidget {
    background: transparent;
    border: none;
    outline: none;
}
QListWidget::item {
    color: #566176;
    padding: 11px 12px;
    margin: 2px 4px;
    border: 1px solid transparent;
    border-radius: 9px;
}
QListWidget::item:hover {
    background: #f6f7fb;
}
QListWidget::item:selected {
    color: #5049d8;
    background: #f0efff;
    border-color: #e7e5ff;
    font-weight: 650;
}
QTabWidget::pane {
    border: none;
    background: transparent;
    top: -1px;
}
QTabBar::tab {
    color: #7c8496;
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    padding: 11px 10px 10px;
    margin-right: 3px;
    font-weight: 600;
}
QTabBar::tab:hover {
    color: #4d566b;
}
QTabBar::tab:selected {
    color: #544de1;
    border-bottom-color: #625bea;
}
QScrollArea {
    background: transparent;
    border: none;
}
QScrollBar:vertical {
    background: transparent;
    width: 9px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: #d5dae5;
    border-radius: 4px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover {
    background: #b8bfce;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: transparent;
    border: none;
    height: 0;
}
QFrame#card {
    background: #ffffff;
    border: 1px solid #e9ecf2;
    border-radius: 12px;
}
QFrame#editorSurface {
    background: #ffffff;
    border: 1px solid #e8ebf1;
    border-radius: 14px;
}
QTextBrowser#resumePreview {
    background: #e9edf4;
    border: 1px solid #e2e6ee;
    border-radius: 11px;
    padding: 8px;
    selection-background-color: #e4e1ff;
}
QSplitter::handle {
    background: transparent;
    width: 8px;
}
QDialog {
    background: #f8f9fc;
}
QDialogButtonBox QPushButton {
    min-width: 78px;
}
QMessageBox {
    background: #ffffff;
}
"""

_DARK_REPLACEMENTS = {
    "#f3f5fa": "#141923",
    "#ffffff": "#202633",
    "#20283a": "#e8edf5",
    "#e7eaf1": "#303746",
    "#8790a2": "#a1adbf",
    "#5d6679": "#b1bdcf",
    "#718096": "#a0acbd",
    "#f3f5f9": "#293140",
    "#354056": "#e0e6ef",
    "#e9ecf2": "#394252",
    "#eaedf5": "#343d4d",
    "#d9deea": "#4b5669",
    "#e2e6f0": "#40495a",
    "#a9b0bd": "#78849a",
    "#f4f5f8": "#262d39",
    "#eceef3": "#303746",
    "#f0efff": "#302d50",
    "#554ee0": "#b6b1ff",
    "#e5e3ff": "#48436f",
    "#e8e6ff": "#38345e",
    "#677187": "#a1adbf",
    "#f1f3f8": "#2b3341",
    "#fbfcfe": "#252d3a",
    "#e3e7ef": "#394354",
    "#d3d9e6": "#566277",
    "#8c86f4": "#9c96ff",
    "#e4e7ef": "#394354",
    "#374151": "#dce3ed",
    "#aaa5f5": "#847ef0",
    "#efedff": "#343052",
    "#5048d8": "#c0bcff",
    "#566176": "#bac4d3",
    "#f6f7fb": "#2a3240",
    "#5049d8": "#c1bdff",
    "#e7e5ff": "#4a456f",
    "#7c8496": "#9ba7bb",
    "#4d566b": "#d8deea",
    "#544de1": "#bebaff",
    "#625bea": "#7972f1",
    "#d5dae5": "#454f60",
    "#b8bfce": "#68758a",
    "#e9ecf2": "#394252",
    "#e8ebf1": "#303746",
    "#e9edf4": "#181e29",
    "#e2e6ee": "#343d4c",
    "#e4e1ff": "#433e67",
    "#f8f9fc": "#1a202b",
    "#e8edf5": "#e8edf5",
}


def stylesheet(dark_mode: bool = False) -> str:
    if not dark_mode:
        return APP_STYLESHEET
    result = APP_STYLESHEET
    for light, dark in _DARK_REPLACEMENTS.items():
        result = result.replace(light, dark)
    return result

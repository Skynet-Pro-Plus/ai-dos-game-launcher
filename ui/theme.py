"""Dark retro QSS theme for the AI DOS Game Launcher."""

APP_STYLE = """
QWidget {
    background-color: #0d0f12;
    color: #d8dde6;
    font-family: "Segoe UI", "Cascadia Mono", Consolas, monospace;
    font-size: 13px;
}
QMainWindow, QDialog {
    background-color: #0d0f12;
}
QLabel#TitleLabel {
    font-family: Consolas, "Cascadia Mono", monospace;
    font-size: 28px;
    font-weight: 700;
    color: #7CFC9A;
    letter-spacing: 1px;
}
QLabel#SubtitleLabel {
    color: #8a93a3;
    font-size: 13px;
}
QLabel#EmptyStateLabel {
    color: #6b7380;
    font-size: 14px;
    padding: 24px;
}
QLineEdit, QPlainTextEdit, QSpinBox, QComboBox {
    background-color: #161a20;
    border: 1px solid #2a3140;
    border-radius: 4px;
    padding: 8px 10px;
    selection-background-color: #2d6a4f;
    color: #e8edf5;
}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {
    border: 1px solid #7CFC9A;
}
QPushButton {
    background-color: #1c2330;
    border: 1px solid #334055;
    border-radius: 4px;
    padding: 8px 14px;
    color: #e8edf5;
}
QPushButton:hover {
    background-color: #243044;
    border-color: #7CFC9A;
}
QPushButton:pressed {
    background-color: #152018;
}
QPushButton#PlayButton {
    background-color: #1b4332;
    border: 1px solid #7CFC9A;
    color: #d8ffe6;
    font-size: 15px;
    font-weight: 700;
    padding: 10px 22px;
    min-width: 96px;
}
QPushButton#PlayButton:hover {
    background-color: #2d6a4f;
}
QPushButton#AccentButton {
    background-color: #1b4332;
    border: 1px solid #52b788;
    color: #d8ffe6;
    font-weight: 600;
}
QPushButton#DangerButton {
    border-color: #9b2226;
    color: #ffb3b3;
}
QListWidget, QTableWidget, QTreeWidget {
    background-color: #12161c;
    border: 1px solid #2a3140;
    border-radius: 4px;
    outline: none;
}
QListWidget::item, QTableWidget::item {
    padding: 2px;
    min-height: 56px;
}
QListWidget::item:selected, QTableWidget::item:selected {
    background-color: #1b4332;
    color: #eafff1;
}
QTabWidget::pane {
    border: 1px solid #2a3140;
    border-radius: 4px;
    top: -1px;
}
QTabBar::tab {
    background: #12161c;
    border: 1px solid #2a3140;
    padding: 8px 16px;
    margin-right: 2px;
    color: #9aa3b2;
}
QTabBar::tab:selected {
    background: #1b4332;
    color: #d8ffe6;
    border-bottom-color: #1b4332;
}
QProgressBar {
    border: 1px solid #2a3140;
    border-radius: 4px;
    background: #12161c;
    text-align: center;
    color: #d8dde6;
    height: 18px;
}
QProgressBar::chunk {
    background-color: #52b788;
}
QStatusBar {
    background: #0a0c0f;
    color: #8a93a3;
}
QGroupBox {
    border: 1px solid #2a3140;
    border-radius: 4px;
    margin-top: 12px;
    padding-top: 8px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
    color: #7CFC9A;
    font-family: Consolas, monospace;
}
QScrollBar:vertical {
    background: #0d0f12;
    width: 12px;
    margin: 0;
}
QScrollBar::handle:vertical {
    background: #2a3140;
    border-radius: 4px;
    min-height: 24px;
}
QMessageBox {
    background-color: #0d0f12;
}
"""


def apply_theme(app) -> None:
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLE)

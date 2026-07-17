#!/usr/bin/env python
"""AI DOS Game Launcher — entry point. Run: python launcher.py"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure project root is on sys.path when launched from any cwd
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from core.config import load_config
from ui.main_window import MainWindow
from ui.theme import apply_theme


def main() -> int:
    # High-DPI: Qt6 enables this by default; set policy explicitly for Windows 11.
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName("AI DOS Game Launcher")
    app.setOrganizationName("dosbox-launcher")
    apply_theme(app)

    # Ensure config.json exists with defaults
    load_config()

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

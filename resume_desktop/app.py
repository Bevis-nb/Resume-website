"""Application entry point."""

from __future__ import annotations

from pathlib import Path
import sys

from PySide6.QtGui import QFont, QFontDatabase, QIcon
from PySide6.QtWidgets import QApplication

from .style import APP_STYLESHEET
from .window import ResumeMainWindow


def _load_bundled_fonts() -> None:
    """Use the repository's bundled CJK font when running from source."""
    font_dir = Path(__file__).resolve().parent.parent / "public" / "fonts"
    for filename in ("NotoSansSC-Regular.otf", "NotoSansSC-Bold.otf"):
        font_path = font_dir / filename
        if font_path.exists():
            QFontDatabase.addApplicationFont(str(font_path))


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Magic Resume")
    app.setOrganizationName("Magic Resume")
    app.setApplicationVersion("1.0.0")
    app.setStyle("Fusion")
    icon_path = Path(__file__).resolve().parent.parent / "public" / "icon.png"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    _load_bundled_fonts()
    app.setFont(QFont("Noto Sans SC", 10))
    app.setStyleSheet(APP_STYLESHEET)

    window = ResumeMainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

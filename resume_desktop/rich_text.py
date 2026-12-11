"""A lightweight, offline rich-text editor using Qt's QTextDocument."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QTextCharFormat, QTextListFormat
from PySide6.QtWidgets import QHBoxLayout, QTextEdit, QToolButton, QVBoxLayout, QWidget

from .models import sanitize_rich_html


class RichTextEditor(QWidget):
    """Rich-text editing controls with no external resources or web engine."""

    def __init__(
        self,
        placeholder: str = "",
        minimum_height: int = 112,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.editor = QTextEdit()
        self.editor.setAcceptRichText(True)
        self.editor.setPlaceholderText(placeholder)
        self.editor.setMinimumHeight(minimum_height)
        self.editor.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(5)
        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(0, 0, 0, 0)
        toolbar.setSpacing(3)
        self._add_format_button(toolbar, "B", "粗体", self._toggle_bold, bold=True)
        self._add_format_button(toolbar, "I", "斜体", self._toggle_italic, italic=True)
        self._add_format_button(toolbar, "U", "下划线", self._toggle_underline, underline=True)
        toolbar.addSpacing(5)
        self._add_format_button(toolbar, "• 列表", "项目符号列表", self._bullet_list)
        self._add_format_button(toolbar, "1. 列表", "编号列表", self._numbered_list)
        toolbar.addStretch(1)
        root.addLayout(toolbar)
        root.addWidget(self.editor)

    def _add_format_button(
        self,
        layout: QHBoxLayout,
        text: str,
        tooltip: str,
        callback,
        bold: bool = False,
        italic: bool = False,
        underline: bool = False,
    ) -> None:
        button = QToolButton()
        button.setText(text)
        button.setToolTip(tooltip)
        button.setAutoRaise(True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setFixedHeight(26)
        if bold:
            button.setStyleSheet("font-weight: 800;")
        elif italic:
            button.setStyleSheet("font-style: italic;")
        elif underline:
            button.setStyleSheet("text-decoration: underline;")
        button.clicked.connect(callback)
        layout.addWidget(button)

    def _apply_format(self, formatting: QTextCharFormat) -> None:
        cursor = self.editor.textCursor()
        if cursor.hasSelection():
            cursor.mergeCharFormat(formatting)
            self.editor.setTextCursor(cursor)
        else:
            self.editor.mergeCurrentCharFormat(formatting)

    def _toggle_bold(self) -> None:
        formatting = QTextCharFormat()
        current_weight = self.editor.currentCharFormat().fontWeight()
        formatting.setFontWeight(
            QFont.Weight.Normal if current_weight >= QFont.Weight.DemiBold else QFont.Weight.Bold
        )
        self._apply_format(formatting)

    def _toggle_italic(self) -> None:
        formatting = QTextCharFormat()
        formatting.setFontItalic(not self.editor.currentCharFormat().fontItalic())
        self._apply_format(formatting)

    def _toggle_underline(self) -> None:
        formatting = QTextCharFormat()
        formatting.setFontUnderline(not self.editor.currentCharFormat().fontUnderline())
        self._apply_format(formatting)

    def _apply_list(self, style: QTextListFormat.Style) -> None:
        cursor = self.editor.textCursor()
        cursor.beginEditBlock()
        cursor.createList(style)
        cursor.endEditBlock()
        self.editor.setTextCursor(cursor)

    def _bullet_list(self) -> None:
        self._apply_list(QTextListFormat.Style.ListDisc)

    def _numbered_list(self) -> None:
        self._apply_list(QTextListFormat.Style.ListDecimal)

    def set_content(self, rich_html: str | None = None, plain_text: str | None = None) -> None:
        safe_html = sanitize_rich_html(rich_html)
        if safe_html:
            self.editor.setHtml(safe_html)
        else:
            self.editor.setPlainText(plain_text or "")

    def to_html(self) -> str:
        return sanitize_rich_html(self.editor.toHtml())

    def to_plain_text(self) -> str:
        return self.editor.toPlainText().strip()

    def setReadOnly(self, readonly: bool) -> None:
        self.editor.setReadOnly(readonly)

    @property
    def textChanged(self):
        return self.editor.textChanged

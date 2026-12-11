"""Small native dialogs used for editable resume records and contact fields."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .models import ICON_GLYPHS, ICON_OPTIONS
from .rich_text import RichTextEditor


RECORD_FIELDS: dict[str, list[tuple[str, str, str]]] = {
    "experience": [
        ("company", "公司", "例如：某某科技"),
        ("position", "职位", "例如：产品设计师"),
        ("date", "时间", "例如：2022.06 — 至今"),
        ("location", "地点", "例如：香港"),
        ("description", "工作内容", "用要点描述职责、成果和数据"),
    ],
    "projects": [
        ("name", "项目名称", "例如：客户管理平台"),
        ("role", "担任角色", "例如：项目负责人"),
        ("date", "时间", "例如：2023.01 — 2023.08"),
        ("link", "项目链接", "可选，仅作为文本保存在简历中"),
        ("link_label", "链接文字", "可选，例如：项目演示"),
        ("description", "项目描述", "用要点描述目标、方案和结果"),
    ],
    "education": [
        ("school", "学校", "例如：香港大学"),
        ("degree", "学历", "例如：硕士"),
        ("major", "专业", "例如：计算机科学"),
        ("gpa", "GPA / 排名", "可选，例如：3.8 / 4.0"),
        ("date", "时间", "例如：2018.09 — 2022.06"),
        ("description", "补充信息", "可填写课程、荣誉或其他内容"),
    ],
    "custom": [
        ("title", "标题", "例如：志愿经历"),
        ("subtitle", "副标题", "例如：社区服务组织"),
        ("date_range", "时间范围", "例如：2023.01 — 2024.01"),
        ("description", "详细描述", "填写要点，支持粗体、斜体和列表"),
    ],
}

RECORD_TITLES = {
    "experience": "工作经历",
    "projects": "项目经历",
    "education": "教育经历",
    "custom": "自定义内容",
}


class RecordEditorDialog(QDialog):
    """Edit one work, project, education, or custom-section record."""

    def __init__(
        self,
        kind: str,
        record: dict[str, Any] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        if kind not in RECORD_FIELDS:
            raise ValueError(f"不支持的简历记录类型：{kind}")
        self.kind = kind
        self.record = dict(record or {})
        title_prefix = "编辑" if record else "新增"
        self.setWindowTitle(f"{title_prefix}{RECORD_TITLES[kind]}")
        self.setMinimumWidth(475)
        self.setModal(True)
        self.fields: dict[str, QWidget] = {}
        self.rich_fields: dict[str, RichTextEditor] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 18)
        root.setSpacing(14)
        heading = QLabel(f"{title_prefix}{RECORD_TITLES[kind]}")
        heading.setObjectName("panelTitle")
        root.addWidget(heading)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(12)
        for key, label_text, placeholder in RECORD_FIELDS[kind]:
            label = QLabel(label_text)
            label.setObjectName("fieldLabel")
            if key == "description":
                editor = RichTextEditor(placeholder=placeholder, minimum_height=160)
                editor.set_content(
                    str(self.record.get("description_html") or ""),
                    str(self.record.get("description") or ""),
                )
                self.rich_fields[key] = editor
            else:
                editor = QLineEdit()
                editor.setPlaceholderText(placeholder)
                editor.setText(str(self.record.get(key, "") or ""))
            self.fields[key] = editor
            form.addRow(label, editor)
        root.addLayout(form)

        buttons = QDialogButtonBox()
        cancel_button = QPushButton("取消")
        save_button = QPushButton("保存")
        save_button.setObjectName("primaryButton")
        buttons.addButton(cancel_button, QDialogButtonBox.ButtonRole.RejectRole)
        buttons.addButton(save_button, QDialogButtonBox.ButtonRole.AcceptRole)
        cancel_button.clicked.connect(self.reject)
        save_button.clicked.connect(self.accept)
        root.addWidget(buttons)

    def values(self) -> dict[str, Any]:
        result: dict[str, Any] = {"id": str(self.record.get("id") or uuid4())}
        for key, editor in self.fields.items():
            if isinstance(editor, QLineEdit):
                result[key] = editor.text().strip()
        for key, editor in self.rich_fields.items():
            result[key] = editor.to_plain_text()
            result[f"{key}_html"] = editor.to_html()
        result["visible"] = bool(self.record.get("visible", True))
        return result


class CustomFieldDialog(QDialog):
    """Edit one profile contact field with its label and display options."""

    def __init__(self, field: dict[str, Any] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.field = dict(field or {})
        self.setWindowTitle("编辑自定义字段" if field else "新增自定义字段")
        self.setMinimumWidth(420)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 18)
        root.setSpacing(14)
        heading = QLabel(self.windowTitle())
        heading.setObjectName("panelTitle")
        root.addWidget(heading)

        form = QFormLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(12)
        self.label_edit = QLineEdit(str(self.field.get("label") or ""))
        self.label_edit.setPlaceholderText("例如：LinkedIn")
        self.value_edit = QLineEdit(str(self.field.get("value") or ""))
        self.value_edit.setPlaceholderText("输入文字或网址（只作为简历文本，不会访问）")
        self.icon_combo = QComboBox()
        for icon, label in ICON_OPTIONS:
            self.icon_combo.addItem(f"{icon}  {label}", icon)
        icon = str(self.field.get("icon") or "⌘")
        icon = ICON_GLYPHS.get(icon.casefold(), icon)
        icon_index = self.icon_combo.findData(icon)
        if icon_index < 0:
            self.icon_combo.addItem(f"{icon[:24]}  当前图标", icon[:24])
            icon_index = self.icon_combo.count() - 1
        self.icon_combo.setCurrentIndex(icon_index)
        self.visible_check = QCheckBox("在简历中显示")
        self.visible_check.setChecked(bool(self.field.get("visible", True)))
        self.label_check = QCheckBox("同时显示字段名称")
        self.label_check.setChecked(bool(self.field.get("display_label", self.field.get("displayLabel", False))))
        form.addRow("字段名称", self.label_edit)
        form.addRow("字段内容", self.value_edit)
        form.addRow("图标", self.icon_combo)
        form.addRow("显示选项", self.visible_check)
        form.addRow("", self.label_check)
        root.addLayout(form)

        buttons = QDialogButtonBox()
        cancel_button = QPushButton("取消")
        save_button = QPushButton("保存")
        save_button.setObjectName("primaryButton")
        buttons.addButton(cancel_button, QDialogButtonBox.ButtonRole.RejectRole)
        buttons.addButton(save_button, QDialogButtonBox.ButtonRole.AcceptRole)
        cancel_button.clicked.connect(self.reject)
        save_button.clicked.connect(self.accept)
        root.addWidget(buttons)

    def values(self) -> dict[str, Any]:
        return {
            "id": str(self.field.get("id") or uuid4()),
            "label": self.label_edit.text().strip(),
            "value": self.value_edit.text().strip(),
            "icon": str(self.icon_combo.currentData() or "⌘"),
            "visible": self.visible_check.isChecked(),
            "display_label": self.label_check.isChecked(),
        }

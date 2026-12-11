"""PySide6 desktop workbench with local-first parity for the web editor."""

from __future__ import annotations

import base64
from copy import deepcopy
import json
from pathlib import Path
import re
import sqlite3
from typing import Any, Callable
from uuid import uuid4

from PySide6.QtCore import QBuffer, QIODevice, QMarginsF, QSize, QSizeF, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QAction,
    QColor,
    QDesktopServices,
    QFontDatabase,
    QIcon,
    QImage,
    QKeySequence,
    QPageLayout,
    QPageSize,
    QPainter,
    QPixmap,
    QTextDocument,
)
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QDoubleSpinBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QMenu,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .backup import remove_resume_backup, write_resume_backup
from .dialogs import CustomFieldDialog, RecordEditorDialog
from .markdown import generate_resume_markdown, import_markdown_resume
from .models import (
    DEFAULT_BASIC_FIELDS,
    DEFAULT_GLOBAL_SETTINGS,
    ICON_GLYPHS,
    ICON_OPTIONS,
    extract_resume_payload,
    new_resume,
    normalize_resume,
    now_iso,
    safe_filename,
    safe_image_data_uri,
)
from .preview import FIELD_ICONS, render_resume_html
from .proofreading import check_resume, format_resume_text
from .rich_text import RichTextEditor
from .storage import ResumeRepository
from .style import stylesheet


BASIC_FIELDS = [
    ("name", "姓名", "例如：陈小明"),
    ("headline", "求职方向 / 职位", "例如：产品经理"),
    ("employment_status", "求职状态", "例如：在职 / 正在求职"),
    ("birth_date", "出生年月", "例如：1996.05"),
    ("email", "电子邮箱", "例如：name@example.com"),
    ("phone", "联系电话", "例如：+852 1234 5678"),
    ("location", "所在地区", "例如：香港"),
    ("website", "个人主页", "可选，仅作为文本保存，不会访问"),
]

TEMPLATES = [
    ("两栏布局", "modern", "左侧个人信息栏，适合内容较丰富的简历"),
    ("经典模板", "classic", "传统单栏，适合大多数求职场景"),
    ("模块标题背景色", "left-right", "用色块分隔模块标题"),
    ("时间线风格", "timeline", "突出经历的时间顺序"),
    ("极简模板", "minimalist", "清爽留白，减少视觉装饰"),
    ("优雅模板", "elegant", "居中标题与衬线字体"),
    ("创意模板", "creative", "醒目的彩色头图区块"),
    ("Editorial", "editorial", "高对比编辑风格与大标题"),
    ("瑞士美学", "swiss", "几何色块与强烈排版层次"),
]

STANDARD_MODULES = [
    ("summary", "个人简介", "📝"),
    ("skills", "专业技能", "⚡"),
    ("experience", "工作经历", "💼"),
    ("projects", "项目经历", "🚀"),
    ("education", "教育经历", "🎓"),
    ("selfEvaluation", "自我评价", "💬"),
    ("certificates", "证书与作品", "🏆"),
]

COLLECTIONS = {
    "experience": {"title": "工作经历", "title_key": "company", "subtitle_key": "position"},
    "projects": {"title": "项目经历", "title_key": "name", "subtitle_key": "role"},
    "education": {"title": "教育经历", "title_key": "school", "subtitle_key": "major"},
}

THEME_COLORS = [
    "#5B55E8", "#1E3A5F", "#0F766E", "#C2413B", "#7C3AED",
    "#155E75", "#334155", "#171717", "#CA5B35", "#2E8B57",
]

class ResumeMainWindow(QMainWindow):
    """Native editor: offline persistence, resume modules, templates and export."""

    def __init__(self, repository: ResumeRepository | None = None) -> None:
        super().__init__()
        self.repository = repository or ResumeRepository()
        self.backup_directory = str(self.repository.get_setting("backup_directory", "") or "")
        self._backup_error = ""
        self.resume: dict[str, Any] = {}
        self.current_resume_id: str | None = None
        self._loading = False
        self._dirty = False
        self._sidebar_updating = False
        self._undo_stack: list[dict[str, Any]] = []
        self._redo_stack: list[dict[str, Any]] = []
        self._line_editors: dict[str, QLineEdit] = {}
        self._field_visibility: dict[str, QCheckBox] = {}
        self._basic_icon_controls: dict[str, QComboBox] = {}
        self._record_lists: dict[str, QListWidget] = {}
        self._record_buttons: dict[str, dict[str, QPushButton]] = {}
        self._setting_controls: dict[str, QWidget] = {}
        self._photo_config_controls: dict[str, QWidget] = {}
        self._updating_photo_controls = False
        self._active_custom_section = ""

        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.setInterval(500)
        self.save_timer.timeout.connect(self._save_now)
        self.history_timer = QTimer(self)
        self.history_timer.setSingleShot(True)
        self.history_timer.setInterval(850)

        self.setWindowTitle("Magic Resume · 本地简历工作台")
        self.setMinimumSize(1160, 760)
        self.resize(1510, 920)
        self._build_ui()
        self._bind_shortcuts()

        resumes = self.repository.list_resumes()
        if not resumes:
            created = self.repository.create()
            resume_id = created["id"]
        else:
            resume_id = resumes[0]["id"]
        self._load_resume(resume_id)
        if self.backup_directory:
            self._sync_all_backups()

    # ------------------------------------------------------------------ layout
    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("appRoot")
        self.setCentralWidget(root)
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        root_layout.addWidget(self._build_sidebar())

        workspace = QWidget()
        workspace_layout = QVBoxLayout(workspace)
        workspace_layout.setContentsMargins(18, 14, 18, 16)
        workspace_layout.setSpacing(13)
        workspace_layout.addWidget(self._build_toolbar())

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(8)
        splitter.addWidget(self._build_editor_panel())
        splitter.addWidget(self._build_preview_panel())
        splitter.setStretchFactor(0, 5)
        splitter.setStretchFactor(1, 6)
        splitter.setSizes([545, 625])
        workspace_layout.addWidget(splitter, 1)
        root_layout.addWidget(workspace, 1)

    def _build_sidebar(self) -> QWidget:
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(252)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 22, 14, 16)
        layout.setSpacing(13)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        mark = QLabel("MR")
        mark.setObjectName("brandMark")
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark.setFixedSize(42, 42)
        brand_copy = QVBoxLayout()
        brand_copy.setSpacing(2)
        brand = QLabel("Magic Resume")
        brand.setObjectName("brandName")
        subtitle = QLabel("本地简历工作台")
        subtitle.setObjectName("brandSubtitle")
        brand_copy.addWidget(brand)
        brand_copy.addWidget(subtitle)
        brand_row.addWidget(mark)
        brand_row.addLayout(brand_copy, 1)
        layout.addLayout(brand_row)

        offline = QLabel("●  完全离线 · 数据仅在本机")
        offline.setObjectName("offlineBadge")
        offline.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(offline)

        self.new_resume_button = QPushButton("＋  新建简历")
        self.new_resume_button.setObjectName("sidebarAction")
        self.new_resume_button.clicked.connect(self._create_resume)
        layout.addWidget(self.new_resume_button)

        section_row = QHBoxLayout()
        section_label = QLabel("我的简历")
        section_label.setObjectName("panelTitle")
        self.resume_count_label = QLabel("0 份")
        self.resume_count_label.setObjectName("mutedText")
        section_row.addWidget(section_label)
        section_row.addStretch(1)
        section_row.addWidget(self.resume_count_label)
        layout.addLayout(section_row)

        self.resume_list = QListWidget()
        self.resume_list.setSpacing(1)
        self.resume_list.currentItemChanged.connect(self._on_resume_selected)
        layout.addWidget(self.resume_list, 1)

        action_row = QHBoxLayout()
        action_row.setSpacing(6)
        self.duplicate_button = QPushButton("复制")
        self.duplicate_button.setObjectName("plainButton")
        self.duplicate_button.clicked.connect(self._duplicate_resume)
        self.delete_button = QPushButton("删除")
        self.delete_button.setObjectName("plainButton")
        self.delete_button.clicked.connect(self._delete_resume)
        action_row.addWidget(self.duplicate_button)
        action_row.addWidget(self.delete_button)
        layout.addLayout(action_row)

        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setStyleSheet("color: #edf0f5; background: #edf0f5; max-height: 1px;")
        layout.addWidget(separator)

        open_folder = QPushButton("⌂  打开本地数据文件夹")
        open_folder.setObjectName("plainButton")
        open_folder.setToolTip(str(self.repository.database_path.parent))
        open_folder.clicked.connect(self._open_data_folder)
        layout.addWidget(open_folder)

        self.backup_status_label = QLabel("")
        self.backup_status_label.setObjectName("sidebarNote")
        self.backup_status_label.setWordWrap(True)
        layout.addWidget(self.backup_status_label)
        backup_row = QHBoxLayout()
        self.backup_button = QPushButton("设置本地备份文件夹…")
        self.backup_button.setObjectName("plainButton")
        self.backup_button.clicked.connect(self._configure_local_backup)
        self.backup_disable_button = QPushButton("关闭")
        self.backup_disable_button.setObjectName("plainButton")
        self.backup_disable_button.setToolTip("停止自动写入备份文件夹；已写入的 JSON 文件会保留")
        self.backup_disable_button.clicked.connect(self._disable_local_backup)
        backup_row.addWidget(self.backup_button, 1)
        backup_row.addWidget(self.backup_disable_button)
        layout.addLayout(backup_row)
        self._refresh_backup_status()

        note = QLabel("自动保存 · A4 / 长页导出\n支持 JSON、Markdown 和 PDF 导入")
        note.setObjectName("sidebarNote")
        note.setWordWrap(True)
        layout.addWidget(note)
        return sidebar

    def _build_toolbar(self) -> QWidget:
        toolbar = QWidget()
        layout = QHBoxLayout(toolbar)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.title_edit = QLineEdit()
        self.title_edit.setObjectName("resumeTitle")
        self.title_edit.setPlaceholderText("简历名称")
        self.title_edit.setMinimumWidth(160)
        self.title_edit.setMaximumWidth(235)
        self.title_edit.textChanged.connect(self._on_title_changed)
        layout.addWidget(self.title_edit)

        self.save_status = QLabel("已保存在本机")
        self.save_status.setObjectName("saveStatus")
        self.save_status.setMinimumWidth(112)
        layout.addWidget(self.save_status)

        self.undo_button = QPushButton("↶")
        self.undo_button.setObjectName("plainButton")
        self.undo_button.setToolTip("撤销（Ctrl+Z）")
        self.undo_button.setFixedWidth(34)
        self.undo_button.clicked.connect(self._undo)
        layout.addWidget(self.undo_button)
        self.redo_button = QPushButton("↷")
        self.redo_button.setObjectName("plainButton")
        self.redo_button.setToolTip("重做（Ctrl+Shift+Z）")
        self.redo_button.setFixedWidth(34)
        self.redo_button.clicked.connect(self._redo)
        layout.addWidget(self.redo_button)
        layout.addStretch(1)

        self.template_combo = QComboBox()
        self.template_combo.setToolTip("切换简历模板")
        for label, template_id, description in TEMPLATES:
            self.template_combo.addItem(label, template_id)
            self.template_combo.setItemData(self.template_combo.count() - 1, description, Qt.ItemDataRole.ToolTipRole)
        self.template_combo.setMinimumWidth(112)
        self.template_combo.currentIndexChanged.connect(self._on_template_changed)
        layout.addWidget(self.template_combo)

        self.proofread_button = QPushButton("本地校对")
        self.proofread_button.setToolTip("离线检查常见错别字、重复标点和重复单词")
        self.proofread_button.clicked.connect(self._open_proofreader)
        layout.addWidget(self.proofread_button)
        self.format_text_button = QPushButton("整理文字")
        self.format_text_button.setToolTip("仅整理连续空格和首尾空白，不改写内容")
        self.format_text_button.clicked.connect(self._format_resume_text)
        layout.addWidget(self.format_text_button)

        self.import_button = QPushButton("导入")
        self.import_button.clicked.connect(self._import_file)
        layout.addWidget(self.import_button)
        self.export_json_button = QPushButton("JSON")
        self.export_json_button.setToolTip("导出完整简历 JSON 备份")
        self.export_json_button.clicked.connect(self._export_json)
        layout.addWidget(self.export_json_button)
        self.export_pdf_button = QPushButton("导出 PDF")
        self.export_pdf_button.setObjectName("primaryButton")
        self.export_pdf_button.clicked.connect(self._export_pdf)
        layout.addWidget(self.export_pdf_button)

        self.more_export_button = QPushButton("更多 ▾")
        export_menu = QMenu(self)
        export_menu.addAction("导出长页 PDF", self._export_long_pdf)
        export_menu.addAction("导出长页 PNG", self._export_long_image)
        export_menu.addAction("导出 Markdown", self._export_markdown)
        export_menu.addSeparator()
        export_menu.addAction("打印…", self._print_resume)
        self.more_export_button.setMenu(export_menu)
        layout.addWidget(self.more_export_button)
        return toolbar

    def _build_editor_panel(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("editorSurface")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(17, 15, 17, 13)
        layout.setSpacing(7)

        heading_row = QHBoxLayout()
        copy = QVBoxLayout()
        copy.setSpacing(2)
        title = QLabel("编辑内容")
        title.setObjectName("panelTitle")
        hint = QLabel("本地编辑 · 自动保存 · 支持撤销重做")
        hint.setObjectName("panelSubtitle")
        copy.addWidget(title)
        copy.addWidget(hint)
        heading_row.addLayout(copy)
        heading_row.addStretch(1)
        layout.addLayout(heading_row)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.addTab(self._build_profile_tab(), "个人")
        self.tabs.addTab(self._build_collection_tab("experience"), "工作")
        self.tabs.addTab(self._build_collection_tab("projects"), "项目")
        self.tabs.addTab(self._build_collection_tab("education"), "教育")
        self.tabs.addTab(self._build_other_tab(), "其它")
        self.tabs.addTab(self._build_settings_tab(), "布局与样式")
        layout.addWidget(self.tabs, 1)
        return panel

    def _card(self, title: str, hint: str = "") -> tuple[QFrame, QVBoxLayout]:
        frame = QFrame()
        frame.setObjectName("card")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(14, 13, 14, 14)
        layout.setSpacing(9)
        label = QLabel(title)
        label.setObjectName("panelTitle")
        layout.addWidget(label)
        if hint:
            note = QLabel(hint)
            note.setObjectName("panelSubtitle")
            note.setWordWrap(True)
            layout.addWidget(note)
        return frame, layout

    def _scroll_page(self, builder: Callable[[QVBoxLayout], None]) -> QWidget:
        page = QWidget()
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 7, 2, 4)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(2, 2, 7, 7)
        content_layout.setSpacing(11)
        builder(content_layout)
        content_layout.addStretch(1)
        scroll.setWidget(content)
        page_layout.addWidget(scroll)
        return page

    def _build_profile_tab(self) -> QWidget:
        def build(content_layout: QVBoxLayout) -> None:
            profile_card, profile_layout = self._card(
                "个人资料",
                "字段可单独隐藏；主页、邮箱等均只作为文本显示，不会在后台访问。",
            )
            form = QFormLayout()
            form.setHorizontalSpacing(10)
            form.setVerticalSpacing(9)
            form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
            for key, label_text, placeholder in BASIC_FIELDS:
                label = QLabel(label_text)
                label.setObjectName("fieldLabel")
                row = QHBoxLayout()
                row.setContentsMargins(0, 0, 0, 0)
                row.setSpacing(5)
                editor = QLineEdit()
                editor.setPlaceholderText(placeholder)
                editor.textChanged.connect(lambda value, field=key: self._set_basic_field(field, value))
                self._line_editors[key] = editor
                row.addWidget(editor, 1)
                if key not in {"name", "headline"}:
                    icon_combo = QComboBox()
                    icon_combo.setMaximumWidth(82)
                    for icon, icon_label in ICON_OPTIONS:
                        icon_combo.addItem(icon, icon)
                        icon_combo.setItemData(icon_combo.count() - 1, icon_label, Qt.ItemDataRole.ToolTipRole)
                    icon_combo.currentIndexChanged.connect(
                        lambda _index, field=key, combo=icon_combo: self._set_basic_icon(field, str(combo.currentData() or ""))
                    )
                    self._basic_icon_controls[key] = icon_combo
                    row.addWidget(icon_combo)
                show_checkbox = QCheckBox("显示")
                show_checkbox.setMaximumWidth(62)
                show_checkbox.toggled.connect(lambda checked, field=key: self._set_field_visibility(field, checked))
                self._field_visibility[key] = show_checkbox
                row.addWidget(show_checkbox)
                form.addRow(label, row)
            self.basic_layout_combo = QComboBox()
            for label, value in (("靠左", "left"), ("居中", "center"), ("靠右", "right")):
                self.basic_layout_combo.addItem(label, value)
            self.basic_layout_combo.currentIndexChanged.connect(self._on_basic_layout_changed)
            form.addRow(QLabel("资料布局"), self.basic_layout_combo)
            profile_layout.addLayout(form)
            content_layout.addWidget(profile_card)

            photo_card, photo_layout = self._card(
                "头像",
                "选择本机图片并调整显示尺寸；图片会以内嵌数据保存在本机，不使用图片链接。",
            )
            photo_row = QHBoxLayout()
            self.photo_preview = QLabel("暂无头像")
            self.photo_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.photo_preview.setFixedSize(102, 126)
            self.photo_preview.setStyleSheet("border: 1px dashed #bdc5d3; border-radius: 8px; color: #8a94a4;")
            photo_row.addWidget(self.photo_preview)
            photo_controls = QVBoxLayout()
            photo_buttons = QHBoxLayout()
            self.photo_upload_button = QPushButton("选择照片…")
            self.photo_upload_button.clicked.connect(self._upload_photo)
            self.photo_remove_button = QPushButton("移除")
            self.photo_remove_button.clicked.connect(self._remove_photo)
            photo_buttons.addWidget(self.photo_upload_button)
            photo_buttons.addWidget(self.photo_remove_button)
            photo_controls.addLayout(photo_buttons)
            config_row = QHBoxLayout()
            self.photo_width_spin = QSpinBox()
            self.photo_width_spin.setRange(24, 240)
            self.photo_width_spin.setSuffix(" px 宽")
            self.photo_height_spin = QSpinBox()
            self.photo_height_spin.setRange(24, 240)
            self.photo_height_spin.setSuffix(" px 高")
            self.photo_ratio_combo = QComboBox()
            for label, value in (("1:1", "1:1"), ("4:3", "4:3"), ("3:4", "3:4"), ("16:9", "16:9"), ("自定义", "custom")):
                self.photo_ratio_combo.addItem(label, value)
            config_row.addWidget(self.photo_width_spin)
            config_row.addWidget(self.photo_height_spin)
            config_row.addWidget(self.photo_ratio_combo)
            photo_controls.addLayout(config_row)
            style_row = QHBoxLayout()
            self.photo_radius_combo = QComboBox()
            for label, value in (("直角", "none"), ("圆角", "medium"), ("圆形", "full"), ("自定义圆角", "custom")):
                self.photo_radius_combo.addItem(label, value)
            self.photo_radius_spin = QSpinBox()
            self.photo_radius_spin.setRange(0, 120)
            self.photo_radius_spin.setSuffix(" px")
            self.photo_visible_check = QCheckBox("在简历中显示")
            style_row.addWidget(QLabel("形状"))
            style_row.addWidget(self.photo_radius_combo)
            style_row.addWidget(self.photo_radius_spin)
            style_row.addWidget(self.photo_visible_check)
            photo_controls.addLayout(style_row)
            photo_row.addLayout(photo_controls, 1)
            photo_layout.addLayout(photo_row)
            content_layout.addWidget(photo_card)
            self.photo_width_spin.valueChanged.connect(self._on_photo_size_changed)
            self.photo_height_spin.valueChanged.connect(self._on_photo_size_changed)
            self.photo_ratio_combo.currentIndexChanged.connect(self._on_photo_ratio_changed)
            self.photo_radius_combo.currentIndexChanged.connect(self._on_photo_config_changed)
            self.photo_radius_spin.valueChanged.connect(self._on_photo_config_changed)
            self.photo_visible_check.toggled.connect(self._on_photo_config_changed)
            self._photo_config_controls = {
                "width": self.photo_width_spin,
                "height": self.photo_height_spin,
                "aspect_ratio": self.photo_ratio_combo,
                "border_radius": self.photo_radius_combo,
                "custom_border_radius": self.photo_radius_spin,
                "visible": self.photo_visible_check,
            }

            fields_card, fields_layout = self._card(
                "自定义联系方式",
                "添加个人主页、LinkedIn、作品集等联系信息，可设置图标、名称和显示状态。",
            )
            self.custom_field_list = QListWidget()
            self.custom_field_list.setMinimumHeight(125)
            fields_layout.addWidget(self.custom_field_list)
            field_actions = QHBoxLayout()
            add_field = QPushButton("＋ 添加字段")
            add_field.clicked.connect(self._add_custom_field)
            edit_field = QPushButton("编辑")
            edit_field.clicked.connect(self._edit_custom_field)
            delete_field = QPushButton("删除")
            delete_field.clicked.connect(self._delete_custom_field)
            move_field_up = QPushButton("上移")
            move_field_up.clicked.connect(lambda: self._move_custom_field(-1))
            move_field_down = QPushButton("下移")
            move_field_down.clicked.connect(lambda: self._move_custom_field(1))
            for button in (add_field, edit_field, delete_field, move_field_up, move_field_down):
                field_actions.addWidget(button)
            fields_layout.addLayout(field_actions)
            self.custom_field_list.itemDoubleClicked.connect(lambda _item: self._edit_custom_field())
            content_layout.addWidget(fields_card)

        return self._scroll_page(build)

    def _build_collection_tab(self, kind: str) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 7, 2, 4)
        frame, card_layout = self._card(
            COLLECTIONS[kind]["title"],
            {
                "experience": "记录职位、时间和可量化的工作成果；可隐藏单项、调整顺序并使用富文本要点。",
                "projects": "突出你的角色、方案和项目结果；项目链接只会作为文字放在简历中。",
                "education": "填写学校、学历、专业、GPA 或排名和学习时间。",
            }[kind],
        )
        add_button = QPushButton("＋ 添加" + COLLECTIONS[kind]["title"])
        add_button.setObjectName("primaryButton")
        add_button.clicked.connect(lambda _checked=False, record_kind=kind: self._add_record(record_kind))
        card_layout.addWidget(add_button, 0, Qt.AlignmentFlag.AlignLeft)

        record_list = QListWidget()
        record_list.setMinimumHeight(330)
        record_list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        record_list.itemDoubleClicked.connect(lambda _item, record_kind=kind: self._edit_record(record_kind))
        self._record_lists[kind] = record_list
        card_layout.addWidget(record_list, 1)

        actions = QHBoxLayout()
        actions.addStretch(1)
        buttons = {
            "edit": QPushButton("编辑"),
            "visibility": QPushButton("隐藏 / 显示"),
            "up": QPushButton("上移"),
            "down": QPushButton("下移"),
            "delete": QPushButton("删除"),
        }
        buttons["edit"].clicked.connect(lambda _checked=False, record_kind=kind: self._edit_record(record_kind))
        buttons["visibility"].clicked.connect(lambda _checked=False, record_kind=kind: self._toggle_record_visibility(record_kind))
        buttons["up"].clicked.connect(lambda _checked=False, record_kind=kind: self._move_record(record_kind, -1))
        buttons["down"].clicked.connect(lambda _checked=False, record_kind=kind: self._move_record(record_kind, 1))
        buttons["delete"].clicked.connect(lambda _checked=False, record_kind=kind: self._delete_record(record_kind))
        for button in buttons.values():
            actions.addWidget(button)
        card_layout.addLayout(actions)
        self._record_buttons[kind] = buttons
        record_list.currentItemChanged.connect(
            lambda current, _previous, record_kind=kind: self._update_record_buttons(record_kind, current)
        )
        layout.addWidget(frame, 1)
        return page

    def _build_other_tab(self) -> QWidget:
        def build(content_layout: QVBoxLayout) -> None:
            summary_card, summary_layout = self._card("个人简介", "概括你的职业方向、经验亮点和核心价值；支持粗体、斜体和列表。")
            self.summary_editor = RichTextEditor("用几句话介绍你的背景与优势……", 145)
            self.summary_editor.textChanged.connect(lambda: self._on_rich_content_changed("summary"))
            summary_layout.addWidget(self.summary_editor)
            content_layout.addWidget(summary_card)

            skills_card, skills_layout = self._card("专业技能", "支持粗体、斜体、下划线、项目符号和编号列表。")
            self.skills_editor = RichTextEditor("例如：产品规划、用户研究、数据分析", 140)
            self.skills_editor.textChanged.connect(lambda: self._on_rich_content_changed("skills"))
            skills_layout.addWidget(self.skills_editor)
            content_layout.addWidget(skills_card)

            self_eval_card, self_eval_layout = self._card("自我评价", "可用要点概括个人优势。文本仅在本机编辑和保存。")
            self.self_eval_editor = RichTextEditor("描述你的优势、经验与职业方向……", 150)
            self.self_eval_editor.textChanged.connect(lambda: self._on_rich_content_changed("self_evaluation"))
            self_eval_layout.addWidget(self.self_eval_editor)
            content_layout.addWidget(self_eval_card)

            certificate_card, certificate_layout = self._card(
                "证书与作品图片",
                "可从本机选择多张图片，支持排序和宽度调整；不支持图片网址，避免任何远程加载。",
            )
            self.certificate_list = QListWidget()
            self.certificate_list.setMinimumHeight(135)
            self.certificate_list.currentItemChanged.connect(self._on_certificate_selected)
            certificate_layout.addWidget(self.certificate_list)
            cert_controls = QHBoxLayout()
            add_certs = QPushButton("＋ 添加图片")
            add_certs.clicked.connect(self._add_certificates)
            paste_cert = QPushButton("粘贴图片")
            paste_cert.clicked.connect(self._paste_certificate)
            remove_cert = QPushButton("删除")
            remove_cert.clicked.connect(self._delete_certificate)
            cert_up = QPushButton("上移")
            cert_up.clicked.connect(lambda: self._move_certificate(-1))
            cert_down = QPushButton("下移")
            cert_down.clicked.connect(lambda: self._move_certificate(1))
            self.certificate_width_spin = QSpinBox()
            self.certificate_width_spin.setRange(10, 100)
            self.certificate_width_spin.setSuffix("% 宽")
            self.certificate_width_spin.valueChanged.connect(self._set_certificate_width)
            for widget in (add_certs, paste_cert, remove_cert, cert_up, cert_down, self.certificate_width_spin):
                cert_controls.addWidget(widget)
            certificate_layout.addLayout(cert_controls)
            content_layout.addWidget(certificate_card)

            custom_card, custom_layout = self._card(
                "自定义模块内容",
                "先在“布局与样式”添加自定义模块，再在这里管理条目。",
            )
            custom_controls = QHBoxLayout()
            self.custom_section_combo = QComboBox()
            self.custom_section_combo.currentIndexChanged.connect(self._on_custom_section_changed)
            custom_controls.addWidget(self.custom_section_combo, 1)
            custom_layout.addLayout(custom_controls)
            self.custom_item_list = QListWidget()
            self.custom_item_list.setMinimumHeight(170)
            self.custom_item_list.itemDoubleClicked.connect(lambda _item: self._edit_custom_item())
            custom_layout.addWidget(self.custom_item_list)
            item_actions = QHBoxLayout()
            self.custom_item_buttons = {
                "add": QPushButton("＋ 添加条目"),
                "edit": QPushButton("编辑"),
                "visibility": QPushButton("隐藏 / 显示"),
                "up": QPushButton("上移"),
                "down": QPushButton("下移"),
                "delete": QPushButton("删除"),
            }
            self.custom_item_buttons["add"].clicked.connect(self._add_custom_item)
            self.custom_item_buttons["edit"].clicked.connect(self._edit_custom_item)
            self.custom_item_buttons["visibility"].clicked.connect(self._toggle_custom_item_visibility)
            self.custom_item_buttons["up"].clicked.connect(lambda: self._move_custom_item(-1))
            self.custom_item_buttons["down"].clicked.connect(lambda: self._move_custom_item(1))
            self.custom_item_buttons["delete"].clicked.connect(self._delete_custom_item)
            self.custom_item_list.currentItemChanged.connect(self._update_custom_item_buttons)
            for button in self.custom_item_buttons.values():
                item_actions.addWidget(button)
            custom_layout.addLayout(item_actions)
            content_layout.addWidget(custom_card)

        return self._scroll_page(build)

    def _build_settings_tab(self) -> QWidget:
        def build(content_layout: QVBoxLayout) -> None:
            template_card, template_layout = self._card("模板与主题色", "九种本地模板；更换主题色会同步更新简历重点色。")
            template_hint = QLabel("当前模板：")
            template_hint.setObjectName("fieldLabel")
            template_row = QHBoxLayout()
            template_row.addWidget(template_hint)
            self.template_description = QLabel("")
            self.template_description.setObjectName("panelSubtitle")
            self.template_description.setWordWrap(True)
            template_row.addWidget(self.template_description, 1)
            template_layout.addLayout(template_row)
            color_row = QHBoxLayout()
            color_row.addWidget(QLabel("主题色"))
            for color in THEME_COLORS:
                color_button = QPushButton()
                color_button.setFixedSize(28, 28)
                color_button.setToolTip(color)
                color_button.setStyleSheet(f"background:{color}; border:2px solid #dce0e8; border-radius:14px; padding:0;")
                color_button.clicked.connect(lambda _checked=False, value=color: self._set_theme_color(value))
                color_row.addWidget(color_button)
            self.custom_color_button = QPushButton("自定义…")
            self.custom_color_button.clicked.connect(self._choose_theme_color)
            color_row.addWidget(self.custom_color_button)
            color_row.addStretch(1)
            template_layout.addLayout(color_row)
            content_layout.addWidget(template_card)

            typography_card, typography_layout = self._card("字体与排版", "控制字号、行高和模块间距，预览与导出 PDF 使用相同设置。")
            typography_form = QFormLayout()
            typography_form.setHorizontalSpacing(12)
            typography_form.setVerticalSpacing(9)
            self.font_combo = QComboBox()
            families = sorted(set(QFontDatabase.families()), key=str.casefold)
            common_fonts = ["Noto Sans SC", "Microsoft YaHei", "PingFang SC", "Arial", "Georgia", "SimSun", "KaiTi"]
            ordered_fonts = list(dict.fromkeys(common_fonts + families))
            for family in ordered_fonts:
                self.font_combo.addItem(family, family)
            self.font_combo.currentIndexChanged.connect(
                lambda _index: self._set_global_setting("font_family", str(self.font_combo.currentData() or self.font_combo.currentText()))
            )
            typography_form.addRow("字体", self.font_combo)
            for key, label, minimum, maximum, value, decimals in (
                ("base_font_size", "正文大小", 8, 24, 10, 0),
                ("header_size", "姓名字号", 12, 42, 24, 0),
                ("subheader_size", "模块标题字号", 9, 28, 12, 0),
                ("line_height", "行高", 1.0, 2.0, 1.45, 1),
                ("page_padding", "页面留白", 0, 100, 32, 0),
                ("section_spacing", "模块间距", 0, 100, 14, 0),
                ("paragraph_spacing", "段落间距", 0, 50, 8, 0),
            ):
                spin = QDoubleSpinBox() if decimals else QSpinBox()
                spin.setRange(minimum, maximum)
                if isinstance(spin, QDoubleSpinBox):
                    spin.setDecimals(decimals)
                    spin.setSingleStep(0.1)
                else:
                    spin.setSingleStep(1)
                spin.setSuffix(" px" if key not in {"line_height"} else " ×")
                spin.valueChanged.connect(lambda value, setting=key: self._set_global_setting(setting, value))
                self._setting_controls[key] = spin
                typography_form.addRow(label, spin)
            typography_layout.addLayout(typography_form)
            content_layout.addWidget(typography_card)

            display_card, display_layout = self._card("显示选项", "打印与预览的行为设置保存在当前简历中。")
            self.display_checks: dict[str, QCheckBox] = {}
            display_options = [
                ("use_icon_mode", "使用图标显示联系方式"),
                ("center_subtitle", "副标题与标题同行显示"),
                ("flexible_header_layout", "允许头像与资料灵活排布"),
                ("auto_one_page", "导出 A4 时尽量自动压缩为一页"),
                ("page_break_lines_visible", "显示分页参考线（导出时不打印）"),
                ("dark_mode", "深色工作台（简历纸张仍保持白底）"),
            ]
            for key, label in display_options:
                checkbox = QCheckBox(label)
                checkbox.toggled.connect(lambda checked, setting=key: self._set_global_setting(setting, checked))
                self.display_checks[key] = checkbox
                display_layout.addWidget(checkbox)
            content_layout.addWidget(display_card)

            field_card, field_layout = self._card("个人资料字段顺序", "拖动上移/下移调整简历中联系方式的排列顺序；取消勾选可隐藏。")
            self.field_order_list = QListWidget()
            self.field_order_list.setMinimumHeight(180)
            self.field_order_list.itemChanged.connect(self._on_field_order_item_changed)
            field_layout.addWidget(self.field_order_list)
            field_move_row = QHBoxLayout()
            self.field_up_button = QPushButton("上移字段")
            self.field_down_button = QPushButton("下移字段")
            self.field_up_button.clicked.connect(lambda: self._move_field_order(-1))
            self.field_down_button.clicked.connect(lambda: self._move_field_order(1))
            field_move_row.addWidget(self.field_up_button)
            field_move_row.addWidget(self.field_down_button)
            field_move_row.addStretch(1)
            field_layout.addLayout(field_move_row)
            content_layout.addWidget(field_card)

            sections_card, sections_layout = self._card("简历模块", "控制模块显示、标题和顺序；自定义模块可以包含任意多条内容。")
            self.section_list = QListWidget()
            self.section_list.setMinimumHeight(210)
            self.section_list.itemChanged.connect(self._on_section_item_changed)
            self.section_list.currentItemChanged.connect(self._on_section_selected)
            sections_layout.addWidget(self.section_list)
            section_buttons = QHBoxLayout()
            self.section_up_button = QPushButton("上移")
            self.section_down_button = QPushButton("下移")
            self.section_delete_button = QPushButton("删除模块")
            self.section_up_button.clicked.connect(lambda: self._move_section(-1))
            self.section_down_button.clicked.connect(lambda: self._move_section(1))
            self.section_delete_button.clicked.connect(self._delete_section)
            section_buttons.addWidget(self.section_up_button)
            section_buttons.addWidget(self.section_down_button)
            section_buttons.addWidget(self.section_delete_button)
            sections_layout.addLayout(section_buttons)
            rename_row = QHBoxLayout()
            self.section_title_edit = QLineEdit()
            self.section_title_edit.setPlaceholderText("选中模块后修改显示名称")
            self.section_title_edit.textEdited.connect(self._rename_selected_section)
            rename_row.addWidget(QLabel("模块标题"))
            rename_row.addWidget(self.section_title_edit, 1)
            sections_layout.addLayout(rename_row)
            add_row = QHBoxLayout()
            self.add_module_combo = QComboBox()
            self.add_module_button = QPushButton("添加标准模块")
            self.add_module_button.clicked.connect(self._add_standard_section)
            self.add_custom_section_button = QPushButton("＋ 自定义模块")
            self.add_custom_section_button.clicked.connect(self._add_custom_section)
            add_row.addWidget(self.add_module_combo, 1)
            add_row.addWidget(self.add_module_button)
            add_row.addWidget(self.add_custom_section_button)
            sections_layout.addLayout(add_row)
            content_layout.addWidget(sections_card)

        return self._scroll_page(build)

    def _build_preview_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(7, 1, 0, 0)
        layout.setSpacing(9)
        header = QHBoxLayout()
        copy = QVBoxLayout()
        copy.setSpacing(2)
        title = QLabel("实时预览")
        title.setObjectName("panelTitle")
        hint = QLabel("本机生成 · A4 页面 · 点击编辑后自动更新")
        hint.setObjectName("panelSubtitle")
        copy.addWidget(title)
        copy.addWidget(hint)
        header.addLayout(copy)
        header.addStretch(1)
        self.zoom_label = QLabel("100%")
        self.zoom_label.setObjectName("mutedText")
        zoom_out = QPushButton("−")
        zoom_out.setFixedWidth(30)
        zoom_out.clicked.connect(lambda: self._change_preview_zoom(-1))
        zoom_in = QPushButton("＋")
        zoom_in.setFixedWidth(30)
        zoom_in.clicked.connect(lambda: self._change_preview_zoom(1))
        header.addWidget(zoom_out)
        header.addWidget(self.zoom_label)
        header.addWidget(zoom_in)
        layout.addLayout(header)

        self.preview = QTextBrowser()
        self.preview.setObjectName("resumePreview")
        self.preview.setOpenExternalLinks(False)
        self.preview.setOpenLinks(False)
        self.preview.setReadOnly(True)
        self.preview.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        self.preview.setPlaceholderText("填写资料后，简历预览会显示在这里。")
        layout.addWidget(self.preview, 1)
        return panel

    def _bind_shortcuts(self) -> None:
        for sequence, callback in (
            ("Ctrl+S", self._save_now),
            ("Ctrl+N", self._create_resume),
            ("Ctrl+I", self._import_file),
            ("Ctrl+E", self._export_pdf),
            ("Ctrl+Z", self._undo),
            ("Ctrl+Shift+Z", self._redo),
            ("Ctrl+Y", self._redo),
        ):
            action = QAction(self)
            action.setShortcut(QKeySequence(sequence))
            action.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
            action.triggered.connect(lambda _checked=False, handler=callback: handler())
            self.addAction(action)

    # ------------------------------------------------------------- data loading
    def _load_resume(self, resume_id: str) -> None:
        stored = self.repository.get(resume_id)
        if stored is None:
            return
        self._loading = True
        self.current_resume_id = resume_id
        self.resume = normalize_resume(stored)
        self._sync_editor_from_model()
        self._loading = False
        self._dirty = False
        self.save_timer.stop()
        self.history_timer.stop()
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._refresh_resume_sidebar(select_id=resume_id)
        self._render_preview()
        self._set_saved_status()
        self._update_undo_buttons()
        self._apply_theme()

    def _sync_editor_from_model(self) -> None:
        self._loading = True
        self.title_edit.setText(str(self.resume.get("title") or "我的简历"))
        basic = self.resume.get("basic") if isinstance(self.resume.get("basic"), dict) else {}
        for key, editor in self._line_editors.items():
            editor.setText(str(basic.get(key) or ""))
        field_order = basic.get("field_order") or []
        visibility = {field.get("key"): bool(field.get("visible", True)) for field in field_order if isinstance(field, dict)}
        for key, checkbox in self._field_visibility.items():
            checkbox.setChecked(visibility.get(key, True))
        icon_map = basic.get("icons") or {}
        for key, combo in self._basic_icon_controls.items():
            icon_name = str(icon_map.get(key) or "")
            icon_value = ICON_GLYPHS.get(icon_name.casefold(), icon_name)
            index = combo.findData(icon_value)
            if index < 0 and icon_value:
                combo.addItem(icon_value[:24], icon_value[:24])
                index = combo.count() - 1
            combo.setCurrentIndex(index if index >= 0 else combo.findData(FIELD_ICONS.get(key, "⌘")))

        self._sync_photo_controls()
        self._refresh_custom_field_list()
        for kind in COLLECTIONS:
            self._refresh_record_list(kind)
        self.summary_editor.set_content(self.resume.get("summary_html"), self.resume.get("summary"))
        self.skills_editor.set_content(self.resume.get("skills_html"), self.resume.get("skills"))
        self.self_eval_editor.set_content(
            self.resume.get("self_evaluation_html"),
            self.resume.get("self_evaluation") or self.resume.get("summary"),
        )
        self._refresh_certificate_list()
        self._refresh_custom_section_combo()
        self._refresh_custom_item_list()
        self._sync_settings_controls()
        template_id = str(self.resume.get("template") or "modern")
        template_index = self.template_combo.findData(template_id)
        self.template_combo.setCurrentIndex(template_index if template_index >= 0 else 0)
        self._loading = False

    def _refresh_resume_sidebar(self, select_id: str | None = None) -> None:
        records = self.repository.list_resumes()
        if select_id is None:
            select_id = self.current_resume_id
        self._sidebar_updating = True
        self.resume_list.blockSignals(True)
        self.resume_list.clear()
        selected_row = -1
        for index, record in enumerate(records):
            item = QListWidgetItem(record.get("title") or "我的简历")
            item.setData(Qt.ItemDataRole.UserRole, record["id"])
            item.setToolTip(f"最后保存：{record.get('updated_at', '')}")
            item.setSizeHint(QSize(206, 44))
            self.resume_list.addItem(item)
            if record["id"] == select_id:
                selected_row = index
        self.resume_count_label.setText(f"{len(records)} 份")
        if selected_row >= 0:
            self.resume_list.setCurrentRow(selected_row)
        self.resume_list.blockSignals(False)
        self._sidebar_updating = False

    def _save_now(self) -> bool:
        self.save_timer.stop()
        if not self._dirty or not self.current_resume_id or not self.resume:
            return True
        self.resume["title"] = self.title_edit.text().strip() or "我的简历"
        try:
            self.resume = self.repository.save(self.resume)
        except (OSError, ValueError, sqlite3.Error) as error:
            self.save_status.setText("保存失败")
            QMessageBox.critical(self, "无法保存", f"简历尚未写入本机数据库。\n\n{error}")
            return False
        self._write_resume_backup(self.resume)
        self._dirty = False
        self._refresh_resume_sidebar(select_id=self.current_resume_id)
        self._set_saved_status()
        return True

    def _set_saved_status(self) -> None:
        from datetime import datetime

        timestamp = str(self.resume.get("updated_at") or "")
        try:
            time_label = datetime.fromisoformat(timestamp).astimezone().strftime("%H:%M")
            self.save_status.setText(f"已保存在本机 · {time_label}")
        except (TypeError, ValueError):
            self.save_status.setText("已保存在本机")

    def _mutate(self, mutation: Callable[[], None], record_history: bool = True) -> None:
        if self._loading:
            return
        before = deepcopy(self.resume)
        mutation()
        if record_history and not self.history_timer.isActive():
            self._undo_stack.append(before)
            if len(self._undo_stack) > 100:
                self._undo_stack.pop(0)
            self._redo_stack.clear()
        if record_history:
            self.history_timer.start()
        self._mark_dirty()

    def _mark_dirty(self) -> None:
        if self._loading:
            return
        self._dirty = True
        self.save_status.setText("有未保存的更改…")
        self.save_timer.start()
        self._render_preview()
        self._update_undo_buttons()

    def _undo(self) -> None:
        if not self._undo_stack:
            return
        self.history_timer.stop()
        self._redo_stack.append(deepcopy(self.resume))
        self.resume = self._undo_stack.pop()
        self._sync_editor_from_model()
        self._dirty = True
        self.save_status.setText("已撤销 · 等待本机保存…")
        self.save_timer.start()
        self._render_preview()
        self._update_undo_buttons()

    def _redo(self) -> None:
        if not self._redo_stack:
            return
        self.history_timer.stop()
        self._undo_stack.append(deepcopy(self.resume))
        self.resume = self._redo_stack.pop()
        self._sync_editor_from_model()
        self._dirty = True
        self.save_status.setText("已重做 · 等待本机保存…")
        self.save_timer.start()
        self._render_preview()
        self._update_undo_buttons()

    def _update_undo_buttons(self) -> None:
        if hasattr(self, "undo_button"):
            self.undo_button.setEnabled(bool(self._undo_stack))
            self.redo_button.setEnabled(bool(self._redo_stack))

    # --------------------------------------------------------------- basic info
    def _on_title_changed(self, value: str) -> None:
        if self._loading:
            return
        self._mutate(lambda: self.resume.__setitem__("title", value.strip() or "我的简历"))

    def _set_basic_field(self, field: str, value: str) -> None:
        if self._loading:
            return
        self._mutate(lambda: self.resume["basic"].__setitem__(field, value.strip()))

    def _set_basic_icon(self, field: str, icon: str) -> None:
        if self._loading:
            return
        def mutation() -> None:
            self.resume["basic"].setdefault("icons", {})[field] = icon
        self._mutate(mutation)

    def _on_basic_layout_changed(self, _index: int) -> None:
        if self._loading:
            return
        layout = str(self.basic_layout_combo.currentData() or "left")
        self._mutate(lambda: self.resume["basic"].__setitem__("layout", layout))

    def _set_field_visibility(self, field: str, visible: bool) -> None:
        if self._loading:
            return
        def mutation() -> None:
            fields = self.resume["basic"].setdefault("field_order", deepcopy(DEFAULT_BASIC_FIELDS))
            matched = False
            for item in fields:
                if item.get("key") == field:
                    item["visible"] = bool(visible)
                    matched = True
                    break
            if not matched:
                label = next((label for key, label, _placeholder in BASIC_FIELDS if key == field), field)
                fields.append({"id": field, "key": field, "label": label, "visible": bool(visible)})
        self._mutate(mutation)
        self._refresh_field_order_list()

    def _set_photo(self, image_data: str) -> None:
        self._mutate(lambda: self.resume["basic"].__setitem__("photo", image_data))
        self._display_photo()

    def _upload_photo(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "选择本机头像", str(Path.home()), "图片文件 (*.png *.jpg *.jpeg *.webp *.bmp);;所有文件 (*)"
        )
        if not path:
            return
        image = QImage(path)
        if image.isNull():
            QMessageBox.warning(self, "无法读取图片", "请选择有效的本机图片文件。")
            return
        self._set_photo(self._encode_image_data(image, 1400))

    def _remove_photo(self) -> None:
        self._set_photo("")

    def _display_photo(self) -> None:
        if not hasattr(self, "photo_preview"):
            return
        data_uri = safe_image_data_uri((self.resume.get("basic") or {}).get("photo"))
        if not data_uri:
            self.photo_preview.setPixmap(QPixmap())
            self.photo_preview.setText("暂无头像")
            return
        match = re.fullmatch(r"data:image/[^;]+;base64,(.+)", data_uri)
        if not match:
            return
        pixmap = QPixmap()
        if pixmap.loadFromData(base64.b64decode(match.group(1))):
            self.photo_preview.setText("")
            self.photo_preview.setPixmap(
                pixmap.scaled(self.photo_preview.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            )

    def _sync_photo_controls(self) -> None:
        if not hasattr(self, "photo_width_spin"):
            return
        config = self.resume.get("basic", {}).get("photo_config") or {}
        self._updating_photo_controls = True
        self.photo_width_spin.setValue(int(config.get("width", 90)))
        self.photo_height_spin.setValue(int(config.get("height", 120)))
        index = self.photo_ratio_combo.findData(config.get("aspect_ratio", "1:1"))
        self.photo_ratio_combo.setCurrentIndex(index if index >= 0 else 0)
        index = self.photo_radius_combo.findData(config.get("border_radius", "none"))
        self.photo_radius_combo.setCurrentIndex(index if index >= 0 else 0)
        self.photo_radius_spin.setValue(int(config.get("custom_border_radius", 0)))
        self.photo_visible_check.setChecked(bool(config.get("visible", True)))
        self._updating_photo_controls = False
        self._display_photo()

    def _on_photo_size_changed(self, _value: int) -> None:
        if self._loading or self._updating_photo_controls:
            return
        ratio = self.photo_ratio_combo.currentData()
        width = self.photo_width_spin.value()
        height = self.photo_height_spin.value()
        multiplier = {"4:3": 0.75, "3:4": 4 / 3, "16:9": 9 / 16}.get(ratio, 1)
        if ratio != "custom":
            if self.sender() is self.photo_width_spin:
                height = max(24, min(240, round(width * multiplier)))
            else:
                width = max(24, min(240, round(height / multiplier)))
            self._updating_photo_controls = True
            self.photo_width_spin.setValue(width)
            self.photo_height_spin.setValue(height)
            self._updating_photo_controls = False
        self._store_photo_config()

    def _on_photo_ratio_changed(self, _index: int) -> None:
        if self._loading or self._updating_photo_controls:
            return
        self._on_photo_size_changed(self.photo_width_spin.value())

    def _on_photo_config_changed(self, *_args) -> None:
        if self._loading or self._updating_photo_controls:
            return
        self._store_photo_config()

    def _store_photo_config(self) -> None:
        config = {
            "width": self.photo_width_spin.value(),
            "height": self.photo_height_spin.value(),
            "aspect_ratio": self.photo_ratio_combo.currentData(),
            "border_radius": self.photo_radius_combo.currentData(),
            "custom_border_radius": self.photo_radius_spin.value(),
            "visible": self.photo_visible_check.isChecked(),
        }
        self._mutate(lambda: self.resume["basic"].__setitem__("photo_config", config))

    def _refresh_custom_field_list(self) -> None:
        if not hasattr(self, "custom_field_list"):
            return
        self.custom_field_list.blockSignals(True)
        self.custom_field_list.clear()
        fields = self.resume.get("basic", {}).get("custom_fields", [])
        for field in fields:
            if not isinstance(field, dict):
                continue
            visibility = "显示" if field.get("visible", True) else "隐藏"
            label = str(field.get("label") or "未命名字段")
            value = str(field.get("value") or "")
            item = QListWidgetItem(f"{field.get('icon') or '⌘'}  {label}：{value}  ·  {visibility}")
            item.setData(Qt.ItemDataRole.UserRole, field.get("id"))
            item.setSizeHint(QSize(360, 34))
            self.custom_field_list.addItem(item)
        self.custom_field_list.blockSignals(False)

    def _selected_custom_field(self) -> tuple[int, dict[str, Any]] | None:
        item = self.custom_field_list.currentItem()
        if not item:
            return None
        field_id = item.data(Qt.ItemDataRole.UserRole)
        fields = self.resume.get("basic", {}).get("custom_fields", [])
        for index, field in enumerate(fields):
            if str(field.get("id")) == str(field_id):
                return index, field
        return None

    def _add_custom_field(self) -> None:
        dialog = CustomFieldDialog(parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        field = dialog.values()
        self._mutate(lambda: self.resume["basic"].setdefault("custom_fields", []).append(field))
        self._refresh_custom_field_list()

    def _edit_custom_field(self) -> None:
        selected = self._selected_custom_field()
        if selected is None:
            return
        index, field = selected
        dialog = CustomFieldDialog(field, parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self._mutate(lambda: self.resume["basic"]["custom_fields"].__setitem__(index, dialog.values()))
        self._refresh_custom_field_list()

    def _delete_custom_field(self) -> None:
        selected = self._selected_custom_field()
        if selected is None:
            return
        index, _field = selected
        self._mutate(lambda: self.resume["basic"]["custom_fields"].pop(index))
        self._refresh_custom_field_list()

    def _move_custom_field(self, delta: int) -> None:
        selected = self._selected_custom_field()
        if selected is None:
            return
        index, _field = selected
        fields = self.resume["basic"].setdefault("custom_fields", [])
        target = index + delta
        if not 0 <= target < len(fields):
            return
        def mutation() -> None:
            fields[index], fields[target] = fields[target], fields[index]
        self._mutate(mutation)
        self._refresh_custom_field_list()
        self.custom_field_list.setCurrentRow(target)

    # --------------------------------------------------------------- collections
    def _record_title(self, kind: str, record: dict[str, Any]) -> str:
        key = COLLECTIONS[kind]["title_key"]
        return str(record.get(key) or "未命名")

    def _refresh_record_list(self, kind: str) -> None:
        record_list = self._record_lists.get(kind)
        if record_list is None:
            return
        record_list.blockSignals(True)
        record_list.clear()
        records = self.resume.get(kind, [])
        if not isinstance(records, list) or not records:
            empty = QListWidgetItem("还没有内容\n点击上方按钮添加一条记录。")
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
            empty.setSizeHint(QSize(320, 58))
            record_list.addItem(empty)
        else:
            for record in records:
                if not isinstance(record, dict):
                    continue
                title = self._record_title(kind, record)
                subtitle = str(record.get(COLLECTIONS[kind]["subtitle_key"]) or "").strip()
                date = str(record.get("date") or "").strip()
                state = "显示" if record.get("visible", True) else "隐藏"
                line_two = " · ".join(value for value in (subtitle, date, state) if value)
                item = QListWidgetItem(f"{title}\n{line_two or '双击编辑详细信息'}")
                item.setData(Qt.ItemDataRole.UserRole, record.get("id"))
                item.setSizeHint(QSize(350, 58))
                record_list.addItem(item)
        record_list.blockSignals(False)
        self._update_record_buttons(kind, record_list.currentItem())

    def _selected_record(self, kind: str) -> tuple[int, dict[str, Any]] | None:
        item = self._record_lists[kind].currentItem()
        if item is None:
            return None
        record_id = item.data(Qt.ItemDataRole.UserRole)
        if not record_id:
            return None
        for index, record in enumerate(self.resume.get(kind, [])):
            if isinstance(record, dict) and str(record.get("id")) == str(record_id):
                return index, record
        return None

    def _update_record_buttons(self, kind: str, current: QListWidgetItem | None) -> None:
        buttons = self._record_buttons.get(kind, {})
        enabled = bool(current and current.data(Qt.ItemDataRole.UserRole))
        for name, button in buttons.items():
            button.setEnabled(enabled)
        if enabled:
            selected = self._selected_record(kind)
            if selected:
                visible = bool(selected[1].get("visible", True))
                buttons["visibility"].setText("隐藏" if visible else "显示")

    def _add_record(self, kind: str) -> None:
        dialog = RecordEditorDialog(kind, parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        record = dialog.values()
        self._mutate(lambda: self.resume.setdefault(kind, []).append(record))
        self._refresh_record_list(kind)

    def _edit_record(self, kind: str) -> None:
        selected = self._selected_record(kind)
        if selected is None:
            return
        index, record = selected
        dialog = RecordEditorDialog(kind, record=record, parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self._mutate(lambda: self.resume[kind].__setitem__(index, dialog.values()))
        self._refresh_record_list(kind)
        self._record_lists[kind].setCurrentRow(index)

    def _delete_record(self, kind: str) -> None:
        selected = self._selected_record(kind)
        if selected is None:
            return
        index, record = selected
        label = self._record_title(kind, record)
        answer = QMessageBox.question(
            self, f"删除{COLLECTIONS[kind]['title']}", f"确定删除“{label}”吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._mutate(lambda: self.resume[kind].pop(index))
        self._refresh_record_list(kind)

    def _toggle_record_visibility(self, kind: str) -> None:
        selected = self._selected_record(kind)
        if selected is None:
            return
        index, record = selected
        self._mutate(lambda: self.resume[kind][index].__setitem__("visible", not bool(record.get("visible", True))))
        self._refresh_record_list(kind)
        self._record_lists[kind].setCurrentRow(index)

    def _move_record(self, kind: str, delta: int) -> None:
        selected = self._selected_record(kind)
        if selected is None:
            return
        index, _record = selected
        records = self.resume.get(kind, [])
        target = index + delta
        if not 0 <= target < len(records):
            return
        def mutation() -> None:
            records[index], records[target] = records[target], records[index]
        self._mutate(mutation)
        self._refresh_record_list(kind)
        self._record_lists[kind].setCurrentRow(target)

    # --------------------------------------------------------- rich text content
    def _on_rich_content_changed(self, field: str) -> None:
        if self._loading:
            return
        editors = {
            "summary": self.summary_editor,
            "skills": self.skills_editor,
            "self_evaluation": self.self_eval_editor,
        }
        editor = editors[field]
        rich_html = editor.to_html()
        plain = editor.to_plain_text()
        self._mutate(
            lambda: (
                self.resume.__setitem__(field, plain),
                self.resume.__setitem__(f"{field}_html", rich_html),
            )
        )

    # --------------------------------------------------------- image certificates
    def _encode_image_data(self, source: QImage, max_edge: int = 1200) -> str:
        if source.isNull():
            raise ValueError("无法读取该图片文件。")
        edge = max(320, min(1600, int(max_edge)))
        while True:
            scaled = source.scaled(edge, edge, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            flattened = QImage(scaled.size(), QImage.Format.Format_RGB32)
            flattened.fill(QColor("white"))
            painter = QPainter(flattened)
            painter.drawImage(0, 0, scaled)
            painter.end()
            for quality in (84, 75, 65, 55):
                buffer = QBuffer()
                buffer.open(QIODevice.OpenModeFlag.WriteOnly)
                if not flattened.save(buffer, "JPEG", quality):
                    buffer.close()
                    raise ValueError("无法编码该图片文件。")
                encoded = bytes(buffer.data())
                buffer.close()
                if len(encoded) <= 2 * 1024 * 1024 or edge <= 320:
                    payload = base64.b64encode(encoded).decode("ascii")
                    return f"data:image/jpeg;base64,{payload}"
            edge = max(320, int(edge * 0.8))

    def _image_data_from_file(self, file_path: str, max_edge: int = 1200) -> str:
        image = QImage(file_path)
        if image.isNull():
            raise ValueError("无法读取该图片文件。")
        return self._encode_image_data(image, max_edge)

    def _paste_certificate(self) -> None:
        image = QApplication.clipboard().image()
        if image.isNull():
            QMessageBox.information(self, "剪贴板没有图片", "请先复制一张图片，再粘贴到证书与作品列表。")
            return
        try:
            certificate = {"id": str(uuid4()), "url": self._encode_image_data(image, 1200), "width": 100}
        except ValueError as error:
            QMessageBox.warning(self, "图片未添加", str(error))
            return
        self._mutate(lambda: self.resume.setdefault("certificates", []).append(certificate))
        self._refresh_certificate_list()
        self.certificate_list.setCurrentRow(max(0, self.certificate_list.count() - 1))

    def _add_certificates(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self, "添加证书或作品图片", str(Path.home()), "图片文件 (*.png *.jpg *.jpeg *.webp *.bmp);;所有文件 (*)"
        )
        if not paths:
            return
        images = []
        for path in paths:
            try:
                images.append({"id": str(uuid4()), "url": self._image_data_from_file(path, 1200), "width": 100})
            except ValueError as error:
                QMessageBox.warning(self, "图片未添加", f"{Path(path).name}：{error}")
        if images:
            self._mutate(lambda: self.resume.setdefault("certificates", []).extend(images))
            self._refresh_certificate_list()
            self.certificate_list.setCurrentRow(max(0, self.certificate_list.count() - 1))

    def _refresh_certificate_list(self) -> None:
        if not hasattr(self, "certificate_list"):
            return
        current_id = None
        if self.certificate_list.currentItem():
            current_id = self.certificate_list.currentItem().data(Qt.ItemDataRole.UserRole)
        self.certificate_list.blockSignals(True)
        self.certificate_list.clear()
        for index, certificate in enumerate(self.resume.get("certificates", []), start=1):
            if not isinstance(certificate, dict):
                continue
            item = QListWidgetItem(f"证书 / 作品 {index}   ·   宽度 {certificate.get('width', 100)}%")
            item.setData(Qt.ItemDataRole.UserRole, certificate.get("id"))
            data_uri = safe_image_data_uri(certificate.get("url"))
            match = re.fullmatch(r"data:image/[^;]+;base64,(.+)", data_uri)
            if match:
                pixmap = QPixmap()
                if pixmap.loadFromData(base64.b64decode(match.group(1))):
                    item.setIcon(QIcon(pixmap.scaled(54, 48, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)))
            item.setSizeHint(QSize(330, 58))
            self.certificate_list.addItem(item)
            if certificate.get("id") == current_id:
                self.certificate_list.setCurrentItem(item)
        self.certificate_list.blockSignals(False)
        selected_item = self.certificate_list.currentItem()
        if selected_item is None and self.certificate_list.count():
            self.certificate_list.setCurrentRow(0)
        else:
            self._on_certificate_selected(selected_item, None)

    def _selected_certificate(self) -> tuple[int, dict[str, Any]] | None:
        item = self.certificate_list.currentItem() if hasattr(self, "certificate_list") else None
        if not item:
            return None
        certificate_id = item.data(Qt.ItemDataRole.UserRole)
        for index, certificate in enumerate(self.resume.get("certificates", [])):
            if str(certificate.get("id")) == str(certificate_id):
                return index, certificate
        return None

    def _on_certificate_selected(self, current: QListWidgetItem | None, _previous: QListWidgetItem | None) -> None:
        if not hasattr(self, "certificate_width_spin") or current is None:
            return
        selected = self._selected_certificate()
        if selected:
            self.certificate_width_spin.blockSignals(True)
            self.certificate_width_spin.setValue(int(selected[1].get("width", 100)))
            self.certificate_width_spin.blockSignals(False)

    def _set_certificate_width(self, value: int) -> None:
        if self._loading:
            return
        selected = self._selected_certificate()
        if not selected:
            return
        index, _certificate = selected
        self._mutate(lambda: self.resume["certificates"][index].__setitem__("width", value))
        self._refresh_certificate_list()
        self.certificate_list.setCurrentRow(index)

    def _delete_certificate(self) -> None:
        selected = self._selected_certificate()
        if not selected:
            return
        index, _certificate = selected
        self._mutate(lambda: self.resume["certificates"].pop(index))
        self._refresh_certificate_list()

    def _move_certificate(self, delta: int) -> None:
        selected = self._selected_certificate()
        if not selected:
            return
        index, _certificate = selected
        certificates = self.resume.get("certificates", [])
        target = index + delta
        if not 0 <= target < len(certificates):
            return
        def mutation() -> None:
            certificates[index], certificates[target] = certificates[target], certificates[index]
        self._mutate(mutation)
        self._refresh_certificate_list()
        self.certificate_list.setCurrentRow(target)

    # --------------------------------------------------------------- custom data
    def _refresh_custom_section_combo(self) -> None:
        if not hasattr(self, "custom_section_combo"):
            return
        selected = str(self.custom_section_combo.currentData() or self._active_custom_section)
        self.custom_section_combo.blockSignals(True)
        self.custom_section_combo.clear()
        sections = [section for section in self.resume.get("menu_sections", []) if str(section.get("id", "")).startswith("custom")]
        for section in sections:
            self.custom_section_combo.addItem(str(section.get("title") or section["id"]), section["id"])
        index = self.custom_section_combo.findData(selected)
        if index >= 0:
            self.custom_section_combo.setCurrentIndex(index)
        elif self.custom_section_combo.count():
            self.custom_section_combo.setCurrentIndex(0)
        self._active_custom_section = str(self.custom_section_combo.currentData() or "")
        self.custom_section_combo.blockSignals(False)
        self._refresh_custom_item_list()

    def _on_custom_section_changed(self, _index: int) -> None:
        if self._loading:
            return
        self._active_custom_section = str(self.custom_section_combo.currentData() or "")
        self._refresh_custom_item_list()

    def _refresh_custom_item_list(self) -> None:
        if not hasattr(self, "custom_item_list"):
            return
        self.custom_item_list.blockSignals(True)
        self.custom_item_list.clear()
        section_id = str(self.custom_section_combo.currentData() or "")
        items = (self.resume.get("custom_data") or {}).get(section_id, []) if section_id else []
        if not items:
            empty = QListWidgetItem("该自定义模块还没有条目。\n在“布局与样式”中可创建或管理模块。")
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
            empty.setSizeHint(QSize(330, 58))
            self.custom_item_list.addItem(empty)
        for item in items:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or "未命名条目")
            subtitle = str(item.get("subtitle") or item.get("date_range") or "")
            visible = "显示" if item.get("visible", True) else "隐藏"
            row = QListWidgetItem(f"{title}\n{' · '.join(part for part in (subtitle, visible) if part)}")
            row.setData(Qt.ItemDataRole.UserRole, item.get("id"))
            row.setSizeHint(QSize(330, 56))
            self.custom_item_list.addItem(row)
        self.custom_item_list.blockSignals(False)
        self._update_custom_item_buttons(self.custom_item_list.currentItem(), None)

    def _selected_custom_item(self) -> tuple[int, dict[str, Any]] | None:
        item = self.custom_item_list.currentItem() if hasattr(self, "custom_item_list") else None
        if not item:
            return None
        item_id = item.data(Qt.ItemDataRole.UserRole)
        section_id = str(self.custom_section_combo.currentData() or "")
        records = (self.resume.get("custom_data") or {}).get(section_id, [])
        for index, record in enumerate(records):
            if str(record.get("id")) == str(item_id):
                return index, record
        return None

    def _update_custom_item_buttons(self, current: QListWidgetItem | None, _previous: QListWidgetItem | None) -> None:
        enabled = bool(current and current.data(Qt.ItemDataRole.UserRole))
        if hasattr(self, "custom_item_buttons"):
            for name, button in self.custom_item_buttons.items():
                button.setEnabled(name == "add" or enabled)
        if enabled:
            selected = self._selected_custom_item()
            if selected:
                self.custom_item_buttons["visibility"].setText("隐藏" if selected[1].get("visible", True) else "显示")

    def _add_custom_item(self) -> None:
        section_id = str(self.custom_section_combo.currentData() or "")
        if not section_id:
            QMessageBox.information(self, "还没有自定义模块", "请先在“布局与样式”中添加一个自定义模块。")
            return
        dialog = RecordEditorDialog("custom", parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        item = dialog.values()
        self._mutate(lambda: self.resume.setdefault("custom_data", {}).setdefault(section_id, []).append(item))
        self._refresh_custom_item_list()

    def _edit_custom_item(self) -> None:
        selected = self._selected_custom_item()
        if selected is None:
            return
        index, item = selected
        section_id = str(self.custom_section_combo.currentData() or "")
        dialog = RecordEditorDialog("custom", item, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self._mutate(lambda: self.resume["custom_data"][section_id].__setitem__(index, dialog.values()))
        self._refresh_custom_item_list()
        self.custom_item_list.setCurrentRow(index)

    def _delete_custom_item(self) -> None:
        selected = self._selected_custom_item()
        if selected is None:
            return
        index, _item = selected
        section_id = str(self.custom_section_combo.currentData() or "")
        self._mutate(lambda: self.resume["custom_data"][section_id].pop(index))
        self._refresh_custom_item_list()

    def _toggle_custom_item_visibility(self) -> None:
        selected = self._selected_custom_item()
        if selected is None:
            return
        index, item = selected
        section_id = str(self.custom_section_combo.currentData() or "")
        self._mutate(lambda: self.resume["custom_data"][section_id][index].__setitem__("visible", not bool(item.get("visible", True))))
        self._refresh_custom_item_list()
        self.custom_item_list.setCurrentRow(index)

    def _move_custom_item(self, delta: int) -> None:
        selected = self._selected_custom_item()
        if selected is None:
            return
        index, _item = selected
        section_id = str(self.custom_section_combo.currentData() or "")
        items = self.resume["custom_data"][section_id]
        target = index + delta
        if not 0 <= target < len(items):
            return
        def mutation() -> None:
            items[index], items[target] = items[target], items[index]
        self._mutate(mutation)
        self._refresh_custom_item_list()
        self.custom_item_list.setCurrentRow(target)

    # ------------------------------------------------------------- layout editor
    def _sync_settings_controls(self) -> None:
        if not hasattr(self, "font_combo"):
            return
        settings = self.resume.get("global_settings") or DEFAULT_GLOBAL_SETTINGS
        for key, widget in self._setting_controls.items():
            value = settings.get(key, DEFAULT_GLOBAL_SETTINGS.get(key))
            if isinstance(widget, (QSpinBox,)):
                widget.setValue(int(value))
            elif isinstance(widget, (QDoubleSpinBox,)):
                widget.setValue(float(value))
        font = str(settings.get("font_family") or "Noto Sans SC")
        index = self.font_combo.findData(font)
        if index < 0:
            self.font_combo.addItem(font, font)
            index = self.font_combo.count() - 1
        self.font_combo.setCurrentIndex(index)
        for key, checkbox in self.display_checks.items():
            checkbox.setChecked(bool(settings.get(key, DEFAULT_GLOBAL_SETTINGS.get(key, False))))
        layout = self.resume.get("basic", {}).get("layout", "left")
        layout_index = self.basic_layout_combo.findData(layout)
        self.basic_layout_combo.setCurrentIndex(layout_index if layout_index >= 0 else 0)
        self._refresh_field_order_list()
        self._refresh_section_list()
        self._refresh_add_module_combo()
        template_id = str(self.resume.get("template") or "modern")
        template_index = self.template_combo.findData(template_id)
        self.template_combo.setCurrentIndex(template_index if template_index >= 0 else 0)
        self._update_template_description()

    def _set_global_setting(self, key: str, value: Any) -> None:
        if self._loading:
            return
        def mutation() -> None:
            self.resume.setdefault("global_settings", {}).update({key: value})
        self._mutate(mutation)
        if key == "dark_mode":
            self._apply_theme()

    def _on_template_changed(self, _index: int) -> None:
        if self._loading:
            return
        template_id = str(self.template_combo.currentData() or "modern")
        self._mutate(lambda: self.resume.__setitem__("template", template_id))
        self._update_template_description()

    def _update_template_description(self) -> None:
        if not hasattr(self, "template_description"):
            return
        template_id = str(self.template_combo.currentData() or "modern")
        description = next((desc for _label, key, desc in TEMPLATES if key == template_id), "")
        self.template_description.setText(description)

    def _set_theme_color(self, color: str) -> None:
        self._set_global_setting("theme_color", color)

    def _choose_theme_color(self) -> None:
        current = QColor(str(self.resume.get("global_settings", {}).get("theme_color", "#5B55E8")))
        color = QColorDialog.getColor(current, self, "选择简历主题色")
        if color.isValid():
            self._set_theme_color(color.name())

    def _apply_theme(self) -> None:
        app = QApplication.instance()
        if app:
            dark = bool(self.resume.get("global_settings", {}).get("dark_mode", False))
            app.setStyleSheet(stylesheet(dark))

    def _refresh_field_order_list(self) -> None:
        if not hasattr(self, "field_order_list"):
            return
        fields = self.resume.get("basic", {}).get("field_order") or deepcopy(DEFAULT_BASIC_FIELDS)
        self.field_order_list.blockSignals(True)
        self.field_order_list.clear()
        for field in fields:
            if not isinstance(field, dict):
                continue
            key = str(field.get("key") or "")
            label = next((name for field_key, name, _placeholder in BASIC_FIELDS if field_key == key), str(field.get("label") or key))
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, key)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if field.get("visible", True) else Qt.CheckState.Unchecked)
            self.field_order_list.addItem(item)
        self.field_order_list.blockSignals(False)

    def _on_field_order_item_changed(self, item: QListWidgetItem) -> None:
        if self._loading:
            return
        key = str(item.data(Qt.ItemDataRole.UserRole) or "")
        visible = item.checkState() == Qt.CheckState.Checked
        def mutation() -> None:
            for field in self.resume["basic"].setdefault("field_order", []):
                if field.get("key") == key:
                    field["visible"] = visible
                    break
        self._mutate(mutation)
        if key in self._field_visibility:
            self._field_visibility[key].blockSignals(True)
            self._field_visibility[key].setChecked(visible)
            self._field_visibility[key].blockSignals(False)

    def _move_field_order(self, delta: int) -> None:
        row = self.field_order_list.currentRow()
        target = row + delta
        fields = self.resume.get("basic", {}).get("field_order", [])
        if row < 0 or not 0 <= target < len(fields):
            return
        def mutation() -> None:
            fields[row], fields[target] = fields[target], fields[row]
            for index, field in enumerate(fields):
                field["order"] = index
        self._mutate(mutation)
        self._refresh_field_order_list()
        self.field_order_list.setCurrentRow(target)

    def _refresh_section_list(self) -> None:
        if not hasattr(self, "section_list"):
            return
        selected_id = None
        if self.section_list.currentItem():
            selected_id = self.section_list.currentItem().data(Qt.ItemDataRole.UserRole)
        self.section_list.blockSignals(True)
        self.section_list.clear()
        for section in self.resume.get("menu_sections", []):
            item = QListWidgetItem(f"{section.get('icon') or '•'}  {section.get('title') or section.get('id')}")
            item.setData(Qt.ItemDataRole.UserRole, section.get("id"))
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if section.get("enabled", True) else Qt.CheckState.Unchecked)
            item.setSizeHint(QSize(320, 37))
            self.section_list.addItem(item)
            if section.get("id") == selected_id:
                self.section_list.setCurrentItem(item)
        self.section_list.blockSignals(False)
        self._refresh_add_module_combo()
        self._on_section_selected(self.section_list.currentItem(), None)

    def _on_section_item_changed(self, item: QListWidgetItem) -> None:
        if self._loading:
            return
        section_id = str(item.data(Qt.ItemDataRole.UserRole) or "")
        enabled = item.checkState() == Qt.CheckState.Checked
        self._mutate(lambda: self._set_section_value(section_id, "enabled", enabled))

    def _set_section_value(self, section_id: str, key: str, value: Any) -> None:
        for section in self.resume.get("menu_sections", []):
            if section.get("id") == section_id:
                section[key] = value
                return

    def _on_section_selected(self, current: QListWidgetItem | None, _previous: QListWidgetItem | None) -> None:
        if not hasattr(self, "section_title_edit"):
            return
        section_id = str(current.data(Qt.ItemDataRole.UserRole)) if current else ""
        section = next((item for item in self.resume.get("menu_sections", []) if item.get("id") == section_id), None)
        self.section_title_edit.blockSignals(True)
        self.section_title_edit.setText(str(section.get("title") or "") if section else "")
        self.section_title_edit.setEnabled(bool(section and section_id != "basic"))
        self.section_title_edit.blockSignals(False)
        self.section_delete_button.setEnabled(bool(section and section_id != "basic"))

    def _rename_selected_section(self, title: str) -> None:
        if self._loading:
            return
        item = self.section_list.currentItem()
        if not item:
            return
        section_id = str(item.data(Qt.ItemDataRole.UserRole) or "")
        self._mutate(lambda: self._set_section_value(section_id, "title", title.strip() or section_id))
        icon = next((section.get("icon", "•") for section in self.resume.get("menu_sections", []) if section.get("id") == section_id), "•")
        item.setText(f"{icon}  {title.strip() or section_id}")
        self._refresh_custom_section_combo()

    def _move_section(self, delta: int) -> None:
        row = self.section_list.currentRow()
        target = row + delta
        sections = self.resume.get("menu_sections", [])
        if row < 0 or not 0 <= target < len(sections):
            return
        def mutation() -> None:
            sections[row], sections[target] = sections[target], sections[row]
            for index, section in enumerate(sections):
                section["order"] = index
        self._mutate(mutation)
        self._refresh_section_list()
        self.section_list.setCurrentRow(target)

    def _delete_section(self) -> None:
        item = self.section_list.currentItem()
        if not item:
            return
        section_id = str(item.data(Qt.ItemDataRole.UserRole) or "")
        if not section_id or section_id == "basic":
            return
        section = next((section for section in self.resume.get("menu_sections", []) if section.get("id") == section_id), {})
        answer = QMessageBox.question(
            self, "删除模块", f"确定删除“{section.get('title') or section_id}”模块吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        def mutation() -> None:
            self.resume["menu_sections"] = [entry for entry in self.resume.get("menu_sections", []) if entry.get("id") != section_id]
            if section_id.startswith("custom"):
                self.resume.get("custom_data", {}).pop(section_id, None)
            for index, entry in enumerate(self.resume["menu_sections"]):
                entry["order"] = index
        self._mutate(mutation)
        self._refresh_section_list()
        self._refresh_custom_section_combo()

    def _refresh_add_module_combo(self) -> None:
        if not hasattr(self, "add_module_combo"):
            return
        existing = {section.get("id") for section in self.resume.get("menu_sections", [])}
        self.add_module_combo.blockSignals(True)
        self.add_module_combo.clear()
        for section_id, title, icon in STANDARD_MODULES:
            if section_id not in existing:
                self.add_module_combo.addItem(f"{icon}  {title}", section_id)
        self.add_module_button.setEnabled(self.add_module_combo.count() > 0)
        self.add_module_combo.blockSignals(False)

    def _add_standard_section(self) -> None:
        section_id = str(self.add_module_combo.currentData() or "")
        definition = next((item for item in STANDARD_MODULES if item[0] == section_id), None)
        if not definition:
            return
        _section_id, title, icon = definition
        def mutation() -> None:
            self.resume.setdefault("menu_sections", []).append(
                {"id": section_id, "title": title, "icon": icon, "enabled": True, "order": len(self.resume["menu_sections"])}
            )
        self._mutate(mutation)
        self._refresh_section_list()
        self._refresh_custom_section_combo()
        for row in range(self.section_list.count()):
            if self.section_list.item(row).data(Qt.ItemDataRole.UserRole) == section_id:
                self.section_list.setCurrentRow(row)
                break

    def _add_custom_section(self) -> None:
        title, accepted = QInputDialog.getText(self, "新增自定义模块", "模块名称：")
        title = title.strip()
        if not accepted or not title:
            return
        section_id = f"custom-{uuid4().hex[:8]}"
        def mutation() -> None:
            self.resume.setdefault("menu_sections", []).append(
                {"id": section_id, "title": title, "icon": "➕", "enabled": True, "order": len(self.resume["menu_sections"])}
            )
            self.resume.setdefault("custom_data", {})[section_id] = []
        self._mutate(mutation)
        self._refresh_section_list()
        self._refresh_custom_section_combo()
        index = self.custom_section_combo.findData(section_id)
        if index >= 0:
            self.custom_section_combo.setCurrentIndex(index)

    # -------------------------------------------------------------- import/export
    def _create_resume(self) -> None:
        if not self._save_now():
            return
        created = self.repository.create()
        self._load_resume(created["id"])
        self._write_resume_backup(created)

    def _duplicate_resume(self) -> None:
        if not self.current_resume_id or not self._save_now():
            return
        try:
            duplicated = self.repository.duplicate(self.current_resume_id)
        except (KeyError, OSError, sqlite3.Error) as error:
            QMessageBox.critical(self, "复制失败", str(error))
            return
        self._load_resume(duplicated["id"])
        self._write_resume_backup(duplicated)

    def _delete_resume(self) -> None:
        if not self.current_resume_id:
            return
        answer = QMessageBox.question(
            self, "删除简历", f"确定删除“{self.resume.get('title') or '我的简历'}”吗？此操作只影响本机数据。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.save_timer.stop()
        self._dirty = False
        deleted_id = self.current_resume_id
        try:
            self.repository.delete(deleted_id)
            self._delete_resume_backup(deleted_id)
            remaining = self.repository.list_resumes()
            created = self.repository.create() if not remaining else None
            next_id = created["id"] if created else remaining[0]["id"]
            self._load_resume(next_id)
        except (OSError, sqlite3.Error) as error:
            QMessageBox.critical(self, "删除失败", str(error))

    def _import_file(self) -> None:
        if not self._save_now():
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            "导入本机简历",
            str(Path.home()),
            "支持的文件 (*.json *.md *.markdown *.txt *.pdf);;JSON (*.json);;Markdown / 文本 (*.md *.markdown *.txt);;PDF (*.pdf)",
        )
        if not path:
            return
        try:
            extension = Path(path).suffix.lower()
            if extension == ".json":
                with open(path, "r", encoding="utf-8-sig") as source:
                    imported = normalize_resume(extract_resume_payload(json.load(source)))
            elif extension in {".md", ".markdown"}:
                imported = import_markdown_resume(Path(path).read_text(encoding="utf-8-sig"))
            elif extension == ".pdf":
                from pypdf import PdfReader

                reader = PdfReader(path)
                text = "\n".join(page.extract_text() or "" for page in reader.pages)
                if not text.strip():
                    raise ValueError("这个 PDF 没有可提取的文本。扫描件需要本机 OCR；当前版本不会将文件发送到云端。")
                imported = self._resume_from_plain_text(text)
            else:
                imported = self._resume_from_plain_text(Path(path).read_text(encoding="utf-8-sig"))
            imported["id"] = str(uuid4())
            imported["created_at"] = now_iso()
            imported["updated_at"] = now_iso()
            if not imported.get("title") or imported.get("title") == "我的简历":
                imported["title"] = str(imported.get("basic", {}).get("name") or "导入的简历")
            imported = self.repository.save(imported)
        except Exception as error:
            QMessageBox.critical(self, "导入失败", f"无法读取该本机文件。\n\n{error}")
            return
        self._load_resume(imported["id"])
        self._write_resume_backup(imported)
        QMessageBox.information(self, "导入完成", "简历已作为新条目保存在本机，原文件没有被修改。")

    def _resume_from_plain_text(self, text: str) -> dict[str, Any]:
        content = text.strip()
        if not content:
            raise ValueError("文件没有可导入的文本。")
        if re.search(r"^#{1,2}\s+", content, flags=re.MULTILINE):
            return import_markdown_resume(content)
        lines = [line.strip() for line in content.splitlines() if line.strip()]
        resume = new_resume("导入的简历")
        resume["basic"]["name"] = lines[0][:100]
        resume["self_evaluation"] = "\n".join(lines[1:]) if len(lines) > 1 else lines[0]
        return resume

    def _export_json(self) -> None:
        if not self._save_now():
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "导出 JSON 备份", str(Path.home() / safe_filename(self.resume.get("title", "我的简历"), "json")), "JSON 文件 (*.json)"
        )
        if not path:
            return
        destination = Path(path)
        if destination.suffix.lower() != ".json":
            destination = destination.with_suffix(".json")
        try:
            destination.write_text(json.dumps(self.resume, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        except OSError as error:
            QMessageBox.critical(self, "导出失败", str(error))
            return
        QMessageBox.information(self, "导出完成", f"JSON 备份已写入：\n{destination}")

    def _export_markdown(self) -> None:
        if not self._save_now():
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "导出 Markdown", str(Path.home() / safe_filename(self.resume.get("title", "我的简历"), "md")), "Markdown 文件 (*.md)"
        )
        if not path:
            return
        destination = Path(path)
        if destination.suffix.lower() not in {".md", ".markdown"}:
            destination = destination.with_suffix(".md")
        try:
            destination.write_text(generate_resume_markdown(self.resume), encoding="utf-8")
        except OSError as error:
            QMessageBox.critical(self, "导出失败", str(error))
            return
        QMessageBox.information(self, "导出完成", f"Markdown 已写入：\n{destination}")

    def _build_print_document(self, page_size: QSizeF, scale: float = 1.0) -> QTextDocument:
        document = QTextDocument(self)
        document.setDocumentMargin(0)
        document.setHtml(render_resume_html(self.resume, preview_scale=scale, page_mode=True))
        document.setPageSize(page_size)
        return document

    def _export_pdf(self) -> None:
        self._export_pdf_file(long_page=False)

    def _export_long_pdf(self) -> None:
        self._export_pdf_file(long_page=True)

    def _export_pdf_file(self, long_page: bool) -> None:
        if not self._save_now():
            return
        suffix = "_长页.pdf" if long_page else ".pdf"
        default_name = safe_filename(self.resume.get("title", "我的简历"), suffix)
        path, _ = QFileDialog.getSaveFileName(
            self, "导出长页 PDF" if long_page else "导出 A4 PDF",
            str(Path.home() / default_name), "PDF 文件 (*.pdf)",
        )
        if not path:
            return
        destination = Path(path)
        if destination.suffix.lower() != ".pdf":
            destination = destination.with_suffix(".pdf")
        try:
            printer = QPrinter(QPrinter.PrinterMode.HighResolution)
            printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
            printer.setOutputFileName(str(destination))
            margin_mm = 8 if long_page else 11
            if not long_page:
                page_layout = QPageLayout(
                    QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait,
                    QMarginsF(margin_mm, margin_mm, margin_mm, margin_mm), QPageLayout.Unit.Millimeter,
                )
                printer.setPageLayout(page_layout)
                page_points = printer.pageLayout().paintRect(QPageLayout.Unit.Point).size()
                scale = 1.0
                document = self._build_print_document(page_points, scale)
                if self.resume.get("global_settings", {}).get("auto_one_page"):
                    while document.pageCount() > 1 and scale > 0.70:
                        scale = round(scale - 0.04, 2)
                        document = self._build_print_document(page_points, scale)
            else:
                width_mm = 210
                width_points = (width_mm - margin_mm * 2) * 72 / 25.4
                document = self._build_print_document(QSizeF(width_points, 100000))
                content_height_mm = document.size().height() * 25.4 / 72
                height_mm = max(297, content_height_mm + margin_mm * 2 + 6)
                page_size = QPageSize(QSizeF(width_mm, height_mm), QPageSize.Unit.Millimeter, "Resume Long Page")
                printer.setPageLayout(
                    QPageLayout(page_size, QPageLayout.Orientation.Portrait,
                                QMarginsF(margin_mm, margin_mm, margin_mm, margin_mm),
                                QPageLayout.Unit.Millimeter)
                )
                document.setPageSize(printer.pageLayout().paintRect(QPageLayout.Unit.Point).size())
            document.print_(printer)
        except Exception as error:
            QMessageBox.critical(self, "PDF 导出失败", f"无法生成 PDF 文件。\n\n{error}")
            return
        if not destination.exists() or destination.stat().st_size == 0:
            QMessageBox.critical(self, "PDF 导出失败", "未能生成 PDF 文件，请检查保存位置是否可写。")
            return
        note = "单页适配已尽量调整字号。" if not long_page and self.resume.get("global_settings", {}).get("auto_one_page") else ""
        QMessageBox.information(self, "导出完成", f"PDF 已保存到：\n{destination}\n{note}")

    def _export_long_image(self) -> None:
        if not self._save_now():
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "导出长页图片", str(Path.home() / safe_filename(self.resume.get("title", "我的简历"), "png")), "PNG 图片 (*.png)"
        )
        if not path:
            return
        destination = Path(path)
        if destination.suffix.lower() != ".png":
            destination = destination.with_suffix(".png")
        try:
            width = 1100
            document = self._build_print_document(QSizeF(width, 100000))
            height = max(1, int(document.size().height()) + 12)
            image = QImage(width, height, QImage.Format.Format_ARGB32)
            image.fill(QColor("white"))
            painter = QPainter(image)
            document.drawContents(painter)
            painter.end()
            if not image.save(str(destination), "PNG"):
                raise OSError("Qt 无法写入该 PNG 文件。")
        except Exception as error:
            QMessageBox.critical(self, "图片导出失败", str(error))
            return
        QMessageBox.information(self, "导出完成", f"长页 PNG 已保存到：\n{destination}")

    def _print_resume(self) -> None:
        if not self._save_now():
            return
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        dialog = QPrintDialog(printer, self)
        dialog.setWindowTitle("打印简历")
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        page_points = printer.pageLayout().paintRect(QPageLayout.Unit.Point).size()
        document = self._build_print_document(page_points)
        if self.resume.get("global_settings", {}).get("auto_one_page"):
            scale = 1.0
            while document.pageCount() > 1 and scale > 0.70:
                scale = round(scale - 0.04, 2)
                document = self._build_print_document(page_points, scale)
        document.print_(printer)

    # ----------------------------------------------------------- offline helpers
    def _format_resume_text(self) -> None:
        formatted = format_resume_text(self.resume)
        if formatted == self.resume:
            QMessageBox.information(self, "文字整理", "没有发现需要整理的空格或首尾空白。")
            return
        answer = QMessageBox.question(
            self,
            "整理文字",
            "将只整理部分字段中的连续空格和首尾空白，不会改写句意。是否应用？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._mutate(lambda: self.resume.update(formatted))
        self._sync_editor_from_model()
        self._render_preview()

    def _open_proofreader(self) -> None:
        findings = check_resume(self.resume)
        dialog = QDialog(self)
        dialog.setWindowTitle("本地简历校对")
        dialog.resize(590, 470)
        layout = QVBoxLayout(dialog)
        headline = QLabel("离线规则检查 · 文本不会离开本机")
        headline.setObjectName("panelTitle")
        headline.setWordWrap(True)
        layout.addWidget(headline)
        explanation = QLabel("只检查少量常见错别字、重复标点和重复英文单词。结果是提示，不会自动改写；专业词汇请自行判断。")
        explanation.setObjectName("panelSubtitle")
        explanation.setWordWrap(True)
        layout.addWidget(explanation)
        results = QListWidget()
        if findings:
            for finding in findings:
                item = QListWidgetItem(
                    f"{finding['field']} · 第 {finding['line']} 行\n“{finding['text']}” → “{finding['suggestion']}”  ·  {finding['reason']}"
                )
                item.setSizeHint(QSize(520, 58))
                results.addItem(item)
        else:
            results.addItem("未发现本地规则覆盖的明显问题。")
        layout.addWidget(results, 1)
        close = QPushButton("关闭")
        close.clicked.connect(dialog.accept)
        layout.addWidget(close, 0, Qt.AlignmentFlag.AlignRight)
        dialog.exec()

    # ---------------------------------------------------------- preview controls
    def _render_preview(self) -> None:
        if not hasattr(self, "preview") or not self.resume:
            return
        scroll_value = self.preview.verticalScrollBar().value()
        self.preview.setHtml(render_resume_html(self.resume))
        self.preview.verticalScrollBar().setValue(scroll_value)

    def _change_preview_zoom(self, direction: int) -> None:
        current = int(self.zoom_label.text().rstrip("%"))
        current = max(60, min(140, current + direction * 10))
        previous = int(self.zoom_label.text().rstrip("%"))
        if current > previous:
            self.preview.zoomIn(max(1, round((current - previous) / 10)))
        elif current < previous:
            self.preview.zoomOut(max(1, round((previous - current) / 10)))
        self.zoom_label.setText(f"{current}%")

    # ------------------------------------------------------------- resume list
    def _on_resume_selected(self, current: QListWidgetItem | None, _previous: QListWidgetItem | None) -> None:
        if self._sidebar_updating or current is None:
            return
        resume_id = current.data(Qt.ItemDataRole.UserRole)
        if not resume_id or resume_id == self.current_resume_id:
            return
        if not self._save_now():
            self._refresh_resume_sidebar(select_id=self.current_resume_id)
            return
        self._load_resume(str(resume_id))

    def _open_data_folder(self) -> None:
        folder = self.repository.database_path.parent
        folder.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def _refresh_backup_status(self) -> None:
        if not hasattr(self, "backup_status_label"):
            return
        if self._backup_error:
            self.backup_status_label.setText(f"本地备份遇到问题：{self._backup_error}")
        elif self.backup_directory:
            self.backup_status_label.setText(f"本地 JSON 备份已启用\n{self.backup_directory}")
        else:
            self.backup_status_label.setText("本地 JSON 自动备份未设置")
        self.backup_button.setText("更改备份文件夹…" if self.backup_directory else "设置本地备份文件夹…")
        self.backup_disable_button.setEnabled(bool(self.backup_directory))

    def _configure_local_backup(self) -> None:
        start_directory = self.backup_directory or str(Path.home())
        directory = QFileDialog.getExistingDirectory(self, "选择本地 JSON 备份文件夹", start_directory)
        if not directory:
            return
        try:
            selected = Path(directory).expanduser().resolve()
            selected.mkdir(parents=True, exist_ok=True)
            self.repository.set_setting("backup_directory", str(selected))
        except (OSError, sqlite3.Error, ValueError) as error:
            QMessageBox.critical(self, "备份设置失败", f"无法保存备份文件夹设置。\n\n{error}")
            return
        self.backup_directory = str(selected)
        self._backup_error = ""
        total, failed = self._sync_all_backups()
        if failed:
            QMessageBox.warning(self, "部分备份失败", f"成功写入 {total} 份；{failed} 份未能写入。请检查文件夹权限。")
        else:
            QMessageBox.information(self, "本地备份已启用", f"已将 {total} 份简历备份到：\n{selected}\n\n之后每次本地保存都会更新 JSON 副本。")

    def _disable_local_backup(self) -> None:
        if not self.backup_directory:
            return
        answer = QMessageBox.question(
            self,
            "关闭本地自动备份",
            "关闭后将停止更新备份文件。已写入文件夹的 JSON 副本会保留。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.repository.set_setting("backup_directory", "")
        except sqlite3.Error as error:
            QMessageBox.critical(self, "设置失败", str(error))
            return
        self.backup_directory = ""
        self._backup_error = ""
        self._refresh_backup_status()

    def _write_resume_backup(self, resume: dict[str, Any], refresh: bool = True) -> bool:
        if not self.backup_directory:
            return True
        try:
            write_resume_backup(self.backup_directory, resume)
            self._backup_error = ""
        except (OSError, TypeError, ValueError) as error:
            self._backup_error = str(error)
            if refresh:
                self._refresh_backup_status()
            return False
        if refresh:
            self._refresh_backup_status()
        return True

    def _sync_all_backups(self) -> tuple[int, int]:
        if not self.backup_directory:
            self._refresh_backup_status()
            return 0, 0
        succeeded = 0
        failed = 0
        try:
            records = self.repository.list_resumes()
            for record in records:
                resume = self.repository.get(record["id"])
                if resume is not None and self._write_resume_backup(resume, refresh=False):
                    succeeded += 1
                elif resume is not None:
                    failed += 1
        except Exception as error:
            self._backup_error = str(error)
            failed += 1
        if failed:
            self._backup_error = f"{failed} 份简历未能写入，请检查备份文件夹权限。"
        else:
            self._backup_error = ""
        self._refresh_backup_status()
        return succeeded, failed

    def _delete_resume_backup(self, resume_id: Any) -> None:
        if not self.backup_directory:
            return
        try:
            remove_resume_backup(self.backup_directory, resume_id)
        except OSError as error:
            self._backup_error = str(error)
            self._refresh_backup_status()

    def closeEvent(self, event: Any) -> None:
        if not self._save_now():
            event.ignore()
            return
        super().closeEvent(event)
